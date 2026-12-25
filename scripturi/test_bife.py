"""Clicuri reale pe bife in Pornire automata, cu intrari false. Nu atinge intrarile tale."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from PyQt5.QtCore import QPoint, Qt
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication
import ui.window as w
from core import system as s

KEY = r"Software\CleanAppTestBife"
user = s.StartupItem("Fals utilizator", "x", "Utilizator", s.HKCU, KEY + r"\Run")
machine = s.StartupItem("Fals toti", "x", "Toti", s.HKLM, KEY + r"\Run32")
state = {"machine": False}; allow = [True]; asked = []
s.set_startup(user, False)

def listing():
    user.enabled, machine.enabled = s._is_enabled(s.HKCU, user.approved_key, user.name), state["machine"]
    return [user] if state.get("gone") else [user, machine]
def request(item, want):
    asked.append(want)
    if want == "remove": state["gone"] = allow[0]
    elif allow[0]: state["machine"] = want
    return allow[0]
s.list_startup, s.request_startup = listing, request
s.startup_enabled = lambda i: state["machine"]
w.junk.is_admin = lambda: False

app = QApplication([]); win = w.MainWindow(); win.show(); win.go(4); page = win.pages[4]
QTest.qWait(300)

def click(i):
    r = page.tree.visualItemRect(page.tree.topLevelItem(i))
    QTest.mouseClick(page.tree.viewport(), Qt.LeftButton, pos=QPoint(r.left() + 13, r.center().y()))
    QTest.qWait(400)
    return page.tree.topLevelItem(i).checkState(0) == Qt.Checked
try:
    assert click(0) and s._is_enabled(s.HKCU, user.approved_key, user.name); print("utilizator, bifat la loc: OK")
    assert not click(0); print("utilizator, debifat: OK")
    assert click(1) and state["machine"]; print("toti utilizatorii, bifat la loc:", page.status.text())
    allow[0] = False
    assert click(1) and state["machine"]; print("permisiune refuzata:", page.status.text())
    assert asked == [True, False]
    w.ask = lambda *a: True
    page.tree.setCurrentItem(page.tree.topLevelItem(1)); page.remove_btn.click(); QTest.qWait(300)
    assert page.tree.topLevelItemCount() == 2; print("scoatere refuzata:", page.status.text())
    allow[0] = True
    page.tree.setCurrentItem(page.tree.topLevelItem(1)); page.remove_btn.click(); QTest.qWait(300)
    assert page.tree.topLevelItemCount() == 1; print("scoatere acceptata:", page.status.text())
    print("OK"); win.close()
finally:
    s.winreg.DeleteKey(s.HKCU, KEY + r"\Run"); s.winreg.DeleteKey(s.HKCU, KEY)
