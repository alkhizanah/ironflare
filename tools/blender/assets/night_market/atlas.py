"""Paint metalwork, storefront enclosures and glazing for the night market."""

import math
import random
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter
import numpy as np
from interchange import enclosure, facade, skyline, tactile
from finishes import alloy, concrete, enamel, finish_patch, glazing, room_light

out = Path(sys.argv[1])
out.mkdir(parents=True, exist_ok=True)
for style, (name, hue, accent) in enumerate(
    [
        ("arcade", (28, 230, 255), (250, 78, 177)),
        ("market", (255, 61, 158), (255, 179, 76)),
        ("relay", (142, 103, 255), (34, 236, 255)),
    ]
):
    rng = random.Random(91 + style)
    base = Image.new("RGB", (512, 512), (35, 32, 49))
    d = ImageDraw.Draw(base)
    # Recessed composite panels, drainage slots, fasteners and inspection markings.
    for row in range(4):
        for col in range(4):
            x, y = col * 64, row * 64
            v = rng.randint(37, 53)
            d.rounded_rectangle(
                (x + 1, y + 1, x + 62, y + 62),
                3,
                (v, v - 4, v + 10),
                outline=(73, 66, 87),
            )
            d.line((x + 5, y + 58, x + 56, y + 58), fill=(22, 20, 32), width=2)
            for dx, dy in ((5, 5), (58, 5), (5, 54), (58, 54)):
                d.point((x + dx, y + dy), fill=(128, 123, 139))
            if (col + row) % 3 == 1:
                for j in range(5):
                    d.line(
                        (x + 13, y + 16 + j * 4, x + 52, y + 16 + j * 4),
                        fill=(23, 23, 33),
                        width=2,
                    )
            if row == 3 or col == 2:
                d.rectangle((x + 8, y + 43, x + 18, y + 44), fill=(134, 105, 91))
    # A continuous bank of individually glazed rooms, inset framing and blinds.
    d.rectangle((256, 0, 511, 255), fill=(19, 19, 34))
    for row in range(6):
        for col in range(8):
            x, y = 259 + col * 32, 4 + row * 42
            lit = rng.random() < (0.70 if style != 2 else 0.61)
            pane = (
                rng.choice(
                    [(246, 169, 86), (255, 211, 136), (193, 111, 75), (240, 184, 125)]
                )
                if lit
                else (49, 46, 69)
            )
            if style == 2 and lit and col % 4 == 1:
                pane = (85, 154, 181)
            if style == 1 and row % 3 == 1:
                pane = (52, 45, 60)
            if style == 0 and col % 4 == 1 and row > 1:
                pane = (47, 41, 59)
            d.rectangle((x, y, x + 25, y + 33), fill=pane)
            # A mix of open blinds, interior partitions and silhouetted window frames.
            if lit:
                for py in range(0, 33):
                    shade = 0.85 + 0.15 * (1 - py / 34)
                    d.line(
                        (x, y + py, x + 25, y + py),
                        fill=tuple(int(c * shade) for c in pane),
                    )
                if (row + 2 * col + style) % 4 == 0:
                    d.rectangle(
                        (x + 2, y + 19, x + 5, y + 33),
                        fill=tuple(int(c * 0.51) for c in pane),
                    )
                    d.line(
                        (x + 1, y + 19, x + 19, y + 19),
                        fill=tuple(int(c * 0.56) for c in pane),
                        width=2,
                    )
            for j in range((col * 2 + row + style) % 8 + 1):
                d.line(
                    (x, y + j * 4, x + 25, y + j * 4),
                    fill=tuple(int(k * 0.63) for k in pane),
                )
            d.line((x + 14, y, x + 14, y + 33), fill=(49, 39, 48), width=2)
            d.rectangle((x - 1, y + 34, x + 27, y + 37), fill=(65, 60, 78))
    base.paste(enclosure((326, 144), style), (0, 256))
    base.paste(enclosure((186, 144), (style + 1) % 4), (326, 256))
    # Walkway diamond plate and strips. Keep borders inset for lower mip levels.
    d.rectangle((0, 402, 255, 511), fill=(54, 51, 71))
    for j in range(7):
        for i in range(16):
            x = i * 18 + (j % 2) * 8
            y = 407 + j * 15
            d.line((x, y, x + 6, y + 4), fill=(82, 79, 97), width=2)
    for i, color in enumerate(
        [
            (33, 29, 47),
            (64, 55, 78),
            (98, 82, 100),
            hue,
            accent,
            (255, 204, 142),
            (148, 135, 158),
            (16, 15, 23),
        ]
    ):
        x = 256 + i * 32
        d.rectangle((x, 403, x + 31, 511), fill=color)
    # Stamped panels at walking distance with a service hatch, worn lips and trench slots.
    d.rounded_rectangle(
        (4, 405, 250, 508), 5, fill=(62, 60, 75), outline=(102, 94, 111), width=2
    )
    d.line((7, 505, 247, 505), fill=(26, 25, 35), width=3)
    for k in range(3):
        xx = 9 + k * 76
        d.rounded_rectangle((xx, 410, xx + 70, 502), 4, outline=(38, 35, 48), width=2)
        for j in range(5):
            d.line(
                (xx + 6 + j * 12, 419, xx + 10 + j * 12, 415),
                fill=(84, 79, 91),
                width=2,
            )
        if k == 1:
            d.rounded_rectangle(
                (xx + 15, 436, xx + 54, 476), 5, fill=(49, 46, 61), outline=(92, 85, 99)
            )
            for j in range(7):
                d.line(
                    (xx + 21, 441 + j * 4, xx + 48, 441 + j * 4),
                    fill=(30, 29, 38),
                    width=2,
                )
    d.rectangle((232, 406, 241, 420), fill=(49, 237, 255))
    d.rectangle((243, 406, 252, 420), fill=(255, 79, 173))
    finish_patch(base, (1, 1, 255, 255), enamel, 31 + style)
    finish_patch(base, (256, 1, 511, 255), glazing, 64 + style)
    finish_patch(base, (2, 404, 232, 509), enamel, 90 + style)
    # Split the block materials by district rather than tinting the entire frame.
    cladding = [
        ((4, 11, 14), (104, 134, 142)),
        ((12, 10, 8), (161, 137, 109)),
        ((4, 8, 11), (111, 125, 135)),
    ]
    base.paste(alloy(base.crop((0, 0, 256, 256)), *cladding[style]), (0, 0))
    facade(base, style)
    base.paste(room_light(base.crop((256, 0, 512, 256))), (256, 0))
    # The neutral gallery treads remain noticeably lighter than the underside and facades.
    deck_area = (0, 402, 232, 512)
    base.paste(
        alloy(base.crop(deck_area), (14, 22, 24), (146, 164, 163), pivot=60),
        deck_area[:2],
    )
    d = ImageDraw.Draw(base)
    # Separate black weather seals, structural steel, and exposed aluminium in silhouette.
    for slot, col in [
        (0, (13, 20, 23)),
        (1, (38, 51, 56)),
        (2, (100, 111, 112)),
        (6, (171, 177, 168)),
        (7, (7, 12, 14)),
    ]:
        x = 256 + slot * 32
        for k in range(109):
            brush = 0.91 + 0.09 * math.sin(math.pi * k / 109)
            d.line(
                (x, 403 + k, x + 31, 403 + k), fill=tuple(int(v * brush) for v in col)
            )
    # Ribbed box girders catch rows of narrow highlights across the dark gallery soffits.
    for slot in (1, 2):
        x = 256 + slot * 32
        for y in range(416, 500, 17):
            d.rectangle((x + 2, y, x + 29, y + 3), fill=(24, 37, 42))
            d.line((x + 3, y + 4, x + 28, y + 4), fill=(91, 113, 117))
    for x in range(6, 228, 18):
        d.polygon(
            [(x, 488), (x + 6, 488), (x + 12, 498), (x + 6, 498)], fill=(146, 122, 78)
        )
    arr = np.array(base).astype(np.int16)
    arr += np.random.default_rng(13).normal(0, 2.6, (512, 512, 1)).astype(np.int16)
    Image.fromarray(np.uint8(np.clip(arr, 0, 255))).save(
        out / (name + ".jpg"), quality=93, subsampling=0
    )

# Asphalt aggregate and brushed covers, with short streaks of reflected storefront lighting.
rng = random.Random(343)
base = Image.new("RGB", (512, 512), (44, 40, 53))
d = ImageDraw.Draw(base)
for row in range(4):
    for col in range(4):
        x, y = col * 128, row * 128
        v = rng.randrange(40, 49)
        d.rectangle(
            (x + 1, y + 1, x + 126, y + 126),
            fill=(v, v - 3, v + 10),
            outline=(65, 59, 75),
        )
        d.line((x + 3, y + 3, x + 125, y + 3), fill=(72, 65, 80))
        for dx, dy in [(5, 5), (122, 5), (5, 122), (122, 122)]:
            d.ellipse((x + dx, y + dy, x + dx + 2, y + dy + 2), fill=(28, 27, 35))
for y in (35, 165, 326, 460):
    x = rng.randrange(50, 380)
    d.rectangle((x, y, x + 64, y + 24), fill=(37, 35, 45), outline=(81, 73, 84))
    for i in range(12):
        d.line(
            (x + 5 + i * 5, y + 4, x + 3 + i * 5, y + 19), fill=(20, 20, 26), width=2
        )
for x in (22, 485):
    for y in range(18, 512, 68):
        d.rectangle((x, y, x + 2, y + 28), fill=(106, 95, 95))
glow = Image.new("RGB", base.size)
p = ImageDraw.Draw(glow)
for cx, cy, hue in [(134, 161, (16, 89, 115)), (386, 364, (99, 24, 72))]:
    for i in range(90):
        y = cy + rng.randrange(-68, 69)
        x = cx + rng.gauss(0, 18)
        p.line(
            (x, y, x + rng.randrange(2, 28), y),
            fill=tuple(int(v * rng.uniform(0.3, 1)) for v in hue),
        )
from PIL import ImageChops

base = concrete(ImageChops.add(base, glow.filter(ImageFilter.GaussianBlur(3))))
# Grazing sky glints stop at metal cover lips; the surrounding concrete stays matte.
d = ImageDraw.Draw(base)
for row in range(4):
    for col in range(4):
        if (row + 2 * col) % 3:
            continue
        x = col * 128
        y = row * 128
        d.line((x + 9, y + 3, x + 34, y + 3), fill=(86, 85, 94))
        d.line((x + 3, y + 7, x + 3, y + 18), fill=(71, 70, 80))

arr = np.array(base).astype(np.int16)
arr += np.random.default_rng(12).normal(0, 3.6, (512, 512, 1)).astype(np.int16)
# The floor mesh carries the low-frequency light pools in its vertices. This tile
# supplies the high-frequency concrete and wet metal information at its original scale.
lum = arr @ np.array((0.2126, 0.7152, 0.0722))
surface = np.clip(112 + (lum - 39) * 2.15, 39, 226)
base = np.repeat(surface[:, :, None], 3, axis=2)
base += np.array((-3, 1, 2))
# Broken wet highlights are easiest to read adjacent to a bright storefront.
fy, fx = np.mgrid[:512, :512]
rough = (
    np.asarray(
        Image.fromarray(
            np.random.default_rng(87).integers(0, 256, (108, 65), np.uint8)
        ).resize((512, 512), Image.Resampling.BICUBIC),
        dtype=float,
    )
    / 255
)
glint = np.maximum(0, rough - 0.52) * 27 * (0.5 + 0.5 * np.sin(0.017 * fx + 0.006 * fy))
base += glint[:, :, None]
paving = Image.fromarray(np.uint8(np.clip(base, 0, 255)))
tactile(paving)
paving.save(out / "paving.jpg", quality=92, subsampling=0)

# A seamless cylindrical skyline behind the fully modeled playable block.
h, w = 1024, 2048
fy, fx = np.mgrid[0:h, 0:w]
a = fx * math.tau / w
haze = np.clip(fy / 512, 0, 1) ** 1.6
mist = (
    0.47 + 0.24 * np.sin(a * 3) + 0.13 * np.sin(a * 9 + 0.3) + 0.08 * np.cos(a * 17)
) * haze
rgb = np.stack(
    [8 + 24 * haze + 12 * mist, 7 + 11 * haze + 8 * mist, 20 + 24 * haze + 20 * mist],
    axis=-1,
)
sky = Image.fromarray(np.uint8(rgb))
d = ImageDraw.Draw(sky)
rng = random.Random(407)
for i in range(600):
    x = rng.randrange(w)
    y = rng.randrange(435)
    v = rng.randrange(34, 99)
    d.point((x, y), fill=(v, v - 5, v + 14))
for plane in range(2):
    x = 0
    while x < w:
        span = rng.randrange(10, 33)
        y = rng.randrange(310, 440) + plane * 25
        face = (19 + plane * 2, 16 + plane * 2, 34 + plane * 3)
        d.rectangle((x, y, x + span, 600), fill=face)
        for xx in range(x + 2, x + span - 2, 4):
            for yy in range(y + 3, 520, 6):
                if rng.random() < 0.33:
                    d.line(
                        (xx, yy, xx + 1, yy),
                        fill=rng.choice([(118, 86, 86), (80, 62, 88), (99, 99, 127)]),
                    )
        x += span + rng.randrange(1, 7)
skyline(sky)
sky.save(out / "night_sky.png")
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tracks"))
from sky import bake

bake(out / "night_sky.png", "night_market")

from shop_atlas import paint

paint(out)

# Vertical load-bearing steel at player height. An exposed splice catches the street light.
pier = Image.new("RGB", (128, 512))
d = ImageDraw.Draw(pier)
for x in range(128):
    face = 62 + int(11 * math.cos((x - 24) / 128 * math.pi))
    d.line((x, 0, x, 511), fill=(face - 8, face + 1, face + 4))
for x in (4, 8, 117, 121):
    d.line(
        (x, 1, x, 409), fill=(29, 36, 38) if x in (4, 117) else (110, 118, 114), width=2
    )
d.rectangle((10, 198, 116, 205), fill=(32, 39, 40))
d.line((11, 196, 115, 196), fill=(114, 119, 111))
for y in (12, 189, 211, 387):
    for x in (15, 110):
        d.ellipse((x - 3, y - 3, x + 3, y + 3), fill=(30, 35, 37))
        d.ellipse((x - 2, y - 2, x + 2, y + 1), fill=(128, 132, 124))
pier = enamel(pier, 376)
pier.save(out / "pier.jpg", quality=93, subsampling=0)
