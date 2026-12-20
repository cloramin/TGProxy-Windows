"""Run directly inside the Qt event loop: python tests/ui_checks.py."""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from PySide6.QtCore import Qt, QTimer, QPoint, QCoreApplication, QEvent
from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import QApplication, QWidget, QPushButton, QComboBox, QLineEdit, QMessageBox
from PySide6.QtTest import QTest
from proxyfinder import app
from proxyfinder.network import parse_links

qapp=QApplication.instance() or QApplication([])
qapp.setQuitOnLastWindowClosed(False)
# Qt's offscreen plugin does not enumerate Windows system fonts.
if sys.platform == 'win32' and qapp.platformName() == 'offscreen':
    import os
    for name in ('segoeui.ttf','segoeuib.ttf'):
        QFontDatabase.addApplicationFont(str(Path(os.environ['WINDIR'])/'Fonts'/name))

def item(host='8.8.8.8', ms=25):
    base=parse_links(f'https://t.me/proxy?server={host}&port=443&secret='+'ab'*16,'test/repo')[0]
    return dict(base,state='reachable',tcp_ms=ms,tested_at='2026-11-29T12:00:00+0330')

class UI(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.patch=patch.object(app,'ROOT',Path(self.temp.name))
        self.patch.start()
        self.w=app.Window()

    def tearDown(self):
        self.w.close()
        self.w.deleteLater()
        QCoreApplication.sendPostedEvents(None,QEvent.Type.DeferredDelete)
        self.patch.stop()
        self.temp.cleanup()

    def fill(self):
        rows=[item(),item('1.1.1.1',100)]
        self.w.items={r['link']:r for r in rows}
        self.w.render_table()
        return rows

    def test_bilingual_and_minimum_layout(self):
        self.fill()
        self.w.show()
        self.w.table.selectAll()
        for lang in ('fa','en'):
            self.w.lang=lang
            self.w.refresh_language()
            self.w.resize(1040,680)
            qapp.processEvents()
            qapp.processEvents()
            self.assertGreaterEqual(self.w.table.viewport().height()//36,6)
            self.assertEqual(sum(self.w.table.columnWidth(i) for i in range(7)),self.w.table.viewport().width())
            self.assertGreaterEqual(self.w.table.horizontalHeader().height(), self.w.table.fontMetrics().height()+16)
            controls=[x for x in self.w.centralWidget().findChildren(QWidget) if isinstance(x,(QPushButton,QComboBox,QLineEdit)) and x.isVisibleTo(self.w)]
            for index,a in enumerate(controls):
                ra=a.rect().translated(a.mapTo(self.w,QPoint()))
                for b in controls[index+1:]:
                    self.assertFalse(ra.intersects(b.rect().translated(b.mapTo(self.w,QPoint()))),
                                     f'{lang}: {a.metaObject().className()} {getattr(a,"text",lambda: "")()} {ra} overlaps {b.metaObject().className()} {getattr(b,"text",lambda: "")()}')
            self.assertTrue(all(widget.text().replace('&&','&')==app.TEXT[key][0 if lang=='fa' else 1] for widget,key in self.w.bindings))

    def click_row(self,row,modifier=Qt.KeyboardModifier.NoModifier):
        self.w.show()
        qapp.processEvents()
        index=self.w.table.model().index(row,1)
        QTest.mouseClick(self.w.table.viewport(),Qt.MouseButton.LeftButton,modifier,
                        self.w.table.visualRect(index).center())

    def test_click_selects_whole_rows_and_exposes_actions(self):
        self.fill()
        self.assertTrue(self.w.selection_bar.isHidden())
        self.click_row(0)
        self.assertEqual(len(self.w.table.selectedItems()),7)
        self.assertEqual(len(self.w.selected()),1)
        self.assertFalse(self.w.selection_bar.isHidden())
        self.click_row(1,Qt.KeyboardModifier.ControlModifier)
        self.assertEqual(len(self.w.table.selectedItems()),14)
        self.assertEqual(len(self.w.selected()),2)
        QTest.mouseClick(self.w.selection_copy,Qt.MouseButton.LeftButton)
        self.assertEqual(set(qapp.clipboard().text().splitlines()),set(self.w.items))
        self.assert_selection_cleared()
        self.w.toggle_language()
        self.assert_selection_cleared()

    def assert_selection_cleared(self,check_current=True):
        self.assertEqual(self.w.selected(),[])
        self.assertEqual(self.w.table.selectedItems(),[])
        if check_current:
            self.assertFalse(self.w.table.currentIndex().isValid())
        self.assertTrue(self.w.selection_bar.isHidden())

    def test_escape_deselects_from_table_and_search(self):
        self.fill()
        self.w.show()
        self.w.activateWindow()
        qapp.processEvents()
        for focus in (self.w.table,self.w.search):
            self.click_row(0)
            focus.setFocus()
            qapp.processEvents()
            with patch.object(app.QApplication,'clipboard') as clipboard:
                QTest.keyClick(focus,Qt.Key.Key_Escape)
                clipboard.assert_not_called()
            self.assert_selection_cleared()
            # Changing focus and refreshing the table must not restore selection.
            self.w.table.setFocus()
            self.w.render_table()
            qapp.processEvents()
            self.assert_selection_cleared(check_current=False)

    def test_keyboard_copy_deselects_and_can_be_repeated(self):
        self.fill()
        self.w.show()
        self.w.activateWindow()
        qapp.processEvents()
        for row in (0,1):
            self.click_row(row)
            link=self.w.selected()[0]['link']
            self.w.table.setFocus()
            qapp.processEvents()
            QTest.keyClick(self.w.table,Qt.Key.Key_C,Qt.KeyboardModifier.ControlModifier)
            self.assertEqual(qapp.clipboard().text(),link)
            self.assert_selection_cleared()

    def test_successful_filter_and_real_speed_sort(self):
        rows=[dict(item('8.8.8.8',25),state='verified',real_ms=90),
              dict(item('9.9.9.9',50),state='verified',real_ms=40),
              item('1.1.1.1',10),
              dict(item('4.2.2.2',20),state='protocol_failed')]
        self.w.items={x['link']:x for x in rows}
        self.w.render_table()
        self.w.result_filter.setCurrentIndex(1)
        self.w.sort.setCurrentIndex(2)
        visible=[self.w.items[self.w.table.item(i,0).data(Qt.ItemDataRole.UserRole)]
                 for i in range(self.w.table.rowCount()) if not self.w.table.isRowHidden(i)]
        self.assertEqual([x['real_ms'] for x in visible],[40,90])
        self.assertEqual(self.w.result_filter.currentText(),self.w.t('filter_real'))

    def test_selection_survives_sorted_refresh_without_extra_rows(self):
        self.fill()
        self.w.sort.setCurrentIndex(1)
        self.click_row(0)
        key=self.w.selected()[0]['link']
        self.w.toggle_language()
        self.assertEqual([x['link'] for x in self.w.selected()],[key])
        self.assertEqual(len(self.w.table.selectedItems()),7)

    def test_selected_delete_confirmation_and_export(self):
        rows=self.fill()
        self.click_row(0)
        key=self.w.selected()[0]['link']
        with patch.object(self.w,'confirm_delete',return_value=False) as confirm:
            self.w.selection_delete.click()
            confirm.assert_called_once_with(1)
            self.assertEqual(len(self.w.items),2)
        with patch.object(self.w,'confirm_delete',return_value=True) as confirm:
            self.w.selection_delete.click()
            confirm.assert_called_once_with(1)
        self.assertNotIn(key,self.w.items)
        self.assertEqual(len(self.w.items),1)
        self.assert_selection_cleared()
        self.w.table.setFocus()
        self.w.render_table()
        qapp.processEvents()
        self.assert_selection_cleared()
        self.assertEqual(set((Path(self.temp.name)/'results.txt').read_text('utf-8').splitlines()),set(self.w.items))

    def test_remove_failed_preserves_untested_and_successful(self):
        states=['verified','reachable','unreachable','protocol_failed','interrupted','testing']
        rows=[dict(item(f'8.8.8.{i+1}'),state=state) for i,state in enumerate(states)]
        self.w.items={x['link']:x for x in rows}
        self.w.render_table()
        self.w.result_filter.setCurrentIndex(1)
        with patch.object(self.w,'confirm_delete',return_value=True) as confirm:
            self.w.delete_failed_button.click()
            confirm.assert_called_once_with(2)
        self.assertEqual({x['state'] for x in self.w.items.values()},
                         {'verified','reachable','interrupted','testing'})

    def test_deletion_disabled_during_scan(self):
        self.fill()
        self.click_row(0)
        self.w.busy=True
        self.w.set_busy(True)
        self.assertFalse(self.w.selection_delete.isEnabled())
        self.assertFalse(self.w.delete_failed_button.isEnabled())
        with patch.object(self.w,'confirm_delete') as confirm:
            self.w.delete_selected()
            confirm.assert_not_called()
        self.assertEqual(len(self.w.items),2)

    def test_confirmation_defaults_to_cancel(self):
        observations=[]
        for lang in ('fa','en'):
            self.w.lang=lang
            self.w.refresh_language()
            def cancel_dialog():
                dialog=qapp.activeModalWidget()
                observations.append((isinstance(dialog,QMessageBox),dialog.defaultButton().text()))
                dialog.defaultButton().click()
            QTimer.singleShot(0,cancel_dialog)
            self.assertFalse(self.w.confirm_delete(2))
            self.assertEqual(observations[-1],(True,self.w.t('cancel')))

    def test_clear_all_confirmation_and_escape_cancellation(self):
        rows=self.fill()
        self.click_row(0)
        self.w.save()
        old_export=(Path(self.temp.name)/'results.txt').read_text('utf-8')
        selected=self.w.selected()[0]['link']
        observations=[]
        def dismiss_dialog():
            dialog=qapp.activeModalWidget()
            observations.append((dialog.text(),dialog.defaultButton().text()))
            QTest.keyClick(dialog,Qt.Key.Key_Escape)
        QTimer.singleShot(0,dismiss_dialog)
        self.w.clear_button.click()
        self.assertEqual(observations,[(self.w.t('clear_confirm',count=2),self.w.t('cancel'))])
        self.assertEqual(len(self.w.items),2)
        self.assertEqual([x['link'] for x in self.w.selected()],[selected])
        self.assertEqual((Path(self.temp.name)/'results.txt').read_text('utf-8'),old_export)
        def accept_dialog():
            dialog=qapp.activeModalWidget()
            for button in dialog.buttons():
                if dialog.buttonRole(button) == QMessageBox.ButtonRole.DestructiveRole:
                    button.click()
                    return
        QTimer.singleShot(0,accept_dialog)
        self.w.clear_button.click()
        self.assertEqual(self.w.items,{})
        self.assert_selection_cleared()
        self.assertEqual((Path(self.temp.name)/'results.txt').read_text('utf-8'),'')

    def test_resize_columns_persists(self):
        self.w.show()
        qapp.processEvents()
        self.w.table.setColumnWidth(5,340)
        self.w.save_settings()
        widths=[self.w.table.columnWidth(i) for i in range(7)]
        self.w.render_table()
        self.w.toggle_language()
        qapp.processEvents()
        self.assertEqual(self.w.table.columnWidth(5),340)
        self.assertEqual(sum(self.w.table.columnWidth(i) for i in range(7)), self.w.table.viewport().width())
        self.w.resize(1100,720)
        qapp.processEvents()
        qapp.processEvents()
        self.assertEqual(sum(self.w.table.columnWidth(i) for i in range(7)), self.w.table.viewport().width())

    def test_defaults_and_removed_controls(self):
        self.assertEqual(self.w.test_kind.currentIndex(),2)
        self.assertEqual(self.w.timeout.currentIndex(),1)
        self.assertEqual(self.w.sort.currentIndex(),0)
        keys={key for widget,key in self.w.bindings}
        self.assertTrue(keys.isdisjoint({'notepad','note','local','selection_hint','copy_selected'}))

    def test_filtered_test_uses_displayed_order(self):
        rows=self.fill()
        third=dict(item('9.9.9.9',50),state='verified',real_ms=90)
        self.w.items[third['link']]=third
        self.w.render_table()
        self.w.sort.setCurrentIndex(4)
        with patch.object(self.w,'begin') as begin:
            self.w.test_visible()
            self.assertEqual([x['server'] for x in begin.call_args.args[0]['items']], ['1.1.1.1','8.8.8.8','9.9.9.9'])
            self.w.result_filter.setCurrentIndex(1)
            self.w.test_visible()
            self.assertEqual([x['server'] for x in begin.call_args.args[0]['items']], ['9.9.9.9'])

    def test_slow_and_inconclusive_rows(self):
        slow = dict(item(), state='verified', real_ms=5234.5, real_retried=True)
        unknown = dict(item('1.1.1.1', 90), state='uncertain', real_status='timeout', real_ms=None)
        self.w.items = {x['link']: x for x in (slow, unknown)}
        self.w.render_table()
        self.assertIn('5234.5', self.w.table.item(0, 4).text())
        self.assertIn(self.w.t('retry_tip'), self.w.table.item(0, 4).toolTip())
        self.w.result_filter.setCurrentIndex(4)
        self.assertTrue(self.w.table.isRowHidden(0))
        self.assertFalse(self.w.table.isRowHidden(1))
        self.w.delete_failed()
        self.assertIn(unknown['link'], self.w.items)
        self.assertEqual(self.w.reachable(), [slow])

    def test_failed_real_is_visible_as_failed(self):
        row=dict(item(),state='protocol_failed',tcp_ms=None,tcp_status='failed',real_ms=None,real_status='failed',real_error='RESPONSE_TIMEOUT')
        self.w.items[row['link']]=row
        self.w.render_table()
        self.assertIn(self.w.t('test_timeout'),self.w.table.item(0,4).text())
        self.assertIn(self.w.t('test_failed'),self.w.table.item(0,3).text())

    def test_double_click_copies_and_multiple_selection(self):
        rows=self.fill()
        self.w.table.selectAll()
        self.w.copy_selected()
        copied=qapp.clipboard().text()
        self.assertEqual(set(copied.splitlines()),{x['link'] for x in rows})
        self.assert_selection_cleared()
        index=self.w.table.model().index(0,1)
        expected=self.w.table.item(0,0).data(Qt.ItemDataRole.UserRole)
        self.w.copy_double_clicked(index)
        self.assertEqual(qapp.clipboard().text(),expected)
        self.assertNotIn('\u2066',qapp.clipboard().text())
        self.assert_selection_cleared()

    def test_mouse_double_click_leaves_no_selection(self):
        self.fill()
        self.click_row(0)
        link=self.w.selected()[0]['link']
        index=self.w.table.model().index(0,1)
        point=self.w.table.visualRect(index).center()
        QTest.mouseDClick(self.w.table.viewport(),Qt.MouseButton.LeftButton,
                         Qt.KeyboardModifier.NoModifier,point)
        QTest.mouseRelease(self.w.table.viewport(),Qt.MouseButton.LeftButton,
                           Qt.KeyboardModifier.NoModifier,point)
        qapp.processEvents()
        self.assertEqual(qapp.clipboard().text(),link)
        self.assert_selection_cleared()

    def test_sort_clear_and_empty_export(self):
        self.fill()
        self.w.apply_sort()
        self.assertIn('8.8.8.8',self.w.table.item(0,1).text())
        self.w.sort.setCurrentIndex(1)
        self.assertIn('1.1.1.1',self.w.table.item(0,1).text())
        with patch.object(self.w,'confirm_delete',return_value=True) as confirm:
            self.w.clear_results()
            confirm.assert_called_once_with(2,all_results=True)
        self.assertEqual(self.w.table.rowCount(),0)
        self.assertEqual(self.w.items,{})
        self.assertEqual((Path(self.temp.name)/'results.txt').read_text('utf-8'),'')

    def test_single_selected_target(self):
        self.fill()
        self.w.show()
        qapp.processEvents()
        index=self.w.table.model().index(0,1)
        QTest.mouseClick(self.w.table.viewport(),Qt.MouseButton.LeftButton,Qt.KeyboardModifier.NoModifier,
                         self.w.table.visualRect(index).center())
        self.assertEqual(len(self.w.selected()),1)
        with patch.object(self.w,'begin') as begin:
            self.w.retest(True)
            self.assertEqual(len(begin.call_args.args[0]['items']),1)

    def test_finishing_never_changes_clipboard(self):
        self.fill()
        self.w.stopped=False
        self.w.got_done=True
        self.w.timed_out=False
        with patch.object(self.w,'read_events'), patch.object(app.QApplication,'clipboard') as clipboard:
            self.w.finished()
            clipboard.assert_not_called()

if __name__=='__main__':
    results=[]
    def run():
        results.append(unittest.TextTestRunner().run(unittest.defaultTestLoader.loadTestsFromTestCase(UI)))
        QTimer.singleShot(100,qapp.quit)
    QTimer.singleShot(0,run)
    qapp.exec()
    qapp.shutdown()
    sys.exit(0 if results[0].wasSuccessful() else 1)
