"""Bake the four-triangle Forest Camp stand from its two existing pine views.

python tools/foliage/ridge_firs.py src/client/assets/props/forest
"""
from io import BytesIO
from pathlib import Path
import json
import struct
import sys

import numpy as np
from PIL import Image
from gltf import png_bytes, write_glb


def bake(root, out):
    source = (root / "pine_hp.impostor.glb").read_bytes()
    size = struct.unpack_from("<I", source, 12)[0]
    doc = json.loads(source[20:20 + size])
    view = doc["bufferViews"][doc["images"][0]["bufferView"]]
    offset = 28 + size + view["byteOffset"]
    atlas = Image.open(BytesIO(source[offset:offset + view["byteLength"]])).convert("RGBA")
    assert atlas.size == (128, 128)
    # Staggered back and front rows. Cool far boughs, lighter leaders, and
    # dark roots keep each tree distinct even when only a few texels remain.
    stand = Image.new("RGBA", (128, 64))
    for i, (x, top, base, width, gain) in enumerate([
        (32,  5, 59, 42, .85), (88,  8, 59, 42, .81), (55,  0, 61, 47, .96),
        (109, 16, 61, 37, .90), (17, 20, 62, 35, .95), (40, 17, 64, 39, 1.15),
        (72, 10, 64, 45, 1.08), (96, 22, 63, 39, 1.04), (59, 28, 64, 36, .88),
    ]):
        left = i % 2 * 64
        src = atlas.crop((left, 0, left + 64, 128))
        if i % 3 == 1:
            src = src.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        # The darkest branch cores stay visible at 16x8 while keeping the
        # bright skylit tips between adjacent crowns on different rows.
        data = np.asarray(src.resize((width, base - top), Image.Resampling.LANCZOS)).astype(float)
        y = np.linspace(0, 1, base - top)[:, None, None]
        data[:, :, :3] *= gain * (1.30 - .44 * y)
        # Keep high leaders visible after minification while leaving
        # daylight under the outer crowns and between their trunks.
        data[:, :, 3] *= 1.13 + 0.41 * (1 - y[:, :, 0]) ** 2
        stand.alpha_composite(Image.fromarray(np.uint8(np.clip(data, 0, 255))), (x - width // 2, top))

    rgba = np.array(stand)
    # Quantize the RGB grain only. Keep the alpha ramp for coverage mips.
    rgba[:, :, :3] = (rgba[:, :, :3].astype(int) + 3).clip(max=255) // 6 * 6
    rgba[rgba[:, :, 3] == 0, :3] = [54, 72, 37]
    stand = Image.fromarray(rgba)
    # Use the existing distant pine's outer radius and vertical envelope.
    # The instancer applies the wider, lower aspect at placement time.
    pos = np.array([[-1.74, 9.1586, 0], [1.84, 9.1586, 0],
                    [-2.62, 4.525, 0], [2.72, 4.525, 0],
                    [-2.62, -.1086, 0], [2.72, -.1086, 0]])
    uv = np.column_stack(((pos[:, 0] + 2.62) / 5.34, (9.1586 - pos[:, 1]) / 9.2672))
    prim = dict(pos=pos, uv=uv, nrm=np.tile([0., 0., 1.], (6, 1)), col=np.ones((6, 4)),
                idx=np.array([[0, 2, 1], [1, 2, 3], [2, 4, 3], [3, 4, 5]]), material=0)
    write_glb(out, [prim], doc["materials"], [png_bytes(stand)])
    return stand


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    bake(folder, folder / "pine_hp.grove.glb")
