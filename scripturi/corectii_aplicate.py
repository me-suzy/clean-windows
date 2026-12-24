"""ARHIVA: corectiile mici facute direct in cod, deja aplicate. Ruleaza dupa adauga_*.py."""
from pathlib import Path

ROOT = Path(__file__).parent.parent
FIXES = [
    ("core/junk.py", '"Claude, componenta pentru mașina virtuală"', '"Claude, mașina virtuală"'),
    ("core/junk.py", '"Claude Code, versiuni vechi"', '"Claude Code vechi"'),
    ("core/junk.py", '"Neactualizată de peste 30 de zile; se poate descărca din nou"',
     '"Veche de peste 30 de zile; ar trebui să se descarce din nou"'),
    ("ui/window.py", '''f"Găsite pe {', '.join(drives)}: {human(sum(r.size for r in results))}."''',
     '''f"Găsite {human(sum(r.size for r in results))} pe {', '.join(drives)}"'''),
    ("ui/window.py", '"Pentru dezinstalare, selectează programul sau dă click dreapta pe el."',
     '"Click dreapta pentru dezinstalare."'),
    # OneDrive era confundat cu Photos: au folder comun
    ("core/system.py", '''    matches = [(len(f), a) for a in apps
               if (f := app_folder(a)) and target.startswith(f + "\\\\")]
    if not matches:
        return None
    longest = max(m[0] for m in matches)
    best = [a for n, a in matches if n == longest]
    return best[0] if len(best) == 1 else None  # folder comun: nu ghicim
''', '''    folders = [(f, a) for a in apps if (f := app_folder(a))]
    folder = max((f for f, _ in folders if target.startswith(f + "\\\\")), key=len, default=None)
    if not folder:
        return None
    # aplicațiile din același folder sau dintr-un subfolder al lui (OneDrive și Photos, de exemplu)
    related = [a for f, a in folders if (f + "\\\\").startswith(folder + "\\\\")]
    if len(related) > 1:
        stem = re.sub(r"\\W", "", os.path.splitext(os.path.basename(target))[0]).lower()
        related = [a for a in related if len(stem) >= 4 and stem in re.sub(r"\\W", "", a.name).lower()]
    return related[0] if len(related) == 1 else None  # neclar: nu ghicim
'''),
]
done = 0
for name, old, new in FIXES:
    p = ROOT / name
    s = p.read_text(encoding="utf-8")
    if new not in s and s.count(old) == 1:
        p.write_text(s.replace(old, new), encoding="utf-8", newline="\n")
        done += 1
    elif new not in s:
        print("Nu se potriveste:", name, old[:60])
print(f"Aplicate acum: {done} din {len(FIXES)}.")
