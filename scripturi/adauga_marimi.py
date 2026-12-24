"""ARHIVA: a adaugat calculul marimii aplicatiilor din folderul lor. Deja aplicat."""
from pathlib import Path

ROOT = Path(__file__).parent.parent
if "def app_folder" in (ROOT / "core/system.py").read_text(encoding="utf-8"):
    raise SystemExit("Deja aplicat.")


def patch(name, pairs):
    p = ROOT / name
    s = p.read_text(encoding="utf-8")
    for old, new in pairs:
        assert s.count(old) == 1, (name, s.count(old), old)
        s = s.replace(old, new)
    return p, s


out = [patch("core/system.py", [
    ("    uninstall: str\n", "    uninstall: str\n    location: str = \"\"\n    icon: str = \"\"\n"),
    ("date, str(cmd))\n", "date, str(cmd),\n                          str(v.get(\"installlocation\") or \"\"), "
     "str(v.get(\"displayicon\") or \"\"))\n"),
    ("def _shell_execute(", '''def _specific_folder(path):
    """Folderul normalizat, sau None dacă e gol, inexistent ori comun mai multor programe."""
    path = os.path.expandvars(path.strip().strip('"'))
    if not os.path.isabs(path) or not os.path.isdir(path):
        return None
    path = os.path.normcase(os.path.realpath(path))
    if re.match(r"(un|_?)inst|setup", os.path.basename(path)):
        path = os.path.dirname(path)
    env = {os.path.normcase(os.environ[v]) for v in
           ("ProgramFiles", "ProgramFiles(x86)", "ProgramData", "LOCALAPPDATA", "APPDATA",
            "USERPROFILE", "SystemRoot") if v in os.environ}
    shared = env | {os.path.join(e, "common files") for e in env} | {os.path.join(e, "programs") for e in env}
    windir = os.path.normcase(os.environ.get("SystemRoot", r"C:\\Windows"))
    # un folder comun sau unul care conține foldere comune ar da o mărime falsă
    if os.path.dirname(path) == path or any(s == path or s.startswith(path + "\\\\") for s in shared):
        return None
    if path.startswith(windir + "\\\\") or re.search(
            r"\\\\(package cache|installshield installation information|common files)(\\\\|$)", path):
        return None
    return path


def app_folder(app):
    if folder := _specific_folder(app.location):
        return folder
    if "app-id" in app.uninstall:  # aplicație web Chrome/Edge: folderul e al browserului
        return None
    for exe in (re.sub(r",-?\\d+$", "", app.icon.strip()).strip('"'), split_command(app.uninstall)[0]):
        if os.path.isabs(exe) and (folder := _specific_folder(os.path.dirname(exe))):
            return folder
    return None


def folder_size(folder, cancelled=lambda: False):
    total, stack = 0, [folder]
    while stack and not cancelled():
        try:
            with os.scandir(stack.pop()) as entries:
                for e in entries:
                    try:
                        if e.is_symlink() or e.is_junction():
                            continue
                        if e.is_dir(follow_symlinks=False):
                            stack.append(e.path)
                        else:
                            total += e.stat(follow_symlinks=False).st_size
                    except OSError:
                        pass
        except OSError:
            pass
    return total


def missing_sizes(apps, cancelled=lambda: False):
    """{(nume, versiune): octeți} pentru aplicațiile fără mărime în registru."""
    folders = {(a.name, a.version): app_folder(a) for a in apps}
    uses = Counter(folders.values())
    todo = {}
    for a in apps:
        folder = folders[a.name, a.version]
        if not a.size and folder and uses[folder] == 1:  # folder folosit de două programe: necunoscut
            todo[a.name, a.version] = folder
    with ThreadPoolExecutor(4) as pool:
        sizes = pool.map(lambda f: folder_size(f, cancelled), todo.values())
        found = {k: s for k, s in zip(todo, sizes) if s}
    return {} if cancelled() else found


def _shell_execute('''),
    ("import winreg\nfrom dataclasses", "import winreg\nfrom collections import Counter\n"
     "from concurrent.futures import ThreadPoolExecutor\nfrom dataclasses"),
]), patch("ui/window.py", [
    ("        a, b = self.data(col, SORT), other.data(col, SORT)\n",
     '''        blank, other_blank = not self.text(col), not other.text(col)
        if blank != other_blank:  # necunoscutele stau la sfârșit în ambele sensuri
            return blank == (self.treeWidget().header().sortIndicatorOrder() == Qt.DescendingOrder)
        a, b = self.data(col, SORT), other.data(col, SORT)
'''),
    ("Pornește dezinstalatorul oficial al aplicației selectate.",
     "Pornește dezinstalatorul oficial al aplicației selectate. "
     "Mărimile cu ≈ sunt calculate din folderul programului."),
    ('''        self.status.setText(f"{len(apps)} aplicații instalate.")
''', '''        self.status.setText(f"{len(apps)} aplicații instalate. Se calculează mărimile lipsă…")
        self.run(lambda p, c: system.missing_sizes(apps, c), self.show_sizes)

    def show_sizes(self, sizes):
        self.tree.setSortingEnabled(False)
        unknown = 0
        for i in range(self.tree.topLevelItemCount()):
            row = self.tree.topLevelItem(i)
            app = row.data(0, ROLE)
            size = sizes.get((app.name, app.version))
            if size:
                row.setText(3, "≈ " + human(size))
                row.setData(3, SORT, size)
                row.setToolTip(3, system.app_folder(app))
            elif not app.size:
                unknown += 1
                row.setToolTip(3, "Programul nu declară mărimea, iar folderul lui nu e cunoscut")
        self.tree.setSortingEnabled(True)
        self.status.setText(f"{self.tree.topLevelItemCount()} aplicații instalate, "
                            f"{unknown} cu mărime necunoscută.")
'''),
])]
for p, s in out:
    p.write_text(s, encoding="utf-8", newline="\n")
print("Aplicat.")
