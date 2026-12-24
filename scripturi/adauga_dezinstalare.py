"""ARHIVA: a adaugat dezinstalarea din Pornire automata. Deja aplicat."""
from pathlib import Path

ROOT = Path(__file__).parent.parent
if "def find_app" in (ROOT / "core/system.py").read_text(encoding="utf-8"):
    raise SystemExit("Deja aplicat.")


def patch(name, pairs):
    p = ROOT / name
    s = p.read_text(encoding="utf-8")
    for old, new in pairs:
        assert s.count(old) == 1, (name, s.count(old), old)
        s = s.replace(old, new)
    return p, s


system = patch("core/system.py", [
    ("    approved_key: str\n    enabled: bool = True\n",
     "    approved_key: str\n    enabled: bool = True\n    view: int = W64\n"
     "    kind: int = 0  # tipul valorii din registru; 0 = fișier din folderul Startup\n"),
    ("                    name, value, _ = winreg.EnumValue(k, i)\n",
     "                    name, value, kind = winreg.EnumValue(k, i)\n"),
    ('''label, hive, f"{APPROVED}\\\\{sub}"))''',
     '''label, hive, f"{APPROVED}\\\\{sub}",
                                                 view=view, kind=kind))'''),
    ("# ---------------------------------------------------------------- aplicații\n",
     '''def startup_target(item):
    """Fișierul pornit de intrare; pentru scurtături, ținta lor."""
    if item.kind:
        exe = split_command(item.command)[0]
        return exe if os.path.isabs(exe) else shutil.which(exe) or exe
    if item.command.lower().endswith(".lnk"):
        from PyQt5.QtCore import QFileInfo
        return os.path.normpath(QFileInfo(item.command).symLinkTarget() or item.command)
    return item.command


def _reg_backup(item, folder):
    """Salvează intrarea ca fișier .reg; dublu clic pe el o pune la loc."""
    os.makedirs(folder, exist_ok=True)
    root = "HKEY_CURRENT_USER" if item.hive == HKCU else "HKEY_LOCAL_MACHINE"
    key = RUN.replace("Software", r"Software\\WOW6432Node", 1) if item.view == W32 else RUN
    name = item.name.replace("\\\\", "\\\\\\\\").replace('"', '\\\\"')
    data = ",".join(f"{b:02x}" for b in (item.command + "\\0").encode("utf-16-le"))
    safe = re.sub(r"[^\\w.-]+", "_", item.name)[:60]
    path = os.path.join(folder, f"{time.strftime('%Y%m%d-%H%M%S')}-{safe}.reg")
    with open(path, "w", encoding="utf-16", newline="\\r\\n") as f:
        f.write(f'Windows Registry Editor Version 5.00\\n\\n[{root}\\\\{key}]\\n"{name}"=hex({item.kind:x}):{data}\\n')
    return path


def remove_startup(item, backup_folder):
    """Scoate intrarea din listă. Programul rămâne pe disc."""
    if item.kind:
        _reg_backup(item, backup_folder)
        with winreg.OpenKey(item.hive, RUN, 0, winreg.KEY_SET_VALUE | item.view) as k:
            winreg.DeleteValue(k, item.name)
    else:
        trash_path(item.command)
        if os.path.exists(item.command):
            raise PermissionError(13, "acces refuzat")
    try:
        with winreg.OpenKey(item.hive, item.approved_key, 0, winreg.KEY_SET_VALUE | W64) as k:
            winreg.DeleteValue(k, item.name)
    except OSError:
        pass  # nu fusese niciodată dezactivată


# ---------------------------------------------------------------- aplicații
'''),
    ("def _specific_folder(path):\n", "def _specific_folder(path, climb=True):\n"),
    ('    if re.match(r"(un|_?)inst|setup"', '    if climb and re.match(r"(un|_?)inst|setup"'),
    ('''r"\\\\(package cache|installshield installation information|common files)(\\\\|$)", path):''',
     '''r"\\\\(package cache|installshield installation information)(\\\\|$)"
            r"|\\\\common files(\\\\[^\\\\]+)?$", path):  # Common Files\\\\Producător e comun mai multor programe'''),
    ('''def app_folder(app):
    if folder := _specific_folder(app.location):
''', '''def app_folder(app, climb=True):
    if folder := _specific_folder(app.location, climb):
'''),
    ("(folder := _specific_folder(os.path.dirname(exe))):", "(folder := _specific_folder(os.path.dirname(exe), climb)):"),
    ("def folder_size(folder,", '''def find_app(item, apps):
    """Aplicația instalată căreia îi aparține intrarea de pornire, sau None."""
    target = os.path.normcase(os.path.realpath(startup_target(item)))
    matches = [(len(f), a) for a in apps
               if (f := app_folder(a)) and target.startswith(f + "\\\\")]
    if not matches:
        return None
    longest = max(m[0] for m in matches)
    best = [a for n, a in matches if n == longest]
    return best[0] if len(best) == 1 else None  # folder comun: nu ghicim


def is_installed(app):
    return any((a.name, a.version, a.uninstall) == (app.name, app.version, app.uninstall)
               for a in list_apps())


def leftover_folder(app):
    """Folderul rămas după dezinstalare, doar dacă niciun alt program nu îl folosește."""
    folder = app_folder(app, climb=False)
    if not folder:
        return None
    for other in list_apps():
        for f in (app_folder(other), app_folder(other, climb=False)):
            if f and (f + "\\\\").startswith(folder + "\\\\"):
                return None
    return folder


def folder_size(folder,'''),
    ("import re\nimport struct\n", "import re\nimport shutil\nimport struct\n"),
    ("import psutil\n", "import psutil\n\nfrom core.files import trash_path\n"),
])

files = patch("core/files.py", [
    ("def move_to_trash(files):", '''def trash_path(path):
    """Mută un fișier sau folder în Coș; cel care apelează verifică dacă a dispărut."""
    buf = ctypes.create_unicode_buffer(os.path.abspath(path) + "\\0")
    # ALLOWUNDO | NOCONFIRMATION | SILENT | NOERRORUI | WANTNUKEWARNING:
    # Windows întreabă dacă nu încape în Coș și ar fi șters definitiv
    op = _FileOp(None, 3, ctypes.addressof(buf), None,
                 0x40 | 0x10 | 0x4 | 0x400 | 0x4000, False, None, None)
    ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op))


def move_to_trash(files):'''),
    ('''            buf = ctypes.create_unicode_buffer(os.path.abspath(f.path) + "\\0")
            # ALLOWUNDO | NOCONFIRMATION | SILENT | NOERRORUI | WANTNUKEWARNING:
            # Windows întreabă dacă fișierul nu încape în Coș și ar fi șters definitiv
            op = _FileOp(None, 3, ctypes.addressof(buf), None,
                         0x40 | 0x10 | 0x4 | 0x400 | 0x4000, False, None, None)
            ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op))
''', "            trash_path(f.path)\n"),
])

window = patch("ui/window.py", [
    ("QLabel, QLineEdit, QMainWindow,", "QLabel, QLineEdit, QMainWindow, QMenu,"),
    ("from ui.style import QSS\n", "from ui.style import QSS\n\nBACKUPS = os.path.join(os.path.dirname(os.path.dirname("
     "os.path.abspath(__file__))), \"copii_pornire\")\n"),
    ("class HomePage(Page):", '''class UninstallPage(Page):
    """Pornește dezinstalatorul, așteaptă să termine, apoi se ocupă de resturi."""

    def __init__(self, title, subtitle):
        super().__init__(title, subtitle)
        self.pending = None
        self.poll = QTimer(self)
        self.poll.setInterval(2000)
        self.poll.timeout.connect(self.check_uninstalled)

    def begin_uninstall(self, app):
        if not ask(self, "Dezinstalare", f"Pornești dezinstalarea pentru {app.name}?\\n\\n"
                   "Se deschide dezinstalatorul oficial al programului.", "Dezinstalează"):
            return
        folder = system.app_folder(app, climb=False)
        if not system.run_uninstaller(app):
            self.status.setText("Dezinstalatorul nu a putut fi pornit.")
            return
        self.pending = (app, folder, time.monotonic() + 1800)
        self.poll.start()
        self.status.setText(f"Se așteaptă dezinstalarea pentru {app.name}…")

    def check_uninstalled(self):
        app, folder, deadline = self.pending
        if not system.is_installed(app):
            self.poll.stop()
            # unele dezinstalatoare mai șterg fișiere câteva secunde după ce dispar din registru
            QTimer.singleShot(3000, lambda: self.after_uninstall(app, folder))
        elif time.monotonic() > deadline:
            self.poll.stop()

    def after_uninstall(self, app, folder):
        note = f"{app.name} a fost dezinstalat."
        if folder and os.path.isdir(folder) and system.leftover_folder(app) == folder:
            size = system.folder_size(folder)
            if ask(self, "Resturi", f"{app.name} a fost dezinstalat, dar folderul lui a rămas:\\n\\n"
                   f"{folder}\\n{human(size)}\\n\\nÎl muți în Coș?", "Mută în Coș"):
                files.trash_path(folder)
                note += (" Folderul rămas nu a putut fi mutat complet; reîncearcă după repornire."
                         if os.path.isdir(folder) else " Folderul rămas e în Coș.")
        self.activated()
        self.status.setText(note)


class HomePage(Page):'''),
    ("class StartupPage(Page):", "class StartupPage(UninstallPage):"),
    ("Programul rămâne instalat și îl poți bifa la loc.\")",
     "Pentru dezinstalare, selectează programul sau dă click dreapta pe el.\")"),
    ('''        self.tree.itemChanged.connect(self.toggle)
        self.box.addWidget(self.tree)
        self.row(self.status, None, button("Reîncarcă", self.activated))
''', '''        self.tree.itemChanged.connect(self.toggle)
        self.tree.itemSelectionChanged.connect(self.update_buttons)
        self.tree.setContextMenuPolicy(Qt.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self.menu)
        self.box.addWidget(self.tree)
        self.uninstall_btn = button("Dezinstalează", self.uninstall, True)
        self.remove_btn = button("Scoate din listă", self.remove)
        self.folder_btn = button("Deschide folderul", self.open_folder)
        self.row(self.uninstall_btn, self.remove_btn, self.folder_btn, None,
                 button("Reîncarcă", self.activated))
        self.box.addWidget(self.status)
        self.apps = []
        self.update_buttons()

    def current(self):
        rows = self.tree.selectedItems()
        return rows[0].data(0, ROLE) if rows else None

    def allowed(self, item):
        return junk.is_admin() or not item.needs_admin

    def update_buttons(self):
        item = self.current()
        app = system.find_app(item, self.apps) if item else None
        self.uninstall_btn.setEnabled(app is not None)
        self.remove_btn.setEnabled(bool(item) and self.allowed(item))
        self.folder_btn.setEnabled(bool(item) and os.path.exists(system.startup_target(item)))
        if item and app:
            self.status.setText(f"{item.name} aparține de: {app.name}")
        elif item:
            self.status.setText(f"{item.name}: nu i-am găsit dezinstalatorul. "
                                "Caută programul în Aplicații sau scoate-l doar din listă.")

    def menu(self, pos):
        row = self.tree.itemAt(pos)
        if not row:
            return
        self.tree.setCurrentItem(row)
        m = QMenu(self)
        for b in (self.uninstall_btn, self.remove_btn, self.folder_btn):
            m.addAction(b.text(), b.click).setEnabled(b.isEnabled())
        m.exec_(self.tree.viewport().mapToGlobal(pos))

    def uninstall(self):
        item = self.current()
        app = system.find_app(item, self.apps) if item else None
        if app:
            self.begin_uninstall(app)

    def remove(self):
        item = self.current()
        if not item or not ask(self, "Scoate din listă", f"Scoți {item.name} din pornirea automată?\\n\\n"
                               "Programul rămâne pe disc. " +
                               ("O copie a intrării se salvează în folderul copii_pornire."
                                if item.kind else "Scurtătura se mută în Coș."), "Scoate"):
            return
        try:
            system.remove_startup(item, BACKUPS)
            text = f"{item.name} a fost scos din pornirea automată."
        except OSError as e:
            text = f"{item.name} nu a putut fi scos: {e.strerror}"
        self.activated()
        self.status.setText(text)

    def open_folder(self):
        item = self.current()
        if item:
            subprocess.Popen(f'explorer /select,"{system.startup_target(item)}"')
'''),
    ('''        items = system.list_startup()
        admin = junk.is_admin()
''', '''        items = system.list_startup()
        self.apps = system.list_apps()
        admin = junk.is_admin()
'''),
    ('''                row.setToolTip(0, "Necesită pornire ca administrator")
        self.tree.blockSignals(False)
''', '''                row.setToolTip(0, "Necesită pornire ca administrator")
        self.tree.blockSignals(False)
        self.update_buttons()
'''),
    ("class AppsPage(Page):", "class AppsPage(UninstallPage):"),
    ('''        app = rows[0].data(0, ROLE)
        if ask(self, "Dezinstalare", f"Pornești dezinstalarea pentru {app.name}?", "Dezinstalează"):
            ok = system.run_uninstaller(app)
            self.status.setText("Dezinstalatorul a pornit. Apasă Reîncarcă după ce termină."
                                if ok else "Dezinstalatorul nu a putut fi pornit.")
''', '''        self.begin_uninstall(rows[0].data(0, ROLE))
'''),
    ("            lambda: self.remove_btn.setEnabled(bool(self.tree.selectedItems())))\n        self.box.addWidget(self.tree)\n",
     '''            lambda: self.remove_btn.setEnabled(bool(self.tree.selectedItems())))
        self.tree.setContextMenuPolicy(Qt.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self.menu)
        self.box.addWidget(self.tree)
'''),
    ("    def apply_filter(self, *_):", '''    def menu(self, pos):
        row = self.tree.itemAt(pos)
        if not row:
            return
        self.tree.setCurrentItem(row)
        folder = system.app_folder(row.data(0, ROLE))
        m = QMenu(self)
        m.addAction("Dezinstalează", self.uninstall)
        m.addAction("Deschide folderul", lambda: os.startfile(folder)).setEnabled(bool(folder))
        m.exec_(self.tree.viewport().mapToGlobal(pos))

    def apply_filter(self, *_):'''),
])
style = patch("ui/style.py", [("QCheckBox { spacing", "QMenu { background: #ffffff; border: 1px solid #c5d2cf; padding: 4px; }\n"
    "QMenu::item { padding: 7px 22px; }\nQMenu::item:selected { background: #d9eeea; }\n"
    "QMenu::item:disabled { color: #93a19f; }\nQCheckBox { spacing")])
for p, s in (system, files, window, style):
    p.write_text(s, encoding="utf-8", newline="\n")
print("Aplicat.")
