"""Test cap-coada in interfata, cu un program fals creat si sters de script.
Programul fals are intrare de pornire, dezinstalator propriu si lasa un fisier in urma."""
import os, subprocess, sys, tempfile, time, winreg as wr
APP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, APP)
from PyQt5.QtWidgets import QApplication
import ui.window as w
from core import system

KEY = system.UNINSTALL + r"\CleanProgramFals"
folder = os.path.join(tempfile.mkdtemp(prefix="cleantest"), "Program Fals")
os.makedirs(folder)
for n in ("fals.exe", "rest.log"):
    open(os.path.join(folder, n), "w").write("x")
bat = os.path.join(folder, "uninstall.bat")
open(bat, "w").write(f'@del "{folder}\\fals.exe"\n@reg delete "HKCU\\{KEY}" /f >nul\n'
                     f'@reg delete "HKCU\\{system.RUN}" /v CleanFals /f >nul\n')
try:
    with wr.CreateKey(wr.HKEY_CURRENT_USER, KEY) as k:
        for n, v in (("DisplayName", "Program Fals"), ("UninstallString", f'"{bat}"'), ("InstallLocation", folder)):
            wr.SetValueEx(k, n, 0, wr.REG_SZ, v)
    with wr.CreateKey(wr.HKEY_CURRENT_USER, system.RUN) as k:
        wr.SetValueEx(k, "CleanFals", 0, wr.REG_SZ, f'"{folder}\\fals.exe" -a')
    app = QApplication([]); win = w.MainWindow(); win.show(); win.go(4)
    page = win.pages[4]
    asked = []
    w.ask = lambda parent, title, text, action: asked.append(title) or True

    def select(name):
        for i in range(page.tree.topLevelItemCount()):
            if page.tree.topLevelItem(i).text(0) == name:
                page.tree.setCurrentItem(page.tree.topLevelItem(i)); return True

    out = os.path.join(APP, "scripturi", "capturi"); os.makedirs(out, exist_ok=True)
    for it in system.list_startup():
        a = system.find_app(it, page.apps); print(f"{it.name[:45]:45} -> {a.name if a else '-'}")
    if select("Wondershare Helper Compact.exe"):
        app.processEvents(); win.grab().save(os.path.join(out, "4b.png"))
    assert select("CleanFals") and page.uninstall_btn.isEnabled()
    page.uninstall_btn.click()
    t = time.time()
    while len(asked) < 2 and time.time() - t < 25:
        app.processEvents(); time.sleep(.02)
    app.processEvents()
    print(asked, page.status.text())
    assert asked == ["Dezinstalare", "Resturi"] and not os.path.exists(folder) and not select("CleanFals")
    print("OK"); win.close()
finally:
    subprocess.run(["reg", "delete", "HKCU\\" + KEY, "/f"], capture_output=True)
    subprocess.run(["reg", "delete", "HKCU\\" + system.RUN, "/v", "CleanFals", "/f"], capture_output=True)
