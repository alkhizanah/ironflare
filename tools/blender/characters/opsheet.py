import os
import sys

from PIL import Image, ImageDraw, ImageFont

FONT = "/usr/share/fonts/noto/NotoSans-CondensedExtraBold.ttf"


def sheet(out, rows, cell=(360, 600)):
    font = ImageFont.truetype(FONT, 22)
    width = max(len(r) for r in rows) * cell[0]
    canvas = Image.new("RGB", (width, len(rows) * cell[1]), (18, 20, 26))
    pen = ImageDraw.Draw(canvas)

    for j, row in enumerate(rows):
        for i, (label, path) in enumerate(row):
            if not os.path.exists(path):
                continue

            im = Image.open(path).convert("RGB")
            im.thumbnail(cell, Image.LANCZOS)
            canvas.paste(im, (i * cell[0] + (cell[0] - im.width) // 2, j * cell[1] + (cell[1] - im.height) // 2))
            pen.text((i * cell[0] + 8, j * cell[1] + 6), label, (235, 235, 235), font)

    canvas.save(out)


if __name__ == "__main__":
    root = "/home/siduck/ssd/battle/chars/build"
    name = sys.argv[1]
    d = os.path.join(root, name, "shots")
    views = [(v, os.path.join(d, v + ".png")) for v in ("front", "ref", "side", "back", "rear", "bust")]
    poses = [[(f"{p}_{s}", os.path.join(d, f"{p}_{s}.png")) for p in ("aim", "reload", "reload2", "run", "run2", "death", "drive")] for s in ("f", "s")]
    sheet(os.path.join(root, name, "views.png"), [views], (600, 1000))
    sheet(os.path.join(root, name, "poses.png"), poses, (450, 600))
