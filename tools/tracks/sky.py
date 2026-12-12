import os
import struct
import sys
from pathlib import Path

sys.path.insert(0, os.environ.get("PYLIB", os.path.expanduser("~/.cache/battle/pylib")))

import etcpak
import numpy as np
from PIL import Image

Image.MAX_IMAGE_PIXELS = None
REACH = 0.5556


def bake(source, name):
    im = Image.open(source).convert("RGB")
    w, h = im.size
    crop = im.crop((0, 0, w, int(round(h * REACH))))
    sky = crop.resize((2048, 512), Image.LANCZOS)
    data = np.asarray(sky, np.float32) / 255
    lum = data @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    y, x = np.unravel_index(np.argmax(lum), lum.shape)
    out = Path(__file__).resolve().parents[2] / "src/client/assets/sky"
    sky.save(out / f"{name}.jpg", quality=93)
    chain = []
    level = sky

    while level.size[0] >= 4 and level.size[1] >= 4:
        chain.append(etcpak.compress_etc2_rgb(level.convert("RGBA").tobytes(), level.size[0], level.size[1]))
        level = level.resize((level.size[0] // 2, level.size[1] // 2), Image.BOX)

    blob = bytearray(b"DFE2") + struct.pack("<HHBB", sky.size[0], sky.size[1], len(chain), 0)

    for c in chain:
        blob += struct.pack("<I", len(c)) + c

    (out / f"{name}.etc").write_bytes(blob)
    band = data[int(512 * 0.9 / REACH * 0.5) : int(512 * 0.97 / REACH * 0.5)].reshape(-1, 3)
    horizon = np.clip(band.mean(0), 0, 0.95) ** 2.2
    a = 2.51 - 2.43 * horizon
    b = 0.03 - 0.59 * horizon
    lin = (-b + np.sqrt(b * b + 0.56 * horizon * a)) / (2 * a)
    print(f"{name}: sun u {(x + 0.5) / 2048:.4f} elevation {90 - (y + 0.5) / 512 * REACH * 180:.1f} fog {lin.round(3).tolist()}")


if __name__ == "__main__":
    bake(sys.argv[1], sys.argv[2])
