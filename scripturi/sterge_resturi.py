"""ARHIVA: butoane pentru liniile moarte si resturile lor. Deja aplicat."""
from pathlib import Path

ROOT = Path(__file__).parent.parent
if "def choose_leftovers" in (ROOT / "ui/window.py").read_text(encoding="utf-8"):
    raise SystemExit("Deja aplicat.")


def patch(name, pairs):
    p = ROOT / name
    s = p.read_text(encoding="utf-8")
    for old, new in pairs:
        assert s.count(old) == 1, (name, s.count(old), old)
        s = s.replace(old, new)
    return p, s


out = [patch("main.py", [
    ("    os.chdir(", '''    if sys.argv[1:2] == ["--purge"]:
        from core.leftovers import apply_request
        sys.exit(apply_request(sys.argv[2] if len(sys.argv) == 3 else ""))
    os.chdir('''),
]), patch("ui/window.py", [
    ("QComboBox, QFileDialog,", "QComboBox, QDialog, QFileDialog,"),
    ("from core import files, junk, system\n", "from core import files, junk, leftovers, system\n"),
    ("class DriveBar(QWidget):", '''def choose_leftovers(parent, items, folders):
    """Arată liniile și resturile găsite. Întoarce folderele bifate sau None la renunțare."""
    box = QDialog(parent)
    box.setWindowTitle("Ștergere linii și resturi")
    box.resize(720, 420)
    layout = QVBoxLayout(box)
    names = ", ".join(i.name for i in items)
    layout.addWidget(label(f"Se scot din pornirea automată: {names}", wrap=True))
    tree = make_tree(["Folder rămas pe disc", "Dimensiune"], [540, 110])
    tree.setRootIsDecorated(False)
    for folder, size in folders:
        row = QTreeWidgetItem(tree, [folder, human(size)])
        row.setCheckState(0, Qt.Checked)
        row.setToolTip(0, folder)
    if folders:
        layout.addWidget(label("Folderele bifate se mută în Coș, cu tot cu setările programului:", wrap=True))
        layout.addWidget(tree)
    else:
        layout.addWidget(label("Nu a rămas niciun folder al lor pe disc."))
        box.resize(520, 150)
    buttons = QHBoxLayout()
    buttons.addStretch()
    no = button("Renunță", box.reject)
    buttons.addWidget(no)
    buttons.addWidget(button("Șterge", box.accept, True))
    layout.addLayout(buttons)
    no.setDefault(True)
    if box.exec_() != QDialog.Accepted:
        return None
    rows = [tree.topLevelItem(i) for i in range(tree.topLevelItemCount())]
    return [r.text(0) for r in rows if r.checkState(0) == Qt.Checked]


class DriveBar(QWidget):'''),
    ('''        left = [i for i in entries if system.startup_exists(i) and system.startup_orphan(i)]

        def step(error=None, item=None):
            nonlocal note
            if item:
                note += (f" {item.name} nu a putut fi scos din pornirea automată: {error}." if error
                         else f" {item.name} a fost scos din pornirea automată.")
            if left:
                entry = left.pop()
                self.status.setText(f"{entry.name}: se scoate din pornirea automată…")
                self.drop_startup(entry, lambda err: step(err, entry))
                return
            self.activated()
            self.status.setText(note)
        step()
''', '''        left = [i for i in entries if system.startup_exists(i) and system.startup_orphan(i)]
        if left:
            self.delete_dead(left, note + " ")
            return
        self.activated()
        self.status.setText(note)

    def delete_dead(self, items, note=""):
        """Scoate liniile programelor dispărute și mută în Coș folderele rămase de la ele."""
        def work(progress, cancelled):
            progress("Caut resturi pe disc…")
            return [(f, system.folder_size(f, cancelled)) for f in leftovers.find_for(items)]

        def found(folders):
            chosen = choose_leftovers(self, items, folders)
            if chosen is None:
                self.activated()
                self.status.setText(note + "Nu s-a șters nimic din listă.")
                return
            self.status.setText("Se șterge…")
            self.run(lambda p, c: leftovers.purge(items, chosen), lambda left: finished(chosen, *left))

        def finished(chosen, entries, folders, refused):
            text = note + f"Linii scoase: {len(items) - len(entries)} din {len(items)}."
            if chosen:
                text += f" Foldere mutate în Coș: {len(chosen) - len(folders)} din {len(chosen)}."
            if refused:
                text += " Permisiunea a fost refuzată."
            elif folders:
                text += " Rămase: " + ", ".join(folders)
            self.activated()
            self.status.setText(text)
        self.run(work, found)
'''),
    ('''        self.row(self.uninstall_btn, self.remove_btn, self.folder_btn, None,
''', '''        self.dead_btn = button("Șterge liniile moarte", lambda: self.delete_dead(self.dead))
        self.dead = []
        self.row(self.uninstall_btn, self.remove_btn, self.folder_btn, None, self.dead_btn,
'''),
    ('''        self.uninstall_btn.setEnabled(app is not None)
''', '''        dead = bool(item) and system.startup_orphan(item)
        term = self.search_term(item) if item and not app and not dead else None
        self.uninstall_btn.setText("Șterge linia și resturile" if dead
                                   else "Caută în Aplicații" if term else "Dezinstalează")
        self.uninstall_btn.setEnabled(bool(app or dead or term))
'''),
    ('''        elif item and system.startup_orphan(item):
            self.status.setText(f"{item.name}: programul nu mai există pe disc. Apasă Scoate din listă.")
''', '''        elif dead:
            self.status.setText(f"{item.name}: programul nu mai există pe disc. Poți șterge linia și resturile.")
        elif term:
            self.status.setText(f"{item.name} nu are dezinstalator propriu; ține probabil de un program {term}.")
'''),
    ("    def menu(self, pos):\n        row = self.tree.itemAt(pos)\n        if not row:\n            return\n"
     "        self.tree.setCurrentItem(row)\n        m = QMenu(self)\n        for b in",
     '''    def search_term(self, item):
        """Producătorul din cale, dacă are aplicații instalate (Adobe, Java)."""
        parts = system.startup_target(item).split("\\\\")
        for i, part in enumerate(parts[:-2]):
            if part.lower() in ("common files", "program files", "program files (x86)"):
                term = parts[i + 1]
                if term.lower() != "common files" and any(
                        term.lower() in f"{a.name} {a.publisher}".lower() for a in self.apps):
                    return term
        return None

    def set_busy(self, busy):
        for w in (self.tree, self.uninstall_btn, self.remove_btn, self.folder_btn, self.dead_btn):
            w.setEnabled(not busy)

    def menu(self, pos):
        row = self.tree.itemAt(pos)
        if not row:
            return
        self.tree.setCurrentItem(row)
        m = QMenu(self)
        for b in'''),
    ('''        if app:
            self.begin_uninstall(app)
''', '''        if app:
            self.begin_uninstall(app)
        elif item and system.startup_orphan(item):
            self.delete_dead([item])
        elif item and (term := self.search_term(item)):
            window = self.window()
            window.pages[5].filter.setText(term)
            window.go(5)
'''),
    ('''        self.tree.blockSignals(False)
        self.update_buttons()
        text = f"{sum''', '''        self.dead = [i for i in items if system.startup_orphan(i)]
        self.dead_btn.setText(f"Șterge toate liniile moarte ({len(self.dead)})")
        self.dead_btn.setVisible(bool(self.dead))
        self.tree.setEnabled(True)
        self.dead_btn.setEnabled(True)
        self.tree.blockSignals(False)
        self.update_buttons()
        text = f"{sum'''),
]), patch("scripturi/test_dezinstalare.py", [
    ('folder = os.path.join(tempfile.mkdtemp(prefix="cleantest"), "Program Fals")',
     '''firm = os.path.join(os.environ["LOCALAPPDATA"], "Firma Falsa Clean")
data = os.path.join(os.environ["APPDATA"], "Firma Falsa Clean")  # resturi in alt loc
folder = os.path.join(firm, "Program Fals")'''),
    ("os.makedirs(folder)\n", 'os.makedirs(folder); os.makedirs(data)\nopen(os.path.join(data, "setari.ini"), "w").write("x")\n'),
    ('system.BACKUPS = os.path.join(os.path.dirname(folder), "copii")', 'system.BACKUPS = tempfile.mkdtemp(prefix="cleantest")'),
    ("    asked = []\n", '''    asked = []
    shown = []
    w.choose_leftovers = lambda parent, items, folders: shown.extend(folders) or [f for f, _ in folders if f in (firm, data)]
'''),
    ('while "scos din" not in', 'while "Linii scoase" not in'),
    ("    assert len(os.listdir(system.BACKUPS)) == 1\n", '''    print([f for f, _ in shown])
    assert {f for f, _ in shown} == {firm, data} and not os.path.exists(data) and not os.path.exists(firm)
    assert len(os.listdir(system.BACKUPS)) == 1
'''),
    ("finally:\n", '''finally:
    shutil.rmtree(firm, ignore_errors=True); shutil.rmtree(data, ignore_errors=True)  # create mai sus
'''),
    ("import os, subprocess,", "import os, shutil, subprocess,"),
]), patch("tests/test_core.py", [
    ("from core import files, junk, system\n", "from core import files, junk, leftovers, system\n"),
    ("def test_app_location(tmp_path):", '''@pytest.fixture
def fake_pc(fake_home, monkeypatch):
    for var, sub in (("ProgramFiles", "PF"), ("ProgramFiles(x86)", "PF86"), ("ProgramData", "PD")):
        (fake_home / sub).mkdir()
        monkeypatch.setenv(var, str(fake_home / sub))
    monkeypatch.setattr(system, "list_apps", lambda: [])
    monkeypatch.setattr(system, "list_startup", lambda: [])
    return fake_home


def test_leftovers_of_vanished_program(fake_pc):
    make(fake_pc / "PD/Oray/AweSun/x.ini")
    make(fake_pc / "Roaming/Oray/AweSun/x")
    make(fake_pc / "Roaming/Shanghai Best Oray Co/AweSun/x")
    make(fake_pc / "Roaming/Shanghai Best Oray Co/Altceva/x")
    make(fake_pc / "Roaming/OrayAlt/x")
    make(fake_pc / "Local/Temp/x")
    found = leftovers.find([str(fake_pc / "PF/Oray/SunLogin/AweSun.exe")])
    assert {os.path.relpath(f, fake_pc) for f in found} == {
        r"PD\\Oray", r"Roaming\\Oray", r"Roaming\\Shanghai Best Oray Co\\AweSun"}


def test_leftovers_keep_other_programs_of_same_vendor(fake_pc, monkeypatch):
    make(fake_pc / "Local/Wondershare/WSHelper/x")
    make(fake_pc / "Local/Wondershare/Filmora/filmora.exe")
    make(fake_pc / "PD/Wondershare/Common/x")
    filmora = system.App("Filmora 13", "", "Wondershare Software", 0, "", "x.exe",
                         str(fake_pc / "Local/Wondershare/Filmora"))
    monkeypatch.setattr(system, "list_apps", lambda: [filmora])
    exe = str(fake_pc / "PF86/Common Files/Wondershare/Wondershare Helper Compact/WSHelper.exe")
    (fake_pc / "PF86/Common Files").mkdir()
    assert leftovers.find([exe]) == [str(fake_pc / "Local/Wondershare/WSHelper")]


@pytest.mark.parametrize("exe", [r"Local\\Temp\\abc\\Prog.exe", r"PF\\Microsoft\\Windows\\Prog.exe",
                                 r"Desktop\\Prog\\Prog.exe", r"PF\\Prog.exe"])
def test_leftovers_only_from_program_folders(fake_pc, exe):
    for d in ("Local/Temp", "Local/Microsoft", "Roaming/Prog", "PD/Windows"):
        make(fake_pc / d / "x")
    assert leftovers.find([str(fake_pc / exe)]) == []


def test_purge_request_refuses_unrelated_folders(fake_pc, monkeypatch):
    keep, junk_dir = make(fake_pc / "PD/Valoros/x"), make(fake_pc / "PD/Firma/x")
    dead = system.StartupItem("Mort", str(fake_pc / "PF/Firma/Produs/mort1.exe"), "", system.HKLM,
                              system.APPROVED + r"\\Run", kind=1)
    removed = []
    monkeypatch.setattr(system, "list_startup", lambda: [dead])
    monkeypatch.setattr(system, "remove_startup", lambda i, b: removed.append(i.name))
    monkeypatch.setattr(leftovers, "trash_path", lambda p: removed.append(os.path.basename(p)))
    text = leftovers.json.dumps({"entries": [["Run", "Mort"], ["Run", "Alt"]],
                                 "folders": [str(keep.parent), str(junk_dir.parent)]})
    assert leftovers.apply_request(text) == 0
    assert removed == ["Firma", "Mort"]
    assert leftovers.apply_request("x") == 2


def test_app_location(tmp_path):'''),
])]
for p, s in out:
    p.write_text(s, encoding="utf-8", newline="\n")
print("Aplicat.")
