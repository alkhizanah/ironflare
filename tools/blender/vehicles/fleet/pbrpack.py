import os
import struct
import sys

sys.path.insert(0, os.environ.get("PYLIB", os.path.expanduser("~/.cache/battle/pylib")))

import etcpak
import numpy as np
from PIL import Image


def half(a, normal):
    h, w = a.shape[:2]
    b = a.reshape(h // 2, 2, w // 2, 2, 3).mean((1, 3))

    if normal:
        v = b * 2 - 1
        v /= np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-4)
        b = v * 0.5 + 0.5

    return b


def pack(src, dst):
    normal = ".nrm." in os.path.basename(src)
    a = np.asarray(Image.open(src).convert("RGB")).astype(np.float32) / 255
    h, w = a.shape[:2]
    chain = [a]

    while min(chain[-1].shape[:2]) > 4:
        chain.append(half(chain[-1], normal))

    out = bytearray(b"DFE2")
    out += struct.pack("<HHBB", w, h, len(chain), 0)

    for level in chain:
        lh, lw = level.shape[:2]
        rgba = np.concatenate([np.clip(level * 255 + 0.5, 0, 255).astype(np.uint8), np.full((lh, lw, 1), 255, np.uint8)], -1)
        data = etcpak.compress_etc2_rgb(rgba.tobytes(), lw, lh)
        out += struct.pack("<I", len(data)) + data

    open(dst, "wb").write(out)
    print("ETC", dst, w, h, len(chain), len(out))


for path in sys.argv[1:]:
    pack(path, path[:-4] + ".etc")
