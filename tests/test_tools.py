import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from PySide6.QtWidgets import QApplication, QTabWidget, QPushButton, QComboBox
from PySide6.QtCore import QTimer
from proxyfinder import app, network, extras, engine

LINK = 'https://t.me/proxy?server=8.8.8.8&port=443&secret=' + 'ab' * 16


class Features(unittest.TestCase):
    def test_qr(self):
        for link in (LINK, LINK.replace('8.8.8.8', 'proxy.example.org')):
            self.assertEqual(extras.decode(extras.encode(link))[0]['link'], link)
        self.assertFalse(extras.decode(extras.encode('https://example.org/')))

    def test_private_source(self):
        for address in ['http://example.org', 'https://u:p@example.org', 'https://example.org:8080']:
            with self.assertRaises(ValueError):
                network.source_host(address)
        with patch('socket.socket') as sock, self.assertRaises(ValueError):
            network.public_list('https://127.0.0.1/a')
        sock.assert_not_called()

    def test_sources(self):
        runner = engine.Engine(dict(limit=15000), lambda event: None)
        with patch.object(engine, 'public_list', return_value=LINK):
            for url in extras.SEEDS:
                runner.extra_source(url)
        self.assertEqual(len(runner.items), 1)
        self.assertEqual(runner.limit, 15000)

    def test_dialog_and_persistence(self):
        qt = QApplication.instance() or QApplication([])
        with TemporaryDirectory() as tmp, patch.object(app, 'ROOT', Path(tmp)):
            w = app.Window()
            item = network.parse_links(LINK, 'example')[0]
            w.items[LINK] = dict(item, state='verified', real_ms=50)
            w.render_table()
            w.table.selectRow(0)
            def apply():
                dialog = qt.activeModalWidget()
                tabs = dialog.findChild(QTabWidget)
                def click(text):
                    next(b for b in dialog.findChildren(QPushButton) if b.text() == text).click()
                click('★ Add selection')
                tabs.widget(2).findChildren(QComboBox)[1].setCurrentIndex(3)
                click('Save settings')
            QTimer.singleShot(0, apply)
            QTimer.singleShot(2000, lambda: qt.activeModalWidget() and qt.activeModalWidget().reject())
            w.tools.open()
            self.assertIn(LINK, w.tools.favorites)
            w.tools.configure(dict(limit=300))
            w.tools.record(w.items[LINK])
            w.got_done, w.stopped, w.timed_out = True, False, False
            w.tools.finish()
            w.close()
            other = app.Window()
            self.assertEqual(other.limit.currentText(), '15000')
            self.assertEqual(other.mode.currentIndex(), 2)
            self.assertEqual(other.tools.history[0][2], {'example': [1, 1]})
            self.assertIn(LINK, other.tools.favorites)
            other.toggle_language()
            self.assertIn('ابزار', other.tools.button.text())
            with patch.object(other, 'begin') as begin:
                other.tools.monitor()
                self.assertTrue(begin.call_args.args[0]['monitor'])
                other.busy = True
                other.tools.monitor()
                begin.assert_called_once()
                other.busy = False
            other.close()

    def test_partial_settings_recover_independently(self):
        qt = QApplication.instance() or QApplication([])
        with TemporaryDirectory() as tmp, patch.object(app, 'ROOT', Path(tmp)):
            (Path(tmp) / 'settings.json').write_text('[]')
            (Path(tmp) / 'tools.json').write_text(
                '{"favorites":null,"limit":"500","history":[null],"profile":9,'
                '"monitor":"false","size":"broken","sources":[42,"https://example.org"]}')
            w = app.Window()
            self.assertEqual(w.limit.currentText(), '500')
            self.assertFalse(w.tools.timer.isActive())
            self.assertFalse(w.tools.history)
            config = dict(mode='find')
            w.tools.configure(config)
            self.assertEqual(config['sources'], ['https://example.org'])
            w.close()

    def test_monitor_does_not_replace_manual_scan(self):
        import json
        qt = QApplication.instance() or QApplication([])
        with TemporaryDirectory() as tmp, patch.object(app, 'ROOT', Path(tmp)):
            w = app.Window()
            item = network.parse_links(LINK, 'example')[0]
            original = dict(item, state='verified', real_ms=50)
            w.items[LINK] = original.copy()
            w.render_table()
            w.progress.setValue(73)
            w.save()
            output = Path(tmp) / 'results.json'
            before = output.read_bytes()
            w.tools.favorites[LINK] = item
            with patch.object(app.QProcess, 'start'), patch.object(w.tools.tray, 'showMessage') as notify:
                w.tools.monitor()
                self.assertEqual(w.items[LINK], original)
                events = [dict(type='result', item=dict(item, state='protocol_failed', real_status='failed')),
                          dict(type='progress', found=1, tested=1, elapsed=4, budget=180,
                               fetching=0, active=0, failed=1), dict(type='done', timed_out=False)]
                w.events_path.write_bytes(b''.join(json.dumps(e).encode() + b'\n' for e in events))
                w.finished()
                notify.assert_called_once()
            self.assertEqual(output.read_bytes(), before)
            self.assertEqual(w.items[LINK], original)
            self.assertEqual(w.progress.value(), 73)
            self.assertFalse(w.busy)
            self.assertEqual(w.tools.history[0][2], {'example': [1, 0]})
            w.close()

    def test_worker_setup_failure_releases_controls(self):
        qt = QApplication.instance() or QApplication([])
        with TemporaryDirectory() as tmp, patch.object(app, 'ROOT', Path(tmp)):
            w = app.Window()
            with patch.object(app.tempfile, 'TemporaryDirectory', side_effect=OSError):
                w.begin(dict(mode='test', items=network.parse_links(LINK, 'manual')))
            self.assertFalse(w.busy)
            self.assertTrue(w.find_button.isEnabled())
            self.assertEqual(w.items[LINK]['real_status'], 'interrupted')
            w.close()

    def test_extra_feed_does_not_starve_other_lists(self):
        feed = '\n'.join(LINK.replace('443', str(port)) for port in range(1, 101))
        with TemporaryDirectory() as tmp, patch.object(engine, 'ROOT', Path(tmp)), \
                patch.object(engine, 'SOURCES', []), patch.object(engine, 'public_list', return_value=feed), \
                patch.object(engine, 'measure', return_value=dict(state='verified')):
            runner = engine.Engine(dict(limit=30, sources=['https://example.org']), lambda e: None)
            runner.extra_source('https://example.org')
            self.assertEqual(len(runner.items), 10)
            runner.run()
            self.assertEqual(len(runner.items), 30)
            self.assertEqual(runner.tested, 30)

    def test_cache_cap_does_not_limit_active_results(self):
        runner = engine.Engine(dict(limit=100), lambda event: None)
        with patch.object(engine, 'CACHE_LIMIT', 2):
            runner.add([network.parse_links(LINK.replace('443', str(port)), 'example')[0]
                        for port in range(1, 6)], fresh=True)
        self.assertEqual(len(runner.fresh), 2)
        self.assertEqual(len(runner.items), 5)

    def test_unusable_source_urls(self):
        for url in ('https://localhost', 'https://224.0.0.1/', 'https://[::1]/',
                    'https://example.org/\x00', 'https://example.org:9000'):
            with self.subTest(url=url), self.assertRaises(ValueError):
                network.source_host(url)

    def test_delayed_render_flushes_without_another_result(self):
        import json
        import time
        qt = QApplication.instance() or QApplication([])
        with TemporaryDirectory() as tmp, patch.object(app, 'ROOT', Path(tmp)):
            w = app.Window()
            w.events_path = Path(tmp) / 'events'
            w.event_offset, w.buffer = 0, b''
            item = dict(network.parse_links(LINK, 'example')[0], state='verified')
            w.events_path.write_bytes(json.dumps(dict(type='result', item=item)).encode() + b'\n')
            w.last_render = time.monotonic() + 1
            w.read_events()
            self.assertEqual(w.table.rowCount(), 0)
            w.last_render = 0
            w.read_events()
            self.assertEqual(w.table.rowCount(), 1)
            w.close()
