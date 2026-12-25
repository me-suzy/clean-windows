"""Arhiva: dezinstalare cu progres, verificare si resturi, pentru orice program. A fost deja aplicat."""
import os
APP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def edit(name, pairs):
    path = os.path.join(APP, *name.split("/"))
    text = open(path, encoding="utf-8").read()
    for old, new in pairs:
        assert text.count(old) == 1, (text.count(old), old)
        text = text.replace(old, new)
    open(path, "w", encoding="utf-8", newline="\n").write(text)


edit("core/system.py", [
    ('''    location: str = ""
    icon: str = ""
''', '''    location: str = ""
    icon: str = ""
    hive: int = 0
    view: int = 0
    key: str = ""  # numele cheii din registru

    def same(self, other):
        return (self.name, self.version, self.uninstall) == (other.name, other.version, other.uninstall)
'''),
    ('''                    with winreg.OpenKey(root, winreg.EnumKey(root, i)) as k:
                        v =''', '''                    key = winreg.EnumKey(root, i)
                    with winreg.OpenKey(root, key) as k:
                        v ='''),
    ('''str(v.get("displayicon") or ""))
''', '''str(v.get("displayicon") or ""),
                          hive, view, key)
'''),
    ('''            and (a.name, a.version, a.uninstall) == (app.name, app.version, app.uninstall)]
''', '''            and a.same(app)]
'''),
    ('''    return any((a.name, a.version, a.uninstall) == (app.name, app.version, app.uninstall)
               for a in list_apps())
''', '''    return any(a.same(app) for a in list_apps())


def uninstaller_gone(app):
    """Dezinstalatorul lipsește sigur de pe disc; un disc neconectat sau un acces refuzat nu contează."""
    exe = split_command(app.uninstall)[0]
    drive = os.path.splitdrive(exe)[0]
    if not re.match(r"[A-Za-z]:$", drive) or not exe.lower().endswith((".exe", ".cmd", ".bat")):
        return False
    if not os.path.isdir(drive + "\\\\"):
        return False
    try:
        os.stat(exe)
    except OSError as e:
        return e.winerror in (2, 3)  # fișier sau cale inexistentă
    return False


def remove_app(app, backup_folder):
    """Scoate din Windows linia unui program al cărui dezinstalator nu mai există, cu o copie .reg."""
    if not app.key or "\\\\" in app.key or not uninstaller_gone(app):
        raise PermissionError(13, "linia nu poate fi scoasă")
    os.makedirs(backup_folder, exist_ok=True)
    safe = re.sub(r"[^\\w.-]+", "_", app.name)[:60]
    backup = os.path.join(backup_folder, f"{time.strftime('%Y%m%d-%H%M%S')}-aplicatie-{safe}.reg")
    key = ("HKCU" if app.hive == HKCU else "HKLM") + "\\\\" + UNINSTALL + "\\\\" + app.key
    view = "/reg:32" if app.view == W32 else "/reg:64"
    reg = os.path.join(os.environ.get("SystemRoot", r"C:\\Windows"), "System32", "reg.exe")
    for args in (["export", key, backup, "/y", view], ["delete", key, "/f", view]):
        if subprocess.run([reg, *args], capture_output=True, creationflags=0x08000000).returncode:
            raise PermissionError(13, "acces refuzat")
'''),
    ('''    for other in list_apps():
        for f in (app''', '''    for other in list_apps():
        if other.same(app):
            continue
        for f in (app'''),
    ('''def run_uninstaller(app):
    return _shell_execute("open", *split_command(app.uninstall))


''', ''),
])
edit("core/leftovers.py", [
    ("from ctypes import wintypes\n", "from ctypes import wintypes\nfrom dataclasses import asdict\n"),
    ('"documents", "downloads", "users", "public", "claude"}',
     '"documents", "downloads", "users", "public", "claude",\n             "installshieldinstallationinformation", "steam", "steamapps"}'),
    ('"start", "startup", "tray",', '"start", "startup", "tray", "uninstall", "uninstaller", "uninst", "unins000", "installer",'),
    ('''def find(exes):
    """Folderele rămase de la programele date (căi de executabile dispărute)."""
    apps = system.list_apps()
''', '''def find(exes, gone=None, extra=()):
    """Folderele rămase de la programele date (căi de executabile dispărute).

    gone: aplicația dezinstalată, dacă mai apare în listă; extra: alte nume ale ei."""
    apps = [a for a in system.list_apps() if not (gone and a.same(gone))]
'''),
    ('''        vendor, products = names_of(exe)
''', '''        vendor, products = names_of(exe)
        products = products | set(extra)
'''),
    ('''def find_for(items):''', '''def _product_name(name):
    """Numele afișat, fără versiune: „HitPaw FotorPea 4.2.1” → hitpawfotorpea."""
    name = re.sub(r"\\(.*?\\)|\\bversion\\b|\\bv?\\d+(\\.\\d+)+\\b|\\b(x64|x86|64-bit|32-bit)\\b", " ", name, flags=re.I)
    name = _norm(name)
    ok = len(name) >= 5 and re.search(r"[a-z]{3}", name) and name not in PROTECTED | GENERIC
    return {name} if ok else set()


def of_app(app, entries=()):
    """[(folder, bifat)] rămase de la o aplicație dezinstalată sau rămasă fără dezinstalator."""
    if "app-id" in app.uninstall:  # aplicație web: totul e al browserului
        return []
    exes = [re.sub(r",-?\\d+$", "", app.icon.strip()).strip('"')]
    if app.location.strip():
        exes.append(os.path.join(app.location.strip().strip('"'), "x.exe"))
    else:
        exes.append(system.split_command(app.uninstall)[0])
    exes = [os.path.normpath(e) for e in exes if os.path.isabs(e)] + [system.startup_target(i) for i in entries]
    names = _product_name(app.name)
    products = set(names).union(*(names_of(e)[1] for e in exes))
    out = {}
    main = system.leftover_folder(app)
    if main and _norm(os.path.basename(main)) not in PROTECTED:
        shown = os.path.normpath(os.path.expandvars(app.location.strip().strip('"')))
        same = os.path.isabs(shown) and os.path.normcase(os.path.realpath(shown)) == main
        main = shown if same else os.path.realpath(main)  # calea scrisă de program, cu literele ei
        base = _norm(os.path.basename(main))
        own = names_of(os.path.join(main, "x.exe")) != (None, set()) or (
            len(base) >= 4 and (base in _norm(app.name) or _norm(app.name) in base))
        whole = system.is_installed(app) and any(f.lower().endswith(".exe") for f in os.listdir(main))
        out[os.path.normcase(main)] = (main, own and not whole)  # programul pare întreg: alegi tu
    for folder in find(exes or [""], app, names):
        # un folder de producător cu alte produse în el rămâne nebifat
        ours = _norm(os.path.basename(folder)) in products or all(
            _norm(d.name) in products for d in _subdirs(folder))
        out.setdefault(os.path.normcase(folder), (folder, ours))
    ticked = [k for k, (_, on) in out.items() if on]
    return [v for k, v in sorted(out.items()) if not any(k.startswith(t + "\\\\") for t in ticked)]


def _trash(folder):
    """Mută folderul în Coș și scoate folderul producătorului, dacă a rămas gol."""
    trash_path(folder)
    parent = os.path.dirname(folder)
    top = os.path.normcase(os.path.dirname(parent))
    if (not os.path.isdir(folder) and _norm(os.path.basename(parent)) not in PROTECTED
            and (top in map(os.path.normcase, _bases()) or re.fullmatch(r"[a-z]:\\\\program files( \\(x86\\))?", top))):
        try:
            os.rmdir(parent)  # reușește doar dacă e gol
        except OSError:
            pass


def find_for(items):'''),
    ('''        folders = {os.path.normcase(f) for f in request["folders"]}
''', '''        folders = {os.path.normcase(f) for f in request["folders"]}
        app = system.App(**request["app"]) if request.get("app") else None
'''),
    ('''    for folder in find_for(dead):
        if os.path.normcase(folder) in folders:
            trash_path(folder)
''', '''    found = find_for(dead)
    installed = next((a for a in system.list_apps() if app and a.same(app)), None)
    if app and (not installed or system.uninstaller_gone(installed)):
        found += [f for f, _ in of_app(installed or app, dead)]
    for folder in dict.fromkeys(found):
        if os.path.normcase(folder) in folders:
            _trash(folder)
    if installed and installed.hive == system.HKLM:
        try:
            system.remove_app(installed, system.BACKUPS)  # refuză dacă dezinstalatorul există
        except OSError:
            pass
'''),
    ('''def purge(items, folders):
    """Mută folderele în Coș și scoate intrările. Întoarce (intrări rămase, foldere rămase, refuzat)."""
''', '''def purge(items, folders, app=None):
    """Mută folderele în Coș și scoate intrările, plus linia lui app dacă nu mai are dezinstalator.
    Întoarce (intrări rămase, foldere rămase, refuzat)."""
'''),
    ('''        if admin or not _system_place(f):
            trash_path(f)
''', '''        if admin or not _system_place(f):
            _trash(f)
'''),
    ('''    refused = False
    if left or machine:''', '''    refused = False
    line = next((a for a in system.list_apps() if app and a.same(app)), None)
    if line and (admin or line.hive == system.HKCU):
        try:
            system.remove_app(line, system.BACKUPS)
        except OSError:
            pass
        line = None
    if left or machine or line:'''),
    ('''                                    "folders": left})
''', '''                                    "folders": left, "app": asdict(app) if app else None})
'''),
])
edit("ui/window.py", [
    ("from core import files, junk, leftovers, system\n", "from core import files, junk, leftovers, system, uninstall\n"),
    ('''def choose_leftovers(parent, items, folders):
''', '''class UninstallDialog(QDialog):
    """Arată unde a ajuns dezinstalarea, de la pornire până la verificarea finală."""

    def __init__(self, parent, name, on_stop, on_retry):
        super().__init__(parent)
        self.setWindowTitle("Dezinstalare")
        self.setWindowFlag(Qt.WindowContextHelpButtonHint, False)
        self.setWindowModality(Qt.WindowModal)
        self.setMinimumWidth(560)
        self.on_stop, self.state, self.began = on_stop, "", time.monotonic()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(14)
        layout.addWidget(label(name, "cardTitle", True))
        self.text = label("", wrap=True)
        self.bar = QProgressBar()
        self.bar.setRange(0, 0)
        self.bar.setTextVisible(False)
        self.time = label("", "muted")
        for w in (self.text, self.bar, self.time):
            layout.addWidget(w)
        buttons = QHBoxLayout()
        buttons.addStretch()
        self.retry = button("Încearcă din nou", on_retry)
        self.close_btn = button("Închide", self.reject)
        buttons.addWidget(self.retry)
        buttons.addWidget(self.close_btn)
        layout.addLayout(buttons)

    def show_state(self, state, text):
        """state: wait (se poate renunța), work (nu se întrerupe), failed sau done."""
        self.state = state
        self.text.setText(text)
        moving = state in ("wait", "work")
        self.bar.setVisible(moving)
        self.time.setVisible(moving)
        self.retry.setVisible(state == "failed")
        self.close_btn.setEnabled(state != "work")
        self.close_btn.setText("Nu mai aștepta" if state == "wait" else "Închide")
        self.text.setMinimumHeight(self.text.heightForWidth(max(500, self.text.width())))
        self.adjustSize()
        self.tick()

    def tick(self):
        s = int(time.monotonic() - self.began)
        self.time.setText(f"Au trecut {s // 60}:{s % 60:02d}")

    def reject(self):
        if self.state != "work":
            super().reject()
            self.on_stop()


def choose_leftovers(parent, items, folders, app=None):
'''),
    ('''    layout.addWidget(label(f"Se scot din pornirea automată: {names}", wrap=True))
''', '''    if app and system.is_installed(app):
        layout.addWidget(label(f"Dezinstalatorul pentru {app.name} nu mai există pe disc, deci nu are ce porni. "
                               "Clean îi scoate linia din Aplicații și păstrează o copie în copii_pornire.", wrap=True))
    elif app:
        layout.addWidget(label(f"{app.name} a fost dezinstalat, dar au rămas urme.", wrap=True))
    if items:
        layout.addWidget(label(f"Se scot din pornirea automată: {names}", wrap=True))
'''),
    ('''    for folder, size in folders:
        row = QTreeWidgetItem(tree, [folder, human(size)])
        row.setCheckState(0, Qt.Checked)
''', '''    for folder, size, *on in folders:
        row = QTreeWidgetItem(tree, [folder, human(size)])
        row.setCheckState(0, Qt.Checked if all(on) else Qt.Unchecked)
'''),
    ('''cu tot cu setările programului:", wrap=True))
''', '''cu tot cu setările programului:", wrap=True))
        if any(not all(on) for _, _, *on in folders):
            layout.addWidget(label("Cele nebifate par să conțină un program întreg sau și altceva; "
                                   "bifează-le doar dacă ești sigur.", "muted", True))
'''),
    ('''        self.pending = None
        self.poll = QTimer(self)
        self.poll.setInterval(2000)
        self.poll.timeout.connect(self.check_uninstalled)
''', '''        self.job = self.dialog = None
        self.poll = QTimer(self)
        self.poll.setInterval(700)
        self.poll.timeout.connect(self.check_uninstalled)
'''),
])
path = os.path.join(APP, "ui", "window.py")
text = open(path, encoding="utf-8").read()
a = text.index("    def begin_uninstall(self, app):"); b = text.index("    def drop_startup(self, item, done")
c = text.index("    def after_uninstall(self, app"); d = text.index("    def delete_dead(self, items")
begin = '''    def begin_uninstall(self, app):
        if self.job:
            return
        gone = system.uninstaller_gone(app)
        if not gone and not ask(self, "Dezinstalare", f"Pornești dezinstalarea pentru {app.name}?\\n\\n"
                                "Se deschide dezinstalatorul oficial al programului.", "Dezinstalează"):
            return
        # după dezinstalare legătura dintre program și urmele lui nu se mai poate afla
        self.job = {"app": app, "folder": system.app_location(app), "entries": system.startup_of(app)}
        self.dialog = UninstallDialog(self, app.name, self.stop_waiting, self.launch)
        if gone:
            self.clean_up()
        else:
            self.launch()

    def launch(self):
        self.dialog.show_state("wait", "Se pornește dezinstalatorul…")
        self.dialog.show()
        self.job.update(tracker=None, idle=None, gone=None)
        tracker, error = uninstall.start(self.job["app"])
        if error:
            self.poll.stop()
            self.dialog.show_state("failed", "Nu s-a dezinstalat: ai refuzat permisiunea cerută de Windows."
                                   if error == uninstall.REFUSED else
                                   f"Dezinstalatorul nu a putut fi pornit (eroarea Windows {error}).")
            return
        self.job["tracker"] = tracker
        self.poll.start()

    def stop_waiting(self):
        """Fereastra de progres a fost închisă."""
        waiting = self.dialog.state == "wait"
        name = self.job["app"].name
        self.poll.stop()
        self.dialog.deleteLater()
        self.job = self.dialog = None
        self.activated()
        if waiting:
            self.status.setText(f"Nu mai urmăresc dezinstalarea pentru {name}. Apasă Reîncarcă după ce se termină.")

    def check_uninstalled(self):
        """Linia din registru spune dacă programul a fost scos; procesele, dacă dezinstalatorul mai lucrează."""
        job, now = self.job, time.monotonic()
        app, running = job["app"], job["tracker"].running()
        self.dialog.tick()
        if not system.is_installed(app):
            job["gone"] = job["gone"] or now
            waited = now - job["gone"]
            # unele dezinstalatoare mai șterg fișiere câteva secunde după ce dispar din registru
            if waited > 3 and (not running or waited > 20):
                self.clean_up()
            else:
                self.dialog.show_state("wait", "Programul a dispărut din listă. Aștept să termine dezinstalatorul; "
                                       "dacă are o fereastră deschisă, închide-o.")
        elif running:
            job["idle"] = None
            self.dialog.show_state("wait", "Dezinstalatorul lucrează. Urmează pașii din fereastra lui.")
        else:
            job["idle"] = job["idle"] or now
            if now - job["idle"] < 6:
                return
            if system.uninstaller_gone(app):  # a șters fișierele, dar și-a uitat linia
                self.clean_up()
            elif self.dialog.state != "failed":  # verificarea continuă, poate mai lucrează ceva în fundal
                self.dialog.show_state("failed", f"{app.name} este încă instalat. Dezinstalatorul s-a închis fără "
                                       "să îl scoată; poate ai apăsat Nu sau Anulare în fereastra lui.")

    def run_job(self, fn, done):
        """Ca run, dar așteaptă calculul mărimilor și arată erorile în fereastra de progres."""
        if self.worker:
            self.worker.requestInterruption()
            QTimer.singleShot(100, lambda: self.run_job(fn, done))
            return

        def safe(progress, cancelled):
            try:
                return True, fn()
            except Exception as e:
                return False, f"{type(e).__name__}: {e}"
        self.run(safe, lambda r: done(r[1]) if r[0] else self.dialog.show_state("done", f"Eroare: {r[1]}"))

    def clean_up(self):
        self.poll.stop()
        app = self.job["app"]
        self.dialog.show_state("work", "Caut resturi în celelalte foldere…")
        self.dialog.show()

        def look():
            entries = [i for i in self.job["entries"] if system.startup_exists(i) and system.startup_orphan(i)]
            return entries, [(f, system.folder_size(f), on) for f, on in leftovers.of_app(app, entries)]

        def found(result):
            entries, folders = result
            if not entries and not folders and not system.is_installed(app):
                self.report([], [], [], [], False)
                return
            chosen = choose_leftovers(self.dialog, entries, folders, app)
            if chosen is None:
                self.dialog.show_state("done", "Nu s-a șters nimic: ai renunțat."
                                       if system.is_installed(app) else
                                       "Programul a fost dezinstalat. Resturile au rămas, cum ai ales.")
                return
            self.dialog.show_state("work", "Se șterg resturile. Windows îți poate cere permisiunea…")
            self.run_job(lambda: leftovers.purge(entries, chosen, app),
                         lambda left: self.report(entries, chosen, *left))
        self.run_job(look, found)

    def report(self, entries, chosen, entries_left, folders_left, refused):
        """Verifică pe disc și în registru, nu presupune."""
        app, folder = self.job["app"], self.job["folder"]
        still = system.is_installed(app)
        out = ["✗ Linia programului a rămas în listă." if still else "✓ Programul nu mai apare în listă."]
        if folder:
            out.append(f"✗ Folderul programului a rămas: {folder}" if os.path.isdir(folder)
                       else "✓ Folderul programului nu mai există.")
        if chosen:
            out.append(f"{'✗' if folders_left else '✓'} Foldere mutate în Coș: "
                       f"{len(chosen) - len(folders_left)} din {len(chosen)}.")
            out += [f"    rămas: {f}" for f in folders_left]
        else:
            out.append("✓ Niciun alt folder de șters.")
        if entries:
            out.append(f"{'✗' if entries_left else '✓'} Linii scoase din pornirea automată: "
                       f"{len(entries) - len(entries_left)} din {len(entries)}.")
        if refused:
            out.append("Permisiunea Windows a fost refuzată.")
        elif folders_left:
            out.append("Un fișier e probabil folosit; reîncearcă după repornirea calculatorului.")
        self.dialog.show_state("done", "\\n".join(out))
        self.activated()

'''
text = text[:a] + begin + text[b:c] + text[d:]
open(path, "w", encoding="utf-8", newline="\n").write(text)
edit("ui/window.py", [
    ('''        self.tree.itemSelectionChanged.connect(
            lambda: self.remove_btn.setEnabled(bool(self.tree.selectedItems())))
''', '''        self.tree.itemSelectionChanged.connect(self.update_button)
'''),
    ('''    def show_location(self, row, pos):''', '''    def update_button(self):
        rows = self.tree.selectedItems()
        gone = bool(rows) and system.uninstaller_gone(rows[0].data(0, ROLE))
        self.remove_btn.setEnabled(bool(rows))
        self.remove_btn.setText("Șterge linia și resturile" if gone else "Dezinstalează")
        if gone:
            self.status.setText(f"{rows[0].text(0)}: dezinstalatorul nu mai există pe disc. "
                                "Poți șterge linia și resturile.")

    def show_location(self, row, pos):'''),
    ('''            row.setToolTip(0, a.name)
''', '''            row.setToolTip(0, a.name)
            if system.uninstaller_gone(a):
                row.setForeground(0, QColor("#b3402a"))
                row.setToolTip(0, a.name + "\\nDezinstalatorul nu mai există pe disc")
'''),
    ('''        m.addAction("Dezinstalează", self.uninstall)
        return m''', '''        m.addAction(self.remove_btn.text(), self.uninstall)
        return m'''),
])
edit("README.md", [
    ("- După o dezinstalare, intrarea de pornire a programului e scoasă și ea, dacă fișierul ei nu mai există.\n",
     "- Dezinstalarea arată o fereastră de progres, verifică dacă programul chiar a dispărut și caută ce a lăsat "
     "în Program Files, ProgramData, AppData și pornirea automată.\n"
     "- Un program al cărui dezinstalator nu mai există apare cu roșu; Clean îi scoate linia și resturile, "
     "cu o copie `.reg` în `copii_pornire`.\n"),
])
edit("scripturi/README.md", [
    ("`selectie_multipla.py`.", "`selectie_multipla.py`, `dezinstalare_completa.py`."),
])
edit("scripturi/test_dezinstalare.py", [
    ("lambda parent, items, folders: shown.extend(folders) or [f for f, _ in folders if f in (firm, data)]",
     "lambda parent, items, folders, app=None: shown.extend(folders) or [f for f, _, on in folders if on and f in (firm, data)]"),
    ('''    while len(asked) < 2 and time.time() - t < 25:
        app.processEvents(); time.sleep(.02)
    while "Linii scoase" not in page.status.text() and time.time() - t < 30:
        app.processEvents(); time.sleep(.02)
    print(asked, page.status.text())
    assert asked == ["Dezinstalare", "Resturi"] and''', '''    assert page.dialog.isVisible()
    while page.dialog.state != "done" and time.time() - t < 30:
        app.processEvents(); time.sleep(.02)
    print(asked, page.dialog.text.text()); assert "✗" not in page.dialog.text.text()
    page.dialog.reject()
    assert asked == ["Dezinstalare"] and'''),
    ("print([f for f, _ in shown])", "print([f for f, _, _ in shown])"),
    ("assert {f for f, _ in shown}", "assert {f for f, _, _ in shown}"),
])
print("Aplicat.")
