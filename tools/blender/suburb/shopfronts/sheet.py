"""Pack the Suburb shop pictures into textures/japan_shops.{jpg,etc}.

python3 sheet.py <work directory or unglazed atlas> <textures directory>

Pass an unglazed packed JPEG to repeat the finish without a Blender render.

Eight cells of 512 by 496 px, two across and four down, each holding a window,
a fascia sign and a cloth. The last 64 rows stay white: tiled walls reach the
clamped corner there and keep their material layer unchanged.
"""
from pathlib import Path
import struct
import sys

import numpy as np
from PIL import Image, ImageFilter

from glazing import weather

ROOT = Path(__file__).resolve().parents[4]
sys.path.extend(str(p) for p in (ROOT / ".zig-cache/asset-python").glob("cpython-*"))

ORDER = ("ramen", "barber", "books", "store", "greens", "cafe", "flowers", "tailor")
SIZE = (1024, 2048)
CELL = (512, 496)
PARTS = {"room": (0, 340), "sign": (342, 414), "cloth": (416, 496)}
LEVELS = 6
ROOM_LIGHT = {"ramen": 0.93, "barber": 0.68, "books": 1.08, "store": 0.68, "greens": 0.92, "cafe": 1.32, "flowers": 1.08, "tailor": 0.72}
SIGN_LIGHT = {"tailor": 0.80}
CLOTH_LIGHT = {"tailor": 0.95}


def depth(picture):
    """Shade the glass behind the cloth and along the frame, brightest mid window."""
    high, wide = picture.height, picture.width
    y = np.linspace(0, 1, high)[:, None]
    x = np.linspace(0, 1, wide)[None, :]
    under = 1 - 0.62 * np.clip((0.42 - y) / 0.19, 0, 1) ** 1.4
    side = 1 - 0.34 * np.exp(-np.minimum(x, 1 - x) / 0.028)
    foot = 1 - 0.30 * np.exp(-(1 - y) / 0.05)
    pool = 1.05 - 0.20 * np.clip(np.hypot((x - 0.55) / 0.60, (y - 0.48) / 0.62) - 0.35, 0, 1)
    pixels = np.asarray(picture, float) * (under * side * foot * pool)[:, :, None]

    return Image.fromarray(np.uint8(np.clip(pixels, 0, 255)))


def dim(picture, light):
    return Image.fromarray(np.uint8(np.clip(np.asarray(picture, float) * light, 0, 255)))


def pack(work):
    sheet = Image.new("RGB", SIZE, "white")
    ready = [n for n in ORDER if (work / f"{n}_room.png").exists()]

    for i, name in enumerate(ORDER):
        name = name if name in ready else ready[i % len(ready)]
        x, y = i % 2 * CELL[0], i // 2 * CELL[1]

        for part, (top, low) in PARTS.items():
            path = work / f"{name}_room.png" if part == "room" else work / "papers" / f"{name}_{part}.png"
            picture = Image.open(path).convert("RGB").resize((CELL[0], low - top), Image.Resampling.HAMMING)

            if part == "room":
                picture = picture.filter(ImageFilter.MedianFilter(3)) if name == "tailor" else picture
                picture = dim(depth(picture), ROOM_LIGHT.get(name, 1.0))
            elif part == "sign":
                picture = dim(picture, SIGN_LIGHT.get(name, 0.95))
            else:
                picture = dim(picture, CLOTH_LIGHT.get(name, 0.94))

            sheet.paste(picture, (x, y + top))

    return sheet


def redden(sheet):
    x = np.asarray(sheet.convert("RGB"), np.float32).copy()
    cloth = x[422:496, 512:1024]
    blue = np.clip((cloth[..., 2] - cloth[..., 0]) / 45, 0, 1)[..., None]
    light = cloth.mean(-1, keepdims=True) / 100
    x[422:496, 512:1024] = cloth * (1 - blue) + light * np.array([176, 48, 44]) * blue
    x[422:496, :512] = x[422:496, 512:1024]

    return Image.fromarray(np.uint8(np.clip(x, 0, 255)))


def etc(path, sheet):
    import etcpak

    out = bytearray(b"DFE2" + struct.pack("<HHBB", *SIZE, LEVELS, 0))

    for level in range(LEVELS):
        size = SIZE[0] >> level, SIZE[1] >> level
        pixels = sheet.resize(size, Image.Resampling.BOX).convert("RGBA").tobytes()
        data = etcpak.compress_etc2_rgb(pixels, *size)
        out += struct.pack("<I", len(data)) + data

    path.write_bytes(out)


def main():
    work, target = map(Path, sys.argv[1:3])
    original = Image.open(work).convert("RGB") if work.is_file() else redden(pack(work))
    if original.size != SIZE:
        raise ValueError(f"Expected a packed atlas of size {SIZE}")
    sheet = weather(original, ORDER, CELL, PARTS)
    jpeg = target / "japan_shops.jpg"
    mobile = target / "japan_shops.etc"
    sheet.save(jpeg.with_suffix(".new.jpg"), quality=88, subsampling=0, optimize=True)
    etc(mobile.with_suffix(".new.etc"), sheet)
    jpeg.with_suffix(".new.jpg").replace(jpeg)
    mobile.with_suffix(".new.etc").replace(mobile)


if __name__ == "__main__":
    main()
