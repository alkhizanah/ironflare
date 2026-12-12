import os
import struct
import sys

sys.path.insert(0, os.environ.get("PYLIB", os.path.expanduser("~/.cache/battle/pylib")))

import etcpak
from PIL import Image

source = sys.argv[1]
root = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
target = os.path.join(root, "src", "client", "assets", "ui", "profiles")
count = 25
columns = 5
cell = 256

sheet = Image.new("RGB", (columns * cell, (count + columns - 1) // columns * cell))

for i in range(count):
    picture = Image.open(os.path.join(source, f"{i + 1:02d}.png")).convert("RGB")
    sheet.paste(picture.resize((cell, cell), Image.LANCZOS), (i % columns * cell, i // columns * cell))

sheet.save(target + ".png", optimize=True)

levels = [sheet]

while levels[-1].width % 8 == 0 and levels[-1].height % 8 == 0:
    levels.append(levels[-1].reduce(2))

out = bytearray(b"DFE2")
out += struct.pack("<HHBB", sheet.width, sheet.height, len(levels), 0)

for level in levels:
    data = etcpak.compress_etc2_rgb(level.convert("RGBA").tobytes(), level.width, level.height)
    out += struct.pack("<I", len(data)) + data

open(target + ".etc", "wb").write(out)
print(sheet.size, len(levels), "levels", os.path.getsize(target + ".png"), "png", len(out), "etc")
