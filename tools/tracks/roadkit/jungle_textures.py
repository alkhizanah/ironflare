import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "near"))
sys.path.insert(0, os.environ.get("PYLIB", os.path.expanduser("~/.cache/battle/pylib")))

import numpy as np
from PIL import Image, ImageFilter

import textures
from textures import detail

SPRITES = Path(os.environ.get("JUNGLE_SPRITES", os.path.expanduser("~/ssd/canopy2/sprites")))
PHOTOS = Path(os.environ.get("JUNGLE_PHOTOS", os.path.expanduser("~/ssd/canopy2/ph/tex")))
OUT = Path(__file__).resolve().parents[3] / "src/client/assets/tracks/canopy"

LEAVES, TREES = 8, 9
FROND = (LEAVES, 0, 0, 1024, 256)
FERN = (LEAVES, 0, 256, 512, 640)
CALATHEA = (LEAVES, 512, 256, 1024, 640)
ANTHURIUM = (LEAVES, 0, 640, 320, 1024)
VINE = (LEAVES, 320, 640, 512, 1024)
WATER = (LEAVES, 512, 640, 672, 1024)
PACHIRA = (LEAVES, 672, 640, 864, 896)
FLOWERS = (LEAVES, 672, 896, 1024, 1024)
SHAFT = (LEAVES, 864, 640, 1024, 896)
JAC_SIDE = (TREES, 0, 0, 512, 512)
SMALL_SIDE = (TREES, 512, 0, 1024, 512)
ISLAND_SIDE = (TREES, 0, 512, 512, 1024)
CROWN = (TREES, 512, 512, 1024, 1024)

PLACE = {
    "frond": (FROND, "centre", True),
    "fern": (FERN, "bottom", False),
    "calathea": (CALATHEA, "bottom", False),
    "anthurium": (ANTHURIUM, "bottom", False),
    "vine": (VINE, "top", False),
    "pachira": (PACHIRA, "bottom", False),
    "flowers": (FLOWERS, "bottom", False),
    "jacaranda_side": (JAC_SIDE, "bottom", False),
    "small_side": (SMALL_SIDE, "bottom", False),
    "island_side": (ISLAND_SIDE, "bottom", False),
    "crown_below": (CROWN, "fill", False),
}

TARGET_LUM = 0.33


def crop(im):
    box = im.getchannel("A").point(lambda v: 255 if v > 20 else 0).getbbox()

    return im.crop(box) if box else im


def level(im):
    a = np.asarray(im, np.float32) / 255
    solid = a[..., 3] > 0.5
    lum = (a[..., :3] @ np.array([0.3, 0.59, 0.11], np.float32))[solid].mean()
    a[..., :3] = np.clip(a[..., :3] * (TARGET_LUM / max(lum, 0.02)), 0, 1)

    return Image.fromarray((a * 255 + 0.5).astype(np.uint8), "RGBA")


def fit(sheet, im, rect, mode, flip):
    _, x0, y0, x1, y1 = rect
    w, h = x1 - x0, y1 - y0

    if flip:
        im = im.transpose(Image.FLIP_LEFT_RIGHT)

    if mode == "fill":
        side = min(im.size)
        cx, cy = im.width // 2, im.height // 2
        im = im.crop((cx - side // 2, cy - side // 2, cx + side // 2, cy + side // 2)).resize((w, h), Image.LANCZOS)
        sheet.alpha_composite(im, (x0, y0))

        return

    im = crop(im)
    pad = 4
    s = min((w - pad * 2) / im.width, (h - pad * 2) / im.height)
    im = im.resize((max(int(im.width * s), 1), max(int(im.height * s), 1)), Image.LANCZOS)
    ox = x0 + (w - im.width) // 2

    if mode == "bottom":
        oy = y1 - im.height - 1
    elif mode == "top":
        oy = y0 + 1
    else:
        oy = y0 + (h - im.height) // 2

    sheet.alpha_composite(im, (ox, oy))


def water_sprite(rect):
    import jungle_atlas

    _, x0, y0, x1, y1 = rect
    im = jungle_atlas.water()

    return im.resize((x1 - x0, y1 - y0), Image.LANCZOS)


def shaft_sprite(rect):
    from textures import fbm

    _, x0, y0, x1, y1 = rect
    w, h = x1 - x0, y1 - y0
    x = np.linspace(-1, 1, w)[None, :]
    y = np.linspace(0, 1, h)[:, None]
    streak = fbm(max(w, h), [8, 24], 91)[:1, :w].repeat(h, 0)
    core = np.exp(-(x / 0.55) ** 2) * (0.6 + 0.8 * (streak - 0.5) + 0.4)
    fade = np.clip(y * 6, 0, 1) * (1 - y) ** 1.3
    alpha = np.clip(core * fade, 0, 1)
    rgb = np.stack([np.full_like(alpha, 1.0), np.full_like(alpha, 0.96), np.full_like(alpha, 0.82)], -1)

    return Image.fromarray((np.concatenate([rgb, alpha[..., None]], -1) * 255).astype(np.uint8), "RGBA")


def sheet(layer):
    out = Image.new("RGBA", (1024, 1024), (0, 0, 0, 0))

    for name, (rect, mode, flip) in PLACE.items():
        if rect[0] != layer:
            continue

        im = level(Image.open(SPRITES / f"{name}.png").convert("RGBA"))
        fit(out, im, rect, mode, flip)

    if layer == LEAVES:
        out.alpha_composite(water_sprite(WATER), WATER[1:3])
        out.paste(shaft_sprite(SHAFT), SHAFT[1:3])

    return np.asarray(out, np.float32) / 255


def photo(name, size, saturation=0.95, contrast=1.0):
    im = Image.open(PHOTOS / f"{name}_diff.jpg").convert("RGB").resize((size, size), Image.LANCZOS)

    return detail(np.asarray(im, np.float32) / 255, saturation, contrast, 0.3)


GROUND = {"g13": "red_laterite_soil_stones", "g14": "forest_leaves_02", "g6": "mossy_rock"}
SOLID = {"s9": "weathered_planks", "s10": "thatch_roof_angled", "s11": "mossy_stone_wall"}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    textures.out = OUT
    only = sys.argv[1:]

    for layer in (LEAVES, TREES):
        name = f"a{layer}"

        if not only or name in only:
            textures.write(name, sheet(layer), cover=True)
            print(name)

    for name, src in GROUND.items():
        if not only or name in only:
            textures.write(name, photo(src, 1024))
            print(name, src)

    for name, src in SOLID.items():
        if not only or name in only:
            textures.write(name, photo(src, 512))
            print(name, src)


if __name__ == "__main__":
    main()
