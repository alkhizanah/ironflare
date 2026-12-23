"""Paint textures/japan_shopfront.{jpg,etc}: menu board, cloth, blade sign and vending machine.

python3 signs.py <textures directory>

Pictures and plain paint only, no writing. The rectangles match the models, and
the top left corner stays white because the unpainted parts of the props use it.
"""
from pathlib import Path
import struct
import sys

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
from papers import bowl, cup, leaf, rgb, soft
from sheet import ROOT

SIZE, SCALE = 256, 4
BOARD, CLOTH, BLADE = (7, 9, 116, 121), (6, 135, 117, 247), (126, 8, 179, 248)
SIDE, DOOR, LEFT, RIGHT = (187, 4, 249, 108), (187, 108, 249, 203), (187, 204, 218, 252), (218, 204, 250, 252)
CREAM, AMBER, CHALK = "#e9dfc8", "#c8893c", "#33463f"
sys.path.extend(str(p) for p in (ROOT / ".zig-cache/asset-python").glob("cpython-*"))


def blank(box, colour):
    return Image.new("RGB", ((box[2] - box[0]) * SCALE, (box[3] - box[1]) * SCALE), colour)


def worn(image, seed, bare, chips=0.90, streak=0.16, shade=0.16):
    """Faded patches, rain marks and paint chipped off the edges."""
    width, height = image.size
    x, y = np.arange(width)[None, :], np.arange(height)[:, None]
    edge = np.minimum(np.minimum(x, width - 1 - x), np.minimum(y, height - 1 - y))
    pixels = np.asarray(image, float)
    pixels *= (0.90 + 0.18 * soft(image.size, seed, 26, 3))[:, :, None]
    lines = soft((width, 9), seed + 1, 0, 14)[4][None, :]
    pixels *= (1 - streak * np.clip((lines - 0.55) / 0.3, 0, 1) * (1 - 0.4 * y / height))[:, :, None]
    pixels *= (1.05 - shade * y / height - 0.24 * np.exp(-edge / 6.0))[:, :, None]
    lost = soft(image.size, seed + 2, 3.0, 2) + 0.42 * np.exp(-edge / 8.0)
    gone = np.clip((lost - chips) / 0.05, 0, 1)[:, :, None]
    pixels = pixels * (1 - gone) + np.array(rgb(bare), float) * gone

    return Image.fromarray(np.uint8(np.clip(pixels, 0, 255)))


def dumplings(draw, x, y, size, ink):
    draw.ellipse((x - size, y - size * 0.10, x + size, y + size * 0.52), fill=ink)

    for step in (-0.52, 0, 0.52):
        draw.pieslice((x + size * (step - 0.36), y - size * 0.42, x + size * (step + 0.36), y + size * 0.42), 180, 360, fill=AMBER, outline=CHALK, width=5)


def board():
    image = blank(BOARD, CHALK)
    draw = ImageDraw.Draw(image)
    width, height = image.size
    draw.rectangle((14, 14, width - 15, height - 15), outline="#b9a47c", width=8)
    draw.rectangle((40, height * 0.60, width - 41, height * 0.60 + 5), fill="#8a9488")
    draw.rectangle((width / 2 - 2, height * 0.64, width / 2 + 2, height - 46), fill="#8a9488")
    bowl(draw, width / 2, height * 0.35, 112, CREAM, AMBER)
    dumplings(draw, width * 0.27, height * 0.78, 66, CREAM)
    cup(draw, width * 0.73, height * 0.78, 58, "#d9a35a", CREAM)

    return worn(image, 5, "#8d7a5c", 1.02, 0.08)


def cloth():
    image = blank(CLOTH, "#33506b")
    draw = ImageDraw.Draw(image)
    width, height = image.size
    draw.rectangle((0, height - 74, width, height - 46), fill=CREAM)
    draw.rectangle((0, height - 32, width, height - 22), fill=CREAM)
    draw.rectangle((0, 0, width, 20), fill="#263b50")
    x, y = np.linspace(0, 1, width)[None, :], np.linspace(0, 1, height)[:, None]
    folds = 0.16 * np.sin(x * 50.3) + 0.08 * np.sin(x * 118 + 1.3)
    light = (1.08 - 0.10 * y + folds * (0.4 + 0.6 * y)) * (1 - 0.36 * np.exp(-y / 0.10))
    bleach = 0.24 * soft(image.size, 31, 40)[:, :, None]
    pixels = np.asarray(image, float) * (1 - bleach) + 120 * bleach

    return Image.fromarray(np.uint8(np.clip(pixels * light[:, :, None], 0, 255)))


def blade():
    image = blank(BLADE, "#7a5a3c")
    width, height = image.size
    grain = soft((height, width), 41, 1.2, 40).T
    image = Image.fromarray(np.uint8(np.clip(np.asarray(image, float) * (0.78 + 0.42 * grain)[:, :, None], 0, 255)))
    draw = ImageDraw.Draw(image)
    inset = blank((0, 0, (width - 52) // SCALE, (height - 60) // SCALE), "#2f5662")
    pen = ImageDraw.Draw(inset)
    wide, tall = inset.size
    pen.rectangle((10, 10, wide - 11, tall - 11), outline="#c9b48a", width=6)
    bowl(pen, wide / 2, tall * 0.17, 50, CREAM, "#2f5662")
    pen.rectangle((10, tall - 190, wide - 11, tall - 150), fill="#c9b48a")
    draw.rectangle((20, 24, width - 21, height - 25), fill="#3a2818")
    image.paste(worn(inset, 43, "#8a6a48", 0.94), ((width - wide) // 2, (height - tall) // 2))

    for y in (13, height - 13):
        for x in (13, width - 13):
            draw.ellipse((x - 6, y - 6, x + 6, y + 6), fill="#2a211a")

    return image


def side():
    image = blank(SIDE, "#a33a2b")
    draw = ImageDraw.Draw(image)
    width, height = image.size
    draw.rectangle((0, height * 0.70, width, height * 0.80), fill=CREAM)
    draw.rectangle((0, height * 0.82, width, height * 0.85), fill=AMBER)
    draw.rectangle((0, height * 0.93, width, height), fill="#6f2a20")

    return worn(image, 51, "#c9b8a4", 1.00, 0.12)


def door():
    image = blank(DOOR, "#d6d3ca")
    draw = ImageDraw.Draw(image)
    width, height = image.size
    draw.rectangle((16, 24, width - 17, height * 0.56), outline="#8f8f89", width=4)
    draw.rectangle((16, height * 0.62, width - 17, height * 0.94), outline="#8f8f89", width=4)
    draw.rounded_rectangle((width * 0.56, height * 0.30, width * 0.84, height * 0.44), 6, fill="#33637a")
    draw.rounded_rectangle((width * 0.60, height * 0.33, width * 0.80, height * 0.41), 4, fill="#9fc0c8")

    for row in range(7):
        y = height * (0.66 + row * 0.037)

        for x in (0.17, 0.53):
            draw.rectangle((width * x, y, width * (x + 0.30), y + 6), fill="#3c4144")

    return worn(image, 61, "#8e5f42", 0.98, 0.12)


def label(box, colour, seed, picture):
    image = blank(box, CREAM)
    draw = ImageDraw.Draw(image)
    width, height = image.size
    draw.rectangle((0, 0, width - 1, height - 1), outline="#77786f", width=8)
    draw.rectangle((8, height * 0.72, width - 9, height - 9), fill=colour)
    picture(draw, width / 2, height * 0.40, 34, colour, CREAM)

    return worn(image, seed, "#a59c8c", 1.1, 0.06)


def paint():
    sheet = Image.new("RGB", (SIZE * SCALE,) * 2, "white")
    parts = {BOARD: board(), CLOTH: cloth(), BLADE: blade(), SIDE: side(), DOOR: door(), LEFT: label(LEFT, "#2f7280", 71, leaf), RIGHT: label(RIGHT, "#a34a2f", 81, cup)}

    for box, picture in parts.items():
        sheet.paste(picture, (box[0] * SCALE, box[1] * SCALE))

    return sheet.resize((SIZE, SIZE), Image.Resampling.BOX)


def etc(path, sheet):
    import etcpak

    head = path.read_bytes()[:10]
    levels = head[8]
    out = bytearray(head)

    for level in range(levels):
        size = max(SIZE >> level, 1)
        pixels = sheet.resize((size, size), Image.Resampling.BOX).convert("RGBA")
        side = max(size, 4)
        data = etcpak.compress_etc2_rgb(pixels.resize((side, side), Image.Resampling.NEAREST).tobytes(), side, side)
        out += struct.pack("<I", len(data)) + data

    return bytes(out)


def main():
    target = Path(sys.argv[1])
    sheet = paint()
    data = etc(target / "japan_shopfront.etc", sheet)
    sheet.save(target / "japan_shopfront.jpg", quality=92, subsampling=0)
    (target / "japan_shopfront.etc").write_bytes(data)


if __name__ == "__main__":
    main()
