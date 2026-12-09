"""Render the actual Qt application with fictional data, without touching user data."""
import json
import os
import sys
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QFont, QFontDatabase
from backend import database
from backend.validation import ai_dataset_checks
from desktop_ui.window import FitSanaWindow

def main():
    out=ROOT/'screenshots'/'desktop'; out.mkdir(parents=True,exist_ok=True)
    app=QApplication.instance() or QApplication([])
    # Qt's offscreen Windows plugin does not enumerate system fonts by itself.
    # Load the installed fonts for the renderer; no Microsoft font is redistributed.
    if sys.platform=='win32':
        fonts=Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts'
        for name in ('segoeui.ttf','segoeuib.ttf'):
            QFontDatabase.addApplicationFont(str(fonts/name))
        app.setFont(QFont('Segoe UI',10))
    with TemporaryDirectory() as folder, patch.object(database,'DB_PATH',Path(folder)/'demo.sqlite3'):
        window=FitSanaWindow(); window.show(); app.processEvents()
        def shot(name,widget=window):
            app.processEvents()
            if not widget.grab().save(str(out/(name+'.png'))): raise RuntimeError('Screenshot save failed')
        shot('01_login')
        dialog=window.register_dialog()
        for key,value in {'name':'FitSana демо қызметкері','email':'demo@fitsana.test','phone':'70000000000',
                          'password':'Demo-Only-2026','repeat':'Demo-Only-2026'}.items(): dialog.fields[key].setText(value)
        dialog.fields['agree'].setChecked(True); dialog.submit()
        window.login_password.setText('Demo-Only-2026'); window.submit_login(); shot('02_clients')
        dialog=window.client_dialog(); dialog.fields['name'].setText('Демо жаңа клиент'); dialog.show(); shot('03_add_client',dialog); dialog.submit()
        window.navigate('ai'); window.ai_goal.setPlainText('Маған жеке бапкер керек'); window.run_ai(); shot('04_ai_premium')
        window.ai_budget.setText('20000'); window.run_ai(); shot('05_ai_budget')
        dialog=window.dataset_dialog(); dialog.show(); shot('06_three_datasets',dialog); dialog.close()
        (ROOT/'docs'/'ai_validation.json').write_text(json.dumps(window.last_dataset_results,ensure_ascii=False,indent=2),encoding='utf-8')
        for key,name in [('analysis','07_analysis'),('rates','08_rates'),('history','09_history'),('reports','10_report'),('profile','11_profile')]:
            window.navigate(key); shot(name)
        window.close(); app.processEvents()
    print(f'Captured 11 Qt screens: {out}')

if __name__=='__main__': main()
