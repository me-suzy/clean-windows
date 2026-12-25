"""ARHIVA: dupa dezinstalare dispare si intrarea din Pornire automata. Deja aplicat."""
from pathlib import Path

ROOT = Path(__file__).parent.parent
if "def startup_orphan" in (ROOT / "core/system.py").read_text(encoding="utf-8"):
    raise SystemExit("Deja aplicat.")


def patch(name, pairs):
    p = ROOT / name
    s = p.read_text(encoding="utf-8")
    for old, new in pairs:
        assert s.count(old) == 1, (name, s.count(old), old)
        s = s.replace(old, new)
    return p, s


out = [patch("core/system.py", [
    ('UNINSTALL = r"Software', '''BACKUPS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "copii_pornire")
UNINSTALL = r"Software'''),
    ('''def request_startup(item, enabled):
    """Cere permisiunea Windows doar pentru această schimbare. False dacă e refuzată."""
''', '''def request_startup(item, action):
    """Cere permisiunea Windows doar pentru această schimbare. False dacă e refuzată.

    action: True (activează), False (dezactivează) sau "remove" (scoate din listă)."""
    action = {True: "on", False: "off"}.get(action, action)
'''),
    ('["--startup", "on" if enabled else "off", item', '["--startup", action, item'),
    ('args[0] not in ("on", "off")', 'args[0] not in ("on", "off", "remove")'),
    ('''                set_startup(item, args[0] == "on")
''', '''                if args[0] == "remove":
                    remove_startup(item, BACKUPS)
                else:
                    set_startup(item, args[0] == "on")
'''),
    ("def startup_enabled(item):", '''def startup_exists(item):
    return any((i.name, i.approved_key, i.hive) == (item.name, item.approved_key, item.hive)
               for i in list_startup())


def startup_enabled(item):'''),
    ("def _reg_backup(", '''def startup_orphan(item):
    """True doar când e sigur că programul pornit de intrare nu mai există pe disc."""
    exe = os.path.normcase(startup_target(item))
    drive, ext = os.path.splitdrive(exe)[0], os.path.splitext(exe)[1]
    if not ext or not os.path.isabs(exe) or not re.fullmatch(r"[a-z]:", drive):
        return False
    if not os.path.isdir(drive + "\\\\"):  # disc deconectat: nu știm
        return False
    windir = os.path.normcase(os.environ.get("SystemRoot", r"C:\\Windows")) + "\\\\"
    if exe.startswith(windir):  # System32 e alt folder pentru programele pe 32 de biți
        return False
    try:
        os.stat(exe)
        return False
    except (FileNotFoundError, NotADirectoryError):
        return True
    except OSError:  # fără drepturi de citire: nu știm
        return False


def startup_of(app):
    """Intrările de pornire care aparțin sigur aplicației."""
    apps = list_apps()
    return [i for i in list_startup() if (a := find_app(i, apps))
            and (a.name, a.version, a.uninstall) == (app.name, app.version, app.uninstall)]


def _reg_backup('''),
]), patch("ui/window.py", [
    ('BACKUPS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "copii_pornire")\n', ""),
    ("from PyQt5.QtCore import Qt, QThread, QTimer, pyqtSignal\n",
     "from PyQt5.QtCore import Qt, QThread, QTimer, pyqtSignal\nfrom PyQt5.QtGui import QColor\n"),
    ('''        folder = system.app_folder(app, climb=False)
        if not system.run_uninstaller''', '''        folder = system.app_folder(app, climb=False)
        # după dezinstalare legătura dintre program și intrare nu se mai poate afla
        entries = system.startup_of(app)
        if not system.run_uninstaller'''),
    ("self.pending = (app, folder, time.monotonic() + 1800)", "self.pending = (app, folder, entries, time.monotonic() + 1800)"),
    ("app, folder, deadline = self.pending", "app, folder, entries, deadline = self.pending"),
    ("lambda: self.after_uninstall(app, folder))", "lambda: self.after_uninstall(app, folder, entries))"),
    ("    def after_uninstall(self, app, folder):", '''    def drop_startup(self, item, done, tries=50):
        """Scoate intrarea din pornirea automată, la nevoie cu permisiunea Windows; done(eroare)."""
        if junk.is_admin() or not item.needs_admin:
            try:
                system.remove_startup(item, system.BACKUPS)
                done(None)
            except OSError as e:
                done(e.strerror or "eroare")
            return
        if not system.request_startup(item, "remove"):
            done("permisiunea a fost refuzată")
            return

        def check(left):
            if not system.startup_exists(item):
                done(None)
            elif left:
                QTimer.singleShot(200, lambda: check(left - 1))
            else:
                done("intrarea e tot acolo")
        check(tries)

    def after_uninstall(self, app, folder, entries):'''),
    ('''" Folderul rămas e în Coș.")
        self.activated()
        self.status.setText(note)
''', '''" Folderul rămas e în Coș.")
        left = [i for i in entries if system.startup_exists(i) and system.startup_orphan(i)]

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
'''),
    ('''        self.remove_btn.setEnabled(bool(item) and self.allowed(item))
        self.remove_btn.setToolTip("Necesită Mod administrator" if item and not self.allowed(item) else "")
''', '''        self.remove_btn.setEnabled(bool(item))
        self.remove_btn.setToolTip("Windows îți cere permisiunea" if item and not self.allowed(item) else "")
'''),
    ('''        elif item:
            self.status.setText(f"{item.name}: nu i-am''', '''        elif item and system.startup_orphan(item):
            self.status.setText(f"{item.name}: programul nu mai există pe disc. Apasă Scoate din listă.")
        elif item:
            self.status.setText(f"{item.name}: nu i-am'''),
    ('''        try:
            system.remove_startup(item, BACKUPS)
            text = f"{item.name} a fost scos din pornirea automată."
        except OSError as e:
            text = f"{item.name} nu a putut fi scos: {e.strerror}"
        self.activated()
        self.status.setText(text)
''', '''
        def done(error):
            self.activated()
            self.status.setText(f"{item.name} nu a putut fi scos: {error}." if error
                                else f"{item.name} a fost scos din pornirea automată.")
        self.status.setText(f"{item.name}: se scoate…")
        self.drop_startup(item, done)
'''),
    ('''                               "Programul rămâne pe disc. " +
''', '''                               + ("Programul nu mai există pe disc. " if system.startup_orphan(item)
                                  else "Programul rămâne pe disc. ") +
'''),
    ('''            row.setToolTip(1, it.command)
''', '''            row.setToolTip(1, it.command)
            if system.startup_orphan(it):
                row.setText(1, "Programul nu mai există: " + it.command)
                row.setForeground(1, QColor("#b3402a"))
'''),
]), patch("scripturi/test_dezinstalare.py", [
    ('''f'@reg delete "HKCU\\\\{system.RUN}" /v CleanFals /f >nul\\n')''', "'')"),
    ("Programul fals are intrare de pornire, dezinstalator propriu si lasa un fisier in urma.",
     "Programul fals isi uita la dezinstalare un fisier si intrarea de pornire, ca Wondershare."),
    ('open(bat, "w")', 'system.BACKUPS = os.path.join(os.path.dirname(folder), "copii")\nopen(bat, "w")'),
    ("    app.processEvents()\n    print(asked,", '''    while "scos din" not in page.status.text() and time.time() - t < 30:
        app.processEvents(); time.sleep(.02)
    print(asked,'''),
    ('    print("OK"); win.close()', '    assert len(os.listdir(system.BACKUPS)) == 1\n    print("OK"); win.close()'),
]), patch("scripturi/test_bife.py", [
    ('''    if allow[0]: state["machine"] = want
''', '''    if want == "remove": state["gone"] = allow[0]
    elif allow[0]: state["machine"] = want
'''),
    ("    return [user, machine]\n", '    return [user] if state.get("gone") else [user, machine]\n'),
    ('''    print("OK"); win.close()
''', '''    w.ask = lambda *a: True
    page.tree.setCurrentItem(page.tree.topLevelItem(1)); page.remove_btn.click(); QTest.qWait(300)
    assert page.tree.topLevelItemCount() == 2; print("scoatere refuzata:", page.status.text())
    allow[0] = True
    page.tree.setCurrentItem(page.tree.topLevelItem(1)); page.remove_btn.click(); QTest.qWait(300)
    assert page.tree.topLevelItemCount() == 1; print("scoatere acceptata:", page.status.text())
    print("OK"); win.close()
'''),
]), patch("tests/test_core.py", [
    ('''    assert done == [("A b", True)]
''', '''    assert done == [("A b", True)]
    removed = []
    monkeypatch.setattr(system, "remove_startup", lambda i, folder: removed.append(i.name))
    assert system.apply_startup_request(["remove", "Run32", "U"]) == 1
    assert system.apply_startup_request(["remove", "Run32", "A b"]) == 0
    assert removed == ["A b"] and done == [("A b", True)]


def test_startup_orphan_only_when_certain(tmp_path):
    exe = make(tmp_path / "a b/x.exe")
    missing = next(d for d in "QRSTUVWXYZ" if not os.path.exists(d + ":\\\\"))
    assert not system.startup_orphan(startup(f'"{exe}" -y'))
    assert system.startup_orphan(startup(f'"{tmp_path}\\\\lipsa\\\\x.exe" -y'))
    for unsure in ("fpplock.exe", missing + r":\\p\\x.exe", r"\\\\server\\p\\x.exe",
                   r"C:\\Program Files\\Ceva fara extensie -y", r"C:\\Windows\\System32\\lipsa123.exe"):
        assert not system.startup_orphan(startup(unsure)), unsure
'''),
])]
for p, s in out:
    p.write_text(s, encoding="utf-8", newline="\n")
print("Aplicat.")
