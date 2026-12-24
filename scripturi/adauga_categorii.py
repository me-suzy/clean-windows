"""ARHIVA: a adaugat categoriile Claude, Codex, Cursor, Electron etc. Deja aplicat."""
from pathlib import Path

ROOT = Path(__file__).parent.parent
p = ROOT / "core/junk.py"
s = p.read_text(encoding="utf-8")
if "_electron_apps" in s:
    raise SystemExit("Deja aplicat.")

a = s.index("def _chromium_roots(")
b = s.index("def build_categories():")
s = s[:a] + '''# Cache Chromium. Cookie-urile, istoricul, parolele, Local Storage și IndexedDB nu sunt atinse.
CHROMIUM_CACHES = ("Cache", "Code Cache", "GPUCache", "ShaderCache", "GrShaderCache",
                   "GraphiteDawnCache", "DawnCache", "DawnGraphiteCache", "DawnWebGPUCache",
                   "Media Cache", "component_crx_cache", "extensions_crx_cache",
                   "Service Worker\\\\ScriptCache", "Crashpad\\\\reports", "Crashpad\\\\attachments")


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


def _all_but_newest(folders):
    return sorted(folders, key=lambda p: p.stat().st_mtime)[:-1]


def _app_categories(local, roaming, home):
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
        Category("claude_old", ai, "Claude Code, versiuni vechi", "Cea mai nouă versiune rămâne",
                 existing(*_all_but_newest(_subdirs(j(claude, "claude-code"))),
                          *_all_but_newest(_subdirs(j(claude, "claude-code-vm")))),
                 processes=("claude.exe",)),
        Category("claude_vm", ai, "Claude, componenta pentru mașina virtuală",
                 "Neactualizată de peste 30 de zile; se poate descărca din nou",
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
                 "Instalatoare păstrate după actualizare", existing(*updaters), min_age_days=7),
        Category("onedrive", "Alte programe", "Jurnale OneDrive", "Mai vechi de 7 zile",
                 [Root(onedrive, pat) for pat in ("*.loggz", "*.etlgz", "*.odlgz", "*.odl")]
                 if os.path.isdir(onedrive) else [], min_age_days=7),
    ]
    for d in _electron_apps(roaming, {"claude", "cursor"}):
        cats.append(Category("electron:" + d.name.lower(), "Alte programe", d.name,
                             "Doar cache; datele aplicației rămân", _chromium_roots(d),
                             min_age_days=0, processes=(d.name.lower() + ".exe",)))
    return [c for c in cats if c.roots]


''' + s[b:]


def sub(old, new):
    global s
    assert s.count(old) == 1, old
    s = s.replace(old, new)


sub('''Root(j(local, "NVIDIA", "DXCache"))],''',
    '''Root(j(local, "NVIDIA", "DXCache")),
                  Root(j(local + "Low", "Intel", "ShaderCache"))],''')
sub('"Shadere DirectX și NVIDIA; jocurile le refac la pornire"', '"Shadere; jocurile le refac la pornire"')
sub('_chromium_roots(j(local, "Google", "Chrome", "User Data")), "chrome.exe"',
    '_chromium_roots(j(local, "Google", "Chrome", "User Data"))\n'
    '         + _chromium_roots(j(local, "Google", "Chrome", "User")), "chrome.exe"')
sub('    dev = [("pip"', '''    home = os.path.expanduser("~")
    cats += _app_categories(local, roaming, home)

    dev = [("pip"''')
sub('''j(local, "npm-cache", "_cacache"))]''', '''j(local, "npm-cache", "_cacache")),
           ("nuget", "Cache NuGet", j(local, "NuGet", "v3-cache")),
           ("electron", "Cache Electron", j(local, "electron", "Cache")),
           ("selenium", "Drivere Selenium", j(home, ".cache", "selenium")),
           ("wdm", "Drivere webdriver-manager", j(home, ".wdm"))]''')
sub('"Pachetele se descarcă din nou la nevoie"', '"Se descarcă din nou la nevoie"')
p.write_text(s, encoding="utf-8", newline="\n")
print("Aplicat.")
