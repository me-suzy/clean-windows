"""Arhiva: un singur clic pe un disc din Stare sistem ajunge pentru scanarea lui. A fost deja aplicat."""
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
    ('''    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.opened.emit()
''', '''    def mousePressEvent(self, event):
        event.accept()

    def mouseReleaseEvent(self, event):
        # la dublu clic, al doilea clic vine după ce pagina s-a schimbat deja
        if event.button() == Qt.LeftButton and self.isVisible() and self.rect().contains(event.pos()):
            self.opened.emit()
'''),
    ('"Dublu clic pe un disc îl scanează doar pe el."', '"Clic pe un disc îl scanează doar pe el."'),
    ('f"Dublu clic: scanează doar {key}"', 'f"Clic: scanează doar {key}"'),
])
edit("README.md", [("dublu clic pe un disc deschide", "clic pe un disc deschide")])
edit("scripturi/README.md", [
    ("Dublu clic real pe un disc", "Clic și dublu clic pe un disc"),
    ("`scaneaza_un_disc.py`.", "`scaneaza_un_disc.py`, `un_singur_clic.py`."),
])
edit("scripturi/test_disc.py", [
    ('"""Dublu clic pe', '"""Clic si dublu clic pe'),
    ('''def finish():''', '''def single(key, widget=0):
    win.go(0); QTest.qWait(50)
    target = home.cards[key][widget]  # bara sau textul de sub ea
    QTest.mouseClick(target, Qt.LeftButton, pos=target.rect().center())


def finish():'''),
    ('''box = page.drives.boxes.pop(other)''', '''for d in disks:  # un singur clic, pe fiecare disc
    single(d, 1); assert win.stack.currentIndex() == 1, d
    finish(); assert page.drives.selected() == [d]; print("un clic:", page.status.text())
single("ram"); assert win.stack.currentIndex() == 0
box = page.drives.boxes.pop(other)'''),
])
print("Aplicat.")
