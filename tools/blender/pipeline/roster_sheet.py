import glob
import os
import re
import sys

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "characters"))

import swat_paint as sp
from lineup_sheet_core import centres

WORK, OUT, TREE, PER = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4])
FONT = "/usr/share/fonts/noto/NotoSans-Regular.ttf"
F = ImageFont.truetype(FONT, 22)
BG = (14, 15, 22)
src = open(os.path.join(TREE, "src/client/soldier.zig")).read()
files = re.findall(r'"([^"]+)"', re.search(r"pub const looks[^=]*= \.\{([^}]*)\}", src).group(1))
names = re.findall(r'"([^"]+)"', re.search(r"pub const look_names[^=]*= \.\{([^}]*)\}", src).group(1))


def tris(name):
    path = os.path.join(TREE, "src/client/assets/characters", name + ".glb")

    if not os.path.exists(path):
        return 0

    doc, _ = sp.read(path)

    return sum(doc["accessors"][p["indices"]]["count"] // 3 for m in doc["meshes"] for p in m["primitives"])


rows = sorted(glob.glob(os.path.join(WORK, "row*.png")), key=lambda p: int(re.search(r"row(\d+)", p).group(1)))
blocks = []

for r, path in enumerate(rows):
    im = Image.open(path).convert("RGB")
    w, h = im.size
    im = im.crop((int(w * 0.06), int(h * 0.3), int(w * 0.94), int(h * 0.86)))
    idx = list(range(r * PER, min((r + 1) * PER, len(files))))
    out = Image.new("RGB", (im.width, im.height + 80), BG)
    out.paste(im, (0, 0))
    pen = ImageDraw.Draw(out)

    for x, i in zip(centres(im, len(idx)), idx):
        for k, line in enumerate((f"{i} {names[i]}", f"{tris(files[i]):,} tris")):
            tw = pen.textlength(line, font=F)
            pen.text((x - tw / 2, im.height + 8 + k * 30), line, (230, 230, 230), font=F)

    blocks.append(out)

sheet = Image.new("RGB", (max(b.width for b in blocks), sum(b.height for b in blocks) + 20 * len(blocks)), BG)
y = 0

for b in blocks:
    sheet.paste(b, (0, y))
    y += b.height + 20

sheet.save(OUT, optimize=True)
print("ROSTER", OUT, sheet.size, len(files))
