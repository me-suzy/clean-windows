"""Resturile programelor care nu mai există: folderele lor și intrările de pornire.

Un folder e propus doar dacă poartă exact numele programului sau al producătorului
și nu e folosit de nimic instalat, pornit sau înregistrat ca serviciu. Totul merge în Coș.
"""
import ctypes
import json
import os
import re
import subprocess
import sys
from ctypes import wintypes
from pathlib import Path

import psutil

from core import system
from core.files import trash_path
from core.junk import _subdirs, is_admin

# foldere comune sau producători mari: numele lor nu spune nimic despre un singur program
PROTECTED = {"microsoft", "windows", "windowsapps", "google", "adobe", "intel", "nvidia", "nvidiacorporation",
             "amd", "apple", "mozilla", "oracle", "java", "temp", "programs", "packages", "packagecache",
             "commonfiles", "programfiles", "programfilesx86", "programdata", "startmenu", "desktop",
             "documents", "downloads", "users", "public", "claude"}
GENERIC = {"client", "server", "service", "update", "updater", "helper", "launcher", "program", "application",
           "install", "setup", "tools", "common", "system", "cache", "local", "roaming", "agent", "daemon",
           "start", "startup", "tray", "resources", "release", "python", "pythonw", "wscript", "cscript"}


def _norm(name):
    return re.sub(r"[\W_]+", "", name).lower()


def _bases():
    env = [os.environ.get(v) for v in ("ProgramFiles", "ProgramFiles(x86)", "ProgramData", "LOCALAPPDATA", "APPDATA")]
    pf, pf86, pdata, local, roaming = env
    out = [os.path.join(p, "Common Files") for p in (pf, pf86) if p]
    out += [os.path.join(local, "Programs"), local, local + "Low", roaming, pdata, pf, pf86]
    return [p for p in dict.fromkeys(out) if p and os.path.isdir(p)]


def names_of(exe):
    """(producător, {nume de program}) din calea unui program instalat; gol dacă nu e sigur."""
    path = os.path.normcase(exe)
    base = next((b for b in _bases() if path.startswith(os.path.normcase(b) + "\\")), None)
    if base:
        rel = Path(exe).parts[len(Path(base).parts):]
    elif re.match(r"[a-z]:\\program files( \(x86\))?\\", path):
        rel = Path(exe).parts[2:]
    else:
        return None, set()
    folders = [_norm(p) for p in rel[:-1]]
    if not folders or folders[0] in PROTECTED:
        return None, set()
    vendor = folders[0] if len(folders) > 1 and len(folders[0]) >= 4 else None
    products = (folders[1:] if vendor else folders) + [_norm(os.path.splitext(rel[-1])[0])]
    return vendor, {p for p in products if len(p) >= 5 and re.search(r"[a-z]{3}", p)
                    and p not in PROTECTED | GENERIC}


def _in_use(apps):
    """Căile folosite de aplicații instalate, programe pornite, servicii și intrări valide."""
    paths = [f for a in apps for f in (system.app_folder(a), system.app_location(a)) if f]
    paths += [system.startup_target(i) for i in system.list_startup() if not system.startup_orphan(i)]
    paths += [p.info["exe"] for p in psutil.process_iter(["exe"]) if p.info["exe"]]
    for s in psutil.win_service_iter():
        try:
            exe = system.split_command(s.binpath())[0]
        except (psutil.Error, OSError):
            continue
        if os.path.exists(exe):
            paths.append(exe)
    return {os.path.normcase(p) for p in paths}


def find(exes):
    """Folderele rămase de la programele date (căi de executabile dispărute)."""
    apps = system.list_apps()
    used = _in_use(apps)
    labels = [_norm(a.name) + "|" + _norm(a.publisher) for a in apps]
    out = {}

    def busy(folder):
        f = os.path.normcase(folder)
        return any(u == f or u.startswith(f + "\\") or f.startswith(u + "\\") for u in used)

    def add(folder):
        if not busy(folder):
            out[os.path.normcase(folder)] = str(folder)

    for exe in exes:
        vendor, products = names_of(exe)
        products = {p for p in products if not any(p in text for text in labels)}
        vendor_free = vendor and not any(vendor in text for text in labels) and not any(
            vendor in map(_norm, Path(u).parts) for u in used)
        for base in _bases():
            for d in _subdirs(base):
                name = _norm(d.name)
                if name in PROTECTED:
                    continue
                words = {w.lower() for w in re.findall(r"\w+", d.name)}
                if (vendor_free and name == vendor) or name in products:
                    add(d)
                elif vendor and (name == vendor or vendor in words):
                    for sub in _subdirs(d):
                        if _norm(sub.name) in products:
                            add(sub)
    # un folder aflat deja în altul din listă nu se repetă
    return sorted(p for k, p in out.items() if not any(k.startswith(o + "\\") for o in out))


def find_for(items):
    return find([system.startup_target(i) for i in items])


# ---------------------------------------------------------------- ștergere

class _ExecInfo(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("fMask", ctypes.c_ulong), ("hwnd", wintypes.HWND),
                ("lpVerb", wintypes.LPCWSTR), ("lpFile", wintypes.LPCWSTR), ("lpParameters", wintypes.LPCWSTR),
                ("lpDirectory", wintypes.LPCWSTR), ("nShow", ctypes.c_int), ("hInstApp", wintypes.HINSTANCE),
                ("lpIDList", ctypes.c_void_p), ("lpClass", wintypes.LPCWSTR), ("hkeyClass", wintypes.HKEY),
                ("dwHotKey", wintypes.DWORD), ("hIcon", wintypes.HANDLE), ("hProcess", wintypes.HANDLE)]


def run_elevated(request, verb="runas"):
    """Pornește main.py --purge ca administrator și așteaptă. False dacă permisiunea e refuzată."""
    args = ["--purge", json.dumps(request)]
    exe = sys.executable
    if not getattr(sys, "frozen", False):
        args.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "main.py"))
        pythonw = os.path.join(os.path.dirname(exe), "pythonw.exe")
        exe = pythonw if os.path.exists(pythonw) else exe
    info = _ExecInfo(fMask=0x40 | 0x100, lpVerb=verb, lpFile=exe,  # păstrează procesul, fără asincron
                     lpParameters=subprocess.list2cmdline(args), nShow=0)
    info.cbSize = ctypes.sizeof(info)
    ctypes.windll.ole32.CoInitializeEx(None, 2)
    if not ctypes.windll.shell32.ShellExecuteExW(ctypes.byref(info)):
        return False
    if info.hProcess:
        handle = wintypes.HANDLE(info.hProcess)
        ctypes.windll.kernel32.WaitForSingleObject(handle, 300_000)
        ctypes.windll.kernel32.CloseHandle(handle)
    return True


def apply_request(text):
    """Partea cu drepturi de administrator: acceptă doar intrări moarte și resturile lor."""
    try:
        request = json.loads(text)
        entries = {(sub, name) for sub, name in request["entries"]}
        folders = {os.path.normcase(f) for f in request["folders"]}
    except (ValueError, KeyError, TypeError):
        return 2
    dead = [i for i in system.list_startup() if system.startup_orphan(i)]
    for folder in find_for(dead):
        if os.path.normcase(folder) in folders:
            trash_path(folder)
    for item in dead:
        if item.needs_admin and (item.approved_key.rsplit("\\", 1)[1], item.name) in entries:
            try:
                system.remove_startup(item, system.BACKUPS)
            except OSError:
                pass  # cel care a cerut verifică rezultatul
    return 0


def _system_place(folder):
    places = [os.environ.get(v) for v in ("ProgramFiles", "ProgramFiles(x86)", "ProgramData")]
    return any(p and os.path.normcase(folder).startswith(os.path.normcase(p) + "\\") for p in places)


def purge(items, folders):
    """Mută folderele în Coș și scoate intrările. Întoarce (intrări rămase, foldere rămase, refuzat)."""
    admin = is_admin()
    for f in folders:
        if admin or not _system_place(f):
            trash_path(f)
    left = [f for f in folders if os.path.isdir(f)]
    machine = [i for i in items if i.needs_admin and not admin]
    refused = False
    if left or machine:
        # întâi partea de administrator, care recunoaște resturile după intrările încă existente
        refused = not run_elevated({"entries": [[i.approved_key.rsplit("\\", 1)[1], i.name] for i in machine],
                                    "folders": left})
    for i in items:
        if i not in machine:
            try:
                system.remove_startup(i, system.BACKUPS)
            except OSError:
                pass
    return ([i for i in items if system.startup_exists(i)], [f for f in folders if os.path.isdir(f)], refused)
