"""FitSana AI native PySide6 application."""
import sys

def main():
    try:
        from PySide6.QtWidgets import QApplication
    except ImportError:
        print('Install dependencies first: python -m pip install -r requirements.txt')
        return 1
    from desktop_ui.window import FitSanaWindow
    app = QApplication(sys.argv)
    app.setApplicationName('FitSana AI')
    window = FitSanaWindow()
    window.show()
    return app.exec()

if __name__ == '__main__':
    raise SystemExit(main())
