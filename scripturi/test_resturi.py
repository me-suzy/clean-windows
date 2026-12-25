"""Liniile moarte si resturile lor, cu foldere si intrari false dintr-un folder temporar.
Nu scrie in registru si nu atinge AppData. Fereastra cu datele tale e doar fotografiata, cu stergerea blocata."""
import os, sys, tempfile
APP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, APP)
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QDialog, QPushButton
import ui.window as w
from core import leftovers, system

out = os.path.join(APP, "scripturi", "capturi")
real_purge = leftovers.purge


def blocked(*_):
    raise RuntimeError("stergerea e blocata in aceasta parte")


leftovers.purge = blocked
app = QApplication([]); win = w.MainWindow(); win.show(); win.go(4); page = win.pages[4]


def select(name):
    for i in range(page.tree.topLevelItemCount()):
        if page.tree.topLevelItem(i).text(0) == name:
            page.tree.setCurrentItem(page.tree.topLevelItem(i)); return True


def press(text, shot=None):
    """Apasa butonul din fereastra cand apare."""
    box = next((x for x in app.topLevelWidgets() if isinstance(x, QDialog) and x.isVisible()), None)
    if not box:
        QTimer.singleShot(100, lambda: press(text, shot)); return
    if shot: box.grab().save(os.path.join(out, shot))
    next(b for b in box.findChildren(QPushButton) if b.text() == text).click()


def wait(text):
    for _ in range(300):
        if text in page.status.text(): return
        QTest.qWait(100)
    raise SystemExit("Fara raspuns: " + page.status.text())


# 1. datele reale: numai citire si Renunta
for i in range(page.tree.topLevelItemCount()):
    row = page.tree.topLevelItem(i); page.tree.setCurrentItem(row)
    print(f"{row.text(0)[:40]:40} {page.uninstall_btn.text() if page.uninstall_btn.isEnabled() else '-'}")
select("Wondershare Helper Compact.exe"); QTest.qWait(200); win.grab().save(os.path.join(out, "4c.png"))
if page.dead:
    press("Renunță", "4d.png"); page.dead_btn.click(); wait("Nu s-a șters nimic")
if select("Adobe ARM") and page.uninstall_btn.isEnabled():
    page.uninstall_btn.click(); QTest.qWait(200); print("cautare:", win.pages[5].filter.text())
    while win.pages[5].worker: QTest.qWait(50)

# 2. calculator fals: toate folderele cautate sunt sub un folder temporar
root = os.path.realpath(tempfile.mkdtemp(prefix="cleantest"))
for var, sub in (("ProgramFiles", "PF"), ("ProgramFiles(x86)", "PF86"), ("ProgramData", "PD"),
                 ("LOCALAPPDATA", "Local"), ("APPDATA", "Roaming")):
    os.environ[var] = os.path.join(root, sub); os.makedirs(os.environ[var])
rest, keep = (os.path.join(root, "Local", n) for n in ("Firma Moarta", "Alta Firma"))
for d in (rest, keep):
    os.makedirs(d); open(os.path.join(d, "x.ini"), "w").write("x")
entry = system.StartupItem("Mort", os.path.join(root, "PF", "Firma Moarta", "Produs", "mort1.exe"),
                           "Utilizator", system.HKCU, "fals", kind=1)
entries = [entry]
system.list_startup = lambda: list(entries)
system.list_apps = lambda: []
system.remove_startup = lambda item, folder: entries.remove(item)
elevated = []
leftovers.run_elevated = lambda *a, **k: elevated.append(a) or False


def guarded(items, folders):
    assert folders == [rest], folders  # orice altceva opreste testul inainte de stergere
    return real_purge(items, folders)


leftovers.purge = guarded
win.go(4)
assert select("Mort") and page.uninstall_btn.isEnabled(); print("buton:", page.uninstall_btn.text())
press("Renunță"); page.uninstall_btn.click(); wait("Nu s-a șters nimic")
assert os.path.exists(rest) and select("Mort"); print("renuntare: OK")
press("Șterge"); page.uninstall_btn.click(); wait("Linii scoase: 1 din 1")
print(page.status.text())
assert not os.path.exists(rest) and os.path.exists(keep) and not entries and not elevated

# 3. selectie multipla, cu clicuri adevarate: doua linii moarte si una vie
live_exe = os.path.join(root, "PF", "viu.exe"); os.makedirs(os.path.dirname(live_exe), exist_ok=True)
open(live_exe, "w").write("x")


def fake(name, exe):
    return system.StartupItem(name, exe, "Utilizator", system.HKCU, "fals", kind=1)


def click(name, mod=Qt.NoModifier):
    row = next(page.tree.topLevelItem(i) for i in range(page.tree.topLevelItemCount())
               if page.tree.topLevelItem(i).text(0) == name)
    QTest.mouseClick(page.tree.viewport(), Qt.LeftButton, mod, page.tree.visualItemRect(row).center())


def reset():
    entries[:] = [fake("Mort A", os.path.join(root, "PF", "Unu", "mort_a.exe")), fake("Viu", live_exe),
                  fake("Mort B", os.path.join(root, "PF", "Doi", "mort_b.exe"))]
    win.go(4)


system.startup_exists = lambda item: item in entries
leftovers.purge = lambda items, folders: real_purge(items, folders) if not folders else blocked()
reset(); click("Mort A"); click("Mort B", Qt.ControlModifier)
assert [i.name for i in page.chosen()] == ["Mort A", "Mort B"]
print("buton:", page.uninstall_btn.text()); QTest.qWait(200); win.grab().save(os.path.join(out, "4e.png"))
click("Viu", Qt.ControlModifier); print(page.status.text())
press("Șterge"); page.uninstall_btn.click(); wait("Linii scoase: 2 din 2")
assert [i.name for i in entries] == ["Viu"]; print("stergere multipla: OK")
reset(); click("Mort A"); click("Mort B", Qt.ShiftModifier); assert len(page.chosen()) == 3
click("Viu"); assert page.current().name == "Viu" and len(page.chosen()) == 1
click("Mort A", Qt.ControlModifier)
w.ask = lambda *a: False; page.remove_btn.click(); assert len(entries) == 3
w.ask = lambda *a: True; page.remove_btn.click(); assert [i.name for i in entries] == ["Mort B"], entries
assert page.tree.isEnabled() and not elevated; print(page.status.text())
# dezinstalarea ramane pentru un singur program
reset(); entries[:] = [fake("Viu", live_exe), fake("Viu 2", live_exe)]; win.go(4)
click("Viu"); click("Viu 2", Qt.ControlModifier)
assert not page.uninstall_btn.isEnabled(); print(page.status.text())
print("OK"); win.close()
