"""Desktop tools inspired by Nimku Proxy. No account or remote QR service."""
import json
import re
import time

import zxingcpp as zx
from PySide6.QtCore import QTimer, QUrl, Qt
from PySide6.QtNetwork import QNetworkInformation
from PySide6.QtGui import QDesktopServices, QImage, QPixmap
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QDialog, QFileDialog,
    QFormLayout, QHBoxLayout, QLabel, QListWidget, QMessageBox, QPushButton,
    QSpinBox, QTabWidget, QTextEdit, QVBoxLayout, QWidget, QSystemTrayIcon)
from .network import parse_links, source_host

SEEDS = ['https://raw.githubusercontent.com/SoliSpirit/mtproto/master/all_proxies.txt',
         'https://t.me/s/NimkuProxy']


def encode(link):
    code = memoryview(zx.write_barcode(zx.BarcodeFormat.QRCode, link, 420, 420))
    h, w = code.shape
    return QImage(code.tobytes(), w, h, w, QImage.Format.Format_Grayscale8).copy()


def decode(image):
    if image.isNull():
        return []
    gray = image.convertToFormat(QImage.Format.Format_Grayscale8)
    data = gray.constBits().cast('B', (gray.height(), gray.bytesPerLine()))
    code = zx.read_barcode(data, formats=zx.BarcodeFormat.QRCode)
    return parse_links(code.text, 'QR') if code else []


def launch(item):
    links = parse_links(item['link'], 'Telegram')
    if links:
        return QDesktopServices.openUrl(QUrl(links[0]['link'].replace('https://t.me/', 'tg://')))
    return False


def validated_settings(data):
    """Recover usable fields independently when settings are partial or damaged."""
    if not isinstance(data, dict):
        return {}
    clean = {}
    ranges = dict(profile=(0, 2), theme=(0, 2), accent=(0, 2), mode=(0, 2),
                  timeout=(0, 2), size=(11, 16), radius=(0, 14))
    for key, (low, high) in ranges.items():
        value = data.get(key)
        if type(value) is int and low <= value <= high:
            clean[key] = value
    if data.get('limit') in ('100', '300', '500', '1000', '3000', '15000'):
        clean['limit'] = data['limit']
    clean['monitor'] = data.get('monitor') is True
    if isinstance(data.get('favorites'), list):
        clean['favorites'] = [v for v in data['favorites'] if isinstance(v, str)]
    if isinstance(data.get('sources'), list):
        clean['sources'] = []
        for address in data['sources'][:12]:
            if isinstance(address, str):
                try:
                    source_host(address)
                except ValueError:
                    continue
                if address not in clean['sources']:
                    clean['sources'].append(address)
    history = data.get('history')
    clean['history'] = []
    for row in history[:50] if isinstance(history, list) else ():
        if not isinstance(row, list) or len(row) != 3:
            continue
        stamp, status, counts = row
        if not isinstance(stamp, str) or status not in ('✓', '…') or not isinstance(counts, dict):
            continue
        if all(isinstance(pair, list) and len(pair) == 2 and
               all(type(n) is int for n in pair) and 0 <= pair[1] <= pair[0]
               for pair in counts.values()):
            clean['history'].append(row)
    return clean


class Tools:
    def __init__(self, window, root, style):
        self.w, self.style = window, style
        self.counts, self.down, self.checking = {}, [], False
        QNetworkInformation.loadDefaultBackend()
        self.path = root / 'tools.json'
        try:
            self.data = validated_settings(json.loads(self.path.read_text('utf8')))
        except (ValueError, OSError):
            self.data = {}
        self.favorites = {x['link']: x for x in parse_links(
            '\n'.join(str(v) for v in self.data.get('favorites', []) if isinstance(v, str)), '★')}
        self.history = self.data.get('history', [])
        self.button = QPushButton()
        self.button.clicked.connect(self.open)
        self.connect_button = QPushButton()
        self.connect_button.clicked.connect(self.connect)
        self.timer = QTimer(window)
        self.timer.timeout.connect(self.monitor)
        self.tray = QSystemTrayIcon(window.windowIcon(), window)

    def tr(self, en, fa):
        return fa if self.w.lang == 'fa' else en

    def translate(self):
        self.button.setText(self.tr('★ Tools / QR', '★ ابزارها / QR'))
        self.connect_button.setText(self.tr('Open in Telegram', 'باز کردن در تلگرام'))

    def save(self):
        self.data.update(favorites=list(self.favorites), history=self.history)
        try:
            tmp = self.path.with_suffix('.tmp')
            tmp.write_text(json.dumps(self.data), encoding='utf8')
            tmp.replace(self.path)
        except OSError:
            self.w.log_event('save_error')

    def restore(self):
        d = self.data
        if not d.get('monitor'):
            self.timer.stop()
        elif not self.timer.isActive():
            self.timer.start(15 * 60 * 1000)
        self.tray.setVisible(bool(d.get('monitor')))
        style = self.style
        if d.get('theme') == 1:
            style = style.replace('#17212b', '#15151a').replace('#202e3b', '#272730').replace('#0e1924', '#101015')
        if d.get('theme') == 2:
            style = style.replace('#17212b', '#103032').replace('#202e3b', '#164144').replace('#0e1924', '#092528')
        if d.get('accent') == 1:
            style = style.replace('#5288c1', '#147761').replace('#6ab7f2', '#7feabb')
        if d.get('accent') == 2:
            style = style.replace('#5288c1', '#7250aa').replace('#6ab7f2', '#cab0ff')
        if 'radius' in d:
            style = re.sub(r'border-radius:\d+px', 'border-radius:%dpx' % d['radius'], style)
        self.w.setStyleSheet(style.replace('13px', '%dpx' % d.get('size', 13)))
        if 'limit' in d:
            self.w.limit.setCurrentText(d['limit'])
            self.w.mode.setCurrentIndex(d.get('mode', 0))
            self.w.timeout.setCurrentIndex(d.get('timeout', 1))

    def configure(self, config):
        self.counts = {}
        self.down = []
        self.checking = config.get('monitor', False)
        if config.get('mode') == 'find':
            config['sources'] = self.data.get('sources', SEEDS)
        profile = self.data.get('profile', 0)
        config['workers'] = [24, 32, 10][profile]
        network = QNetworkInformation.instance()
        if not profile and network:
            medium = network.transportMedium()
            if medium == QNetworkInformation.TransportMedium.Cellular:
                config['workers'] = 10
            elif medium == QNetworkInformation.TransportMedium.WiFi:
                config['workers'] = 32
        if self.checking:
            config.update(test_kind='real', budget=180)

    def record(self, item):
        counts = self.counts.setdefault(item['source'], [0, 0])
        counts[0] += 1
        counts[1] += int(item['state'] == 'verified')
        if self.checking and item.get('real_status') == 'failed':
            self.down.append(item['server'])

    def finish(self):
        stamp = time.strftime('%Y-%m-%d %H:%M')
        status = '✓' if self.w.got_done and not self.w.timed_out and not self.w.stopped else '…'
        self.history.insert(0, [stamp, status, self.counts])
        del self.history[50:]
        self.save()
        if self.checking and self.down and not self.w.stopped:
            msg = self.tr('Favorites failed', 'علاقه‌مندی‌های ناموفق')
            self.tray.showMessage(msg, ', '.join(self.down[:5]))
            self.w.statusBar().showMessage(msg + ' · ' + str(len(self.down)), 60000)

    def monitor(self):
        if self.favorites and not self.w.busy and QApplication.activeModalWidget() is None:
            self.w.begin(dict(mode="test", items=list(self.favorites.values()), monitor=True))

    def connect(self):
        self.open_telegram(self.w.selected())

    def open_telegram(self, selected):
        if len(selected) != 1:
            self.w.set_status('choose')
        elif not launch(selected[0]):
            QMessageBox.warning(self.w, 'Telegram', self.tr('Install Telegram Desktop.', 'تلگرام دسکتاپ را نصب کنید.'))

    def open(self):
        w, tr, d = self.w, self.tr, self.data
        dialog = QDialog(w)
        dialog.setWindowTitle(self.button.text())
        dialog.resize(680, 480)
        tabs = QTabWidget()
        layout = QVBoxLayout(dialog)
        layout.addWidget(tabs)

        def tab(title):
            page = QWidget()
            tabs.addTab(page, title)
            return QVBoxLayout(page)

        def button(row, title, action):
            btn = QPushButton(title)
            btn.clicked.connect(lambda: action())
            row.addWidget(btn)
            return btn

        def test(items):
            if items and not w.busy:
                dialog.accept()
                w.begin(dict(mode='test', items=items))

        page = tab(tr('Favorites', 'علاقه‌مندی‌ها'))
        listing = QListWidget()
        page.addWidget(listing)

        def populate():
            listing.clear()
            for item in self.favorites.values():
                listing.addItem(item['server'] + ':' + str(item['port']) + '   …' + item['secret'][-6:])
            listing.setCurrentRow(0)

        def refresh():
            populate()
            w.render_table()
            self.save()

        def add():
            for item in w.selected():
                self.favorites[item['link']] = item
            refresh()

        def current():
            i = listing.currentRow()
            return list(self.favorites.values())[i] if i >= 0 else None

        def remove():
            if current():
                del self.favorites[current()['link']]
                refresh()

        row = QHBoxLayout()
        page.addLayout(row)
        button(row, tr('★ Add selection', '★ افزودن انتخاب‌ها'), add).setEnabled(bool(w.selected()))
        button(row, tr('Remove', 'حذف'), remove)
        button(row, 'Telegram', lambda: current() and self.open_telegram([current()]))
        button(row, tr('Test all', 'تست همه'), lambda: test(list(self.favorites.values()))).setEnabled(not w.busy)
        populate()
        monitor = QCheckBox(tr('Check every 15 minutes while open and idle · notify on failure',
                               'بررسی هر ۱۵ دقیقه هنگام باز و آزاد بودن برنامه و اعلان خطا'))
        monitor.setChecked(bool(d.get('monitor')))
        page.addWidget(monitor)

        page = tab(tr('Share', 'اشتراک'))
        label = QLabel(tr('Select one row to show its QR code.', 'برای نمایش QR یک ردیف انتخاب کنید.'))
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        page.addWidget(label)
        selected = w.selected()
        if len(selected) == 1:
            image = encode(selected[0]['link'])
            label.setPixmap(QPixmap.fromImage(image))
        row = QHBoxLayout()
        page.addLayout(row)

        def export(qr):
            path = QFileDialog.getSaveFileName(dialog, 'Export', 'proxy.png' if qr else 'verified.txt')[0]
            if path:
                try:
                    if qr:
                        if not image.save(path, 'PNG'):
                            raise OSError()
                    else:
                        with open(path, 'w', encoding='utf8') as out:
                            for item in sorted(w.items.values(), key=w.rank):
                                if item.get('state') == 'verified':
                                    print(item['link'], file=out)
                except OSError:
                    QMessageBox.warning(dialog, 'TGProxy', w.t('save_error'))

        def load():
            path = QFileDialog.getOpenFileName(dialog, 'QR', '', 'Images (*.png *.jpg *.jpeg *.bmp *.webp)')[0]
            if path:
                try:
                    items = decode(QImage(path))
                except (ValueError, RuntimeError):
                    items = []
                if len(items) != 1:
                    QMessageBox.warning(dialog, 'QR', w.t('invalid'))
                elif QMessageBox.question(dialog, 'QR', tr('Test proxy?', 'پروکسی تست شود؟') +
                        '\n' + items[0]['server'] + ':' + str(items[0]['port'])) == QMessageBox.StandardButton.Yes:
                    test(items[:1])

        button(row, tr('Import QR', 'ورود QR'), load).setEnabled(not w.busy)
        button(row, tr('Save QR', 'ذخیره QR'), lambda: export(True)).setEnabled(len(selected) == 1)
        button(row, tr('Verified TXT', 'خروجی تأییدشده‌ها'), lambda: export(False)).setEnabled(
            any(x.get('state') == 'verified' for x in w.items.values()))

        page = tab(tr('Scan', 'اسکن'))
        form = QFormLayout()
        page.addLayout(form)

        def combo(name, options, index):
            control = QComboBox()
            control.addItems(options)
            control.setCurrentIndex(index)
            form.addRow(name, control)
            return control

        profile = combo(tr('Network', 'شبکه'), [tr('Auto', 'خودکار'), 'Wi-Fi', 'LTE'], d.get('profile', 0))
        depth = combo(tr('Preset', 'پیش‌تنظیم'), [tr('Custom · main controls', 'دستی · صفحه اصلی'),
            tr('Quick', 'سریع'), tr('Balanced', 'متعادل'), tr('Full · 15,000 / 60 min', 'کامل · ۱۵۰۰۰ / ۶۰ دقیقه')], 0)
        page.addWidget(QLabel(tr('Additional public HTTPS lists · one per line · up to 12 · no redirects',
                                 'منابع عمومی HTTPS اضافی · هر خط یک نشانی · حداکثر ۱۲ · بدون تغییر مسیر')))
        sources = QTextEdit()
        sources.setAcceptRichText(False)
        sources.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        sources.setPlainText('\n'.join(d.get('sources', SEEDS)))
        page.addWidget(sources)
        button(page, tr('Restore Nimku lists', 'بازیابی منابع Nimku'), lambda: sources.setPlainText('\n'.join(SEEDS)))

        page = tab(tr('Appearance', 'ظاهر'))
        form = QFormLayout()
        page.addLayout(form)
        theme = combo(tr('Theme', 'پوسته'), ['Ocean', 'Graphite', 'Forest'], d.get('theme', 0))
        accent = combo(tr('Accent', 'رنگ'), ['Blue', 'Mint', 'Violet'], d.get('accent', 0))
        size = QSpinBox()
        size.setRange(11, 16)
        size.setValue(d.get('size', 13))
        form.addRow(tr('Text size', 'اندازه متن'), size)
        radius = QSpinBox()
        radius.setRange(0, 14)
        radius.setValue(d.get('radius', 5))
        form.addRow(tr('Corner radius', 'گردی گوشه‌ها'), radius)

        page = tab(tr('History', 'تاریخچه'))
        log = QTextEdit()
        log.setReadOnly(True)
        lines = [tr('MTProto verified / completed by source', 'تأیید MTProto / تست تکمیل‌شده به تفکیک منبع')]
        for stamp, status, counts in self.history:
            lines.append('\n' + stamp + '  ' + status)
            for source, (total, passed) in counts.items():
                lines.append(f'{passed}/{total}   {source}')
        log.setPlainText('\n'.join(lines))
        page.addWidget(log)

        def clear():
            self.history.clear()
            log.clear()
            self.save()

        button(page, tr('Clear history', 'پاک کردن تاریخچه'), clear)

        def apply():
            urls = list(dict.fromkeys(x.strip() for x in sources.toPlainText().splitlines() if x.strip()))
            try:
                if len(urls) > 12:
                    raise ValueError()
                for address in urls:
                    source_host(address)
            except ValueError:
                tabs.setCurrentIndex(2)
                QMessageBox.warning(dialog, 'HTTPS', tr('Check the source URLs and limit.', 'نشانی و تعداد منابع را بررسی کنید.'))
                return
            i = depth.currentIndex()
            if i:
                w.limit.setCurrentText(['', '300', '1000', '15000'][i])
                w.mode.setCurrentIndex(i - 1)
            if profile.currentIndex() != d.get("profile", 0):
                w.timeout.setCurrentIndex([1, 0, 2][profile.currentIndex()])
            d.update(monitor=monitor.isChecked(), sources=urls, profile=profile.currentIndex(),
                     limit=w.limit.currentText(), mode=w.mode.currentIndex(), timeout=w.timeout.currentIndex(),
                     theme=theme.currentIndex(), accent=accent.currentIndex(), size=size.value())
            if radius.value() != d.get('radius', 5):
                d['radius'] = radius.value()
            self.save()
            self.restore()
            dialog.accept()

        row = QHBoxLayout()
        layout.addLayout(row)
        button(row, w.t('cancel'), dialog.reject)
        button(row, tr('Save settings', 'ذخیره تنظیمات'), apply).setEnabled(not w.busy)
        dialog.exec()
        dialog.deleteLater()
