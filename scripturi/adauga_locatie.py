"""ARHIVA: coloane redimensionabile si locatia programului in Aplicatii. Deja aplicat."""
from pathlib import Path

ROOT = Path(__file__).parent.parent
if "def app_location" in (ROOT / "core/system.py").read_text(encoding="utf-8"):
    raise SystemExit("Deja aplicat.")


def patch(name, pairs):
    p = ROOT / name
    s = p.read_text(encoding="utf-8")
    for old, new in pairs:
        assert s.count(old) == 1, (name, s.count(old), old)
        s = s.replace(old, new)
    return p, s


out = [patch("core/system.py", [
    ("def find_app(item, apps):", '''def app_location(app):
    """Folderul de arătat utilizatorului; spre deosebire de app_folder, poate fi comun (Office)."""
    if folder := app_folder(app):
        return os.path.realpath(folder)
    windir = os.path.normcase(os.environ.get("SystemRoot", r"C:\\Windows")) + "\\\\"
    icon = re.sub(r",-?\\d+$", "", app.icon.strip()).strip('"')
    for path in (app.location.strip().strip('"'), os.path.dirname(icon),
                 os.path.dirname(split_command(app.uninstall)[0])):
        path = os.path.expandvars(path)
        if (os.path.isabs(path) and os.path.isdir(path)
                and not (os.path.normcase(path) + "\\\\").startswith(windir)):
            return os.path.realpath(path)
    return None


def find_app(item, apps):'''),
]), patch("ui/style.py", [
    ("QHeaderView::section { background: #eef3f2; border: none;",
     "QHeaderView::section { background: #eef3f2; border: none; border-right: 1px solid #b4c4c1;"),
]), patch("ui/window.py", [
    ("QStackedWidget, QTreeWidget, QTreeWidgetItem,", "QStackedWidget, QToolTip, QTreeWidget, QTreeWidgetItem,"),
    ("def make_tree(", '''class Tree(QTreeWidget):
    """Tabel cu coloane care se pot trage. O coloană umple spațiul liber până când tragi tu de ele."""
    held = pyqtSignal(object, object)  # rând, poziție: clic ținut apăsat
    HOLD_MS = 3000

    def __init__(self, stretch):
        super().__init__()
        self.stretch, self.fitting, self.manual = stretch, False, False
        self.header().sectionResized.connect(self._resized)
        self.pressed_item = self.pressed_at = None
        self.hold = QTimer(self)
        self.hold.setSingleShot(True)
        self.hold.timeout.connect(lambda: self.held.emit(self.pressed_item, self.pressed_at))

    def _resized(self, *_):
        if not self.fitting:
            self.manual = True

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if not self.manual:
            others = sum(self.columnWidth(i) for i in range(self.columnCount()) if i != self.stretch)
            self.fitting = True
            self.setColumnWidth(self.stretch, max(120, self.viewport().width() - others))
            self.fitting = False

    def mousePressEvent(self, event):
        super().mousePressEvent(event)
        self.pressed_item = self.itemAt(event.pos()) if event.button() == Qt.LeftButton else None
        if self.pressed_item:
            self.pressed_at = event.globalPos()
            self.hold.start(self.HOLD_MS)

    def mouseMoveEvent(self, event):
        if self.itemAt(event.pos()) is not self.pressed_item:
            self.hold.stop()
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self.hold.stop()
        super().mouseReleaseEvent(event)

    def clear(self):
        self.hold.stop()
        self.pressed_item = None
        super().clear()


def make_tree('''),
    ("    t = QTreeWidget()\n", "    t = Tree(stretch)\n"),
    ('''    for i, w in enumerate(widths):
        t.setColumnWidth(i, w)
    t.header().setSectionResizeMode(stretch, QHeaderView.Stretch)
''', '''    t.header().setSectionResizeMode(QHeaderView.Interactive)
    t.fitting = True
    for i, w in enumerate(widths):
        t.setColumnWidth(i, w)
    t.fitting = False
'''),
    ("[300, 120, 180, 100, 100])", "[300, 120, 170, 115, 100])"),
    ('''            row.setData(3, SORT, a.size)
''', '''            row.setData(3, SORT, a.size)
            row.setToolTip(0, a.name)
'''),
    ('''        self.box.addWidget(self.tree)
        self.box.addWidget(self.status)

    def activated(self):
        apps = system.list_apps()
''', '''        self.tree.held.connect(self.show_location)
        self.box.addWidget(self.tree)
        self.box.addWidget(self.status)

    def show_location(self, row, pos):
        text = system.app_location(row.data(0, ROLE)) or "Locația nu este cunoscută"
        self.status.setText(text)
        QToolTip.showText(pos, text, self.tree, self.tree.rect(), 15000)

    def copy_location(self, folder):
        QApplication.clipboard().setText(folder)
        self.status.setText(f"Copiat: {folder}")

    def activated(self):
        apps = system.list_apps()
'''),
    ("import (QButtonGroup,", "import (QApplication, QButtonGroup,"),
    ('''        folder = system.app_folder(row.data(0, ROLE))
        m = QMenu(self)
        m.addAction("Dezinstalează", self.uninstall)
        m.addAction("Deschide folderul", lambda: os.startfile(folder)).setEnabled(bool(folder))
        m.exec_(self.tree.viewport().mapToGlobal(pos))
''', '''        self.build_menu(row).exec_(self.tree.viewport().mapToGlobal(pos))

    def build_menu(self, row):
        folder = system.app_location(row.data(0, ROLE))
        m = QMenu(self)
        m.addAction("Deschide locația" if folder else "Locație necunoscută",
                    lambda: os.startfile(folder)).setEnabled(bool(folder))
        m.addAction("Copiază locația", lambda: self.copy_location(folder)).setEnabled(bool(folder))
        m.addSeparator()
        m.addAction("Dezinstalează", self.uninstall)
        return m
'''),
])]
for p, s in out:
    p.write_text(s, encoding="utf-8", newline="\n")
print("Aplicat.")
