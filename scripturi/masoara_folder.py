"""Arata ce ocupa loc in folderele date. Doar citeste.

Exemplu: python masoara_folder.py "%USERPROFILE%\\.cache" "%APPDATA%\\Cursor"
"""
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from core.system import folder_size, human

if len(sys.argv) < 2:
    raise SystemExit(__doc__)
with ThreadPoolExecutor(8) as pool:
    for base in map(os.path.expandvars, sys.argv[1:]):
        if not os.path.isdir(base):
            print("Lipseste:", base)
            continue
        entries = [e for e in os.scandir(base) if not (e.is_symlink() or e.is_junction())]
        sizes = pool.map(lambda e: folder_size(e.path) if e.is_dir() else e.stat().st_size, entries)
        print("==", base)
        for n, e in sorted(zip(sizes, entries), key=lambda x: -x[0])[:15]:
            print(f"{human(n):>10}  {time.strftime('%Y-%m-%d', time.localtime(e.stat().st_mtime))}  {e.name}")
