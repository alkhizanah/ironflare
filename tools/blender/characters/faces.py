import sys

from PIL import Image, ImageDraw

CELL, EDGE, COLS = 96, 4, 5

out, *paths = sys.argv[1:]
rows = (len(paths) + COLS - 1) // COLS
sheet = Image.new("RGBA", (COLS * CELL, rows * CELL))
size = CELL - EDGE * 2
mask = Image.new("L", (CELL * 4, CELL * 4))
ImageDraw.Draw(mask).rounded_rectangle((EDGE * 4, EDGE * 4, (CELL - EDGE) * 4 - 1, (CELL - EDGE) * 4 - 1), size, fill=255)
mask = mask.resize((CELL, CELL), Image.LANCZOS)

for i, path in enumerate(paths):
    face = Image.open(path).convert("RGB")
    k = min(face.size)
    face = face.crop((int(k * 0.04), 0, int(k * 0.96), int(k * 0.92))).resize((CELL, CELL), Image.LANCZOS)
    face.putalpha(mask)
    sheet.paste(face, (i % COLS * CELL, i // COLS * CELL))

sheet.save(out, optimize=True)
