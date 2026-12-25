"""Arhiva: selectie multipla in Pornire automata si culoare de selectie mai inchisa. A fost deja aplicat."""
import os
APP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def edit(name, pairs):
    path = os.path.join(APP, *name.split("/"))
    text = open(path, encoding="utf-8").read()
    for old, new in pairs:
        assert text.count(old) == 1, (text.count(old), old)
        text = text.replace(old, new)
    open(path, "w", encoding="utf-8", newline="\n").write(text)


edit("ui/style.py", [
    ("QTreeWidget::item:selected { background: #d9eeea; color: #1d2b2a; }",
     "QTreeWidget::item:selected { background: #2f5f58; color: #ffffff; }"),
    ("QMenu { background", "QTreeWidget::indicator:checked:selected { border-color: #ffffff; }\nQMenu { background"),
])
edit("ui/window.py", [
    ("from PyQt5.QtWidgets import (QApplication,", "from PyQt5.QtWidgets import (QAbstractItemView, QApplication,"),
    ('''"Click dreapta pentru dezinstalare.")
''', '''"Ctrl+clic sau Shift+clic selectează mai multe linii.")
'''),
    ('''        self.tree.itemChanged.connect(self.toggle)
''', '''        self.tree.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.tree.itemChanged.connect(self.toggle)
'''),
    ('''    def current(self):
        rows = self.tree.selectedItems()
        return rows[0].data(0, ROLE) if rows else None
''', '''    def chosen(self):
        """Intrările selectate, în ordinea din tabel."""
        rows = [self.tree.topLevelItem(i) for i in range(self.tree.topLevelItemCount())]
        return [r.data(0, ROLE) for r in rows if r.isSelected()]

    def current(self):
        """Intrarea selectată, doar dacă e una singură."""
        items = self.chosen()
        return items[0] if len(items) == 1 else None
'''),
    ('''    def update_buttons(self):
        item = self.current()
''', '''    def update_buttons(self):
        items = self.chosen()
        if len(items) > 1:
            dead = [i for i in items if system.startup_orphan(i)]
            self.uninstall_btn.setText(f"Șterge liniile moarte și resturile ({len(dead)})" if dead
                                       else "Dezinstalează")
            self.uninstall_btn.setEnabled(bool(dead))
            self.remove_btn.setEnabled(True)
            self.remove_btn.setToolTip("")
            self.folder_btn.setEnabled(False)
            text = f"{len(items)} linii selectate."
            if not dead:
                text += " Dezinstalarea merge pentru un singur program odată."
            elif len(dead) < len(items):
                text += f" Se șterg doar cele {len(dead)} moarte; programele existente rămân neatinse."
            self.status.setText(text)
            return
        item = self.current()
'''),
    ('''        self.tree.setCurrentItem(row)
        m = QMenu(self)
        for b in''', '''        if not row.isSelected():  # clic dreapta pe o selecție multiplă o păstrează
            self.tree.setCurrentItem(row)
        m = QMenu(self)
        for b in'''),
    ('''    def uninstall(self):
        item = self.current()
        app =''', '''    def uninstall(self):
        items = self.chosen()
        if len(items) > 1:
            dead = [i for i in items if system.startup_orphan(i)]
            if dead:
                self.delete_dead(dead)
            return
        item = self.current()
        app ='''),
    ('''    def remove(self):
        item = self.current()
''', '''    def remove_many(self, items):
        names = "\\n".join("• " + i.name for i in items)
        asks = sum(not self.allowed(i) for i in items)
        text = f"Scoți aceste {len(items)} linii din pornirea automată?\\n\\n{names}\\n\\nProgramele rămân pe disc."
        if asks:
            text += f" Windows îți cere permisiunea de {asks} ori." if asks > 1 else " Windows îți cere permisiunea."
        if not ask(self, "Scoate din listă", text, "Scoate"):
            return
        self.set_busy(True)

        def step(left, error=None):
            if error or not left:  # la refuz ne oprim, nu mai întrebăm pentru fiecare linie
                self.activated()
                self.set_busy(False)
                self.update_buttons()
                gone = sum(not system.startup_exists(i) for i in items)
                self.status.setText(f"Linii scoase: {gone} din {len(items)}." + (f" Oprit: {error}." if error else ""))
                return
            self.status.setText(f"{left[0].name}: se scoate…")
            self.drop_startup(left[0], lambda e: step(left[1:], e))
        step(items)

    def remove(self):
        items = self.chosen()
        if len(items) > 1:
            self.remove_many(items)
            return
        item = self.current()
'''),
])
edit("scripturi/test_resturi.py", [
    ('''from PyQt5.QtCore import QTimer
''', '''from PyQt5.QtCore import Qt, QTimer
'''),
    ('''print("OK"); win.close()''', '''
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
print("OK"); win.close()'''),
])
edit("scripturi/README.md", [
    ("`curata_pornirea.py`, `sterge_resturi.py`.", "`curata_pornirea.py`, `sterge_resturi.py`,\n`selectie_multipla.py`."),
])
edit("README.md", [
    ("- **Scoate din listă** salvează", "- În **Pornire automată**, Ctrl+clic și Shift+clic selectează mai multe linii pentru ștergere; "
     "dezinstalarea merge pe rând.\n- **Scoate din listă** salvează"),
])
print("Aplicat.")
