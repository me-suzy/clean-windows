"""Liniile moarte si resturile lor, cu foldere si intrari false dintr-un folder temporar.
Nu scrie in registru si nu atinge AppData. Fereastra cu datele tale e doar fotografiata, cu stergerea blocata."""
import os, sys, tempfile
APP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, APP)
from PyQt5.QtCore import QTimer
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
print("OK"); win.close()
