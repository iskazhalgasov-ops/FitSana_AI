"""Exercise real Qt forms offscreen against isolated, disposable databases."""
import os
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialog, QMessageBox
from backend import accounts, database, reporting
from desktop_ui.window import FitSanaWindow

class DesktopTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])

    def setUp(self):
        self.temp=TemporaryDirectory(); self.patch=patch.object(database,'DB_PATH',Path(self.temp.name)/'app.sqlite3'); self.patch.start()
        self.window=FitSanaWindow(); self.window.show(); self.app.processEvents()
        dialog=self.window.register_dialog()
        for key,value in {'name':'Сынақ қызметкері','email':'test@fitsana.test','phone':'70000000000',
                          'password':'Test-Password-2026','repeat':'Test-Password-2026'}.items():
            dialog.fields[key].setText(value)
        dialog.fields['agree'].setChecked(True); dialog.submit()
        self.assertEqual(dialog.result(),QDialog.DialogCode.Accepted)
        self.window.login_password.setText('Test-Password-2026')
        QTest.mouseClick(self.window.login_button,Qt.MouseButton.LeftButton); self.app.processEvents()
        self.assertIsNotNone(self.window.user,self.window.auth_notice.text())

    def tearDown(self):
        self.window.close(); self.app.processEvents(); self.patch.stop(); self.temp.cleanup()

    def test_client_crud_validation_search_and_persistence(self):
        w=self.window; dialog=w.client_dialog(); dialog.submit()
        self.assertNotEqual(dialog.result(),QDialog.DialogCode.Accepted)
        self.assertTrue(dialog.error.text())
        dialog.fields['name'].setText('Сынақ клиенті'); dialog.submit()
        self.assertEqual(dialog.result(),QDialog.DialogCode.Accepted,dialog.error.text())
        w.client_search.setText('сынақ'); self.assertEqual(w.clients_table.rowCount(),1)
        w.clients_table.selectRow(0); record=w.require_client()
        edit=w.client_dialog(record); edit.fields['name'].setText('Жаңартылған клиент'); edit.submit()
        self.assertEqual(w.db.execute('SELECT name FROM clients WHERE id=?',(record['id'],)).fetchone()[0],'Жаңартылған клиент')
        w.client_search.setText('Жаңартылған'); w.clients_table.selectRow(0)
        old_end=w.require_client()['end']; w.renew_selected()
        self.assertGreater(database.must_row(w.db,'clients',record['id'])['end'],old_end)
        check=database.connect()
        try: self.assertEqual(check.execute('SELECT COUNT(*) FROM clients').fetchone()[0],11)
        finally: check.close()
        w.client_search.setText('Жаңартылған'); w.clients_table.selectRow(0)
        with patch.object(QMessageBox,'question',return_value=QMessageBox.StandardButton.Yes): w.delete_selected()
        self.assertEqual(w.db.execute('SELECT COUNT(*) FROM clients').fetchone()[0],10)

    def test_ai_results_are_in_qt_and_history(self):
        w=self.window; w.navigate('ai'); w.ai_goal.setPlainText('Маған жеке бапкер керек')
        QTest.mouseClick(w.ai_button,Qt.MouseButton.LeftButton)
        self.assertEqual(w.last_ai_result['plan']['name'],'Премиум'); self.assertIn('Премиум',w.ai_result.toPlainText())
        w.ai_budget.setText('20000'); QTest.mouseClick(w.ai_button,Qt.MouseButton.LeftButton)
        self.assertEqual(w.last_ai_result['status'],'over_budget')
        w.ai_budget.setText('қате'); QTest.mouseClick(w.ai_button,Qt.MouseButton.LeftButton)
        self.assertTrue(w.notice.text())
        dialog=w.dataset_dialog(); self.assertTrue(all(r['passed'] for r in w.last_dataset_results)); dialog.close()
        w.navigate('history'); w.history_kind.setCurrentIndex(w.history_kind.findData('ai'))
        self.assertEqual(w.history_table.rowCount(),2)

    def test_comparison_rates_profile_and_report_export(self):
        w=self.window; w.navigate('analysis')
        self.assertIn('Стандарт',w.comparison_result.text()); self.assertIn('70.0',w.comparison_result.text())
        for spin,value in zip(w.weights,(0,0,100)): spin.setValue(value)
        w.run_comparison(); self.assertIn('Премиум',w.comparison_result.text())
        w.navigate('rates'); edit=w.rate_dialog(w.rates()[0]); edit.fields['price'].setValue(19000); edit.submit()
        self.assertEqual(w.rates()[0]['price'],19000)
        w.navigate('profile'); edit=w.profile_dialog(); edit.fields['name'].setText('Жаңартылған қызметкер'); edit.submit()
        self.assertEqual(w.user['name'],'Жаңартылған қызметкер')
        w.navigate('reports'); self.assertIn('Тарифтер бойынша статистика',w.report_preview.toPlainText())
        for fmt in ('html','csv'):
            target=Path(self.temp.name)/('report.'+fmt)
            with patch('desktop_ui.pages.QFileDialog.getSaveFileName',return_value=(str(target),fmt)): w.save_report(fmt)
            self.assertGreater(target.stat().st_size,100)

    def test_external_password_change_invalidates_session(self):
        w=self.window
        with w.db: accounts.replace_password(w.db,w.user['id'],{'password':'New-Password-2026','repeat':'New-Password-2026'})
        w.navigate('clients'); self.assertIsNone(w.user)
        self.assertEqual(w.root.currentWidget(),w.auth)

if __name__=='__main__': unittest.main()
