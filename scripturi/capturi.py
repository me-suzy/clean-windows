"""Porneste interfata, scaneaza (doar citire), testeaza stergerea pe un folder de proba
si salveaza cate o captura pentru fiecare pagina in scripturi/capturi."""
import os, sys, time, tempfile
APP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, APP)
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "capturi")
os.makedirs(OUT, exist_ok=True)
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import Qt
from core import junk, files
import ui.window as w

app = QApplication([])
win = w.MainWindow()
win.show()

def pump(cond, limit=40):
    t = time.time()
    while cond() and time.time() - t < limit:
        app.processEvents(); time.sleep(.01)
    return time.time() - t

def shot(n):
    pump(lambda: True, .4)
    win.grab().save(os.path.join(OUT, n + ".png"))

pump(lambda: True, 2.3); shot("0")
junk_page = win.pages[1]
win.start_scan()
shot("1a")
assert not junk_page.worker and not junk_page.scan_btn.isEnabled(), "fara disc ales nu se scaneaza"
junk_page.drives.boxes["C:"].click()
win.start_scan()
print("scan s", round(pump(lambda: junk_page.worker), 1), junk_page.total.text(), junk_page.status.text())
shot("1")
bar = junk_page.tree.verticalScrollBar(); bar.setValue(bar.maximum() // 2); shot("1b")
for i in (4, 5):
    win.go(i); pump(lambda: win.pages[i].worker)
    if i == 5: win.pages[5].tree.sortByColumn(3, Qt.AscendingOrder)
    shot(str(i)); print(i, win.pages[i].status.text())

# de aici, numai pe un folder de proba
others = [d for d in junk_page.drives.boxes if d != "C:"]
junk_page.drives.boxes["C:"].click(); junk_page.drives.boxes["D:"].click(); junk_page.scan()
pump(lambda: junk_page.worker); print("doar D:", junk_page.status.text(), sorted(junk_page.results))
junk_page.drives.all.click(); assert len(junk_page.drives.selected()) == len(others) + 1
tmp = tempfile.mkdtemp(prefix="cleantest", dir=OUT)
for n in ("a.bin", "b.bin"):
    open(os.path.join(tmp, n), "wb").write(b"q" * (2 << 20))
open(os.path.join(tmp, "big.bin"), "wb").write(b"z" * (60 << 20))
w.ask = lambda *a: True
lp = win.pages[2]; win.go(2)
assert not lp.scan_btn.isEnabled()
lp.drives.boxes["D:"].click(); lp.size.setCurrentIndex(0); lp.scan(); pump(lambda: lp.worker)
print("large D:", lp.status.text())
assert all(i.data(0, w.ROLE).path[:2] == "D:" for i in lp.file_items())
shot("2d")
lp.folder.setText(tmp); lp.size.setCurrentIndex(0); lp.scan()
pump(lambda: lp.worker); shot("2"); print("large", lp.status.text())
dp = win.pages[3]; win.go(3); dp.folder.setText(tmp); dp.scan(); pump(lambda: dp.worker)
print("dup", dp.status.text()); dp.pick(); shot("3")
dp.trash(); pump(lambda: dp.worker); print("trash", dp.status.text(), os.listdir(tmp))
cat = junk.Category("t", "Test", "Proba", "", [junk.Root(tmp)], min_age_days=0)
junk.build_categories = lambda: [cat]
junk_page.scan(); pump(lambda: junk_page.worker)
print("junk", junk_page.total.text()); junk_page.clean()
pump(lambda: junk_page.worker); pump(lambda: junk_page.worker)
print("clean", junk_page.status.text(), os.listdir(tmp))
win.close()
os.rmdir(tmp)
