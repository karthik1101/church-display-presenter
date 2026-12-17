import sys
import traceback
from datetime import datetime

from PySide6.QtWidgets import QApplication, QMessageBox

from db import APP_DIR, Database
from operator_window import OperatorWindow

_showing = False


def show_error(exc_type, exc, tb):
    """Show errors in a message box and save them to error.log (a packaged .exe has no console)."""
    global _showing
    text = "".join(traceback.format_exception(exc_type, exc, tb))
    log = APP_DIR / "error.log"
    try:
        APP_DIR.mkdir(exist_ok=True)
        with open(log, "a", encoding="utf-8") as f:
            f.write(f"\n--- {datetime.now():%Y-%m-%d %H:%M:%S} ---\n{text}")
    except OSError:
        pass
    try:
        sys.__excepthook__(exc_type, exc, tb)
    except Exception:
        pass
    if not _showing:
        _showing = True
        try:
            QMessageBox.critical(None, "Church Presenter - something went wrong",
                                 f"{exc_type.__name__}: {exc}\n\nDetails were saved in:\n{log}")
        finally:
            _showing = False


def main():
    app = QApplication(sys.argv)
    sys.excepthook = show_error
    win = OperatorWindow(Database())
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
