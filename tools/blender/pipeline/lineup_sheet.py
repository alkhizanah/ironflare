import os
import sys

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lineup_sheet_core import centres

WORK, OUT = sys.argv[1:3]
NAMES = sys.argv[3:]
FONT = "/usr/share/fonts/noto/NotoSans-Regular.ttf"
F = ImageFont.truetype(FONT, 30) if os.path.exists(FONT) else ImageFont.load_default()
S = ImageFont.truetype(FONT, 24) if os.path.exists(FONT) else F
BG = (14, 15, 22)


def caption(im, labels, title, xs=None):
    out = Image.new("RGB", (im.width, im.height + 130), BG)
    out.paste(im, (0, 50))
    pen = ImageDraw.Draw(out)
    pen.text((12, 8), title, (240, 240, 240), font=F)

    for x, text in zip(xs or centres(im, len(labels)), labels):
        for k, line in enumerate(text.split("|")):
            w = pen.textlength(line, font=S)
            pen.text((x - w / 2, im.height + 56 + k * 32), line, (230, 230, 230), font=S)

    return out


def crop(path, frac):
    im = Image.open(path).convert("RGB")
    w, h = im.size
    cw = int(w * frac)

    return im.crop(((w - cw) // 2, int(h * 0.12), (w + cw) // 2, h))


front = crop(os.path.join(WORK, "front.png"), 0.75)
xs = centres(front, len(NAMES))
rows = [caption(front, NAMES, "3 m, front", xs), caption(crop(os.path.join(WORK, "back.png"), 0.75), NAMES, "3 m, back", xs)]
n = len(NAMES)
pairs = [caption(crop(os.path.join(WORK, f"pair{i}.png"), 0.6), names, "1.5 m") for i, names in ((1, NAMES[n - 4 : n - 2]), (2, NAMES[n - 2 :]))]
width = max(r.width for r in rows)
pair_row = Image.new("RGB", (sum(p.width for p in pairs) + 20, max(p.height for p in pairs)), BG)
x = 0

for p in pairs:
    pair_row.paste(p, (x, 0))
    x += p.width + 20

blocks = rows + [pair_row]
sheet = Image.new("RGB", (max(b.width for b in blocks), sum(b.height for b in blocks) + 40 * len(blocks)), BG)
y = 0

for b in blocks:
    sheet.paste(b, (0, y))
    y += b.height + 40

sheet.save(OUT, optimize=True)
print("LINEUP", OUT, sheet.size)
