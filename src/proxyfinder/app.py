"""Qt desktop UI with native bidirectional text and streaming scan results."""
import json
import os
from pathlib import Path
import sys
import time
import tempfile
from PySide6.QtCore import Qt, QProcess, QTimer, QSize
from PySide6.QtGui import QColor, QFont, QIcon, QKeySequence, QShortcut
from PySide6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QComboBox, QCheckBox, QLineEdit, QTableWidget, QTableWidgetItem,
    QHeaderView, QAbstractItemView, QFrame, QProgressBar, QTextEdit, QDialog,
    QDialogButtonBox, QMessageBox, QSizePolicy)
from .extras import Tools
from .network import parse_links
from .table import ProxyTable
from .paths import DATA_DIR, APP_ROOT, PROJECT_ROOT, asset

ROOT = DATA_DIR
LTR, RTL = Qt.LayoutDirection.LeftToRight, Qt.LayoutDirection.RightToLeft
TEXT = {
 'title': ('TGProxy', 'TGProxy'),
 'find': ('پیدا کردن و تست', 'Find & test'),
 'stop': ('توقف', 'Stop'),
 'full': ('کامل · ۶۰ دقیقه', 'Full · 60 minutes'),
 'quick': ('سریع · ۴۵ ثانیه', 'Quick · 45 seconds'),
 'deep': ('گسترده · ۱۲۰ ثانیه', 'Extended · 120 seconds'),
 'limit': ('حداکثر لینک', 'Link limit'),
 'timeout': ('مهلت هر اتصال', 'Connection timeout'),
 'seconds2': ('۲ ثانیه', '2 seconds'),
 'seconds4': ('۴ ثانیه', '4 seconds'),
 'seconds6': ('۶ ثانیه', '6 seconds'),
 'found': ('لینک پیدا شده', 'Links found'),
 'tested': ('تست انجام شده', 'Checks completed'),
 'passed': ('لینک پاسخ‌گو', 'Reachable links'),
 'elapsed': ('ثانیه گذشته', 'Seconds elapsed'),
 'test_sort': ('تست و مرتب‌سازی', 'Test & sort'),
 'test_selected': ('تست انتخاب‌شده‌ها', 'Test selected'),
 'test_all': ('تست دوبارهٔ همه', 'Retest all'),
 'paste': ('افزودن لینک و تست', 'Paste & test'),
 'sort': ('مرتب‌سازی', 'Sort by'),
 'test_visible': ('تست', 'Test'),
 'test_visible_tip': ('تست ردیف‌های نمایش‌داده‌شده با همین ترتیب', 'Test the visible rows in the current sort order'),
 'filter_all': ('همهٔ نتایج', 'All results'),
 'filter_real': ('موفق', 'Successful'),
 'delete_selected': ('حذف انتخاب‌شده‌ها', 'Delete selected'),
 'delete_failed': ('پاک کردن ناموفق‌ها', 'Remove failed'),
 'delete_title': ('حذف نتیجه‌ها', 'Delete results'),
 'delete_confirm': ('آیا مطمئنی می‌خواهی {count} نتیجه را حذف کنی؟', 'Are you sure you want to delete {count} results?'),
 'delete_yes': ('حذف', 'Delete'),
 'deleted': ('{count} نتیجه حذف شد.', '{count} results deleted.'),
 'selected_count': ('{count} ردیف انتخاب شده', '{count} rows selected'),
 'no_failed': ('نتیجهٔ ناموفقی برای حذف وجود ندارد.', 'There are no failed results to remove.'),
 'filter_tcp': ('فقط پاسخ TCP', 'TCP only'),
 'filter_failed': ('ناموفق', 'Failed'),
 'test_failed': ('ناموفق', 'Failed'),
 'uncertain': ('نامشخص', 'Uncertain'),
 'retry_tip': ('پس از وقفه، با مهلت ۱۰ ثانیه دوباره تست شد.', 'Retested with a 10-second timeout after a timeout.'),
 'retry_policy': ('پس از پایان مهلت، یک بار دیگر با مهلت ۱۰ ثانیه تست می‌شود. سقف زمان اسکن پابرجاست.', 'On timeout, retry once with 10 seconds. The overall scan deadline still applies.'),
 'test_timeout': ('پایان مهلت', 'Timed out'),
 'fastest': ('کمترین پینگ TCP', 'Lowest TCP ping'),
 'slowest': ('بیشترین پینگ TCP', 'Highest TCP ping'),
 'server_sort': ('نام سرور', 'Server name'),
 'source_sort': ('منبع', 'Source'),
 'recent': ('آخرین تست', 'Most recent test'),
 'filter': ('جست‌وجوی سرور یا منبع…', 'Search server or source…'),
 'status_col': ('وضعیت', 'Status'),
 'server_col': ('سرور', 'Server'),
 'latency_col': ('TCP Ping · ms', 'TCP Ping · ms'),
 'real_col': ('Real delay · ms', 'Real delay · ms'),
 'test_type': ('نوع تست', 'Test type'),
 'tcp': ('TCP Ping', 'TCP Ping'),
 'real': ('Real delay', 'Real delay'),
 'both': ('هر دو', 'Both'),
 'verified': ('پاسخ پروتکل', 'MTProto response'),
 'protocol_failed': ('پروتکل بی‌پاسخ', 'MTProto failed'),
 'real_fast': ('کمترین تأخیر واقعی', 'Lowest real delay'),
 'real_slow': ('بیشترین تأخیر واقعی', 'Highest real delay'),
 'cleared': ('نتیجه‌ها پاک شدند.', 'Results cleared.'),
 'tcp_tip': ('میانهٔ دو اتصال TCP؛ تأیید پاسخ تلگرام نیست.', 'Median of two TCP connects; not a Telegram response check.'),
 'real_tip': ('زمان اتصال و دریافت پاسخ MTProto از مسیر پروکسی به مرکز دادهٔ ۲؛ بدون ورود به حساب.', 'TCP + MTProxy handshake + nonce-matching resPQ on DC 2; no account login.'),
 'port_col': ('پورت', 'Port'),
 'source_col': ('منبع', 'Source'),
 'time_col': ('زمان تست', 'Tested at'),
 'reachable': ('پورت پاسخ‌گو', 'TCP reachable'),
 'unreachable': ('بی‌پاسخ', 'Unreachable'),
 'testing': ('در حال تست', 'Testing'),
 'interrupted': ('تست ناتمام', 'Interrupted'),
 'copy_top': ('کپی ۲۰ لینک سریع‌تر', 'Copy fastest 20'),
 'copy_selected': ('کپی انتخاب‌شده‌ها', 'Copy selected'),
 'copy_all': ('کپی همهٔ پاسخ‌گوها', 'Copy all reachable'),
 'clear': ('پاک کردن نتایج', 'Clear results'),
 'clear_confirm': ('آیا مطمئنی می‌خواهی همهٔ {count} پروکسی را از نتایج حذف کنی؟', 'Are you sure you want to remove all {count} proxies from the results?'),
 'ready': ('آماده؛ نتیجه‌ها هنگام تست نمایش داده می‌شوند.', 'Ready. Results appear as soon as each test finishes.'),
 'starting': ('در حال شروع؛ دریافت و تست هم‌زمان انجام می‌شوند…', 'Starting — downloading and testing in parallel…'),
 'working': ('دریافت منابع: {fetching} · تست هم‌زمان: {active} · بی‌پاسخ: {failed}', 'Sources loading: {fetching} · Active tests: {active} · Failed: {failed}'),
 'done': ('تست تمام شد؛ {count} لینک پاسخ‌گو.', 'Finished. {count} reachable links.'),
 'deadline': ('زمان تعیین‌شده تمام شد؛ {count} لینک پاسخ‌گو آماده است.', 'Time limit reached. {count} reachable links are ready.'),
 'stopped': ('متوقف شد؛ نتیجه‌های آماده حفظ شدند.', 'Stopped. Completed results were kept.'),
 'no_sources': ('منبعی دریافت نشد؛ دسترسی اینترنت به گیت‌هاب را بررسی و دوباره تلاش کنید.', 'No sources loaded. Check access to GitHub and try again.'),
 'no_pass': ('هیچ سروری پاسخ نداد؛ مهلت اتصال را بیشتر کنید یا دوباره تست بگیرید.', 'No server responded. Increase the connection timeout or try again.'),
 'copied': ('{count} لینک کپی شد.', '{count} links copied.'),
 'choose': ('ابتدا یک یا چند ردیف را انتخاب کنید.', 'Select one or more rows first.'),
 'empty': ('هنوز لینک پاسخ‌گویی برای این کار وجود ندارد.', 'There are no reachable links for this action yet.'),
 'paste_hint': ('لینک‌های پروکسی تلگرام را اینجا بچسبانید؛ هر لینک در یک خط.', 'Paste Telegram proxy links here, one per line.'),
 'invalid': ('لینک معتبر پروکسی تلگرام پیدا نشد.', 'No valid Telegram proxy links were found.'),
 'cancel': ('انصراف', 'Cancel'),
 'run_test': ('شروع تست', 'Start testing'),
 'activity': ('گزارش دریافت', 'Download log'),
 'source_start': ('دریافت از {source}…', 'Downloading from {source}…'),
 'source_ok': ('{count} لینک از {source} دریافت شد.', 'Received {count} links from {source}.'),
 'source_error': ('دریافت از {source} ناموفق بود: {error}', 'Could not load {source}: {error}'),
 'cache': ('تست فوری {count} لینک ذخیره‌شده، هم‌زمان با دریافت منابع تازه.', 'Retesting {count} cached links while fresh sources download.'),
 'api_limit': ('محدودیت گیت‌هاب؛ منابع مستقیم همچنان تست می‌شوند.', 'GitHub API limit reached. Direct sources are still being tested.'),
 'save_error': ('ذخیرهٔ فایل نتیجه یا حافظهٔ موقت ناموفق بود.', 'Could not save results or cache.'),
 'fatal': ('اجرای تست ناموفق بود: {error}', 'The scanner could not run: {error}'),
 'manual': ('ورودی دستی', 'Manual input'),
}

def tr(lang, key, **values):
    # Isolate interpolated Latin tokens; never reverse logical text or copied URLs.
    if lang == 'fa':
        values = {k: '\u2066' + str(v) + '\u2069' for k, v in values.items()}
    return TEXT[key][0 if lang == 'fa' else 1].format(**values)

STYLE = '''
QWidget { background:#17212b; color:#e7eef5; font-family:"Segoe UI"; font-size:13px; }
QLabel { background:transparent; }
QFrame#sidebar { background:#0e1621; border-radius:14px; }
QFrame#card { background:#202e3b; border:1px solid #2c3d4c; border-radius:5px; }
QFrame#card QLabel { background:transparent; }
QLabel#title { font-size:23px; font-weight:700; }
QLabel#muted { color:#93a6b8; }
QLabel#number { font-size:23px; font-weight:600; color:#6ab7f2; }
QLabel#brand { color:#65b5ef; font-size:30px; background:transparent; font-weight:700; }
QPushButton { background:#2b3c4d; border:1px solid #354b60; border-radius:5px; padding:5px 10px; }
QPushButton:hover { background:#354e64; }
QPushButton:disabled { color:#60778b; background:#1f2c38; border-color:#2c3d4c; }
QPushButton#primary { background:#5288c1; border-color:#5288c1; color:white; font-weight:600; }
QPushButton#primary:hover { background:#349cdb; }
QPushButton#stop { color:#f19c9c; }
QComboBox,QLineEdit,QTextEdit { background:#0e1924; border:1px solid #34495b; border-radius:7px; padding:5px; selection-background-color:#2b7cae; }
QComboBox::drop-down { border:0; width:22px; }
QComboBox QAbstractItemView { background:#223344; selection-background-color:#2b7cae; }
QTableWidget { background:#17212b; alternate-background-color:#1b2936; border:1px solid #2c3d4c; border-radius:9px; gridline-color:#233545; selection-background-color:#2b5274; }
QHeaderView::section { background:#202e3b; color:#b4c6d6; padding:4px 6px; border:0; border-right:1px solid #2c3b49; border-bottom:1px solid #334757; }
QTableWidget::item { padding:3px 6px; border-right:1px solid #263542; }
QTableWidget::item:selected { background:#355e80; color:#ffffff; }
QTableWidget::item:selected:!active { background:#355e80; color:#ffffff; }
QTableWidget::item:focus { outline:none; }
QScrollBar:vertical { background:#15222e; width:12px; margin:0; border:0; }
QScrollBar::handle:vertical { background:#456278; min-height:30px; border-radius:5px; }
QScrollBar::handle:vertical:hover { background:#5a7d98; }
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical { height:0; border:0; }
QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical { background:transparent; }
QProgressBar { background:#253748; border:0; border-radius:3px; max-height:5px; }
QProgressBar::chunk { background:#55a9e3; border-radius:3px; }
QCheckBox { spacing:8px; }
QCheckBox::indicator { width:16px; height:16px; }
QToolTip { background:#273f52; color:white; border:0; padding:5px; }
'''

class NumericItem(QTableWidgetItem):
    def __lt__(self, other):
        a, b = self.data(Qt.ItemDataRole.UserRole + 1), other.data(Qt.ItemDataRole.UserRole + 1)
        if a is None or b is None:
            if a is None and b is None:
                return False
            descending = self.tableWidget().horizontalHeader().sortIndicatorOrder() == Qt.SortOrder.DescendingOrder
            return (a is None) if descending else (b is None)
        return a < b

class Window(QMainWindow):
    def __init__(self):
        super().__init__()
        ROOT.mkdir(parents=True, exist_ok=True)
        self.settings = {}
        try:
            self.settings = json.loads((ROOT / 'settings.json').read_text('utf-8'))
        except (OSError, ValueError):
            pass
        if not isinstance(self.settings, dict):
            self.settings = {}
        self.lang = self.settings.get('language', 'en')
        if self.lang not in ('fa', 'en'):
            self.lang = 'fa'
        self.items, self.logs = {}, []
        self.bindings, self.combos = [], []
        self.process = None
        self.busy = False
        self.status_data = ('ready', {})
        self.stats = dict(found=0, tested=0, passed=0, elapsed=0)
        self.setWindowIcon(QIcon(str(asset("icon.svg"))))
        self.resize(1230, 820)
        self.setMinimumSize(1040, 680)
        self.setStyleSheet(STYLE)
        central = QWidget()
        self.setCentralWidget(central)
        outer = QHBoxLayout(central)
        outer.setContentsMargins(12, 12, 12, 12)
        outer.setSpacing(12)
        content = QVBoxLayout()
        content.setSpacing(7)
        outer.addLayout(content, 1)
        heading = QHBoxLayout()
        logo = QLabel()
        logo.setPixmap(QIcon(str(asset('icon.svg'))).pixmap(36, 36))
        logo.setFixedSize(40, 40)
        heading.addWidget(logo)
        heading.addWidget(self.label('title', 'title'))
        heading.addStretch()
        self.tools = Tools(self, ROOT, STYLE)
        heading.addWidget(self.tools.button)
        heading.addWidget(self.tools.connect_button)
        self.language = QPushButton()
        self.language.setFixedHeight(32)
        self.language.clicked.connect(self.toggle_language)
        heading.addWidget(self.language)
        content.addLayout(heading)
        cards = QHBoxLayout()
        self.stat_labels = {}
        for key in ('found', 'tested', 'passed', 'elapsed'):
            card = QFrame()
            card.setObjectName('card')
            card.setFixedHeight(42)
            layout = QHBoxLayout(card)
            layout.setContentsMargins(10, 6, 10, 6)
            value = QLabel('0')
            value.setObjectName('number')
            value.setLayoutDirection(LTR)
            self.stat_labels[key] = value
            layout.addWidget(value)
            layout.addWidget(self.label(key, 'muted'))
            cards.addWidget(card)
        content.addLayout(cards)
        controls = QHBoxLayout()
        self.find_button = self.button('find', self.find, 'primary')
        self.stop_button = self.button('stop', self.cancel, 'stop')
        self.stop_button.setEnabled(False)
        self.mode = self.combo(['quick', 'deep', 'full'])
        self.limit = QComboBox()
        self.limit.setFixedHeight(36)
        self.limit.addItems(['100', '300', '500', '1000', '3000', '15000'])
        self.limit.setCurrentText('300')
        self.limit.setLayoutDirection(LTR)
        controls.addWidget(self.find_button)
        controls.addWidget(self.stop_button)
        controls.addWidget(self.mode)
        controls.addStretch()
        controls.addWidget(self.label('limit', 'muted'))
        controls.addWidget(self.limit)
        content.addLayout(controls)
        card = QFrame()
        card.setObjectName('card')
        card.setFixedHeight(98)
        testing = QVBoxLayout(card)
        testing.setContentsMargins(10, 8, 10, 8)
        testing.setSpacing(6)
        row = QHBoxLayout()
        row.addWidget(self.label('test_type', 'muted'))
        self.test_kind = self.combo(['tcp', 'real', 'both'])
        self.test_kind.setCurrentIndex(2)
        row.addWidget(self.test_kind)
        row.addWidget(self.label('timeout', 'muted'))
        self.timeout = self.combo(['seconds2', 'seconds4', 'seconds6'])
        self.timeout.setCurrentIndex(1)
        row.addWidget(self.timeout)
        row.addStretch()
        self.test_selected = self.button('test_selected', lambda: self.retest(True))
        self.test_all = self.button('test_all', lambda: self.retest(False))
        self.paste_button = self.button('paste', self.paste_dialog)
        for button in (self.test_selected, self.test_all, self.paste_button):
            row.addWidget(button)
        testing.addLayout(row)
        row = QHBoxLayout()
        row.addWidget(self.label('sort', 'muted'))
        self.sort = self.combo(['fastest', 'slowest', 'real_fast', 'real_slow', 'server_sort', 'source_sort', 'recent'])
        self.sort.currentIndexChanged.connect(self.apply_sort)
        row.addWidget(self.sort)
        self.test_visible_button = self.button('test_visible', self.test_visible, 'primary')
        row.addWidget(self.test_visible_button)
        self.search = QLineEdit()
        self.search.setFixedHeight(36)
        self.search.setMinimumWidth(140)
        self.search.textChanged.connect(self.filter_rows)
        row.addWidget(self.search, 1)
        self.result_filter = self.combo(['filter_all', 'filter_real', 'filter_tcp', 'filter_failed', 'uncertain'])
        self.result_filter.currentIndexChanged.connect(self.filter_rows)
        row.addWidget(self.result_filter)
        testing.addLayout(row)
        content.addWidget(card)
        self.status_label = QLabel()
        self.status_label.setFixedHeight(22)
        content.addWidget(self.status_label)
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(4)
        content.addWidget(self.progress)
        self.table = ProxyTable(self.settings.get('column_ratios'))
        self.table.setMinimumHeight(250)
        self.table.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.table.setAlternatingRowColors(True)
        self.table.setShowGrid(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().hide()
        self.table.verticalHeader().setDefaultSectionSize(36)
        self.table.horizontalHeader().setFixedHeight(44)
        self.table.horizontalHeader().setDefaultAlignment(Qt.AlignmentFlag.AlignCenter)
        self.table.setSortingEnabled(True)
        self.table.doubleClicked.connect(self.copy_double_clicked)
        self.copy_shortcut = QShortcut(QKeySequence.StandardKey.Copy, self.table)
        self.copy_shortcut.activated.connect(self.copy_selected)
        self.escape_shortcut = QShortcut(QKeySequence(Qt.Key.Key_Escape), self)
        self.escape_shortcut.activated.connect(self.clear_selection)
        content.addWidget(self.table, 1)
        self.selection_bar = QFrame()
        selection_layout = QHBoxLayout(self.selection_bar)
        selection_layout.setContentsMargins(0,0,0,0)
        self.selection_label = QLabel()
        selection_layout.addWidget(self.selection_label)
        self.selection_copy = QPushButton()
        self.selection_copy.setIcon(QIcon(str(asset('copy.svg'))))
        self.selection_copy.setIconSize(QSize(20,20))
        self.selection_copy.setFixedSize(36,36)
        self.selection_copy.clicked.connect(self.copy_selected)
        self.selection_delete = QPushButton()
        self.selection_delete.setIcon(QIcon(str(asset('trash.svg'))))
        self.selection_delete.setIconSize(QSize(20,20))
        self.selection_delete.setFixedSize(36,36)
        self.selection_delete.clicked.connect(self.delete_selected)
        selection_layout.addWidget(self.selection_copy)
        selection_layout.addWidget(self.selection_delete)
        selection_layout.addStretch()
        self.selection_bar.hide()
        content.addWidget(self.selection_bar)
        self.table.itemSelectionChanged.connect(self.update_selection_actions)
        row = QHBoxLayout()
        for key, fn in [('copy_top', self.copy_top), ('copy_all', self.copy_all)]:
            row.addWidget(self.button(key, fn, 'primary' if key == 'copy_top' else ''))
        row.addStretch()
        self.activity = self.button('activity', self.toggle_activity)
        row.addWidget(self.activity)
        self.clear_button = self.button('clear', self.clear_results)
        row.addWidget(self.clear_button)
        self.delete_failed_button = self.button('delete_failed', self.delete_failed)
        row.addWidget(self.delete_failed_button)
        content.addLayout(row)
        self.activity_dialog = QDialog(self)
        self.activity_dialog.resize(760, 320)
        log_layout = QVBoxLayout(self.activity_dialog)
        self.logbox = QTextEdit()
        self.logbox.setReadOnly(True)
        log_layout.addWidget(self.logbox)
        self.event_timer = QTimer(self)
        self.event_timer.setInterval(100)
        self.event_timer.timeout.connect(self.read_events)
        self.tools.restore()
        self.refresh_language()
        self.apply_sort()

    def t(self, key, **values):
        return tr(self.lang, key, **values)

    def label(self, key, name=''):
        label = QLabel()
        label.setTextFormat(Qt.TextFormat.PlainText)
        label.setObjectName(name)
        self.bindings.append((label, key))
        return label

    def button(self, key, fn, name=''):
        button = QPushButton()
        button.setFixedHeight(36)
        button.setObjectName(name)
        button.clicked.connect(fn)
        self.bindings.append((button, key))
        return button

    def combo(self, keys):
        combo = QComboBox()
        combo.setFixedHeight(36)
        combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        combo.addItems([self.t(k) for k in keys])
        self.combos.append((combo, keys))
        return combo

    def toggle_language(self):
        self.lang = 'en' if self.lang == 'fa' else 'fa'
        self.refresh_language()
        try:
            self.save_settings()
        except OSError:
            self.log_event('save_error')

    def refresh_language(self):
        self.setLayoutDirection(RTL if self.lang == 'fa' else LTR)
        self.setWindowTitle(self.t('title'))
        self.activity_dialog.setWindowTitle(self.t('activity'))
        self.tools.translate()
        self.language.setText('English' if self.lang == 'fa' else 'فارسی')
        self.language.setLayoutDirection(LTR if self.lang == 'fa' else RTL)
        for widget, key in self.bindings:
            text = self.t(key)
            widget.setText(text.replace('&', '&&') if isinstance(widget, (QPushButton, QCheckBox)) else text)
        for combo, keys in self.combos:
            combo.blockSignals(True)
            for i, key in enumerate(keys):
                combo.setItemText(i, self.t(key))
            combo.setMinimumWidth(combo.fontMetrics().horizontalAdvance(max([self.t(k) for k in keys], key=len)) + 48)
            combo.blockSignals(False)
        self.timeout.setToolTip(self.t('retry_policy'))
        self.search.setPlaceholderText(self.t('filter'))
        self.test_visible_button.setToolTip(self.t('test_visible_tip'))
        self.selection_copy.setToolTip(self.t('copy_selected'))
        self.selection_copy.setAccessibleName(self.t('copy_selected'))
        self.selection_delete.setToolTip(self.t('delete_selected'))
        self.selection_delete.setAccessibleName(self.t('delete_selected'))
        self.table.setHorizontalHeaderLabels([self.t(k) for k in ('status_col', 'server_col', 'port_col', 'latency_col', 'real_col', 'source_col', 'time_col')])
        self.table.horizontalHeaderItem(3).setToolTip(self.t('tcp_tip'))
        self.table.horizontalHeaderItem(4).setToolTip(self.t('real_tip'))
        self.status_label.setText(self.t(self.status_data[0], **self.status_data[1]))
        self.render_table()
        self.render_logs()

    def set_status(self, key, **values):
        self.status_data = (key, values)
        self.status_label.setText(self.t(key, **values))

    def log_event(self, key, **values):
        self.logs.append((key, values))
        self.logs = self.logs[-100:]
        self.render_logs()

    def render_logs(self):
        self.logbox.setPlainText('\n'.join(self.t(key, **values) for key, values in self.logs))
        self.logbox.verticalScrollBar().setValue(self.logbox.verticalScrollBar().maximum())

    def toggle_activity(self):
        if self.activity_dialog.isVisible():
            self.activity_dialog.hide()
        else:
            self.activity_dialog.show()

    def update_stats(self):
        self.stats['passed'] = len(self.reachable())
        for key, value in self.stats.items():
            self.stat_labels[key].setText(str(value))

    def reachable(self):
        return [x for x in self.items.values() if x.get('state') in ('reachable', 'verified')]

    def selected(self):
        return [self.items[self.table.item(i.row(), 0).data(Qt.ItemDataRole.UserRole)]
                for i in self.table.selectionModel().selectedRows()
                if self.table.item(i.row(),0) is not None and not self.table.isRowHidden(i.row())
                and self.table.item(i.row(),0).data(Qt.ItemDataRole.UserRole) in self.items]

    def update_selection_actions(self):
        if not hasattr(self,'selection_bar'):
            return
        count = len(self.selected())
        self.selection_bar.setVisible(count > 0)
        self.selection_label.setText(self.t('selected_count',count=count))
        self.selection_delete.setEnabled(count > 0 and not self.busy)

    def clear_selection(self):
        # Clear the current index too, so focus changes cannot revive an old row.
        self.table.selectionModel().clear()
        self.update_selection_actions()

    def render_table(self):
        selected = {x['link'] for x in self.selected()} if self.table.rowCount() else set()
        self.table.blockSignals(True)
        self.table.clearSelection()
        header = self.table.horizontalHeader()
        sort_column, sort_order = header.sortIndicatorSection(), header.sortIndicatorOrder()
        self.table.setSortingEnabled(False)
        self.table.setRowCount(len(self.items))
        for row, item in enumerate(self.items.values()):
            source = item['source'].replace('https://raw.githubusercontent.com/', '')
            if source == 'manual':
                source = self.t('manual')
            def number(key):
                if item.get(key) is not None:
                    return f"{item[key]:.1f}"
                if item.get(key.split('_')[0] + '_status') == 'timeout':
                    return self.t('uncertain')
                if item.get(key.split('_')[0] + '_status') == 'failed':
                    timed_out = key == 'real_ms' and 'TIMEOUT' in str(item.get('real_error', ''))
                    return self.t('test_timeout' if timed_out else 'test_failed')
                return '—'
            star = '★ ' if item['link'] in self.tools.favorites else ''
            values = [star + self.t(item.get('state', 'testing')), item['server'], str(item['port']),
                      number('tcp_ms'), number('real_ms'), source, item.get('tested_at', '')[11:19] or '—']
            for col, value in enumerate(values):
                cell = NumericItem(value) if col in (2, 3, 4, 6) else QTableWidgetItem(value)
                cell.setData(Qt.ItemDataRole.UserRole, item['link'])
                if col in (2, 3, 4):
                    key = {2: 'port', 3: 'tcp_ms', 4: 'real_ms'}[col]
                    cell.setData(Qt.ItemDataRole.UserRole + 1, item.get(key))
                elif col == 6:
                    cell.setData(Qt.ItemDataRole.UserRole + 1, item.get('tested_at', ''))
                if col > 0 and not (col == 5 and item['source'] == 'manual'):
                    cell.setText('\u2066' + value + '\u2069')
                    cell.setTextAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
                if col == 0:
                    color = '#68d7ae' if item.get('state') == 'verified' else '#78b7e5' if item.get('state') == 'reachable' else '#e6b877'
                    cell.setForeground(QColor(color))
                tooltip = item['link'] if col == 1 else value
                if col in (3, 4):
                    prefix = 'tcp' if col == 3 else 'real'
                    tooltip = self.t(prefix + '_tip') + '\n' + item.get(prefix + '_tested_at', '')
                    if item.get(prefix + '_retried'):
                        tooltip += '\n' + self.t('retry_tip')
                    if col == 4 and item.get('real_error'):
                        tooltip += '\n' + item['real_error']
                cell.setToolTip(tooltip)
                self.table.setItem(row, col, cell)
            if item['link'] in selected:
                for col in range(7):
                    self.table.item(row, col).setSelected(True)
        self.table.setSortingEnabled(True)
        self.table.sortItems(max(0, sort_column), sort_order)
        self.table.blockSignals(False)
        self.filter_rows()

    def filter_rows(self):
        query = self.search.text().casefold().strip()
        for row in range(self.table.rowCount()):
            item = self.items[self.table.item(row, 0).data(Qt.ItemDataRole.UserRole)]
            kind = self.result_filter.currentIndex()
            matches = [True, item.get('state') == 'verified', item.get('tcp_ms') is not None and item.get('real_ms') is None, item.get('state') in ('unreachable', 'protocol_failed', 'interrupted'), item.get('state') == 'uncertain'][kind]
            self.table.setRowHidden(row, not matches or query not in (item['server'] + ' ' + item['source']).casefold())
        self.update_selection_actions()

    def apply_sort(self):
        column, descending = [(3, False), (3, True), (4, False), (4, True), (1, False), (5, False), (6, True)][self.sort.currentIndex()]
        self.table.sortItems(column, Qt.SortOrder.DescendingOrder if descending else Qt.SortOrder.AscendingOrder)

    def test_visible(self):
        self.apply_sort()
        items = [self.items[self.table.item(row, 0).data(Qt.ItemDataRole.UserRole)]
                 for row in range(self.table.rowCount()) if not self.table.isRowHidden(row)]
        if items:
            self.begin({'mode': 'test', 'items': items})
        else:
            self.set_status('empty')

    def find(self):
        if self.busy:
            return
        self.items.clear()
        self.table.setRowCount(0)
        self.begin({'mode': 'find', 'discover': self.mode.currentIndex() > 0})

    def retest(self, selected):
        items = self.selected() if selected else list(self.items.values())
        if not items:
            self.set_status('choose' if selected else 'empty')
            return
        self.begin({'mode': 'test', 'items': items})

    def begin(self, config):
        if self.busy:
            return
        self.busy, self.stopped, self.got_done = True, False, False
        self.scan_mode = config['mode']
        if not config.get('monitor'):
            self.logs.clear()
            self.stats = dict(found=0, tested=0, passed=0, elapsed=0)
            self.render_logs()
            self.update_stats()
        config.update(limit=int(self.limit.currentText()), timeout=[2, 4, 6][self.timeout.currentIndex()],
                      test_kind=['tcp', 'real', 'both'][self.test_kind.currentIndex()],
                      budget=[45, 120, 3600][self.mode.currentIndex()])
        self.tools.configure(config)
        if config['mode'] == 'test':
            config['limit'] = len(config['items'])
            # Preserve original dictionaries for serialization; invalidate stale test results.
            config['items'] = [dict(x) for x in config['items']]
            if not self.tools.checking:
                for item in config['items']:
                    self.items[item['link']] = dict(item, state='testing', tested_at='')
                    for prefix in ('tcp', 'real') if config['test_kind'] == 'both' else (config['test_kind'],):
                        self.items[item['link']][prefix + '_retried'] = False
                        self.items[item['link']][prefix + '_error'] = None
                        self.items[item['link']][prefix + '_ms'] = None
                        self.items[item['link']][prefix + '_status'] = 'testing'
                self.render_table()
        if not self.tools.checking:
            self.set_status('starting')
            self.progress.setValue(0)
        self.set_busy(True)
        self.buffer = b''
        self.event_offset = 0
        self.scan_temp = None
        try:
            self.scan_temp = tempfile.TemporaryDirectory(prefix='scan-', dir=ROOT)
            self.config_path = Path(self.scan_temp.name) / 'config.json'
            self.events_path = Path(self.scan_temp.name) / 'events.jsonl'
            self.config_path.write_text(json.dumps(config), encoding='utf-8')
        except OSError:
            self.abort_start(self.t('save_error'))
            return
        if self.process is not None:
            self.process.deleteLater()
        self.process = QProcess(self)
        self.process.setWorkingDirectory(str(APP_ROOT))
        self.process.finished.connect(self.finished)
        self.process.errorOccurred.connect(self.process_error)
        if getattr(sys, 'frozen', False):
            program, args = sys.executable, ['--worker', str(self.config_path), str(self.events_path)]
        else:
            program = str(Path(sys.executable).with_name('python.exe')) if os.name == 'nt' else sys.executable
            args = [str(PROJECT_ROOT / 'run.py'), '--worker', str(self.config_path), str(self.events_path)]
        self.render_pending = False
        self.last_render = 0
        self.event_timer.start()
        self.process.start(program, args)

    def set_busy(self, busy):
        for widget in (self.find_button, self.test_selected, self.test_all, self.paste_button, self.mode, self.limit, self.timeout, self.test_kind, self.clear_button, self.test_visible_button, self.delete_failed_button):
            widget.setEnabled(not busy)
        self.stop_button.setEnabled(busy)
        self.update_selection_actions()

    def read_events(self):
        if not hasattr(self, 'events_path') or not self.events_path.exists():
            return
        with self.events_path.open('rb') as stream:
            stream.seek(self.event_offset)
            self.buffer += stream.read()
            self.event_offset = stream.tell()
        changed = False
        lines = self.buffer.split(b'\n')
        self.buffer = lines.pop()
        for line in lines:
            try:
                event = json.loads(line)
            except ValueError:
                continue
            kind = event.pop('type')
            if kind == 'result':
                item = event['item']
                self.tools.record(item)
                if self.tools.checking:
                    continue
                if item.get('state') in ('reachable', 'verified', 'uncertain') or item.get('tcp_ms') is not None or self.scan_mode == 'test':
                    previous = self.items.get(item['link'], {})
                    self.items[item['link']] = dict(previous, **item)
                    if item.get('test_kind') == 'tcp' and item.get('tcp_status') in ('failed', 'timeout'):
                        self.items[item['link']]['real_ms'] = None
                        self.items[item['link']]['real_status'] = 'not_tested'
                        self.items[item['link']]['real_retried'] = False
                        self.items[item['link']]['real_error'] = None
                    changed = True
            elif kind == 'progress' and not self.tools.checking:
                self.stats.update({k: event[k] for k in ('found', 'tested', 'elapsed')})
                self.update_stats()
                self.progress.setValue(min(100, int(100 * event['elapsed'] / event['budget'])))
                self.set_status('working', **{k: event[k] for k in ('fetching', 'active', 'failed')})
            elif kind == 'done':
                self.got_done = True
                self.timed_out = event['timed_out']
            elif kind in TEXT:
                self.log_event(kind, **event)
        if changed:
            self.render_pending = True
        if getattr(self, 'render_pending', False) and time.monotonic() - getattr(self, 'last_render', 0) >= min(3, len(self.items) / 2000):
            self.render_pending = False
            self.last_render = time.monotonic()
            self.render_table()
            self.update_stats()

    def process_error(self, error):
        if error == QProcess.ProcessError.FailedToStart:
            self.abort_start(self.process.errorString())

    def abort_start(self, error):
        self.log_event('fatal', error=error)
        self.interrupt_pending()
        self.finish_ui()
        self.tools.checking = False
        self.set_status('fatal', error=error)

    def interrupt_pending(self):
        for item in self.items.values():
            if item.get('state') == 'testing':
                item['state'] = 'interrupted'
                for key in ('real_status', 'tcp_status'):
                    if item.get(key) == 'testing':
                        item[key] = 'interrupted'
        self.render_table()

    def finished(self, *args):
        self.read_events()
        if self.tools.checking:
            self.finish_ui()
            self.tools.finish()
            self.tools.checking = False
            return
        self.interrupt_pending()
        self.finish_ui()
        self.tools.finish()
        count = len(self.reachable())
        if self.stopped:
            self.set_status('stopped')
        elif not self.got_done:
            self.set_status('fatal', error='Process exited')
        elif not count:
            self.set_status('no_sources' if not self.stats['found'] else 'no_pass')
        else:
            self.set_status('deadline' if self.timed_out else 'done', count=count)
        self.save()

    def finish_ui(self):
        self.event_timer.stop()
        if getattr(self, 'scan_temp', None):
            try:
                self.scan_temp.cleanup()
            except OSError:
                self.log_event('save_error')
            self.scan_temp = None
        self.busy = False
        self.set_busy(False)
        self.update_stats()
        if not self.tools.checking and self.got_done and not self.timed_out:
            self.progress.setValue(100)

    def cancel(self):
        if self.busy and self.process:
            self.stopped = True
            self.process.kill()

    def save(self):
        try:
            results = sorted(self.reachable(), key=self.rank)
            (ROOT / 'results.txt').write_text('\n'.join(x['link'] for x in results), encoding='utf-8')
            (ROOT / 'results.json').write_text(json.dumps(results, indent=2), encoding='utf-8')
        except OSError:
            self.log_event('save_error')

    def copy(self, items, quiet=False, selected=False):
        items = list(items) if selected else [x for x in items if x.get('state') in ('reachable', 'verified')]
        if not items:
            self.set_status('empty')
            return
        QApplication.clipboard().setText('\n'.join(x['link'] for x in items))
        self.clear_selection()
        if not quiet:
            self.set_status('copied', count=len(items))

    def copy_top(self, checked=False, quiet=False):
        items, seen = [], set()
        for item in sorted(self.reachable(), key=self.rank):
            key = (item['server'], item['port'])
            if key not in seen:
                items.append(item)
                seen.add(key)
            if len(items) == 20:
                break
        self.copy(items, quiet)

    def copy_all(self):
        self.copy(sorted(self.reachable(), key=self.rank))

    def copy_selected(self):
        self.copy(self.selected(), selected=True)

    def copy_double_clicked(self, index):
        link = self.table.item(index.row(), 0).data(Qt.ItemDataRole.UserRole)
        self.copy([self.items[link]], selected=True)

    @staticmethod
    def rank(item):
        return item.get('real_ms') if item.get('real_ms') is not None else item.get('tcp_ms', float('inf')) or float('inf')

    def clear_results(self):
        if self.busy:
            return
        if self.items and not self.confirm_delete(len(self.items), all_results=True):
            return
        self.clear_selection()
        self.table.setRowCount(0)
        self.items.clear()
        self.stats = dict(found=0, tested=0, passed=0, elapsed=0)
        self.update_stats()
        self.progress.setValue(0)
        self.save()
        self.set_status('cleared')

    def confirm_delete(self,count,all_results=False):
        dialog = QMessageBox(self)
        dialog.setWindowTitle(self.t('delete_title'))
        dialog.setText(self.t('clear_confirm' if all_results else 'delete_confirm',count=count))
        dialog.setIcon(QMessageBox.Icon.Question)
        delete = dialog.addButton(self.t('delete_yes'),QMessageBox.ButtonRole.DestructiveRole)
        cancel = dialog.addButton(self.t('cancel'),QMessageBox.ButtonRole.RejectRole)
        dialog.setDefaultButton(cancel)
        dialog.exec()
        return dialog.clickedButton() == delete

    def remove_items(self,items):
        if self.busy or not items or not self.confirm_delete(len(items)):
            return
        self.clear_selection()
        self.table.setRowCount(0)
        for item in items:
            self.items.pop(item['link'],None)
        self.render_table()
        self.update_stats()
        self.save()
        self.set_status('deleted',count=len(items))

    def delete_selected(self):
        self.remove_items(self.selected())

    def delete_failed(self):
        failed = [x for x in self.items.values() if x.get('state') in ('unreachable','protocol_failed')]
        if failed:
            self.remove_items(failed)
        else:
            self.set_status('no_failed')

    def save_settings(self):
        (ROOT / 'settings.json').write_text(json.dumps(dict(language=self.lang,
            column_ratios=self.table.column_ratios())), encoding='utf-8')

    def paste_dialog(self):
        dialog = QDialog(self)
        dialog.setWindowTitle(self.t('paste'))
        dialog.resize(680, 330)
        layout = QVBoxLayout(dialog)
        layout.addWidget(QLabel(self.t('paste_hint')))
        edit = QTextEdit()
        edit.setAcceptRichText(False)
        edit.setLayoutDirection(LTR)
        layout.addWidget(edit)
        buttons = QDialogButtonBox()
        run = buttons.addButton(self.t('run_test'), QDialogButtonBox.ButtonRole.AcceptRole)
        buttons.addButton(self.t('cancel'), QDialogButtonBox.ButtonRole.RejectRole)
        buttons.rejected.connect(dialog.reject)
        buttons.accepted.connect(dialog.accept)
        layout.addWidget(buttons)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            items = parse_links(edit.toPlainText(), 'manual')
            if items:
                self.begin({'mode': 'test', 'items': items[:3000]})
            else:
                self.set_status('invalid')

    def closeEvent(self, event):
        self.tools.timer.stop()
        self.tools.tray.hide()
        try:
            self.save_settings()
        except OSError:
            pass
        if self.process and self.process.state() != QProcess.ProcessState.NotRunning:
            self.stopped = True
            self.process.kill()
            self.process.waitForFinished(1000)
        event.accept()

def main():
    application = QApplication.instance() or QApplication(sys.argv)
    application.setFont(QFont('Segoe UI', 10))
    window = Window()
    window.apply_sort()
    window.showMaximized()
    code = application.exec()
    application.shutdown()
    sys.exit(code)

if __name__ == '__main__':
    main()
