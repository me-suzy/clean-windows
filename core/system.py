"""Programe la pornire, aplicații instalate, starea sistemului."""
import ctypes
import os
import re
import shutil
import struct
import subprocess
import sys
import time
import winreg
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

import psutil

from core.files import trash_path

HKCU, HKLM = winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE
W64, W32 = winreg.KEY_WOW64_64KEY, winreg.KEY_WOW64_32KEY
RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"
APPROVED = r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved"
BACKUPS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "copii_pornire")
UNINSTALL = r"Software\Microsoft\Windows\CurrentVersion\Uninstall"


# ---------------------------------------------------------------- pornire automată

@dataclass
class StartupItem:
    name: str
    command: str
    source: str
    hive: int
    approved_key: str
    enabled: bool = True
    view: int = W64
    kind: int = 0  # tipul valorii din registru; 0 = fișier din folderul Startup

    @property
    def needs_admin(self):
        return self.hive == HKLM


def _is_enabled(hive, key, name):
    try:
        with winreg.OpenKey(hive, key, 0, winreg.KEY_READ | W64) as k:
            data, _ = winreg.QueryValueEx(k, name)
            return not (data and data[0] & 1)
    except OSError:
        return True


def list_startup():
    items = []
    for hive, view, sub, label in ((HKCU, W64, "Run", "Utilizator"),
                                   (HKLM, W64, "Run", "Toți utilizatorii"),
                                   (HKLM, W32, "Run32", "Toți utilizatorii (32 biți)")):
        try:
            with winreg.OpenKey(hive, RUN, 0, winreg.KEY_READ | view) as k:
                for i in range(winreg.QueryInfoKey(k)[1]):
                    name, value, kind = winreg.EnumValue(k, i)
                    if name:
                        items.append(StartupItem(name, str(value), label, hive, f"{APPROVED}\\{sub}",
                                                 view=view, kind=kind))
        except OSError:
            pass
    tail = r"Microsoft\Windows\Start Menu\Programs\Startup"
    for hive, env, label in ((HKCU, "APPDATA", "Folder Startup"),
                             (HKLM, "ProgramData", "Folder Startup comun")):
        folder = os.path.join(os.environ.get(env, ""), tail)
        if os.path.isdir(folder):
            for name in os.listdir(folder):
                if name.lower() != "desktop.ini":
                    items.append(StartupItem(name, os.path.join(folder, name), label, hive,
                                             f"{APPROVED}\\StartupFolder"))
    for it in items:
        it.enabled = _is_enabled(it.hive, it.approved_key, it.name)
    return sorted(items, key=lambda i: i.name.lower())


def set_startup(item, enabled):
    """Același mecanism ca Task Manager: intrarea rămâne și poate fi reactivată oricând."""
    filetime = 0 if enabled else int((time.time() + 11644473600) * 10_000_000)
    data = struct.pack("<IQ", 2 if enabled else 3, filetime)
    with winreg.CreateKeyEx(item.hive, item.approved_key, 0, winreg.KEY_SET_VALUE | W64) as k:
        winreg.SetValueEx(k, item.name, 0, winreg.REG_BINARY, data)
    item.enabled = enabled


def request_startup(item, action):
    """Cere permisiunea Windows doar pentru această schimbare. False dacă e refuzată.

    action: True (activează), False (dezactivează) sau "remove" (scoate din listă)."""
    action = {True: "on", False: "off"}.get(action, action)
    main = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "main.py")
    args = ["--startup", action, item.approved_key.rsplit("\\", 1)[1], item.name]
    pythonw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    exe = pythonw if os.path.exists(pythonw) else sys.executable
    if not getattr(sys, "frozen", False):
        args.insert(0, main)
    return _shell_execute("runas", exe, subprocess.list2cmdline(args))


def apply_startup_request(args):
    """Partea rulată cu drepturi de administrator; acceptă doar intrări existente."""
    if len(args) != 3 or args[0] not in ("on", "off", "remove"):
        return 2
    for item in list_startup():
        if item.hive == HKLM and item.name == args[2] and item.approved_key == f"{APPROVED}\\{args[1]}":
            try:
                if args[0] == "remove":
                    remove_startup(item, BACKUPS)
                else:
                    set_startup(item, args[0] == "on")
                return 0
            except OSError:
                return 1
    return 1


def startup_exists(item):
    return any((i.name, i.approved_key, i.hive) == (item.name, item.approved_key, item.hive)
               for i in list_startup())


def startup_enabled(item):
    return _is_enabled(item.hive, item.approved_key, item.name)


def startup_target(item):
    """Fișierul pornit de intrare; pentru scurtături, ținta lor."""
    if item.kind:
        exe = split_command(item.command)[0]
        return exe if os.path.isabs(exe) else shutil.which(exe) or exe
    if item.command.lower().endswith(".lnk"):
        from PyQt5.QtCore import QFileInfo
        return os.path.normpath(QFileInfo(item.command).symLinkTarget() or item.command)
    return item.command


def startup_orphan(item):
    """True doar când e sigur că programul pornit de intrare nu mai există pe disc."""
    exe = os.path.normcase(startup_target(item))
    drive, ext = os.path.splitdrive(exe)[0], os.path.splitext(exe)[1]
    if not ext or not os.path.isabs(exe) or not re.fullmatch(r"[a-z]:", drive):
        return False
    if not os.path.isdir(drive + "\\"):  # disc deconectat: nu știm
        return False
    windir = os.path.normcase(os.environ.get("SystemRoot", r"C:\Windows")) + "\\"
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
            and a.same(app)]


def _reg_backup(item, folder):
    """Salvează intrarea ca fișier .reg; dublu clic pe el o pune la loc."""
    os.makedirs(folder, exist_ok=True)
    root = "HKEY_CURRENT_USER" if item.hive == HKCU else "HKEY_LOCAL_MACHINE"
    key = RUN.replace("Software", r"Software\WOW6432Node", 1) if item.view == W32 else RUN
    name = item.name.replace("\\", "\\\\").replace('"', '\\"')
    data = ",".join(f"{b:02x}" for b in (item.command + "\0").encode("utf-16-le"))
    safe = re.sub(r"[^\w.-]+", "_", item.name)[:60]
    path = os.path.join(folder, f"{time.strftime('%Y%m%d-%H%M%S')}-{safe}.reg")
    with open(path, "w", encoding="utf-16", newline="\r\n") as f:
        f.write(f'Windows Registry Editor Version 5.00\n\n[{root}\\{key}]\n"{name}"=hex({item.kind:x}):{data}\n')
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

@dataclass
class App:
    name: str
    version: str
    publisher: str
    size: int
    installed: str
    uninstall: str
    location: str = ""
    icon: str = ""
    hive: int = 0
    view: int = 0
    key: str = ""  # numele cheii din registru

    def same(self, other):
        return (self.name, self.version, self.uninstall) == (other.name, other.version, other.uninstall)


def list_apps():
    apps = {}
    for hive, view in ((HKLM, W64), (HKLM, W32), (HKCU, W64)):
        try:
            root = winreg.OpenKey(hive, UNINSTALL, 0, winreg.KEY_READ | view)
        except OSError:
            continue
        with root:
            for i in range(winreg.QueryInfoKey(root)[0]):
                try:
                    key = winreg.EnumKey(root, i)
                    with winreg.OpenKey(root, key) as k:
                        v = {n.lower(): d for n, d, _ in
                             (winreg.EnumValue(k, x) for x in range(winreg.QueryInfoKey(k)[1]))}
                except OSError:
                    continue
                name, cmd = v.get("displayname"), v.get("uninstallstring")
                if not name or not cmd or v.get("systemcomponent") == 1 or v.get("parentkeyname"):
                    continue
                size = v.get("estimatedsize")
                raw = str(v.get("installdate") or "")
                date = f"{raw[:4]}-{raw[4:6]}-{raw[6:]}" if re.fullmatch(r"\d{8}", raw) else ""
                app = App(str(name).strip(), str(v.get("displayversion") or ""),
                          str(v.get("publisher") or ""),
                          size * 1024 if isinstance(size, int) else 0, date, str(cmd),
                          str(v.get("installlocation") or ""), str(v.get("displayicon") or ""),
                          hive, view, key)
                apps.setdefault((app.name, app.version), app)
    return sorted(apps.values(), key=lambda a: a.name.lower())


def split_command(cmd):
    """Desparte comanda de dezinstalare în (executabil, argumente)."""
    cmd = os.path.expandvars(cmd.strip())
    if m := re.match(r'"([^"]+)"\s*(.*)', cmd, re.S):
        exe, args = m.groups()
    elif m := re.match(r"(.+?\.(?:exe|cmd|bat))(?:\s+(.*))?$", cmd, re.I | re.S):
        exe, args = m.group(1), m.group(2) or ""
    else:
        exe, _, args = cmd.partition(" ")
    if os.path.basename(exe).lower() in ("msiexec.exe", "msiexec"):
        args = re.sub(r"/I\s*(?=\{)", "/X", args, flags=re.I)  # /I ar repara, nu ar dezinstala
    return exe, args


def _specific_folder(path, climb=True):
    """Folderul normalizat, sau None dacă e gol, inexistent ori comun mai multor programe."""
    path = os.path.expandvars(path.strip().strip('"'))
    if not os.path.isabs(path) or not os.path.isdir(path):
        return None
    path = os.path.normcase(os.path.realpath(path))
    if climb and re.match(r"(un|_?)inst|setup", os.path.basename(path)):
        path = os.path.dirname(path)
    env = {os.path.normcase(os.environ[v]) for v in
           ("ProgramFiles", "ProgramFiles(x86)", "ProgramData", "LOCALAPPDATA", "APPDATA",
            "USERPROFILE", "SystemRoot") if v in os.environ}
    shared = env | {os.path.join(e, "common files") for e in env} | {os.path.join(e, "programs") for e in env}
    windir = os.path.normcase(os.environ.get("SystemRoot", r"C:\Windows"))
    # un folder comun sau unul care conține foldere comune ar da o mărime falsă
    if os.path.dirname(path) == path or any(s == path or s.startswith(path + "\\") for s in shared):
        return None
    if path.startswith(windir + "\\") or re.search(
            r"\\(package cache|installshield installation information)(\\|$)"
            r"|\\common files(\\[^\\]+)?$", path):  # Common Files\\Producător e comun mai multor programe
        return None
    return path


def app_folder(app, climb=True):
    if folder := _specific_folder(app.location, climb):
        return folder
    if "app-id" in app.uninstall:  # aplicație web Chrome/Edge: folderul e al browserului
        return None
    for exe in (re.sub(r",-?\d+$", "", app.icon.strip()).strip('"'), split_command(app.uninstall)[0]):
        if os.path.isabs(exe) and (folder := _specific_folder(os.path.dirname(exe), climb)):
            return folder
    return None


def app_location(app):
    """Folderul de arătat utilizatorului; spre deosebire de app_folder, poate fi comun (Office)."""
    if folder := app_folder(app):
        return os.path.realpath(folder)
    windir = os.path.normcase(os.environ.get("SystemRoot", r"C:\Windows")) + "\\"
    icon = re.sub(r",-?\d+$", "", app.icon.strip()).strip('"')
    for path in (app.location.strip().strip('"'), os.path.dirname(icon),
                 os.path.dirname(split_command(app.uninstall)[0])):
        path = os.path.expandvars(path)
        if (os.path.isabs(path) and os.path.isdir(path)
                and not (os.path.normcase(path) + "\\").startswith(windir)):
            return os.path.realpath(path)
    return None


def find_app(item, apps):
    """Aplicația instalată căreia îi aparține intrarea de pornire, sau None."""
    target = os.path.normcase(os.path.realpath(startup_target(item)))
    folders = [(f, a) for a in apps if (f := app_folder(a))]
    folder = max((f for f, _ in folders if target.startswith(f + "\\")), key=len, default=None)
    if not folder:
        return None
    # aplicațiile din același folder sau dintr-un subfolder al lui (OneDrive și Photos, de exemplu)
    related = [a for f, a in folders if (f + "\\").startswith(folder + "\\")]
    if len(related) > 1:
        stem = re.sub(r"\W", "", os.path.splitext(os.path.basename(target))[0]).lower()
        related = [a for a in related if len(stem) >= 4 and stem in re.sub(r"\W", "", a.name).lower()]
    return related[0] if len(related) == 1 else None  # neclar: nu ghicim


def is_installed(app):
    return any(a.same(app) for a in list_apps())


def uninstaller_gone(app):
    """Dezinstalatorul lipsește sigur de pe disc; un disc neconectat sau un acces refuzat nu contează."""
    exe = split_command(app.uninstall)[0]
    drive = os.path.splitdrive(exe)[0]
    if not re.match(r"[A-Za-z]:$", drive) or not exe.lower().endswith((".exe", ".cmd", ".bat")):
        return False
    if not os.path.isdir(drive + "\\"):
        return False
    try:
        os.stat(exe)
    except OSError as e:
        return e.winerror in (2, 3)  # fișier sau cale inexistentă
    return False


def remove_app(app, backup_folder):
    """Scoate din Windows linia unui program al cărui dezinstalator nu mai există, cu o copie .reg."""
    if not app.key or "\\" in app.key or not uninstaller_gone(app):
        raise PermissionError(13, "linia nu poate fi scoasă")
    os.makedirs(backup_folder, exist_ok=True)
    safe = re.sub(r"[^\w.-]+", "_", app.name)[:60]
    backup = os.path.join(backup_folder, f"{time.strftime('%Y%m%d-%H%M%S')}-aplicatie-{safe}.reg")
    key = ("HKCU" if app.hive == HKCU else "HKLM") + "\\" + UNINSTALL + "\\" + app.key
    view = "/reg:32" if app.view == W32 else "/reg:64"
    reg = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "reg.exe")
    for args in (["export", key, backup, "/y", view], ["delete", key, "/f", view]):
        if subprocess.run([reg, *args], capture_output=True, creationflags=0x08000000).returncode:
            raise PermissionError(13, "acces refuzat")


def leftover_folder(app):
    """Folderul rămas după dezinstalare, doar dacă niciun alt program nu îl folosește."""
    folder = app_folder(app, climb=False)
    if not folder:
        return None
    for other in list_apps():
        if other.same(app):
            continue
        for f in (app_folder(other), app_folder(other, climb=False)):
            if f and (f + "\\").startswith(folder + "\\"):
                return None
    return folder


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


def _shell_execute(verb, exe, args):
    fn = ctypes.windll.shell32.ShellExecuteW
    fn.restype = ctypes.c_ssize_t
    return fn(None, verb, exe, args, None, 1) > 32


def restart_as_admin():
    script = os.path.abspath(sys.argv[0])
    args = "" if getattr(sys, "frozen", False) else f'"{script}"'
    return _shell_execute("runas", sys.executable, args)


# ---------------------------------------------------------------- stare sistem

def drives():
    out = []
    for p in psutil.disk_partitions(all=False):
        if "fixed" not in p.opts:
            continue
        try:
            u = psutil.disk_usage(p.mountpoint)
            out.append((p.device.rstrip("\\"), u.used, u.total, u.free))
        except OSError:
            pass
    return out


def human(n):
    n = float(n)
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024:
            return f"{n:.0f} {unit}" if unit in ("B", "KB") else f"{n:.1f} {unit}".replace(".", ",")
        n /= 1024
    return f"{n:.2f} TB".replace(".", ",")
