"""Print the paper goods, signs and cloths of the Suburb shops.

python3 papers.py <output directory>

Nothing here carries writing. Boards are plain painted wood, cloths are striped
or hemmed, and the small papers inside the shops are pictures.
"""
import math
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

SIGN = (2048, 256)
CLOTH = (2048, 380)

INK, CREAM, RED, TEAL, BROWN = "#2a1c16", "#fff1d6", "#c83e2c", "#245c6e", "#4a2e1e"
PALE = "#ece4d2"

SHOPS = {
    "ramen": dict(board="#a2301f", trim="#e9c9a0", cloth=TEAL, cloth_ink="#f3ead6", motif="hem", panels=4),
    "barber": dict(board=PALE, trim=TEAL, cloth=PALE, cloth_ink=TEAL, motif="stripes", panels=1),
    "books": dict(board=BROWN, trim="#b98f58", cloth="#6e3a26", cloth_ink="#d9bd8c", motif="hem", panels=5),
    "store": dict(board="#ddd3bf", trim="#59605f", cloth="#a93b2a", cloth_ink=CREAM, motif="stripes", panels=1),
    "greens": dict(board=TEAL, trim="#dccfae", cloth=PALE, cloth_ink=TEAL, motif="scallop", panels=1),
    "cafe": dict(board="#5a2f1e", trim="#c79c62", cloth="#7a3b29", cloth_ink="#e8d3ad", motif="pinstripe", panels=1),
    "flowers": dict(board="#e4dccb", trim="#7f9a8e", cloth=TEAL, cloth_ink=CREAM, motif="scallop", panels=1),
    "tailor": dict(board="#4d5659", trim="#8f8a7a", cloth="#3d464a", cloth_ink="#8d9492", motif="slats", panels=1),
}


def rgb(text):
    return tuple(int(text[i:i + 2], 16) for i in (1, 3, 5))


def grain(image, amount, seed, soft=1.2):
    rng = np.random.default_rng(seed)
    noise = Image.fromarray(np.uint8(np.clip(rng.normal(128, 60, image.size[::-1]), 0, 255)))
    noise = np.asarray(noise.filter(ImageFilter.GaussianBlur(soft)), float) - 128
    pixels = np.asarray(image, float) * (1 + amount * noise[:, :, None] / 128)

    return Image.fromarray(np.uint8(np.clip(pixels, 0, 255)))


def bowl(d, x, y, r, ink, ground):
    d.pieslice((x - r, y - r * 0.95, x + r, y + r * 0.95), 0, 180, fill=ink)
    d.rectangle((x - r * 0.42, y + r * 0.82, x + r * 0.42, y + r * 1.02), fill=ink)
    d.rectangle((x - r * 1.08, y - r * 0.10, x + r * 1.08, y + r * 0.06), fill=ink)
    d.line((x - r * 0.72, y + r * 0.34, x + r * 0.72, y + r * 0.34), fill=ground, width=max(int(r * 0.09), 2))

    for k in (-0.45, 0.0, 0.45):
        points = [(x + r * (k + 0.10 * math.sin(t * 6.283)), y - r * (0.28 + 0.62 * t)) for t in np.linspace(0, 1, 24)]
        d.line(points, fill=ink, width=max(int(r * 0.12), 2), joint="curve")


def swirl(d, x, y, r, ink, ground):
    points = []

    for k in range(16):
        turn, reach = k * math.pi / 8, r * (0.92 if k % 2 else 0.78)
        points.append((x + reach * math.cos(turn), y + reach * math.sin(turn)))

    d.polygon(points, fill=ink)
    curl = [(x + r * 0.055 * t * math.cos(t), y + r * 0.055 * t * math.sin(t)) for t in np.linspace(0.6, 10.2, 90)]
    d.line(curl, fill=ground, width=max(int(r * 0.13), 2), joint="curve")


def fruit(d, x, y, r, ink, ground):
    for side in (-1, 1):
        d.ellipse((x + side * r * 0.32 - r * 0.52, y - r * 0.45, x + side * r * 0.32 + r * 0.52, y + r * 0.85), fill=ink)

    d.line((x, y - r * 0.36, x + r * 0.10, y - r * 0.80), fill=ink, width=max(int(r * 0.13), 3))
    d.chord((x + r * 0.10, y - r * 0.98, x + r * 0.70, y - r * 0.38), 160, 340, fill=ink)
    d.arc((x - r * 0.62, y - r * 0.22, x + r * 0.10, y + r * 0.62), 150, 230, fill=ground, width=max(int(r * 0.10), 2))


def pear(d, x, y, r, ink, ground):
    d.ellipse((x - r * 0.66, y - r * 0.20, x + r * 0.66, y + r * 0.90), fill=ink)
    d.ellipse((x - r * 0.38, y - r * 0.68, x + r * 0.38, y + r * 0.40), fill=ink)
    d.line((x, y - r * 0.60, x - r * 0.10, y - r * 0.98), fill=ink, width=max(int(r * 0.13), 3))
    d.arc((x - r * 0.48, y, x + r * 0.2, y + r * 0.70), 130, 210, fill=ground, width=max(int(r * 0.10), 2))


def cup(d, x, y, r, ink, ground):
    d.arc((x + r * 0.30, y - r * 0.12, x + r * 1.0, y + r * 0.48), 270, 100, fill=ink, width=max(int(r * 0.15), 3))
    d.pieslice((x - r * 0.72, y - r * 0.85, x + r * 0.66, y + r * 0.72), 0, 180, fill=ink)
    d.rectangle((x - r * 0.72, y - r * 0.16, x + r * 0.66, y - r * 0.04), fill=ink)
    d.rounded_rectangle((x - r * 0.95, y + r * 0.78, x + r * 0.90, y + r * 0.92), int(r * 0.07), fill=ink)

    for k in (-0.26, 0.20):
        points = [(x + r * (k + 0.09 * math.sin(t * 6.283)), y - r * (0.32 + 0.56 * t)) for t in np.linspace(0, 1, 24)]
        d.line(points, fill=ink, width=max(int(r * 0.12), 2), joint="curve")


def flower(d, x, y, r, ink, ground):
    for k in range(6):
        turn = k * math.pi / 3
        px, py = x + math.cos(turn) * r * 0.56, y + math.sin(turn) * r * 0.56
        d.ellipse((px - r * 0.37, py - r * 0.37, px + r * 0.37, py + r * 0.37), fill=ink)

    d.ellipse((x - r * 0.30, y - r * 0.30, x + r * 0.30, y + r * 0.30), fill=ground)
    d.ellipse((x - r * 0.15, y - r * 0.15, x + r * 0.15, y + r * 0.15), fill=ink)


def leaf(d, x, y, r, ink, ground):
    side = [(x + r * 0.46 * math.sin(math.pi * t), y - r * 0.9 + r * 1.6 * t) for t in np.linspace(0, 1, 30)]
    other = [(2 * x - px, py) for px, py in reversed(side)]
    d.polygon(side + other, fill=ink)
    d.line((x, y - r * 0.55, x, y + r * 0.95), fill=ground, width=max(int(r * 0.08), 2))
    d.line((x, y + r * 0.66, x, y + r * 0.95), fill=ink, width=max(int(r * 0.10), 2))


ICONS = dict(bowl=bowl, swirl=swirl, apple=fruit, pear=pear, cup=cup, flower=flower, leaf=leaf)


def soft(size, seed, blur, stretch=1):
    """Smooth noise from 0 to 1, drawn long along x when stretched."""
    rng = np.random.default_rng(seed)
    small = Image.fromarray(np.uint8(rng.uniform(0, 255, (size[1], max(size[0] // stretch, 1)))))
    noise = np.asarray(small.resize(size, Image.Resampling.BICUBIC).filter(ImageFilter.GaussianBlur(blur)), float)

    return np.clip((noise - noise.min()) / (np.ptp(noise) + 1e-6), 0, 1)


def sign(shop, seed):
    """Three painted boards in a wooden frame, sun faded, chipped and rain marked."""
    width, height = SIGN
    paint, trim = np.array(rgb(shop["board"]), float), np.array(rgb(shop["trim"]), float)
    x, y = np.arange(width)[None, :], np.arange(height)[:, None]
    edge = np.minimum(np.minimum(x, width - 1 - x), np.minimum(y, height - 1 - y))
    face = edge >= 26
    grey = paint.mean()
    faded = (paint * 0.74 + grey * 0.26) * 1.03 + 6
    wood = np.array((139, 116, 92), float)
    long_grain, blotch = soft(SIGN, seed, 1.2, 40), soft(SIGN, seed + 3, 46, 3)
    sunned = np.clip(0.20 + 0.75 * (blotch - 0.35) + 0.45 * np.exp(-(edge - 26) / 26.0) + 0.25 * (1 - y / height), 0, 0.75)
    board = (paint * (1 - sunned[:, :, None]) + faded * sunned[:, :, None]) * (0.90 if grey > 180 else 1.0)

    for i in range(3):
        here = (x >= width * i // 3) & (x < width * (i + 1) // 3)
        board *= np.where(here, (1.0, 0.92, 1.05)[(i + seed) % 3], 1)[:, :, None]

    pixels = np.where(face[:, :, None], board, trim * 0.90) * (0.94 + 0.11 * long_grain)[:, :, None]

    for seam in (width // 3, 2 * width // 3):
        near = np.abs(x - seam) * np.ones_like(y)
        pixels *= (1 - 0.72 * np.exp(-near / 3.6) * face)[:, :, None]
        pixels *= (1 + 0.16 * np.exp(-np.abs(near - 9) / 3.0) * face)[:, :, None]

    pixels *= (1 - 0.66 * np.exp(-np.abs(edge - 28) / 5.0))[:, :, None]
    pixels *= (1 + 0.16 * np.exp(-np.abs(edge - 5) / 4.0))[:, :, None]
    seam_far = np.minimum(np.abs(x - width // 3), np.abs(x - 2 * width // 3)) * np.ones_like(y)
    chips = soft(SIGN, seed + 1, 2.6, 6) + 0.40 * np.exp(-edge / 9.0) + 0.24 * np.exp(-np.abs(edge - 34) / 12.0) + 0.16 * np.exp(-seam_far / 16.0) + 0.10 * (y / height)
    bare = np.clip((chips - 0.90) / 0.05, 0, 1)[:, :, None]
    lip = np.clip((np.roll(bare, 4, 0) - bare), 0, 1)
    pixels = pixels * (1 - bare) + wood * (0.75 + 0.45 * long_grain)[:, :, None] * bare
    pixels *= 1 + 0.30 * lip
    streaks = soft((width, 9), seed + 2, 0, 22)[4][None, :]
    pixels *= (1 - 0.19 * np.clip((streaks - 0.58) / 0.3, 0, 1) * (1 - y / height * 0.5))[:, :, None]
    pixels *= (1.12 - 0.30 * np.clip(y / height, 0, 1) ** 1.6 - 0.46 * np.exp(-y / 22.0) - 0.34 * np.exp(-(height - y) / 26.0))[:, :, None]

    for px in (60, width // 3 - 38, width // 3 + 38, 2 * width // 3 - 38, 2 * width // 3 + 38, width - 60):
        for py in (62, height - 62):
            far = np.hypot(x - px, y - py)
            pixels *= (1 - 0.70 * np.clip((10 - far) / 3, 0, 1))[:, :, None]
            drip = np.exp(-np.abs(x - px) / 6.0) * np.clip((y - py) / 8.0, 0, 1) * np.exp(-np.clip(y - py, 0, None) / 60.0)
            pixels *= (1 - 0.34 * drip[:, :, None] * np.array((0.6, 0.9, 1.0)))

    return Image.fromarray(np.uint8(np.clip(pixels, 0, 255)))


def cloth(shop):
    width, height = CLOTH
    motif, ink = shop["motif"], shop["cloth_ink"]
    base = np.array(rgb(shop["cloth"]), float)
    x = np.linspace(0, 1, width)[None, :, None]
    y = np.linspace(0, 1, height)[:, None, None]
    fold = (0.13 * np.sin(x * 61) + 0.07 * np.sin(x * 143 + 1.7)) * (motif != "slats")
    light = (1.10 - 0.16 * y + fold * (0.5 + 0.9 * y)) * (1 - 0.62 * np.exp(-y / 0.17)) * (1 - 0.22 * np.exp(-(1 - y) / 0.05))
    image = Image.new("RGB", (width, height), shop["cloth"])
    draw = ImageDraw.Draw(image)

    if motif == "stripes":
        step = width / 17

        for i in range(0, 17, 2):
            draw.rectangle((step * i, 0, step * (i + 1), height), fill=ink)
    elif motif == "pinstripe":
        for i in range(1, 24):
            draw.rectangle((width / 24 * i - 7, 0, width / 24 * i + 7, height), fill=ink)
    elif motif == "scallop":
        step = width / 20
        draw.rectangle((0, height - 60, width, height), fill=ink)

        for i in range(20):
            draw.ellipse((step * i, height - 104, step * (i + 1), height - 16), fill=ink)
    elif motif == "slats":
        for low in range(0, height, 38):
            draw.rectangle((0, low, width, low + 9), fill="#1f2628")
            draw.rectangle((0, low + 9, width, low + 13), fill=ink)
    else:
        draw.rectangle((0, height - 74, width, height - 46), fill=ink)
        draw.rectangle((0, height - 30, width, height - 20), fill=ink)

    pixels = np.asarray(image, float)

    if motif != "slats":
        bleach = (0.10 + 0.34 * soft(CLOTH, len(motif), 50, 2) + 0.16 * np.exp(-(1 - y[:, :, 0]) / 0.12))[:, :, None]
        pixels = pixels * (1 - bleach) + (pixels.mean(2, keepdims=True) * 0.8 + 38) * bleach

    image = grain(Image.fromarray(np.uint8(np.clip(pixels * light, 0, 255))), 0.035, 9, 0.8)

    if motif == "slats":
        return image

    draw = ImageDraw.Draw(image)
    dark = tuple(int(c * 0.30) for c in rgb(shop["cloth"]))

    for i in range(1, shop["panels"]):
        middle = width / shop["panels"] * i
        draw.polygon(((middle - 2, 40), (middle + 2, 40), (middle + 8, height), (middle - 8, height)), fill=dark)

    draw.rectangle((0, 0, width, 26), fill="#6d4a2c")
    draw.rectangle((0, 24, width, 32), fill="#2c1c10")

    return image


def strip(icon, colour, seed):
    image = grain(Image.new("RGB", (150, 400), "#f4e7c4"), 0.05, seed)
    draw = ImageDraw.Draw(image)

    draw.rectangle((0, 0, 149, 34), fill=colour)
    ICONS[icon](draw, 75, 215, 58, colour, "#f4e7c4")

    return image


def poster_noodles():
    image = grain(Image.new("RGB", (420, 600), "#e9f0ec"), 0.03, 2)
    draw = ImageDraw.Draw(image)

    draw.rectangle((0, 0, 419, 599), outline=TEAL, width=18)
    draw.rectangle((0, 0, 419, 96), fill=TEAL)
    draw.rectangle((0, 520, 419, 599), fill=RED)
    draw.ellipse((50, 160, 370, 460), fill="#f7f3e8", outline=TEAL, width=10)
    draw.ellipse((84, 194, 336, 426), fill="#c9813a")
    draw.arc((110, 220, 310, 400), 20, 200, fill="#efcf86", width=20)
    draw.arc((130, 250, 300, 400), 40, 230, fill="#f4dc9c", width=16)
    draw.ellipse((228, 216, 312, 300), fill="#fbf5e6")
    draw.ellipse((248, 236, 292, 280), fill="#e59a35")
    draw.polygon(((110, 260), (190, 222), (206, 260), (124, 300)), fill="#2f4a3a")
    draw.ellipse((170, 330, 240, 390), fill="#a4513a")

    return image


def poster_dumpling():
    image = grain(Image.new("RGB", (420, 600), "#f3e6cc"), 0.03, 5)
    draw = ImageDraw.Draw(image)

    draw.rectangle((0, 0, 419, 210), fill=RED)
    bowl(draw, 210, 118, 74, CREAM, RED)
    draw.ellipse((36, 290, 384, 530), fill="#fffaf0", outline="#7a1f14", width=8)

    for i in range(5):
        x = 70 + i * 50
        draw.pieslice((x, 352, x + 96, 476), 180, 360, fill="#d99a4e", outline="#8a4d1d", width=5)
        draw.rectangle((x + 6, 412, x + 88, 432), fill="#a4621f")

    return image


def tag(icon, colour):
    image = grain(Image.new("RGB", (300, 200), "#fbf3df"), 0.04, len(icon))
    draw = ImageDraw.Draw(image)

    draw.rectangle((8, 8, 291, 191), outline=colour, width=14)
    ICONS[icon](draw, 150, 100, 58, colour, "#fbf3df")

    return image


def main(target):
    target.mkdir(parents=True, exist_ok=True)

    for i, (name, shop) in enumerate(SHOPS.items()):
        sign(shop, 10 * i + 3).save(target / f"{name}_sign.png")
        cloth(shop).save(target / f"{name}_cloth.png")

    for i, icon in enumerate(("bowl", "swirl", "bowl", "cup", "bowl", "swirl", "cup", "bowl")):
        strip(icon, (RED, TEAL, BROWN)[i % 3], i).save(target / f"menu_{i}.png")

    for i, icon in enumerate(("apple", "pear", "leaf", "apple")):
        tag(icon, (RED, BROWN, TEAL, RED)[i]).save(target / f"price_{i}.png")

    poster_noodles().save(target / "poster_noodles.png")
    poster_dumpling().save(target / "poster_dumpling.png")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
