import os
import struct
import sys

import etcpak
import numpy as np
from PIL import Image

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import swat_paint as sp

WORK, OUT, NAME = sys.argv[1:4]
fw, fh = 64, 128
frames = 8
GAIN = float(os.environ.get("CARD_GAIN", "0.74"))
atlas = np.zeros((fh, fw * frames, 4), np.float32)

for k in range(frames):
    im = np.asarray(Image.open(os.path.join(WORK, "card", f"f{k}.png")).convert("RGBA"), np.float32) / 255
    a = im[..., 3:4]
    pre = np.concatenate((im[..., :3] * a, a), 2)
    small = pre.reshape(fh, im.shape[0] // fh, fw, im.shape[1] // fw, 4).mean((1, 3))
    al = small[..., 3]
    rgb = small[..., :3] / np.maximum(al[..., None], 1e-4)
    pad = np.zeros((128, 128, 3), np.float32)
    wpad = np.zeros((128, 128), np.float32)
    pad[:fh, :fw] = rgb * (al[..., None] > 0.02)
    wpad[:fh, :fw] = (al > 0.02).astype(np.float32)
    filled = sp.pull_push(pad * wpad[..., None], wpad)[:fh, :fw]
    atlas[:, k * fw : (k + 1) * fw, :3] = np.where(al[..., None] > 0.02, rgb, filled) * GAIN
    atlas[:, k * fw : (k + 1) * fw, 3] = np.clip((al - 0.5) * 1.6 + 0.5, 0, 1)

card = Image.fromarray((np.clip(atlas, 0, 1) * 255 + 0.5).astype(np.uint8), "RGBA")
card.save(os.path.join(OUT, NAME + ".card.png"), optimize=True)
chain = [card]

while min(chain[-1].size) > 4:
    w, h = chain[-1].size
    chain.append(chain[-1].resize((max(4, w // 2), max(4, h // 2)), Image.LANCZOS))

blob = bytearray(b"DFE2")
blob += struct.pack("<HHBB", card.width, card.height, len(chain), 1)

for level in chain:
    data = etcpak.compress_etc2_rgba(level.tobytes(), level.width, level.height)
    blob += struct.pack("<I", len(data)) + data

open(os.path.join(OUT, NAME + ".card.etc"), "wb").write(blob)
print("CARD", NAME, card.size, len(blob))
