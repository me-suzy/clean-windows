"""Pune cele 6 capturi facute de capturi.py intr-o singura imagine."""
from pathlib import Path
from PIL import Image

d = Path(__file__).parent / "capturi"
a = [Image.open(d / f"{i}.png").convert("RGB") for i in range(6)]
w, h = a[0].size
m = Image.new("RGB", (w * 2, h * 3))
for i, x in enumerate(a):
    m.paste(x, (i % 2 * w, i // 2 * h))
m.save(d / "all.png")
print(d / "all.png")
