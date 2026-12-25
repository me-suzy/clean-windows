"""Afiseaza ce ar gasi aplicatia, fara sa stearga nimic.

Exemplu: python raport_scanare.py C: D:
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from core import junk
from core.system import human

sys.stdout.reconfigure(encoding="utf-8")
drives = [a.rstrip("\\").upper() for a in sys.argv[1:]]
if not drives:
    raise SystemExit("Scrie discurile, de exemplu: python raport_scanare.py C: D:")

total = chosen = 0
for r in junk.scan([c for c in junk.for_drives(junk.build_categories(), drives) if not c.needs_admin]):
    total += r.size
    chosen += r.size if r.category.selected else 0
    print(f"{'[x]' if r.category.selected else '[ ]'} {human(r.size):>10} {r.count:>7}  "
          f"{r.category.group} / {r.category.name}")
print(f"Total {human(total)}, bifat implicit {human(chosen)}")
