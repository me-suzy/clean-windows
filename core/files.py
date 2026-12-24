"""Fișiere mari și duplicate. Ștergerea se face mereu prin Coșul de reciclare."""
import ctypes
import hashlib
import heapq
import os
import stat
from collections import defaultdict
from ctypes import wintypes
from dataclasses import dataclass

SKIP_DIRS = {"windows", "program files", "program files (x86)", "programdata", "appdata",
             "$recycle.bin", "system volume information", "recovery", "windowsapps",
             ".git", "node_modules", "$windows.~bt", "$windows.~ws"}
# fișiere aflate doar în cloud (OneDrive): citirea lor le-ar descărca
CLOUD = 0x00001000 | 0x00040000 | 0x00400000
HIDDEN_SYSTEM = stat.FILE_ATTRIBUTE_SYSTEM


@dataclass
class UserFile:
    path: str
    size: int
    mtime: float


def walk(folders, min_size, cancelled=lambda: False, progress=lambda text: None):
    stack = list(folders)
    while stack and not cancelled():
        current = stack.pop()
        progress(current)
        try:
            with os.scandir(current) as entries:
                for e in entries:
                    try:
                        if e.is_symlink() or e.is_junction():
                            continue
                        if e.is_dir(follow_symlinks=False):
                            if e.name.lower() not in SKIP_DIRS:
                                stack.append(e.path)
                            continue
                        st = e.stat(follow_symlinks=False)
                    except OSError:
                        continue
                    if st.st_file_attributes & (CLOUD | HIDDEN_SYSTEM):
                        continue
                    if st.st_size >= min_size:
                        yield UserFile(e.path, st.st_size, st.st_mtime)
        except OSError:
            continue


def find_large(folders, min_size, limit=500, progress=lambda t: None, cancelled=lambda: False):
    return heapq.nlargest(limit, walk(folders, min_size, cancelled, progress), key=lambda f: f.size)


def _digest(path, first_only, cancelled=lambda: False):
    h = hashlib.blake2b(digest_size=32)
    with open(path, "rb") as fh:
        if first_only:
            h.update(fh.read(65536))
        else:
            while chunk := fh.read(1 << 20):
                if cancelled():
                    return None
                h.update(chunk)
    return h.digest()


def _split(files, key):
    groups = defaultdict(list)
    for f in files:
        try:
            k = key(f)
        except OSError:
            continue
        if k is not None:
            groups[k].append(f)
    return [g for g in groups.values() if len(g) > 1]


def find_duplicates(folders, min_size=1 << 20, progress=lambda t: None, cancelled=lambda: False):
    """Compară dimensiunea, apoi primii 64 KB, apoi tot conținutul."""
    out = []
    for same_size in _split(walk(folders, max(1, min_size), cancelled, progress), lambda f: f.size):
        # hardlink-urile sunt același fișier pe disc, nu duplicate
        unique = {}
        for f in same_size:
            try:
                st = os.stat(f.path)
                unique.setdefault((st.st_dev, st.st_ino), f)
            except OSError:
                pass
        for same_head in _split(unique.values(), lambda f: _digest(f.path, True)):
            if cancelled():
                return []
            progress(same_head[0].path)
            for group in _split(same_head, lambda f: _digest(f.path, False, cancelled)):
                out.append(sorted(group, key=lambda f: f.mtime))
    if cancelled():
        return []
    return sorted(out, key=lambda g: -g[0].size * (len(g) - 1))


def unchanged(f):
    try:
        st = os.stat(f.path)
        return st.st_size == f.size and st.st_mtime == f.mtime
    except OSError:
        return False


def safe_duplicates(groups, chosen):
    """Întoarce fișierele care pot fi șterse: în fiecare grup rămâne o copie neschimbată."""
    out = []
    for group in groups:
        remove = [f for f in group if f.path in chosen and unchanged(f)]
        if any(f.path not in chosen and unchanged(f) for f in group):
            out.extend(remove)
    return out


class _FileOp(ctypes.Structure):
    _fields_ = [("hwnd", wintypes.HWND), ("wFunc", wintypes.UINT),
                ("pFrom", ctypes.c_void_p), ("pTo", ctypes.c_void_p),
                ("fFlags", ctypes.c_ushort), ("fAnyOperationsAborted", wintypes.BOOL),
                ("hNameMappings", ctypes.c_void_p), ("lpszProgressTitle", wintypes.LPCWSTR)]


def trash_path(path):
    """Mută un fișier sau folder în Coș; cel care apelează verifică dacă a dispărut."""
    buf = ctypes.create_unicode_buffer(os.path.abspath(path) + "\0")
    # ALLOWUNDO | NOCONFIRMATION | SILENT | NOERRORUI | WANTNUKEWARNING:
    # Windows întreabă dacă nu încape în Coș și ar fi șters definitiv
    op = _FileOp(None, 3, ctypes.addressof(buf), None,
                 0x40 | 0x10 | 0x4 | 0x400 | 0x4000, False, None, None)
    ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op))


def move_to_trash(files):
    """Mută în Coș. Întoarce (octeți, fișiere mutate, fișiere rămase)."""
    freed = moved = failed = 0
    for f in files:
        if unchanged(f):
            trash_path(f.path)
        if unchanged(f) or os.path.exists(f.path):
            failed += 1
        else:
            moved += 1
            freed += f.size
    return freed, moved, failed
