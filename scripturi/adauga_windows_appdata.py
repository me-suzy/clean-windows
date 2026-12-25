"""ARHIVA: categorii noi pentru C:\\Windows si AppData. Deja aplicat."""
from pathlib import Path

ROOT = Path(__file__).parent.parent
if "def _walk_dirs" in (ROOT / "core/junk.py").read_text(encoding="utf-8"):
    raise SystemExit("Deja aplicat.")


def patch(name, pairs):
    p = ROOT / name
    s = p.read_text(encoding="utf-8")
    for old, new in pairs:
        assert s.count(old) == 1, (name, s.count(old), old)
        s = s.replace(old, new)
    return p, s


out = [patch("core/junk.py", [
    ("    recursive: bool = True\n", '''    recursive: bool = True
    lock: str = ""  # cât timp există acest fișier, programul e deschis și folderul se sare
'''),
    ("def _all_but_newest(", '''CHAT_APPS = {"mirc", "hexchat", "x-chat 2", ".purple", "trillian", "miranda", "miranda ng"}
# foldere în care nu are rost să se caute jurnale: programe, date de browser, cache cu mii de foldere
SKIP_DIRS = CHAT_APPS | {"programs", "packages", "temp", "node_modules", "site-packages", "user data",
                         "ebwebview", "cache", "_cacache", "claude", "cursor"}
LOG_DIR = re.compile(r"logs?", re.I)
DUMP_DIR = re.compile(r"dumps?|crash(es|dumps?| ?reports?)?", re.I)


def _walk_dirs(base, depth):
    """Subfolderele până la o adâncime, fără programe instalate și fără date de browser."""
    for d in _subdirs(base):
        yield d
        if depth > 1 and d.name.lower() not in SKIP_DIRS:
            yield from _walk_dirs(d, depth - 1)


def _webview_roots(local, dirs):
    """Cache-ul paginilor web încorporate în programe (WebView2) și al lui Copilot."""
    bases = [d for d in dirs if d.name == "EBWebView"]
    bases += [p / sub / "EBWebView" for p in _subdirs(os.path.join(local, "Packages"))
              for sub in ("LocalState", "LocalCache")]
    bases.append(Path(local, "Microsoft", "Copilot", "User Data"))
    return [replace(r, lock=str(b / "lockfile")) for b in bases for r in _chromium_roots(b)]


def _log_roots(folder, patterns):
    """Fișierele din folder și subfoldere, fără bazele LevelDB, ale căror date se numesc tot .log."""
    return [Root(str(d), pat, False) for d in [folder, *_walk_dirs(folder, 4)]
            if not (d / "CURRENT").exists() for pat in patterns]


def _without_covered(roots, cats):
    """Scoate folderele aflate deja în altă categorie, ca să nu fie numărate de două ori."""
    taken = {os.path.normcase(r.path) for c in cats for r in c.roots}
    seen, out = set(), []
    for r in roots:
        path = os.path.normcase(r.path)
        key = (path, r.pattern)
        if key not in seen and path not in taken and not any(str(p) in taken for p in Path(path).parents):
            seen.add(key)
            out.append(r)
    return out


def _all_but_newest('''),
    ("def _app_categories(local, roaming, home):", "def _app_categories(local, roaming, home, dirs):"),
    ('''"Instalatoare păstrate după actualizare", existing(*updaters), min_age_days=7),
''', '''"Instalatoare păstrate după actualizare",
                 existing(*updaters)
                 + [Root(str(d), pat, False) for d in dirs if d.name.lower() == "updates"
                    for pat in ("*setup*.exe", "*.msi")], min_age_days=7),
        Category("webview", "Alte programe", "Pagini web din programe",
                 "Cache WebView2 (Office, TeamViewer, Copilot); programele deschise se sar",
                 _webview_roots(local, dirs), min_age_days=1),
'''),
    ('''    j = os.path.join

    cats = [
        Category("user_temp"''', '''    j = os.path.join
    sysdrive = os.path.splitdrive(windir)[0] + "\\\\"
    system_profiles = [j(windir, "ServiceProfiles", "LocalService"),
                       j(windir, "ServiceProfiles", "NetworkService"),
                       j(windir, "System32", "config", "systemprofile")]
    inet = j("Microsoft", "Windows", "INetCache")
    packages = _subdirs(j(local, "Packages"))

    cats = [
        Category("user_temp"'''),
    ('''                 [Root(j(local, "Temp"))]),
''', '''                 [Root(j(local, "Temp")), Root(j(local + "Low", "Temp"))]),
        # Content.Outlook lipsește intenționat: acolo stau atașamentele deschise și modificate
        Category("inet", "Sistem", "Temporare aplicații Windows",
                 "Cache de internet și fișierele temporare ale aplicațiilor din Store",
                 [Root(j(local, inet, "IE")), Root(j(local, inet, "Low", "IE"))]
                 + [Root(str(p / sub)) for p in packages
                    for sub in ("TempState", "AC\\\\Temp", "AC\\\\INetCache") if (p / sub).is_dir()],
                 min_age_days=7),
'''),
    ('''"Folderul Temp al sistemului", [Root(j(windir, "Temp"))], needs_admin=True),''',
     '''"Folderele Temp ale sistemului și ale serviciilor",
                 [Root(j(windir, "Temp")), Root(j(windir, "SystemTemp"))]
                 + [Root(j(p, "AppData", "Local", sub)) for p in system_profiles
                    for sub in ("Temp", inet)], needs_admin=True),'''),
    ('''                 [Root(j(windir, "SoftwareDistribution", "Download"))],
                 min_age_days=7, needs_admin=True),
''', '''                 [Root(j(windir, "SoftwareDistribution", "Download")),
                  Root(j(windir, "SoftwareDistribution", "DeliveryOptimization")),
                  Root(j(system_profiles[1], "AppData", "Local", "Microsoft", "Windows",
                         "DeliveryOptimization", "Cache"))],
                 min_age_days=7, needs_admin=True),
        Category("win_setup", "Sistem", "Resturi de instalare Windows",
                 "Mai vechi de 30 de zile; după ștergere nu mai poți reveni la versiunea anterioară",
                 [Root(sysdrive + n) for n in ("$Windows.~BT", "$Windows.~WS", "$GetCurrent")],
                 min_age_days=30, needs_admin=True, selected=False),
        Category("win_logs", "Sistem", "Jurnale Windows",
                 "Jurnale de instalare și actualizare, mai vechi de 7 zile",
                 [Root(j(windir, "Logs", n)) for n in
                  ("CBS", "DISM", "DPX", "MoSetup", "NetSetup", "SIH", "WindowsUpdate", "waasmedic")]
                 + [Root(windir, "*.log", False), Root(j(windir, "debug"), "*.log"),
                    Root(j(windir, "Panther"), "*.log"), Root(j(windir, "Panther"), "*.etl"),
                    Root(j(pdata, "USOShared", "Logs"), "*.etl")],
                 min_age_days=7, needs_admin=True),
'''),
    ('''                 [Root(j(windir, "Minidump")),
''', '''                 [Root(j(windir, "Minidump")), Root(windir, "memory.dmp", False),
                  Root(j(windir, "LiveKernelReports")),
'''),
    ('''    cats += _app_categories(local, roaming, home)
''', '''    dirs = [d for base in (local, roaming, local + "Low") for d in _walk_dirs(base, 6)]
    cats += _app_categories(local, roaming, home, dirs)
    dumps = [r for d in dirs if DUMP_DIR.fullmatch(d.name) for r in _log_roots(d, ("*.dmp", "*.mdmp"))]
    next(c for c in cats if c.key == "user_dumps").roots += _without_covered(dumps, cats)
    logs = [r for d in dirs if LOG_DIR.fullmatch(d.name) for r in _log_roots(d, ("*.log", "*.log.*"))]
    if logs := _without_covered(logs, cats):
        cats.append(Category("app_logs", "Alte programe", "Jurnale ale programelor",
                             "Fișiere .log din folderele de jurnale, mai vechi de 7 zile",
                             logs, min_age_days=7, selected=False))
'''),
    ('''    if not os.path.isdir(root.path) or _is_link(root.path):
''', '''    if not os.path.isdir(root.path) or _is_link(root.path) or _locked(root):
'''),
    ("def iter_root(", '''def _locked(root):
    return bool(root.lock) and os.path.lexists(root.lock)


def iter_root('''),
    ("        delete_files(res.files, cat.min_age_days, out, cancelled)\n",
     '''        busy = {r.path for r in cat.roots if _locked(r)}  # pornit între scanare și curățare
        files = [f for f in res.files if f.root not in busy]
        out.skipped += len(res.files) - len(files)
        delete_files(files, cat.min_age_days, out, cancelled)
'''),
]), patch("scripturi/raport_scanare.py", [
    ('drives = [a.rstrip', 'sys.stdout.reconfigure(encoding="utf-8")\ndrives = [a.rstrip'),
]), patch("tests/test_core.py", [
    ('''    for cat in junk.build_categories():
        for root in cat.roots:
            p = os.path.normcase(root.path)
''', '''    drive = os.environ["SystemDrive"].lower()
    setup = {drive + "\\\\" + n for n in ("$windows.~bt", "$windows.~ws", "$getcurrent")}
    windir = os.path.normcase(os.environ["SystemRoot"])
    for cat in junk.build_categories():
        for root in cat.roots:
            p = os.path.normcase(root.path)
            if p in setup:
                continue
            if p == windir:  # direct din Windows: doar jurnale și MEMORY.DMP, fără subfoldere
                assert not root.recursive and root.pattern in ("*.log", "memory.dmp")
                continue
            for bad in ("installer", "winsxs", "system32\\\\drivers", "prefetch"):
                assert not p.startswith(windir + "\\\\" + bad), p
'''),
    ("def test_duplicates(tmp_path):", '''def test_webview_cache_and_running_program(fake_home):
    web = fake_home / "Local/Office/Wef/EBWebView"
    make(web / "Default/Preferences")
    make(web / "Default/Cache/Cache_Data/f")
    make(web / "Default/Cookies")
    assert names("webview") == {"f"}
    cat = next(c for c in junk.build_categories() if c.key == "webview")
    cat.min_age_days = 0
    res = junk.scan([cat])
    make(web / "lockfile")  # programul pornește după scanare
    assert junk.clean(res).skipped == 1
    assert (web / "Default/Cache/Cache_Data/f").exists()
    assert names("webview") == set()


def test_logs_and_dumps_without_user_data(fake_home):
    r = fake_home / "Roaming"
    make(r / "App/logs/sub/a.log")
    make(r / "App/logs/notes.txt")
    make(r / "App/logs/db/CURRENT")
    make(r / "App/logs/db/000003.log")  # date LevelDB, nu jurnal
    make(r / "mIRC/logs/chat.log")
    make(r / "App/Crash Reports/pending/x.dmp")
    make(fake_home / "Local/CrashDumps/y.dmp")
    assert names("app_logs") == {"a.log"}
    assert names("user_dumps") == {"x.dmp", "y.dmp"}
    cat = next(c for c in junk.build_categories() if c.key == "user_dumps")
    cat.min_age_days = 0
    assert junk.scan([cat])[0].count == 2  # fără dublări


def test_update_kits_but_not_updater_programs(fake_home):
    make(fake_home / "Roaming/Editor/Updates/Editor-Setup.exe")
    make(fake_home / "Roaming/Editor/Updates/versioninfo.ini")
    make(fake_home / "Local/Video/Video Update/Qt5Core.dll")
    make(fake_home / "Roaming/Video/Download/effect.mp4")
    assert names("updaters") == {"Editor-Setup.exe"}


def test_outlook_attachments_are_kept(fake_home):
    inet = fake_home / "Local/Microsoft/Windows/INetCache"
    make(inet / "IE/AB12/page.htm")
    make(inet / "Content.Outlook/X/contract.docx")
    make(fake_home / "Local/Packages/App_x/TempState/t")
    make(fake_home / "Local/Packages/App_x/LocalState/keep")
    assert names("inet") == {"page.htm", "t"}


def test_duplicates(tmp_path):'''),
])]
for p, s in out:
    p.write_text(s, encoding="utf-8", newline="\n")
print("Aplicat.")
