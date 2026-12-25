"""Scanarea și ștergerea fișierelor inutile.

Reguli de siguranță:
  * se șterge doar din folderele listate explicit în build_categories();
  * nu se urmează niciodată legături simbolice sau joncțiuni;
  * fișierele recente (posibil în uz) sunt sărite;
  * înainte de fiecare ștergere se verifică din nou că fișierul e în folderul permis.
"""
import ctypes
import fnmatch
import os
import re
import stat
import time
from ctypes import wintypes
from dataclasses import dataclass, field, replace
from pathlib import Path

import psutil

DAY = 86400
REPARSE = stat.FILE_ATTRIBUTE_REPARSE_POINT


@dataclass
class Root:
    path: str
    pattern: str = "*"
    recursive: bool = True
    lock: str = ""  # cât timp există acest fișier, programul e deschis și folderul se sare


@dataclass
class Category:
    key: str
    group: str
    name: str
    description: str
    roots: list = field(default_factory=list)
    min_age_days: float = 1
    needs_admin: bool = False
    selected: bool = True
    processes: tuple = ()  # se sare peste categorie cât timp rulează unul dintre acestea
    recycle_bin: bool = False
    drives: tuple = ()  # discurile al căror Coș se scanează


@dataclass
class JunkFile:
    path: str
    size: int
    root: str


@dataclass
class ScanResult:
    category: Category
    files: list = field(default_factory=list)
    size: int = 0
    count: int = 0


@dataclass
class CleanResult:
    freed: int = 0
    deleted: int = 0
    skipped: int = 0
    notes: list = field(default_factory=list)


def is_admin():
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except OSError:
        return False


# ---------------------------------------------------------------- categorii

# Cache Chromium. Cookie-urile, istoricul, parolele, Local Storage și IndexedDB nu sunt atinse.
CHROMIUM_CACHES = ("Cache", "Code Cache", "GPUCache", "ShaderCache", "GrShaderCache",
                   "GraphiteDawnCache", "DawnCache", "DawnGraphiteCache", "DawnWebGPUCache",
                   "Media Cache", "component_crx_cache", "extensions_crx_cache",
                   "Service Worker\\ScriptCache", "Crashpad\\reports", "Crashpad\\attachments")


def _subdirs(path):
    try:
        with os.scandir(path) as entries:
            return [Path(e.path) for e in entries
                    if e.is_dir(follow_symlinks=False) and not e.is_junction()]
    except OSError:
        return []


def _is_http_cache(path):
    """Deosebește cache-ul Chromium de un folder „cache” propriu al aplicației."""
    return (path / "Cache_Data").is_dir() or (path / "index").is_file()


def _chromium_roots(user_data):
    """Cache-ul din folderul de bază și din toate profilurile, inclusiv cele imbricate."""
    base = Path(user_data)
    if not base.is_dir():
        return []
    level1 = _subdirs(base)
    nested = level1 + [d for p in level1 for d in _subdirs(p)]
    profiles = [base] + [p for p in nested
                         if (p / "Preferences").is_file() or (p / "Local State").is_file()]
    return [Root(str(p / n)) for p in profiles for n in CHROMIUM_CACHES
            if (p / n).is_dir() and (n != "Cache" or _is_http_cache(p / n))]


def _firefox_roots(local):
    return [Root(str(p / n)) for p in _subdirs(Path(local, "Mozilla", "Firefox", "Profiles"))
            for n in ("cache2", "startupCache", "thumbnails") if (p / n).is_dir()]


def _electron_apps(roaming, known):
    """Aplicații construite pe Chromium (Discord, Slack, VS Code...), recunoscute după cache."""
    return [d for d in _subdirs(roaming) if d.name.lower() not in known
            and ((d / "GPUCache").is_dir() or (d / "Code Cache").is_dir())]


CHAT_APPS = {"mirc", "hexchat", "x-chat 2", ".purple", "trillian", "miranda", "miranda ng"}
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


def _all_but_newest(folders):
    return sorted(folders, key=lambda p: p.stat().st_mtime)[:-1]


def _app_categories(local, roaming, home, dirs):
    def existing(*paths):
        return [Root(str(p)) for p in paths if os.path.isdir(p)]

    j = os.path.join
    claude, cursor = j(roaming, "Claude"), j(roaming, "Cursor")
    codex = [d for pkg in _subdirs(j(local, "Packages")) if pkg.name.startswith("OpenAI.Codex_")
             for d in _subdirs(pkg / "LocalCache")
             if d.name.startswith("codex-windows-runtime-framework-")]
    onedrive = j(local, "Microsoft", "OneDrive", "logs")
    updaters = [d for d in _subdirs(local) if d.name.endswith("-updater")
                and ((d / "installer.exe").is_file() or (d / "pending").is_dir())]
    ai = "Inteligență artificială"

    cats = [
        Category("claude", ai, "Claude", "Cache și jurnale; conversațiile și setările rămân",
                 _chromium_roots(claude)
                 + existing(j(claude, "logs"), j(local, "Claude", "Logs"),
                            j(local, "claude-cli-nodejs", "Cache")),
                 min_age_days=0, processes=("claude.exe",)),
        Category("claude_old", ai, "Claude Code vechi", "Cea mai nouă versiune rămâne",
                 existing(*_all_but_newest(_subdirs(j(claude, "claude-code"))),
                          *_all_but_newest(_subdirs(j(claude, "claude-code-vm")))),
                 processes=("claude.exe",)),
        Category("claude_vm", ai, "Claude, mașina virtuală",
                 "Veche de peste 30 de zile; ar trebui să se descarce din nou",
                 existing(j(claude, "claude-code-vm")), min_age_days=30, selected=False,
                 processes=("claude.exe",)),
        Category("codex", ai, "Codex, kituri vechi", "Pachete de instalare; cel mai nou rămâne",
                 existing(*_all_but_newest(codex)), processes=("codex.exe",)),
        Category("cursor", ai, "Cursor", "Cache și jurnale; codul, chaturile și extensiile rămân",
                 _chromium_roots(cursor)
                 + existing(*(j(cursor, n) for n in ("CachedData", "CachedExtensionVSIXs", "logs"))),
                 min_age_days=0, processes=("cursor.exe",)),
        Category("ai_models", ai, "Modele AI descărcate",
                 "Hugging Face și Whisper; se descarcă din nou la folosire",
                 existing(j(home, ".cache", "huggingface", "hub"), j(home, ".cache", "whisper")),
                 min_age_days=0, selected=False),
        Category("updaters", "Alte programe", "Kituri de actualizare rămase",
                 "Instalatoare păstrate după actualizare",
                 existing(*updaters)
                 + [Root(str(d), pat, False) for d in dirs if d.name.lower() == "updates"
                    for pat in ("*setup*.exe", "*.msi")], min_age_days=7),
        Category("webview", "Alte programe", "Pagini web din programe",
                 "Cache WebView2 (Office, TeamViewer, Copilot); programele deschise se sar",
                 _webview_roots(local, dirs), min_age_days=1),
        Category("onedrive", "Alte programe", "Jurnale OneDrive", "Mai vechi de 7 zile",
                 [Root(onedrive, pat) for pat in ("*.loggz", "*.etlgz", "*.odlgz", "*.odl")]
                 if os.path.isdir(onedrive) else [], min_age_days=7),
    ]
    for d in _electron_apps(roaming, {"claude", "cursor"}):
        cats.append(Category("electron:" + d.name.lower(), "Alte programe", d.name,
                             "Doar cache; datele aplicației rămân", _chromium_roots(d),
                             min_age_days=0, processes=(d.name.lower() + ".exe",)))
    return [c for c in cats if c.roots]


def build_categories():
    local = os.environ["LOCALAPPDATA"]
    windir = os.environ.get("SystemRoot", r"C:\Windows")
    pdata = os.environ.get("ProgramData", r"C:\ProgramData")
    j = os.path.join
    sysdrive = os.path.splitdrive(windir)[0] + "\\"
    system_profiles = [j(windir, "ServiceProfiles", "LocalService"),
                       j(windir, "ServiceProfiles", "NetworkService"),
                       j(windir, "System32", "config", "systemprofile")]
    inet = j("Microsoft", "Windows", "INetCache")
    packages = _subdirs(j(local, "Packages"))

    cats = [
        Category("user_temp", "Sistem", "Fișiere temporare",
                 "Resturi lăsate de programe, mai vechi de o zi",
                 [Root(j(local, "Temp")), Root(j(local + "Low", "Temp"))]),
        # Content.Outlook lipsește intenționat: acolo stau atașamentele deschise și modificate
        Category("inet", "Sistem", "Temporare aplicații Windows",
                 "Cache de internet și fișierele temporare ale aplicațiilor din Store",
                 [Root(j(local, inet, "IE")), Root(j(local, inet, "Low", "IE"))]
                 + [Root(str(p / sub)) for p in packages
                    for sub in ("TempState", "AC\\Temp", "AC\\INetCache") if (p / sub).is_dir()],
                 min_age_days=7),
        Category("win_temp", "Sistem", "Temporare Windows",
                 "Folderele Temp ale sistemului și ale serviciilor",
                 [Root(j(windir, "Temp")), Root(j(windir, "SystemTemp"))]
                 + [Root(j(p, "AppData", "Local", sub)) for p in system_profiles
                    for sub in ("Temp", inet)], needs_admin=True),
        Category("win_update", "Sistem", "Cache Windows Update",
                 "Pachete descărcate, mai vechi de 7 zile",
                 [Root(j(windir, "SoftwareDistribution", "Download")),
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
        Category("user_dumps", "Sistem", "Rapoarte de erori",
                 "Fișiere create când se blochează un program",
                 [Root(j(local, "CrashDumps")),
                  Root(j(local, "Microsoft", "Windows", "WER", "ReportArchive")),
                  Root(j(local, "Microsoft", "Windows", "WER", "ReportQueue"))]),
        Category("sys_dumps", "Sistem", "Rapoarte erori sistem",
                 "Utile doar dacă investighezi un ecran albastru",
                 [Root(j(windir, "Minidump")), Root(windir, "memory.dmp", False),
                  Root(j(windir, "LiveKernelReports")),
                  Root(j(pdata, "Microsoft", "Windows", "WER", "ReportArchive")),
                  Root(j(pdata, "Microsoft", "Windows", "WER", "ReportQueue"))],
                 needs_admin=True, selected=False),
        Category("thumbs", "Sistem", "Miniaturi Explorer",
                 "Windows le reface când deschizi folderele",
                 [Root(j(local, "Microsoft", "Windows", "Explorer"), "thumbcache_*.db", False)],
                 min_age_days=0, selected=False),
        Category("shaders", "Sistem", "Cache grafic",
                 "Shadere; jocurile le refac la pornire",
                 [Root(j(local, "D3DSCache")), Root(j(local, "NVIDIA", "DXCache")),
                  Root(j(local + "Low", "Intel", "ShaderCache"))],
                 selected=False),
        Category("recycle", "Sistem", "Coș de reciclare",
                 "Golește Coșul de pe discurile bifate",
                 selected=False, recycle_bin=True),
    ]

    roaming = os.environ.get("APPDATA", "")
    browsers = [
        ("chrome", "Google Chrome", _chromium_roots(j(local, "Google", "Chrome", "User Data"))
         + _chromium_roots(j(local, "Google", "Chrome", "User")), "chrome.exe"),
        ("edge", "Microsoft Edge", _chromium_roots(j(local, "Microsoft", "Edge", "User Data")), "msedge.exe"),
        ("brave", "Brave", _chromium_roots(j(local, "BraveSoftware", "Brave-Browser", "User Data")), "brave.exe"),
        ("opera", "Opera", _chromium_roots(j(local, "Opera Software", "Opera Stable"))
         + _chromium_roots(j(roaming, "Opera Software", "Opera Stable")), "opera.exe"),
        ("firefox", "Mozilla Firefox", _firefox_roots(local), "firefox.exe"),
    ]
    for key, name, roots, proc in browsers:
        if roots:
            cats.append(Category(key, "Browsere", name, "Doar cache; parolele și istoricul rămân",
                                 roots, min_age_days=0, processes=(proc,)))

    home = os.path.expanduser("~")
    dirs = [d for base in (local, roaming, local + "Low") for d in _walk_dirs(base, 6)]
    cats += _app_categories(local, roaming, home, dirs)
    dumps = [r for d in dirs if DUMP_DIR.fullmatch(d.name) for r in _log_roots(d, ("*.dmp", "*.mdmp"))]
    next(c for c in cats if c.key == "user_dumps").roots += _without_covered(dumps, cats)
    logs = [r for d in dirs if LOG_DIR.fullmatch(d.name) for r in _log_roots(d, ("*.log", "*.log.*"))]
    if logs := _without_covered(logs, cats):
        cats.append(Category("app_logs", "Alte programe", "Jurnale ale programelor",
                             "Fișiere .log din folderele de jurnale, mai vechi de 7 zile",
                             logs, min_age_days=7, selected=False))

    dev = [("pip", "Cache pip", j(local, "pip", "cache")),
           ("npm", "Cache npm", j(local, "npm-cache", "_cacache")),
           ("nuget", "Cache NuGet", j(local, "NuGet", "v3-cache")),
           ("electron", "Cache Electron", j(local, "electron", "Cache")),
           ("selenium", "Drivere Selenium", j(home, ".cache", "selenium")),
           ("wdm", "Drivere webdriver-manager", j(home, ".wdm"))]
    for key, name, path in dev:
        if os.path.isdir(path):
            cats.append(Category(key, "Dezvoltare", name, "Se descarcă din nou la nevoie",
                                 [Root(path)], min_age_days=0, selected=False))
    return cats


# ---------------------------------------------------------------- coș de reciclare

class _RBInfo(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("i64Size", ctypes.c_longlong),
                ("i64NumItems", ctypes.c_longlong)]


def recycle_bin_info(drive):
    """(octeți, elemente) din Coșul unui disc, de exemplu „C:”."""
    info = _RBInfo()
    info.cbSize = ctypes.sizeof(info)
    if ctypes.windll.shell32.SHQueryRecycleBinW(drive + "\\", ctypes.byref(info)) != 0:
        return 0, 0
    return info.i64Size, info.i64NumItems


def empty_recycle_bin(drive):
    if not re.fullmatch(r"[A-Za-z]:", drive):  # o cale goală ar goli Coșul de pe toate discurile
        raise ValueError(drive)
    # fără confirmare, fără fereastră de progres, fără sunet (aplicația a cerut deja acordul)
    return ctypes.windll.shell32.SHEmptyRecycleBinW(None, drive + "\\", 0x1 | 0x2 | 0x4) == 0


def for_drives(categories, drives):
    """Păstrează doar folderele și Coșurile de pe discurile alese."""
    wanted = {d.upper() for d in drives}
    out = []
    for cat in categories:
        if cat.recycle_bin:
            if wanted:
                out.append(replace(cat, drives=tuple(sorted(wanted))))
            continue
        roots = [r for r in cat.roots if os.path.splitdrive(r.path)[0].upper() in wanted]
        if roots:
            out.append(replace(cat, roots=roots))
    return out


# ---------------------------------------------------------------- scanare

def _is_link(path):
    try:
        return bool(os.lstat(path).st_file_attributes & REPARSE)
    except OSError:
        return True


def _locked(root):
    return bool(root.lock) and os.path.lexists(root.lock)


def iter_root(root, min_age_days, cancelled=lambda: False):
    if not os.path.isdir(root.path) or _is_link(root.path) or _locked(root):
        return
    limit = time.time() - min_age_days * DAY
    stack = [root.path]
    while stack and not cancelled():
        try:
            with os.scandir(stack.pop()) as entries:
                for e in entries:
                    try:
                        st = e.stat(follow_symlinks=False)
                    except OSError:
                        continue
                    if st.st_file_attributes & REPARSE:
                        continue
                    if stat.S_ISDIR(st.st_mode):
                        if root.recursive:
                            stack.append(e.path)
                    elif (max(st.st_mtime, st.st_ctime) <= limit
                          and fnmatch.fnmatch(e.name.lower(), root.pattern.lower())):
                        yield JunkFile(e.path, st.st_size, root.path)
        except OSError:
            continue


def scan(categories, progress=lambda text: None, cancelled=lambda: False):
    results = []
    for cat in categories:
        if cancelled():
            break
        progress(cat.name)
        res = ScanResult(cat)
        if cat.recycle_bin:
            for drive in cat.drives:
                size, count = recycle_bin_info(drive)
                res.size += size
                res.count += count
        else:
            for root in cat.roots:
                res.files.extend(iter_root(root, cat.min_age_days, cancelled))
            res.size = sum(f.size for f in res.files)
            res.count = len(res.files)
        results.append(res)
    return results


# ---------------------------------------------------------------- ștergere

def running_processes():
    return {(p.info["name"] or "").lower() for p in psutil.process_iter(["name"])}


def _inside(real_dir, real_root):
    a, b = os.path.normcase(real_dir), os.path.normcase(real_root)
    return a == b or a.startswith(b.rstrip("\\") + "\\")


def delete_files(files, min_age_days, result, cancelled=lambda: False):
    limit = time.time() - min_age_days * DAY
    real = {}
    touched = {}

    def realpath(p):
        if p not in real:
            real[p] = os.path.realpath(p)
        return real[p]

    for f in files:
        if cancelled():
            return
        parent = os.path.dirname(f.path)
        try:
            st = os.lstat(f.path)
            safe = (not st.st_file_attributes & REPARSE
                    and not _is_link(f.root)
                    and _inside(realpath(parent), realpath(f.root))
                    and max(st.st_mtime, st.st_ctime) <= limit)
            if not safe:
                result.skipped += 1
                continue
            os.unlink(f.path)
        except OSError:  # în uz sau fără drepturi
            result.skipped += 1
            continue
        result.deleted += 1
        result.freed += st.st_size
        touched[parent] = f.root

    # se elimină doar folderele rămase goale după ștergerile de mai sus
    for folder, root in sorted(touched.items(), key=lambda x: -len(x[0])):
        while os.path.normcase(folder) != os.path.normcase(root) and len(folder) > len(root):
            try:
                os.rmdir(folder)  # reușește numai dacă folderul e gol
            except OSError:
                break
            folder = os.path.dirname(folder)


def clean(results, progress=lambda text: None, cancelled=lambda: False):
    out = CleanResult()
    running = running_processes()
    for res in results:
        if cancelled():
            break
        cat = res.category
        progress(cat.name)
        if any(p in running for p in cat.processes):
            out.notes.append(f"{cat.name} e deschis. Închide-l și scanează din nou.")
            continue
        if cat.recycle_bin:
            for drive in cat.drives:
                size, count = recycle_bin_info(drive)
                if count == 0:
                    continue
                if empty_recycle_bin(drive):
                    out.freed += size
                    out.deleted += count
                else:
                    out.notes.append(f"Coșul de pe {drive} nu a putut fi golit.")
            continue
        busy = {r.path for r in cat.roots if _locked(r)}  # pornit între scanare și curățare
        files = [f for f in res.files if f.root not in busy]
        out.skipped += len(res.files) - len(files)
        delete_files(files, cat.min_age_days, out, cancelled)
    return out
