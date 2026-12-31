"""Bake the Strela's shared surface maps from its original UV sheet, offline."""

import io
import json
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter


def bake(directory):
    source = (directory / "hull.glb").read_bytes()
    size = struct.unpack_from("<I", source, 12)[0]
    doc = json.loads(source[20 : 20 + size])
    image = doc["images"][0]
    view = doc["bufferViews"][image["bufferView"]]
    start = 28 + size + view.get("byteOffset", 0)
    paint = Image.open(io.BytesIO(source[start : start + view["byteLength"]])).convert("RGB")
    assert paint.size == (1024, 1024)
    paint = paint.resize((512, 512), Image.Resampling.LANCZOS)

    # The same olive paint runs across the hull, rotating base and launch boxes.
    # Separate the tyre and window islands before deriving worn edges. Broad
    # shadows are already in the paint and must not get a second AO pass.
    y, x = np.mgrid[:512, :512] / 512
    rgb = np.asarray(paint, dtype=np.float32)
    grey = paint.convert("L")
    lum = np.asarray(grey, dtype=np.float32)
    detail = lum - np.asarray(grey.filter(ImageFilter.GaussianBlur(2)))
    tyres = (x < 0.269) & (y > 0.822)
    glass = (x > 0.525) & (x < 0.716) & (y > 0.742) & (y < 0.816) & (lum < 25)
    exposed = np.clip((detail - 5) / 30, 0, 1) * np.clip((lum - 55) / 55, 0, 1)
    neutral = np.clip((13 - np.ptp(rgb, axis=2)) / 12, 0, 1)
    metal = np.maximum(exposed, neutral * np.clip((lum - 34) / 75, 0, 1))
    seam = np.clip(-detail / 28, 0, 1)
    rough = np.clip(136 + 20 * seam - 58 * metal - 0.37 * detail, 65, 183)
    rough = np.where(tyres, 212, np.where(glass, 47, rough))
    metal = np.where(tyres | glass, 0, metal)
    orm = np.stack((255 - 63 * seam, rough, 9 + 195 * metal), axis=2)
    dy, dx = np.gradient(np.clip(detail, -14, 14))
    normal = np.stack((-dx, -dy, np.full_like(dx, 66)), axis=2)
    normal /= np.linalg.norm(normal, axis=2, keepdims=True)
    for name, values in (("relief", 127.5 + normal * 127.5), ("finish", orm)):
        Image.fromarray(np.rint(values).astype(np.uint8)).save(directory / (name + ".png"))


if __name__ == "__main__":
    bake(Path(sys.argv[1]))
