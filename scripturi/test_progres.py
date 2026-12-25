"""Fereastra de progres la dezinstalare, cu trei programe false create si sterse de script:
fara dezinstalator (ca HitPaw), cu dezinstalare anulata si cu un dezinstalator lent care lucreaza prin alt proces."""
import os, shutil, sys, tempfile, time, winreg as wr
APP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, APP)
from PyQt5.QtCore import QTimer
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QDialog, QPushButton
import ui.window as w
from core import leftovers, system

out = os.path.join(APP, "scripturi", "capturi")
root = os.path.realpath(tempfile.mkdtemp(prefix="cleantest"))
system.BACKUPS = os.path.join(root, "copii")
data = os.path.join(os.environ["APPDATA"], "Proba Moarta Clean")
names = {"moarta": "Proba Moarta Clean 4.2.1", "anulata": "Proba Anulata Clean", "lenta": "Proba Lenta Clean"}
folders = {k: os.path.join(root, v) for k, v in names.items()}
real_purge = leftovers.purge


def guarded(items, chosen, app=None):
    assert not items and all(f == data or f.startswith(root + "\\") for f in chosen), chosen
    return real_purge(items, chosen, app)


leftovers.purge = guarded
leftovers.run_elevated = lambda *a, **k: False
keys = {k: system.UNINSTALL + "\\CleanProba" + k for k in names}
app = QApplication([]); win = w.MainWindow(); win.show(); page = win.pages[5]


def select(name):
    for i in range(page.tree.topLevelItemCount()):
        if page.tree.topLevelItem(i).text(0) == name:
            page.tree.setCurrentItem(page.tree.topLevelItem(i)); return True


def press_delete():
    box = next((x for x in app.topLevelWidgets() if isinstance(x, QDialog) and x.isVisible()
                and x.windowTitle().startswith("Ștergere")), None)
    if not box:
        QTimer.singleShot(100, press_delete); return
    box.grab().save(os.path.join(out, "5d.png"))
    next(b for b in box.findChildren(QPushButton) if b.text() == "Șterge").click()


def until(state, limit=25):
    t = time.time()
    while page.dialog.state != state:
        assert time.time() - t < limit, (page.dialog.state, page.dialog.text.text())
        QTest.qWait(50)


try:
    os.makedirs(data); open(os.path.join(data, "x.ini"), "w").write("x")
    for k in ("anulata", "lenta"):
        os.makedirs(folders[k]); open(os.path.join(folders[k], "date.txt"), "w").write("x")
    bat = {k: os.path.join(folders[k], "uninstall.bat") for k in names}
    open(bat["anulata"], "w").write("@exit /b 1\n")
    lent = os.path.join(root, "lent.bat")  # copia din Temp care face treaba
    open(lent, "w").write(f'@ping -n 9 127.0.0.1 >nul\n@reg delete "HKCU\\{keys["lenta"]}" /f >nul\n@exit\n')
    open(bat["lenta"], "w").write(f'@start "" /b cmd /c "{lent}"\n@exit\n')
    for k in names:
        with wr.CreateKey(wr.HKEY_CURRENT_USER, keys[k]) as h:
            for n, v in (("DisplayName", names[k]), ("UninstallString", f'"{bat[k]}"'), ("InstallLocation", folders[k])):
                wr.SetValueEx(h, n, 0, wr.REG_SZ, v)
    w.ask = lambda *a: True
    win.go(5)

    assert select(names["moarta"]); print("buton:", page.remove_btn.text()); assert "linia" in page.remove_btn.text()
    QTest.qWait(200); win.grab().save(os.path.join(out, "5c.png"))
    press_delete(); page.remove_btn.click(); until("done"); text = page.dialog.text.text(); print(text)
    QTest.qWait(200); page.dialog.grab().save(os.path.join(out, "5e.png"))
    assert "✗" not in text and not os.path.exists(data); page.dialog.reject()
    assert not select(names["moarta"]) and len(os.listdir(system.BACKUPS)) == 1; print("fara dezinstalator: OK")

    assert select(names["anulata"]) and page.remove_btn.text() == "Dezinstalează"
    page.remove_btn.click(); until("failed"); print(page.dialog.text.text())
    page.dialog.reject(); assert select(names["anulata"]) and os.path.exists(folders["anulata"]); print("anulata: OK")

    assert select(names["lenta"]); page.remove_btn.click(); QTest.qWait(7500)
    assert page.dialog.state == "wait", page.dialog.text.text()  # inca lucreaza, desi primul proces s-a inchis
    page.dialog.grab().save(os.path.join(out, "5f.png")); print(page.dialog.text.text())
    press_delete(); until("done"); text = page.dialog.text.text(); print(text)
    assert "✗" not in text and not os.path.exists(folders["lenta"]); page.dialog.reject()
    assert not select(names["lenta"]); print("lenta: OK")
    print("OK"); win.close()
finally:
    for k in keys.values():
        try: wr.DeleteKey(wr.HKEY_CURRENT_USER, k)
        except OSError: pass
    shutil.rmtree(root, ignore_errors=True); shutil.rmtree(data, ignore_errors=True)  # create mai sus
