"""Clic si dublu clic pe un disc din Stare sistem. Doar scaneaza: stergerea e blocata."""
import os, sys, time
APP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, APP)
from PyQt5.QtCore import Qt
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication
import ui.window as w


def blocked(*_):
    raise RuntimeError("stergerea e blocata")


w.junk.clean = blocked
app = QApplication([]); win = w.MainWindow(); win.show(); QTest.qWait(200)
home, page = win.pages[0], win.pages[1]


def double(key):
    win.go(0); QTest.qWait(50)
    bar = home.cards[key][0]  # chiar pe bara din card
    pos = bar.rect().center()  # secventa trimisa de Windows la un dublu clic
    QTest.mouseClick(bar, Qt.LeftButton, pos=pos)
    QTest.mouseDClick(bar, Qt.LeftButton, pos=pos)
    QTest.mouseRelease(bar, Qt.LeftButton, pos=pos)


def single(key, widget=0):
    win.go(0); QTest.qWait(50)
    target = home.cards[key][widget]  # bara sau textul de sub ea
    QTest.mouseClick(target, Qt.LeftButton, pos=target.rect().center())


def finish():
    t = time.time()
    while page.worker or page.wanted:
        assert time.time() - t < 60; QTest.qWait(50)


double("cpu"); assert win.stack.currentIndex() == 0  # procesorul nu e disc
disks = list(page.drives.boxes); other = next(d for d in disks if d != "C:")
double(other); assert win.stack.currentIndex() == 1; finish()
assert page.drives.selected() == [other]; print(page.status.text())
win.grab().save(os.path.join(APP, "scripturi", "capturi", "1c.png"))
double("C:"); assert page.scanning; double(other)  # razgandire in timpul scanarii
finish(); assert page.drives.selected() == [other] and other in page.status.text(), page.status.text()
double("C:"); finish(); assert page.drives.selected() == ["C:"]; print(page.status.text())
for d in disks:  # un singur clic, pe fiecare disc
    single(d, 1); assert win.stack.currentIndex() == 1, d
    finish(); assert page.drives.selected() == [d]; print("un clic:", page.status.text())
single("ram"); assert win.stack.currentIndex() == 0
box = page.drives.boxes.pop(other); box.deleteLater()  # disc conectat dupa pornire
double(other); finish(); assert page.drives.selected() == [other]
print("OK"); win.close()
