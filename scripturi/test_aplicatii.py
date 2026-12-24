"""Verifica in pagina Aplicatii: tragerea coloanelor, meniul de locatie si clicul tinut 3 secunde."""
import os, sys, time
APP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, APP)
from PyQt5.QtCore import QEvent, QPoint, Qt
from PyQt5.QtGui import QMouseEvent
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QToolTip
import ui.window as w
from core import system

app = QApplication([]); win = w.MainWindow(); win.show(); win.go(5); page = win.pages[5]
t = time.time()
while page.worker and time.time() - t < 40: QTest.qWait(50)
tree, head = page.tree, page.tree.header()
assert sum(tree.columnWidth(i) for i in range(5)) <= tree.viewport().width() + 2

# trage separatorul dintre Nume si Versiune cu 200 px spre dreapta
before = tree.columnWidth(0); edge = head.sectionViewportPosition(1) - 1; y = head.height() // 2
QTest.mousePress(head.viewport(), Qt.LeftButton, pos=QPoint(edge, y))
for dx in (50, 120, 200):  # QTest.mouseMove nu transmite butonul apasat
    p = QPoint(edge + dx, y)
    app.sendEvent(head.viewport(), QMouseEvent(QEvent.MouseMove, p, head.viewport().mapToGlobal(p),
                                               Qt.NoButton, Qt.LeftButton, Qt.NoModifier))
QTest.mouseRelease(head.viewport(), Qt.LeftButton, pos=QPoint(edge + 200, y))
print("Nume:", before, "->", tree.columnWidth(0)); assert tree.columnWidth(0) > before + 150
wide = tree.columnWidth(0); win.resize(win.width() + 60, win.height()); QTest.qWait(100)
assert tree.columnWidth(0) == wide  # latimea aleasa ramane

row = next(tree.topLevelItem(i) for i in range(tree.topLevelItemCount())
           if system.app_location(tree.topLevelItem(i).data(0, w.ROLE)))
tree.scrollToItem(row); QTest.qWait(100)
folder = system.app_location(row.data(0, w.ROLE))
old = app.clipboard().text()
menu = page.build_menu(row); print([a.text() for a in menu.actions() if a.text()])
page.copy_location(folder); assert app.clipboard().text() == folder
app.clipboard().setText(old)

pos = tree.visualItemRect(row).center()
QTest.mousePress(tree.viewport(), Qt.LeftButton, pos=pos); QTest.qWait(1500)
assert page.status.text() != folder and not QToolTip.isVisible()  # prea devreme
QTest.mouseRelease(tree.viewport(), Qt.LeftButton, pos=pos); page.status.setText("")
QTest.qWait(2000); assert page.status.text() == ""  # clic scurt: nimic
QTest.mousePress(tree.viewport(), Qt.LeftButton, pos=pos); QTest.qWait(3400)
print("clic tinut:", QToolTip.text()); assert QToolTip.isVisible() and QToolTip.text() == folder
out = os.path.join(APP, "scripturi", "capturi"); os.makedirs(out, exist_ok=True)
win.grab().save(os.path.join(out, "5b.png"))
QTest.mouseRelease(tree.viewport(), Qt.LeftButton, pos=pos)
unknown = [tree.topLevelItem(i).text(0) for i in range(tree.topLevelItemCount())
           if not system.app_location(tree.topLevelItem(i).data(0, w.ROLE))]
print("fara locatie:", len(unknown), "din", tree.topLevelItemCount()); print("OK"); win.close()
