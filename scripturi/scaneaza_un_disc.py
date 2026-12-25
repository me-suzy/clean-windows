"""Arhiva: dublu clic pe un disc din Stare sistem scaneaza doar acel disc. A fost deja aplicat."""
import os
APP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def edit(name, pairs):
    path = os.path.join(APP, *name.split("/"))
    text = open(path, encoding="utf-8").read()
    for old, new in pairs:
        assert text.count(old) == 1, (text.count(old), old)
        text = text.replace(old, new)
    open(path, "w", encoding="utf-8", newline="\n").write(text)


edit("ui/window.py", [
    ('''        for dev, _, total, free in system.drives():
            box = QCheckBox(f"{dev} {human(total)}")
            box.setToolTip(f"{human(free)} liberi")
            box.clicked.connect(self._drive_clicked)
            self.boxes[dev] = box
            layout.addWidget(box)
''', '''        for drive in system.drives():
            self.add(*drive)
'''),
    ('''    def _drive_clicked(self):
''', '''    def add(self, dev, _, total, free):
        box = QCheckBox(f"{dev} {human(total)}")
        box.setToolTip(f"{human(free)} liberi")
        box.clicked.connect(self._drive_clicked)
        self.boxes[dev] = box
        self.layout().insertWidget(len(self.boxes), box)  # după eticheta „Discuri:”

    def select_only(self, dev):
        """Bifează doar discul dat; îl adaugă dacă a fost conectat după pornire."""
        for drive in system.drives():
            if drive[0] == dev and dev not in self.boxes:
                self.add(*drive)
        for d, b in self.boxes.items():
            b.setChecked(d == dev)
        self._drive_clicked()

    def _drive_clicked(self):
'''),
    ('''class HomePage(Page):
    def __init__(self, go_clean):
        super().__init__("Stare sistem", "Spațiul de pe discuri și încărcarea calculatorului.")
''', '''class DriveCard(QFrame):
    opened = pyqtSignal()

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.opened.emit()


class HomePage(Page):
    def __init__(self, go_clean, scan_drive):
        super().__init__("Stare sistem", "Spațiul de pe discuri și încărcarea calculatorului. "
                         "Dublu clic pe un disc îl scanează doar pe el.")
        self.scan_drive = scan_drive
'''),
    ('''    def card(self, key, title, percent, detail):
        if key not in self.cards:
            frame = QFrame()
            frame.setObjectName("card")
''', '''    def card(self, key, title, percent, detail, drive=False):
        if key not in self.cards:
            frame = DriveCard() if drive else QFrame()
            frame.setObjectName("card")
            if drive:
                frame.setProperty("drive", True)
                frame.setCursor(Qt.PointingHandCursor)
                frame.setToolTip(f"Dublu clic: scanează doar {key}")
                frame.opened.connect(lambda: self.scan_drive(key))
'''),
    ('''                      f"{human(free)} liberi din {human(total)}")
''', '''                      f"{human(free)} liberi din {human(total)}", True)
'''),
    ('''        self.results = {}
        self.choices = {}
''', '''        self.scanning, self.wanted = False, None
        self.results = {}
        self.choices = {}
'''),
    ('''    def scan(self, message=None):
''', '''    def scan_only(self, dev):
        """Scanează un singur disc. O scanare în curs se oprește; o curățare în curs, nu."""
        if self.worker and not self.scanning:
            return
        waiting, self.wanted = self.wanted, dev
        if not waiting:
            self.start_wanted()

    def start_wanted(self):
        if self.worker:
            self.stop()
            QTimer.singleShot(100, self.start_wanted)
            return
        dev, self.wanted = self.wanted, None
        self.drives.select_only(dev)
        self.scan()

    def scan(self, message=None):
'''),
    ('''        def done(found):
            self.all_categories,''', '''        def done(found):
            self.scanning = False
            self.all_categories,'''),
    ('''        self.run(work, done)

    def clean(self):
        chosen =''', '''        if not self.worker:
            self.scanning = True
            self.run(work, done)

    def clean(self):
        chosen ='''),
    ('''        self.run(lambda p, c: junk.clean(chosen, p, c), done)
''', '''        self.scanning = False
        self.run(lambda p, c: junk.clean(chosen, p, c), done)
'''),
    ("HomePage(lambda: self.start_scan()))", "HomePage(lambda: self.start_scan(), self.scan_drive))"),
    ('''    def elevate(self):
''', '''    def scan_drive(self, dev):
        self.go(1)
        self.pages[1].scan_only(dev)

    def elevate(self):
'''),
])
edit("ui/style.py", [
    ("#card QLabel {", '#card[drive="true"]:hover { border-color: #0b7a68; background: #f3faf8; }\n#card QLabel {'),
])
edit("README.md", [
    ("- Se scanează doar discurile bifate; la pornire nu e bifat niciunul.\n",
     "- Se scanează doar discurile bifate; la pornire nu e bifat niciunul.\n"
     "- În **Stare sistem**, dublu clic pe un disc deschide **Curățare** și îl scanează doar pe el.\n"),
])
edit("scripturi/README.md", [
    ("`dezinstalare_completa.py`.", "`dezinstalare_completa.py`, `scaneaza_un_disc.py`."),
    ("| `imbina_capturi.py`", "| `test_disc.py` | Dublu clic real pe un disc din Stare sistem; doar scanează |\n| `imbina_capturi.py`"),
])
edit("scripturi/verifica_tot.sh", [
    ("test_progres.py & g=$!\n", "test_progres.py & g=$!\npython scripturi/test_disc.py & h=$!\n"),
    ("$f $g; do", "$f $g $h; do"),
])
print("Aplicat.")
