import os
import sys

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QApplication

from ui.window import MainWindow


def main():
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps)
    app = QApplication(sys.argv)
    app.setApplicationName("Clean")
    window = MainWindow()
    window.show()
    return app.exec_()


if __name__ == "__main__":
    if sys.argv[1:2] == ["--startup"]:
        from core.system import apply_startup_request
        sys.exit(apply_startup_request(sys.argv[2:]))
    if sys.argv[1:2] == ["--purge"]:
        from core.leftovers import apply_request
        sys.exit(apply_request(sys.argv[2] if len(sys.argv) == 3 else ""))
    os.chdir(os.path.dirname(os.path.abspath(sys.argv[0])))
    sys.exit(main())
