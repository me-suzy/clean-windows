"""Toate ștergerile din teste se fac numai în foldere temporare create de pytest."""
import os
import subprocess
import time

import pytest

from core import files, junk, leftovers, system

OLD = time.time() - 10 * junk.DAY


def make(path, data=b"x" * 100, old=True):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    if old:
        os.utime(path, (OLD, OLD))
    return path


@pytest.fixture
def ignore_ctime(monkeypatch):
    """Data creării nu poate fi modificată ușor, deci mutăm ceasul înainte cu 5 zile."""
    now = time.time()
    monkeypatch.setattr(junk.time, "time", lambda: now + 5 * junk.DAY)
    return now


def category(root, **kw):
    return junk.Category("t", "T", "Test", "", [junk.Root(str(root), **kw)], min_age_days=1)


def test_clean_deletes_old_files_and_empty_dirs(tmp_path, ignore_ctime):
    make(tmp_path / "junk/a/b/old.tmp")
    outside = make(tmp_path / "keep.txt")
    res = junk.scan([category(tmp_path / "junk")])
    assert (res[0].count, res[0].size) == (1, 100)
    out = junk.clean(res)
    assert (out.deleted, out.freed) == (1, 100)
    assert (tmp_path / "junk").is_dir()
    assert not (tmp_path / "junk/a").exists()
    assert outside.exists()


def test_recent_files_are_skipped(tmp_path):
    make(tmp_path / "junk/new.tmp")  # creat acum, chiar dacă mtime e vechi
    assert junk.scan([category(tmp_path / "junk")])[0].count == 0


def test_file_modified_after_scan_is_kept(tmp_path, ignore_ctime):
    f = make(tmp_path / "junk/a.tmp")
    res = junk.scan([category(tmp_path / "junk")])
    os.utime(f, (ignore_ctime + 5 * junk.DAY,) * 2)
    assert junk.clean(res).skipped == 1
    assert f.exists()


def test_junction_is_not_followed(tmp_path, ignore_ctime):
    precious = make(tmp_path / "precious/doc.txt")
    (tmp_path / "junk").mkdir()
    subprocess.run(["cmd", "/c", "mklink", "/J", str(tmp_path / "junk/link"),
                    str(tmp_path / "precious")], check=True, capture_output=True)
    assert junk.scan([category(tmp_path / "junk")])[0].count == 0
    # nici dacă folderul e înlocuit cu o joncțiune între scanare și ștergere
    out = junk.CleanResult()
    fake = junk.JunkFile(str(tmp_path / "junk/link/doc.txt"), 100, str(tmp_path / "junk"))
    junk.delete_files([fake], 1, out)
    assert out.skipped == 1 and precious.exists()


def test_locked_file_is_skipped(tmp_path, ignore_ctime):
    f = make(tmp_path / "junk/locked.tmp")
    with open(f, "rb"):
        out = junk.clean(junk.scan([category(tmp_path / "junk")]))
    assert out.skipped == 1 and f.exists()


def test_pattern_and_non_recursive(tmp_path, ignore_ctime):
    make(tmp_path / "j/thumbcache_1.db")
    make(tmp_path / "j/other.db")
    make(tmp_path / "j/sub/thumbcache_2.db")
    res = junk.scan([category(tmp_path / "j", pattern="thumbcache_*.db", recursive=False)])
    assert [os.path.basename(f.path) for f in res[0].files] == ["thumbcache_1.db"]


def test_running_browser_is_skipped(tmp_path, ignore_ctime, monkeypatch):
    f = make(tmp_path / "cache/x")
    cat = category(tmp_path / "cache")
    cat.processes = ("chrome.exe",)
    monkeypatch.setattr(junk, "running_processes", lambda: {"chrome.exe"})
    out = junk.clean(junk.scan([cat]))
    assert f.exists() and out.notes


PRIVATE = {"cookies", "login data", "history", "bookmarks", "web data", "key4.db", "logins.json",
           "places.sqlite", "token", "state.vscdb", "claude_desktop_config.json"}
PRIVATE_DIRS = {"local storage", "indexeddb", "session storage", "projects", "sessions",
                "claude-code-sessions", "local-agent-mode-sessions", "globalstorage", "extensions"}


def test_real_categories_stay_in_known_folders():
    home = os.path.normcase(os.path.expanduser("~"))
    allowed = [os.path.normcase(os.environ[v]) for v in
               ("LOCALAPPDATA", "APPDATA", "SystemRoot", "ProgramData")]
    allowed += [allowed[0] + "low", home + "\\.cache", home + "\\.wdm"]
    drive = os.environ["SystemDrive"].lower()
    setup = {drive + "\\" + n for n in ("$windows.~bt", "$windows.~ws", "$getcurrent")}
    windir = os.path.normcase(os.environ["SystemRoot"])
    for cat in junk.build_categories():
        for root in cat.roots:
            p = os.path.normcase(root.path)
            if p in setup:
                continue
            if p == windir:  # direct din Windows: doar jurnale și MEMORY.DMP, fără subfoldere
                assert not root.recursive and root.pattern in ("*.log", "memory.dmp")
                continue
            for bad in ("installer", "winsxs", "system32\\drivers", "prefetch"):
                assert not p.startswith(windir + "\\" + bad), p
            assert any(p.startswith(a + "\\") or p == home + "\\.wdm" for a in allowed), p
            assert not p.startswith(home + "\\.claude"), p


def test_real_scan_contains_no_private_data():
    cats = [c for c in junk.build_categories()
            if c.group != "Dezvoltare" and c.key not in ("user_temp", "ai_models")]
    for res in junk.scan([c for c in cats if not c.needs_admin]):
        for f in res.files:
            parts = f.path.lower().split("\\")
            assert parts[-1] not in PRIVATE, f.path
            assert not PRIVATE_DIRS & set(parts[:-1]), f.path


@pytest.fixture
def fake_home(tmp_path, monkeypatch):
    for var, sub in (("LOCALAPPDATA", "Local"), ("APPDATA", "Roaming"), ("USERPROFILE", "")):
        (tmp_path / sub).mkdir(exist_ok=True)
        monkeypatch.setenv(var, str(tmp_path / sub))
    return tmp_path


def names(key):
    cat = next((c for c in junk.build_categories() if c.key == key), None)
    if cat is None:
        return None
    cat.min_age_days = 0
    return {os.path.basename(f.path) for f in junk.scan([cat])[0].files}


def test_claude_keeps_conversations(fake_home):
    c = fake_home / "Roaming/Claude"
    make(c / "Cache/Cache_Data/f_1")
    make(c / "logs/main.log")
    make(c / "Local Storage/keep")
    make(c / "claude-code-sessions/keep")
    make(c / "claude_desktop_config.json")
    make(fake_home / ".claude/projects/keep.jsonl")
    assert names("claude") == {"f_1", "main.log"}


def test_only_newest_version_is_kept(fake_home):
    base = fake_home / "Roaming/Claude/claude-code"
    make(base / "1.9.0/old.exe")
    make(base / "1.10.0/new.exe")
    os.utime(base / "1.9.0", (OLD, OLD))
    assert names("claude_old") == {"old.exe"}
    pkg = fake_home / "Local/Packages/OpenAI.Codex_x/LocalCache"
    make(pkg / "codex-windows-runtime-framework-A/only.msix")
    assert names("codex") is None  # o singură versiune: nimic de șters


def test_electron_apps_and_own_cache_folder(fake_home):
    make(fake_home / "Roaming/Discord/GPUCache/g")
    make(fake_home / "Roaming/Discord/Cache/my-own-data")  # nu e cache Chromium
    make(fake_home / "Roaming/Plain/Cache/data")
    assert names("electron:discord") == {"g"}
    assert names("electron:plain") is None


def test_nested_chrome_profile_and_hf_token(fake_home):
    p = fake_home / "Local/Google/Chrome/User Data/Default"
    make(p / "Cache/Cache_Data/a")
    make(p / "Preferences")
    make(p / "Default/Preferences")
    make(p / "Default/Code Cache/b")
    make(p / "Default/Cookies")
    assert names("chrome") == {"a", "b"}
    make(fake_home / ".cache/huggingface/token")
    make(fake_home / ".cache/huggingface/hub/m/blob")
    assert names("ai_models") == {"blob"}


def test_webview_cache_and_running_program(fake_home):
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


def test_duplicates(tmp_path):
    a = make(tmp_path / "a.bin", b"1" * 200_000)
    b = make(tmp_path / "s/b.bin", b"1" * 200_000)
    make(tmp_path / "c.bin", b"1" * 199_999 + b"2")  # aceeași dimensiune, alt final
    os.link(a, tmp_path / "hard.bin")
    groups = files.find_duplicates([str(tmp_path)], 1)
    assert len(groups) == 1 and len(groups[0]) == 2
    everything = {f.path for f in groups[0]}
    assert files.safe_duplicates(groups, everything) == []  # nu se pot șterge toate copiile
    safe = files.safe_duplicates(groups, {str(b)})
    assert [f.path for f in safe] == [str(b)]
    for f in groups[0]:
        if f.path != str(b):
            os.unlink(f.path)  # copia păstrată a dispărut
    assert files.safe_duplicates(groups, {str(b)}) == []


def test_large_files_sorted(tmp_path):
    for i in (10, 30, 20):
        make(tmp_path / f"{i}.bin", b"x" * i)
    assert [f.size for f in files.find_large([str(tmp_path)], 15)] == [30, 20]


def test_large_files_only_in_chosen_folders(tmp_path):
    for name in "abc":
        make(tmp_path / name / f"{name}.bin")
    found = files.find_large([str(tmp_path / "a"), str(tmp_path / "c")], 1)
    assert {os.path.basename(f.path) for f in found} == {"a.bin", "c.bin"}
    assert files.find_large([], 1) == []


def test_only_chosen_drives_are_scanned(monkeypatch):
    cats = [junk.Category("mix", "", "", "", [junk.Root("C:\\x"), junk.Root("d:\\y")]),
            junk.Category("c", "", "", "", [junk.Root("C:\\z")]),
            junk.Category("bin", "", "", "", recycle_bin=True)]
    assert junk.for_drives(cats, []) == []
    got = junk.for_drives(cats, ["D:"])
    assert [c.key for c in got] == ["mix", "bin"]
    assert [r.path for r in got[0].roots] == ["d:\\y"]
    assert len(cats[0].roots) == 2  # originalul rămâne neschimbat

    emptied = []
    monkeypatch.setattr(junk, "recycle_bin_info", lambda d: (10, 1))
    monkeypatch.setattr(junk, "empty_recycle_bin", lambda d: emptied.append(d) or True)
    junk.clean(junk.scan(got[1:]))
    assert emptied == ["D:"]


def test_empty_recycle_bin_refuses_missing_drive():
    for bad in ("", "C:\\x"):
        with pytest.raises(ValueError):
            junk.empty_recycle_bin(bad)


def test_move_to_trash(tmp_path):
    f = make(tmp_path / "clean_app_test_ă.txt")
    st = f.stat()
    assert files.move_to_trash([files.UserFile(str(f), 100, st.st_mtime)]) == (100, 1, 0)
    assert not f.exists()


@pytest.mark.parametrize("cmd,expected", [
    (r'"C:\A B\u.exe" /S', (r"C:\A B\u.exe", "/S")),
    (r"C:\A B\u.exe /S /x", (r"C:\A B\u.exe", "/S /x")),
    ("MsiExec.exe /I{12-34}", ("MsiExec.exe", "/X{12-34}")),
])
def test_split_command(cmd, expected):
    assert system.split_command(cmd) == expected


def test_startup_toggle():
    key = r"Software\CleanAppTest"
    item = system.StartupItem("demo", "x", "", system.HKCU, key)
    try:
        system.set_startup(item, False)
        assert not system._is_enabled(system.HKCU, key, "demo")
        system.set_startup(item, True)
        assert system._is_enabled(system.HKCU, key, "demo")
    finally:
        system.winreg.DeleteKey(system.HKCU, key)


def test_missing_sizes(tmp_path):
    make(tmp_path / "One/app.exe", b"x" * 500)
    make(tmp_path / "One/data/d.bin", b"x" * 500)
    make(tmp_path / "Shared/u.exe")

    def app(name, size=0, cmd="", loc="", icon=""):
        return system.App(name, "1", "", size, "", cmd, loc, icon)

    one, shared = str(tmp_path / "One"), str(tmp_path / "Shared" / "u.exe")
    apps = [app("location", loc=one), app("a", cmd=f'"{shared}" /S'), app("b", icon=shared + ",0"),
            app("msi", cmd="MsiExec.exe /X{1}"), app("generic", loc=os.environ["ProgramFiles"]),
            app("root", loc="C:\\"), app("web", cmd=f'"{one}\\app.exe" --uninstall-app-id=x')]
    assert system.missing_sizes(apps) == {("location", "1"): 1000}


def app(name, cmd="", loc=""):
    return system.App(name, "1", "", 0, "", cmd, loc)


def startup(command, **kw):
    return system.StartupItem("demo", command, "", system.HKCU, r"Software\CleanAppTest",
                              kind=system.winreg.REG_SZ, **kw)


def test_find_app(tmp_path):
    exe = make(tmp_path / "Common Files/Vendor/Helper/h.exe")
    helper = app("Helper", loc=str(exe.parent))
    vendor = app("Vendor", loc=str(exe.parent.parent))  # folder comun: ignorat
    assert system.find_app(startup(f'"{exe}" -x'), [vendor, helper]) is helper
    assert system.find_app(startup(str(exe)), [helper, app("Alt", loc=str(exe.parent))]) is None
    assert system.find_app(startup(r"C:\nimic\x.exe"), [helper]) is None


def test_find_app_with_shared_uninstaller(tmp_path):
    exe = make(tmp_path / "OneDrive/OneDrive.exe")
    make(tmp_path / "OneDrive/26.1/s.exe")
    photos = app("Photos", loc=str(exe.parent))
    drive = app("Microsoft OneDrive", loc=str(exe.parent / "26.1"))
    assert system.find_app(startup(str(exe)), [photos, drive]) is drive
    assert system.find_app(startup(str(exe)), [photos, app("Altul", loc=drive.location)]) is None


def test_leftover_folder_not_offered_when_shared(tmp_path, monkeypatch):
    make(tmp_path / "Vendor/A/a.exe")
    parent, child = app("P", loc=str(tmp_path / "Vendor")), app("A", loc=str(tmp_path / "Vendor/A"))
    monkeypatch.setattr(system, "list_apps", lambda: [])
    assert system.leftover_folder(parent) == os.path.normcase(tmp_path / "Vendor")
    monkeypatch.setattr(system, "list_apps", lambda: [child])
    assert system.leftover_folder(parent) is None


def test_remove_startup_and_restore_from_backup(tmp_path, monkeypatch):
    wr, run = system.winreg, r"Software\CleanAppTestRun"
    monkeypatch.setattr(system, "RUN", run)
    item = startup(r'"C:\Ă B\x.exe" -y')
    try:
        with wr.CreateKey(wr.HKEY_CURRENT_USER, run) as k:
            wr.SetValueEx(k, "demo", 0, wr.REG_SZ, item.command)
        system.remove_startup(item, str(tmp_path))
        with wr.OpenKey(wr.HKEY_CURRENT_USER, run) as k, pytest.raises(OSError):
            wr.QueryValueEx(k, "demo")
        backup = next(tmp_path.glob("*.reg"))
        subprocess.run(["reg", "import", str(backup)], check=True, capture_output=True)
        with wr.OpenKey(wr.HKEY_CURRENT_USER, run) as k:
            assert wr.QueryValueEx(k, "demo") == (item.command, wr.REG_SZ)
    finally:
        wr.DeleteKey(wr.HKEY_CURRENT_USER, run)


def test_startup_request_only_touches_existing_machine_entries(monkeypatch):
    run = system.APPROVED + r"\Run32"
    machine = system.StartupItem("A b", "x", "", system.HKLM, run)
    user = system.StartupItem("U", "x", "", system.HKCU, run)
    done = []
    monkeypatch.setattr(system, "list_startup", lambda: [machine, user])
    monkeypatch.setattr(system, "set_startup", lambda i, on: done.append((i.name, on)))
    assert system.apply_startup_request(["on", "Run32", "A b"]) == 0
    assert system.apply_startup_request(["on", "Run", "A b"]) == 1
    assert system.apply_startup_request(["on", "Run32", "U"]) == 1
    assert system.apply_startup_request(["x", "Run32", "A b"]) == 2
    assert done == [("A b", True)]
    removed = []
    monkeypatch.setattr(system, "remove_startup", lambda i, folder: removed.append(i.name))
    assert system.apply_startup_request(["remove", "Run32", "U"]) == 1
    assert system.apply_startup_request(["remove", "Run32", "A b"]) == 0
    assert removed == ["A b"] and done == [("A b", True)]


def test_startup_orphan_only_when_certain(tmp_path):
    exe = make(tmp_path / "a b/x.exe")
    missing = next(d for d in "QRSTUVWXYZ" if not os.path.exists(d + ":\\"))
    assert not system.startup_orphan(startup(f'"{exe}" -y'))
    assert system.startup_orphan(startup(f'"{tmp_path}\\lipsa\\x.exe" -y'))
    for unsure in ("fpplock.exe", missing + r":\p\x.exe", r"\\server\p\x.exe",
                   r"C:\Program Files\Ceva fara extensie -y", r"C:\Windows\System32\lipsa123.exe"):
        assert not system.startup_orphan(startup(unsure)), unsure


@pytest.fixture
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
        r"PD\Oray", r"Roaming\Oray", r"Roaming\Shanghai Best Oray Co\AweSun"}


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


@pytest.mark.parametrize("exe", [r"Local\Temp\abc\Prog.exe", r"PF\Microsoft\Windows\Prog.exe",
                                 r"Desktop\Prog\Prog.exe", r"PF\Prog.exe"])
def test_leftovers_only_from_program_folders(fake_pc, exe):
    for d in ("Local/Temp", "Local/Microsoft", "Roaming/Prog", "PD/Windows"):
        make(fake_pc / d / "x")
    assert leftovers.find([str(fake_pc / exe)]) == []


def test_purge_request_refuses_unrelated_folders(fake_pc, monkeypatch):
    keep, junk_dir = make(fake_pc / "PD/Valoros/x"), make(fake_pc / "PD/Firma/x")
    dead = system.StartupItem("Mort", str(fake_pc / "PF/Firma/Produs/mort1.exe"), "", system.HKLM,
                              system.APPROVED + r"\Run", kind=1)
    removed = []
    monkeypatch.setattr(system, "list_startup", lambda: [dead])
    monkeypatch.setattr(system, "remove_startup", lambda i, b: removed.append(i.name))
    monkeypatch.setattr(leftovers, "trash_path", lambda p: removed.append(os.path.basename(p)))
    text = leftovers.json.dumps({"entries": [["Run", "Mort"], ["Run", "Alt"]],
                                 "folders": [str(keep.parent), str(junk_dir.parent)]})
    assert leftovers.apply_request(text) == 0
    assert removed == ["Firma", "Mort"]
    assert leftovers.apply_request("x") == 2


def test_app_location(tmp_path):
    make(tmp_path / "Office/a.exe")
    office = str(tmp_path / "Office")
    assert os.path.normcase(system.app_location(app("x", loc=office))) == os.path.normcase(office)
    assert system.app_location(app("x", cmd="MsiExec.exe /X{1}")) is None
    windows = os.environ["SystemRoot"]
    assert system.app_location(app("x", cmd=f'"{windows}\\System32\\msiexec.exe" /X')) is None


def test_uninstaller_gone(tmp_path):
    exe = make(tmp_path / "unins000.exe")
    assert not system.uninstaller_gone(app("a", cmd=f'"{exe}" /S'))
    assert system.uninstaller_gone(app("a", cmd=f'"{tmp_path}\\nu\\unins000.exe"'))
    for cmd in ("MsiExec.exe /X{1}", r"C:\Program Files\fara extensie", r"\\server\x\u.exe", ""):
        assert not system.uninstaller_gone(app("a", cmd=cmd))
    free = next(c for c in "QWXYJKLMNOP" if not os.path.exists(c + ":\\"))
    assert not system.uninstaller_gone(app("a", cmd=free + r":\p\unins000.exe"))


def test_leftovers_of_app(fake_pc, monkeypatch):
    make(fake_pc / "Local/HitPaw Software/HitPawFotorPea/x")
    make(fake_pc / "Roaming/HitPaw Edimakor/x")
    make(fake_pc / "PF86/InstallShield Installation Information/x/y")
    hitpaw = app("HitPaw FotorPea 4.2.1", r'"E:\Program Files (x86)\HitPaw\HitPaw FotorPea\unins000.exe"')
    monkeypatch.setattr(system, "list_apps", lambda: [hitpaw])
    assert leftovers.of_app(hitpaw) == [(str(fake_pc / "Local/HitPaw Software/HitPawFotorPea"), True)]
    shield = app("Ceva Program", f'"{fake_pc}\\PF86\\InstallShield Installation Information\\x\\setup.exe"')
    assert leftovers.of_app(shield) == []


def test_whole_program_is_not_ticked(fake_pc, monkeypatch):
    exe = make(fake_pc / "PF/Arhivator/arhivator.exe")
    whole = app("Arhivator", f'"{exe.parent}\\uninstall.exe"', str(exe.parent))
    monkeypatch.setattr(system, "list_apps", lambda: [whole])
    assert [on for _, on in leftovers.of_app(whole)] == [False]
    monkeypatch.setattr(system, "list_apps", lambda: [])
    assert [on for _, on in leftovers.of_app(whole)] == [True]


def test_elevated_request_refuses_installed_app(fake_pc, monkeypatch):
    exe = make(fake_pc / "PF/Firma/Viu/unins000.exe")
    live = app("Viu Program", f'"{exe}"', str(exe.parent))
    live.hive, live.key = system.HKLM, "Viu"
    monkeypatch.setattr(system, "list_apps", lambda: [live])
    touched = []
    monkeypatch.setattr(leftovers, "trash_path", touched.append)
    monkeypatch.setattr(system.subprocess, "run", lambda *a, **k: touched.append(a))
    text = leftovers.json.dumps({"entries": [], "folders": [str(exe.parent)], "app": leftovers.asdict(live)})
    leftovers.apply_request(text)
    assert touched == []
