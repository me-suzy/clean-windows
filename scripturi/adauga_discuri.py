"""ARHIVA: a adaugat alegerea discurilor prin bife. Deja aplicat."""
from pathlib import Path

ROOT = Path(__file__).parent.parent
if "class DriveBar" in (ROOT / "ui/window.py").read_text(encoding="utf-8"):
    raise SystemExit("Deja aplicat.")


def patch(name, pairs):
    p = ROOT / name
    s = p.read_text(encoding="utf-8")
    for old, new in pairs:
        assert s.count(old) == 1, (name, s.count(old), old)
        s = s.replace(old, new)
    return p, s


out = [patch("core/junk.py", [
    ("from dataclasses import dataclass, field\n", "from dataclasses import dataclass, field, replace\n"),
    ("    recycle_bin: bool = False\n",
     "    recycle_bin: bool = False\n    drives: tuple = ()  # discurile al căror Coș se scanează\n"),
    ('''def recycle_bin_info():
    info = _RBInfo()
    info.cbSize = ctypes.sizeof(info)
    if ctypes.windll.shell32.SHQueryRecycleBinW(None, ctypes.byref(info)) != 0:
        return 0, 0
    return info.i64Size, info.i64NumItems


def empty_recycle_bin():
    # fără confirmare, fără fereastră de progres, fără sunet (aplicația a cerut deja acordul)
    return ctypes.windll.shell32.SHEmptyRecycleBinW(None, None, 0x1 | 0x2 | 0x4) == 0
''', '''def recycle_bin_info(drive):
    """(octeți, elemente) din Coșul unui disc, de exemplu „C:”."""
    info = _RBInfo()
    info.cbSize = ctypes.sizeof(info)
    if ctypes.windll.shell32.SHQueryRecycleBinW(drive + "\\\\", ctypes.byref(info)) != 0:
        return 0, 0
    return info.i64Size, info.i64NumItems


def empty_recycle_bin(drive):
    if not re.fullmatch(r"[A-Za-z]:", drive):  # o cale goală ar goli Coșul de pe toate discurile
        raise ValueError(drive)
    # fără confirmare, fără fereastră de progres, fără sunet (aplicația a cerut deja acordul)
    return ctypes.windll.shell32.SHEmptyRecycleBinW(None, drive + "\\\\", 0x1 | 0x2 | 0x4) == 0


def for_drives(categories, drives):
    """Păstrează doar folderele și Coșurile de pe discurile alese."""
    wanted = {d.upper() for d in drives}
    out = []
    for cat in categories:
        if cat.recycle_bin:
            if wanted:
                out.append(replace(cat, drives=tuple(sorted(wanted))))
            continue
        roots = [r for r in cat.roots if os.path.splitdrive(r.path)[0].upper() in wanted]
        if roots:
            out.append(replace(cat, roots=roots))
    return out
'''),
    ("import os\nimport stat\n", "import os\nimport re\nimport stat\n"),
    ('"Golește coșul de pe toate unitățile"', '"Golește Coșul de pe discurile bifate"'),
    ("            res.size, res.count = recycle_bin_info()\n",
     "            for drive in cat.drives:\n                size, count = recycle_bin_info(drive)\n"
     "                res.size += size\n                res.count += count\n"),
    ('''            if res.count == 0:
                continue
            size, count = recycle_bin_info()
            if empty_recycle_bin():
                out.freed += size
                out.deleted += count
            else:
                out.notes.append("Coșul de reciclare nu a putut fi golit.")
''', '''            for drive in cat.drives:
                size, count = recycle_bin_info(drive)
                if count == 0:
                    continue
                if empty_recycle_bin(drive):
                    out.freed += size
                    out.deleted += count
                else:
                    out.notes.append(f"Coșul de pe {drive} nu a putut fi golit.")
'''),
]), patch("core/files.py", [
    ("def walk(folder,", "def walk(folders,"),
    ("    stack = [folder]\n", "    stack = list(folders)\n"),
    ("def find_large(folder,", "def find_large(folders,"),
    ("limit, walk(folder,", "limit, walk(folders,"),
    ("def find_duplicates(folder,", "def find_duplicates(folders,"),
    ("_split(walk(folder,", "_split(walk(folders,"),
]), patch("ui/style.py", [
    ("QTreeWidget::indicator { width", "QTreeWidget::indicator, QCheckBox::indicator { width"),
    ("QTreeWidget::indicator:checked {", "QTreeWidget::indicator:checked, QCheckBox::indicator:checked {"),
    ("QHeaderView::section {", "QCheckBox { spacing: 7px; }\nQCheckBox:focus { color: #0b7a68; }\nQHeaderView::section {"),
]), patch("ui/window.py", [
    ("QButtonGroup, QComboBox,", "QButtonGroup, QCheckBox, QComboBox,"),
    ("class Page(QWidget):", '''class DriveBar(QWidget):
    """Câte o bifă pentru fiecare disc. La pornire nu e bifat niciunul."""
    changed = pyqtSignal()

    def __init__(self):
        super().__init__()
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(18)
        layout.addWidget(label("Discuri:", "muted"))
        self.boxes = {}
        for dev, _, total, free in system.drives():
            box = QCheckBox(f"{dev} {human(total)}")
            box.setToolTip(f"{human(free)} liberi")
            box.clicked.connect(self._drive_clicked)
            self.boxes[dev] = box
            layout.addWidget(box)
        self.all = QCheckBox("Toate")
        self.all.clicked.connect(self.select_all)
        layout.addWidget(self.all)
        layout.addStretch()

    def _drive_clicked(self):
        self.all.setChecked(all(b.isChecked() for b in self.boxes.values()))
        self.changed.emit()

    def select_all(self, on):
        self.all.setChecked(on)
        for b in self.boxes.values():
            b.setChecked(on)
        self.changed.emit()

    def clear(self):
        for b in [self.all, *self.boxes.values()]:
            b.setChecked(False)

    def selected(self):
        return [d for d, b in self.boxes.items() if b.isChecked()]


class Page(QWidget):'''),
    # Curățare
    ("Scanarea nu șterge nimic. Alegi din listă, apoi confirmi.",
     "Bifează discurile și scanează. Scanarea nu șterge nimic: alegi din listă, apoi confirmi."),
    ('''        self.row(self.total, None, self.stop_btn, self.scan_btn, self.clean_btn)
''', '''        self.drives = DriveBar()
        self.drives.changed.connect(self.drives_changed)
        self.row(self.total, None, self.stop_btn, self.scan_btn, self.clean_btn)
        self.box.addWidget(self.drives)
'''),
    ('''        self.status.setText("Dublu clic pe o categorie îi deschide folderul.")

''', '''        self.status.setText("Alege cel puțin un disc.")

    def drives_changed(self):
        """Rezultatele vechi nu mai corespund selecției, deci se golesc."""
        self.results = {}
        self.categories = junk.build_categories()
        self.fill()
        self.total.setText("Nescanat")
        self.set_busy(False)
        chosen = self.drives.selected()
        self.status.setText(f"Apasă Scanează pentru {', '.join(chosen)}" if chosen
                            else "Alege cel puțin un disc.")

'''),
    ('''        self.scan_btn.setEnabled(not busy)
        self.stop_btn.setVisible(busy)
        self.tree.setEnabled(not busy)
''', '''        self.scan_btn.setEnabled(not busy and bool(self.drives.selected()))
        self.drives.setEnabled(not busy)
        self.stop_btn.setVisible(busy)
        self.tree.setEnabled(not busy)
'''),
    ('''        self.categories = junk.build_categories()
        cats = [''', '''        drives = self.drives.selected()
        if not drives:
            self.status.setText("Alege cel puțin un disc.")
            return
        self.categories = junk.for_drives(junk.build_categories(), drives)
        cats = ['''),
    ('''f"Găsite în total: {human(sum(r.size for r in results))}.")''',
     '''f"Găsite pe {', '.join(drives)}: {human(sum(r.size for r in results))}.")'''),
    # Fișiere mari și Duplicate
    ('''        self.folder = QLineEdit(os.path.expanduser("~"))
''', '''        self.drives = DriveBar()
        self.drives.changed.connect(self.drives_changed)
        self.folder = QLineEdit()
        self.folder.setPlaceholderText("Sau caută doar într-un folder")
        self.folder.textChanged.connect(self.folder_changed)
'''),
    ('''        self.row(self.folder, self.browse_btn, self.size, self.scan_btn, self.stop_btn)
''', '''        self.box.addWidget(self.drives)
        self.row(self.folder, self.browse_btn, self.size, self.scan_btn, self.stop_btn)
'''),
    ('''        self.status.setText("Folderele de sistem și AppData sunt excluse.")

''', '''        self.status.setText("Alege discuri sau un folder. Folderele de sistem și AppData sunt excluse.")

    def drives_changed(self):
        if self.drives.selected():
            self.folder.clear()
        self.set_busy(False)

    def folder_changed(self, text):
        if text.strip():
            self.drives.clear()
        self.set_busy(False)

    def targets(self):
        folder = self.folder.text().strip()
        return [folder] if folder else [d + "\\\\" for d in self.drives.selected()]

'''),
    ('''        for w in (self.scan_btn, self.folder, self.browse_btn, self.size, self.tree):
            w.setEnabled(not busy)
''', '''        for w in (self.drives, self.folder, self.browse_btn, self.size, self.tree):
            w.setEnabled(not busy)
        self.scan_btn.setEnabled(not busy and bool(self.targets()))
'''),
    ('''        folder = self.folder.text().strip()
        if not os.path.isdir(folder):
            self.status.setText("Folderul nu există.")
            return
''', '''        folders = self.targets()
        if not folders:
            self.status.setText("Alege cel puțin un disc sau un folder.")
            return
        if not all(os.path.isdir(f) for f in folders):
            self.status.setText("Folderul nu există.")
            return
'''),
    ("self.search(folder, size, p, c)", "self.search(folders, size, p, c)"),
    ("files.find_large(folder,", "files.find_large(folders,"),
    ("files.find_duplicates(folder,", "files.find_duplicates(folders,"),
    ("Cele mai mari 500 de fișiere din folderul ales.", "Cele mai mari 500 de fișiere de pe discurile alese."),
    ('''        self.go(1)
        self.pages[1].scan()
''', '''        """Deschide Curățare; scanează direct doar dacă sunt deja bifate discuri."""
        self.go(1)
        self.pages[1].scan()
'''),
])]
w, s = out[-1]
s = s.replace("def search(self, folder, size,", "def search(self, folders, size,")
out[-1] = (w, s)
for p, s in out:
    p.write_text(s, encoding="utf-8", newline="\n")
print("Aplicat.")
