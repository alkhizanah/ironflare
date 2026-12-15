import os
import struct
import subprocess
import sys

if os.environ.get("PYLIB"):
    sys.path.insert(0, os.environ["PYLIB"])

import etcpak
import numpy as np
from PIL import Image

COLOR_SIZE = int(os.environ.get("LIT_SIZE", "1024"))


def etc(image, path):
    levels = []
    level = image

    while True:
        w, h = level.size
        levels.append(etcpak.compress_etc2_rgb(level.convert("RGBA").tobytes(), w, h))

        if w <= 4 or h <= 4:
            break

        level = level.resize((w // 2, h // 2), Image.BOX)

    with open(path, "wb") as out:
        out.write(b"DFE2" + struct.pack("<HHBB", image.size[0], image.size[1], len(levels), 0))

        for data in levels:
            out.write(struct.pack("<I", len(data)) + data)


def convert(raw_path, out_dir):
    data = open(raw_path, "rb").read()
    n, key = struct.unpack("<IQ", data[:12])
    pixels = np.frombuffer(data, np.uint8, n * n * 4, 12).reshape(n, n, 4)
    name = os.path.basename(raw_path)[: -len(".rgba")]
    color = Image.fromarray(np.ascontiguousarray(pixels[:, :, :3]))

    if COLOR_SIZE < n:
        color = color.resize((COLOR_SIZE, COLOR_SIZE), Image.BOX)

    etc(color, os.path.join(out_dir, f"{name}.etc"))

    with open(os.path.join(out_dir, f"{name}.bin"), "wb") as out:
        out.write(struct.pack("<IQ", n, key))
        if not name.endswith("_road_lit"):
            out.write(np.ascontiguousarray(pixels[:, :, 3]).tobytes())

    code = os.path.join(out_dir, f"{name}.bin")
    subprocess.run(["zstd", "--ultra", "-22", "-q", "-f", "--rm", code, "-o", f"{code}.zst"], check=True)

    print(name, "color", COLOR_SIZE, "code", n)


raw_dir, out_dir = sys.argv[1], sys.argv[2]

for f in sorted(os.listdir(raw_dir)):
    if f.endswith("_lit.rgba"):
        convert(os.path.join(raw_dir, f), out_dir)
