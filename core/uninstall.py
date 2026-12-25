"""Pornește un dezinstalator și urmărește procesele lui până se termină."""
import ctypes
import os
from ctypes import wintypes

from core import system
from core.leftovers import _ExecInfo

# pot rămâne deschise mult după dezinstalare (pagina „de ce ai plecat?”)
IGNORED = {"conhost.exe", "chrome.exe", "msedge.exe", "firefox.exe", "opera.exe", "brave.exe", "iexplore.exe",
           "explorer.exe"}
REFUSED = 1223  # ERROR_CANCELLED: permisiunea Windows a fost refuzată


class _Entry(ctypes.Structure):
    _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD), ("pid", wintypes.DWORD),
                ("heap", ctypes.c_size_t), ("module", wintypes.DWORD), ("threads", wintypes.DWORD),
                ("ppid", wintypes.DWORD), ("pri", wintypes.LONG), ("flags", wintypes.DWORD),
                ("exe", wintypes.WCHAR * 260)]


def processes():
    """{pid: (pid părinte, nume)}; părintele apare și dacă s-a închis între timp."""
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    snap = wintypes.HANDLE(k.CreateToolhelp32Snapshot(2, 0))
    entry, out = _Entry(), {}
    entry.dwSize = ctypes.sizeof(entry)
    ok = k.Process32FirstW(snap, ctypes.byref(entry))
    while ok:
        out[entry.pid] = (entry.ppid, entry.exe.lower())
        ok = k.Process32NextW(snap, ctypes.byref(entry))
    k.CloseHandle(snap)
    return out


class Tracker:
    """Dezinstalatoarele se copiază des în Temp și continuă de acolo, deci urmărim și copiii."""

    def __init__(self, pid=None):
        self.known = {}
        if pid:
            self.known[pid] = processes().get(pid, (0, ""))[1]

    def running(self):
        now, grew = processes(), True
        while grew:
            new = {p: name for p, (parent, name) in now.items()
                   if parent in self.known and p not in self.known and name not in IGNORED}
            self.known.update(new)
            grew = bool(new)
        return any(p in now and now[p][1] == name for p, name in self.known.items())


def start(app):
    """Întoarce (Tracker, 0) sau (None, codul erorii Windows)."""
    exe, args = system.split_command(app.uninstall)
    folder = os.path.dirname(exe) if os.path.isabs(exe) else None
    info = _ExecInfo(fMask=0x40 | 0x100 | 0x400, lpVerb=None, lpFile=exe, lpParameters=args,
                     lpDirectory=folder, nShow=1)
    info.cbSize = ctypes.sizeof(info)
    if not ctypes.WinDLL("shell32", use_last_error=True).ShellExecuteExW(ctypes.byref(info)):
        return None, ctypes.get_last_error() or 1
    if not info.hProcess:
        return Tracker(), 0
    k, handle = ctypes.windll.kernel32, wintypes.HANDLE(info.hProcess)
    tracker = Tracker(k.GetProcessId(handle))
    k.CloseHandle(handle)
    return tracker, 0
