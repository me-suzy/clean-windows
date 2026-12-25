"""ARHIVA: lista de categorii nu mai blocheaza fereastra. Deja aplicat."""
from pathlib import Path

p = Path(__file__).parent.parent / "ui/window.py"
s = p.read_text(encoding="utf-8")
if "self.all_categories" in s:
    raise SystemExit("Deja aplicat.")
for old, new in [
    ("        self.categories = junk.build_categories()\n        self.fill()\n        self.set_busy(False)\n",
     "        self.categories = self.all_categories = junk.build_categories()\n"
     "        self.fill()\n        self.set_busy(False)\n"),
    ("        self.results = {}\n        self.categories = junk.build_categories()\n",
     "        self.results = {}\n        self.categories = self.all_categories\n"),
    ('''        self.categories = junk.for_drives(junk.build_categories(), drives)
        cats = [c for c in self.categories if self.admin or not c.needs_admin]

        def done(results):
''', '''
        def work(progress, cancelled):
            progress("Caut foldere")
            every = junk.build_categories()
            cats = junk.for_drives(every, drives)
            return every, cats, junk.scan([c for c in cats if self.admin or not c.needs_admin],
                                          progress, cancelled)

        def done(found):
            self.all_categories, self.categories, results = found
'''),
    ("        self.run(lambda p, c: junk.scan(cats, p, c), done)\n", "        self.run(work, done)\n"),
]:
    assert s.count(old) == 1, (s.count(old), old)
    s = s.replace(old, new)
p.write_text(s, encoding="utf-8", newline="\n")
print("Aplicat.")
