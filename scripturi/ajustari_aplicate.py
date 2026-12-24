"""ARHIVA: ajustarile de aspect, deja aplicate. La o noua rulare se opreste fara sa modifice nimic."""
from pathlib import Path

ROOT = Path(__file__).parent.parent


def sub(p, prs):
    s = (ROOT / p).read_text(encoding="utf-8")
    for a, b in prs:
        if s.count(a) != 1 or b in s:
            raise SystemExit("Ajustarile sunt deja aplicate.")
        s = s.replace(a, b)
    (ROOT / p).write_text(s, encoding="utf-8", newline="\n")


sub("ui/window.py", [
    ('button("Repornește ca administrator", self.elevate)', 'button("Mod administrator", self.elevate)'),
    ("self.resize(1080, 700)", "self.resize(1180, 740)"),
    ("            item.setData(0, ROLE, cat.key)\n",
     "            item.setData(0, ROLE, cat.key)\n            item.setToolTip(0, cat.name)\n"
     "            item.setToolTip(1, cat.description)\n"),
    ('"Dimensiune"], [270, 200, 80, 100], 1)', '"Dimensiune"], [290, 200, 80, 110], 1)'),
])
sub("ui/style.py", [("QTreeWidget::item:selected {",
                     "QTreeWidget::item:disabled { color: #93a19f; }\nQTreeWidget::item:selected {")])
sub("core/junk.py", [('"Rapoarte de erori ale sistemului"', '"Rapoarte erori sistem"')])
