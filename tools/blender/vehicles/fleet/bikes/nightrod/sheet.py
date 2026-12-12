import sys

from PIL import Image, ImageDraw

src, thumb, out = sys.argv[1], sys.argv[2], sys.argv[3]
crop = (330, 330, 910, 656)
cells = [
    ("3/4", f"{src}/q34.png", crop),
    ("side", f"{src}/side.png", crop),
    ("steered 0.45", f"{src}/steer.png", crop),
    ("rider seated", f"{src}/rider.png", None),
    ("rider 3/4", f"{src}/riderq.png", None),
    ("race chase", f"{src}/race.png", None),
    ("garage thumbnail", thumb, None),
]
w, h = 640, 360
sheet = Image.new("RGB", (w * 3, h * 3), (20, 20, 22))
draw = ImageDraw.Draw(sheet)

for i, (label, path, box) in enumerate(cells):
    img = Image.open(path).convert("RGB")

    if box:
        img = img.crop(box)

    img.thumbnail((w, h), Image.LANCZOS)
    x, y = (i % 3) * w, (i // 3) * h
    sheet.paste(img, (x + (w - img.width) // 2, y + (h - img.height) // 2))
    draw.rectangle((x, y, x + 150, y + 22), fill=(0, 0, 0))
    draw.text((x + 6, y + 5), label, fill=(255, 255, 255))

sheet.save(out)
