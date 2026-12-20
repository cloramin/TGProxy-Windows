"""Streaming scanner. Network work runs in a disposable child process."""
import json
import os
import queue
import random
import sys
import threading
import time
from pathlib import Path
import urllib.parse as url
from .network import Fetcher, parse_links, public_list, source_host
from .probes import measure
from .paths import DATA_DIR as ROOT

SOURCES = [
    ('SoliSpirit/mtproto', 'master', 'verified.txt'),
    ('0xRadikal/Free-Telegram-Proxy', 'main', 'fast/tg.txt'),
    ('tgmtproxy/telegram-mtproto-proxy-list', 'main', 'proxies.txt'),
    ('Therealwh/MTPproxyLIST', 'main', 'verified/proxy_all_verified.txt'),
    ('suryadev-sm/free-mtproto-proxy-list', 'main', 'proxies.txt'),
    ('leshchenko1979/tgproxy', 'main', 'docs/proxies.txt'),
]

CACHE_LIMIT = 20000


class Engine:
    def __init__(self, config, emit):
        self.config, self.emit = config, emit
        self.stop = threading.Event()
        self.lock = threading.RLock()
        self.jobs = queue.Queue()
        self.items, self.endpoints, self.finished = {}, {}, {}
        self.tested = self.active = self.failed = self.fetching = 0
        self.fresh = {}
        self.limit = min(15000, max(1, int(config.get('limit', 300))))
        self.kind = config.get('test_kind', 'both')
        if self.kind not in ('tcp', 'real', 'both'):
            raise ValueError('Invalid test kind')

    def send(self, kind, **values):
        self.emit(dict(type=kind, **values))

    def add(self, items, fresh=False, cap=None):
        items = list(items)
        if fresh:
            with self.lock:
                for item in items:
                    if len(self.fresh) >= CACHE_LIMIT or self.stop.is_set():
                        break
                    self.fresh.setdefault(item['link'], item)
        if cap is not None and len(items) > cap:
            items = random.Random(7).sample(items, cap)
        with self.lock:
            for item in items:
                if self.stop.is_set() or len(self.items) >= self.limit:
                    break
                if item['link'] in self.items:
                    continue
                self.items[item['link']] = item
                key = (item['server'], item['port'], item['secret'] if self.kind != 'tcp' else '')
                if key not in self.endpoints:
                    self.endpoints[key] = []
                    self.jobs.put(key)
                self.endpoints[key].append(item)
                if key in self.finished and self.finished[key]:
                    self.result(item, self.finished[key])

    def result(self, item, checked):
        self.send('result', item=dict(checked, **item))

    def tester(self):
        while not self.stop.is_set():
            try:
                key = self.jobs.get(timeout=.15)
            except queue.Empty:
                continue
            with self.lock:
                self.active += 1
                item = self.endpoints[key][0]
            try:
                checked = measure(item, self.stop, float(self.config.get('timeout', 4.0)), self.kind)
            except Exception:
                checked = dict(item, state='unreachable', test_kind=self.kind, error='INTERNAL_ERROR')
            with self.lock:
                self.finished[key] = checked
                self.active -= 1
                self.tested += 1
                if checked['state'] in ('unreachable', 'protocol_failed'):
                    self.failed += 1
                for item in self.endpoints[key]:
                    self.result(item, checked)
            self.jobs.task_done()

    def add_source(self, items):
        # Give late feeds a chance. Fill spare slots once all downloads finish.
        cap = max(1, self.limit // 3) if self.limit < 15000 else None
        self.add(items, fresh=True, cap=cap)

    def fetch_file(self, repo, branch, path):
        address = f'https://raw.githubusercontent.com/{repo}/{url.quote(branch, safe="")}/{url.quote(path)}'
        self.send('source_start', source=repo)
        try:
            fetcher = Fetcher(lambda _: None, self.stop)
            items = parse_links(fetcher.get(address), address)
            self.add_source(items)
            self.send('source_ok', source=repo, count=len(items))
        except Exception as exc:
            self.send('source_error', source=repo, error=type(exc).__name__)

    def extra_source(self, address):
        label = 'HTTPS'
        try:
            label = source_host(address)
            self.send('source_start', source=label)
            items = parse_links(public_list(address), label)
            self.add_source(items)
            self.send('source_ok', source=label, count=len(items))
        except Exception as exc:
            self.send('source_error', source=label, error=type(exc).__name__)

    def producer(self, fn, *args):
        try:
            fn(*args)
        finally:
            with self.lock:
                self.fetching -= 1

    def launch_source(self, fn, *args):
        with self.lock:
            self.fetching += 1
        threading.Thread(target=self.producer, args=(fn, *args), daemon=True).start()

    def discover(self):
        fetcher = Fetcher(lambda _: self.send('api_limit'), self.stop)
        try:
            endpoint = 'https://api.github.com/search/repositories?' + url.urlencode(dict(q='mtproto proxy list', sort='updated', per_page=6))
            repos = json.loads(fetcher.get(endpoint)).get('items', [])
            for repo in repos:
                if self.stop.is_set():
                    break
                if repo.get('archived') or any(repo['full_name'] == x[0] for x in SOURCES):
                    continue
                name, branch = repo['full_name'], repo['default_branch']
                try:
                    tree = json.loads(fetcher.get(f'https://api.github.com/repos/{name}/git/trees/{url.quote(branch, safe="")}?recursive=1'))
                    paths = [x['path'] for x in tree.get('tree', []) if x['type'] == 'blob'
                             and x.get('size', 0) < 1_000_000 and x['path'].lower().endswith(('.txt', '.md'))
                             and not x['path'].startswith('.')]
                    paths.sort(key=lambda p: (0 if 'prox' in p.lower() else 1, len(p)))
                    for path in paths[:2]:
                        self.fetch_file(name, branch, path)
                except Exception as exc:
                    self.send('source_error', source=name, error=type(exc).__name__)
        except Exception as exc:
            self.send('source_error', source='GitHub API', error=type(exc).__name__)

    def run(self):
        ROOT.mkdir(parents=True, exist_ok=True)
        started = time.monotonic()
        budget = min(3600, max(1, float(self.config.get('budget', 45))))
        for _ in range(max(1, min(32, self.config.get("workers", 24)))):
            threading.Thread(target=self.tester, daemon=True).start()
        if self.config.get('mode') == 'test':
            items = []
            for item in self.config.get('items', []):
                items.extend(parse_links(item.get('link', ''), item.get('source', 'manual')))
            self.add(items)
        else:
            # Retest a small cache sample immediately while fresh sources arrive.
            try:
                cached = json.loads((ROOT / 'cache.json').read_text('utf-8'))
                items = []
                for item in cached[:CACHE_LIMIT]:
                    items.extend(parse_links(item['link'], item.get('source', 'cache')))
                self.add(items, cap=min(40, max(1, self.limit // 5)))
                self.send('cache', count=min(len(items), 40, max(1, self.limit // 5)))
            except (OSError, ValueError, KeyError, TypeError):
                pass
            for address in self.config.get('sources', [])[:12]:
                self.launch_source(self.extra_source, address)
            for source in SOURCES:
                self.launch_source(self.fetch_file, *source)
            if self.config.get('discover'):
                self.launch_source(self.discover)
        filled = False
        while not self.stop.is_set():
            elapsed = time.monotonic() - started
            with self.lock:
                if not self.fetching and not filled and elapsed < budget:
                    filled = True
                    if len(self.items) < self.limit:
                        self.add(self.fresh.values())
                self.send('progress', found=len(self.items), tested=self.tested, failed=self.failed,
                          active=self.active, fetching=self.fetching, elapsed=round(elapsed), budget=budget)
                complete = self.fetching == 0 and self.tested == len(self.endpoints)
            if complete or elapsed >= budget:
                break
            self.stop.wait(.25)
        self.stop.set()
        with self.lock:
            fresh = list(self.fresh.values())
        if fresh:
            try:
                temp = ROOT / 'cache.tmp'
                temp.write_text(json.dumps(fresh), encoding='utf-8')
                temp.replace(ROOT / 'cache.json')
            except OSError:
                self.send('save_error')
        self.send('done', timed_out=not complete)

def worker_main(config_path, events_path):
    output_lock = threading.Lock()
    with open(events_path, 'w', encoding='utf-8') as stream:
        def emit(event):
            with output_lock:
                stream.write(json.dumps(event, ensure_ascii=True) + '\n')
                stream.flush()
        try:
            Engine(json.loads(Path(config_path).read_text('utf-8')), emit).run()
        except Exception as exc:
            emit(dict(type='fatal', error=type(exc).__name__))
    # Stalled DNS/network threads cannot keep a scan alive beyond its budget.
    os._exit(0)
