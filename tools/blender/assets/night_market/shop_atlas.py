"""Street-facing service bays, lit windows and coated steel enclosures."""

import math
import random
from PIL import Image, ImageDraw
import numpy as np
from interchange import enclosure
from finishes import alloy, enamel, glazing, room_light


def paint(out):
    # Draw at twice the UV layout resolution to resolve cabinet edges in closeups.
    s = 2
    sheet = Image.new("RGB", (512 * s, 512 * s), (27, 24, 36))
    rng = random.Random(620)

    def patch(box, background):
        x, y, w, h = box
        return Image.new("RGB", (w * s, h * s), background)

    def paste(im, x, y):
        sheet.paste(im, (x * s, y * s))

    for i in range(4):
        paste(enclosure((128 * s, 80 * s), i), (i % 2) * 128, (i // 2) * 80)
    paste(enclosure((192 * s, 66 * s), 1), 0, 445)
    # Four corner-lit street-level room panels with pipework, vents and roller shutters.
    for i in range(4):
        x, y = 256 + (i % 2) * 128, (i // 2) * 80
        im = patch((x, y, 128, 80), (43, 37, 52))
        d = ImageDraw.Draw(im)

        def rect(box, c):
            d.rectangle(tuple(v * s for v in box), fill=c)

        rect((2, 3, 125, 77), (69, 62, 75))
        rect((5, 5, 122, 75), (28, 26, 37))
        rect((8, 8, 34, 70), (56, 54, 67))
        for row in range(10):
            rect((10, 14 + row * 5, 31, 16 + row * 5), (34, 31, 40))
        rect((38, 8, 117, 41), (18, 17, 28))
        for col in range(5):
            px = 40 + col * 15
            amber = rng.choice(
                [(255, 202, 108), (241, 163, 80), (206, 125, 81), (86, 65, 76)]
            )
            rect((px, 11, px + 12, 37), amber)
            rect((px, 20, px + 12, 21), tuple(int(v * 0.68) for v in amber))
            if col % 2 == i % 2:
                rect((px + 6, 26, px + 9, 37), (92, 72, 75))
        for col in range(3):
            px = 39 + col * 26
            rect((px, 46, px + 24, 68), (57, 49, 61))
            rect((px + 2, 48, px + 21, 62), (40, 35, 46))
        rect(
            (37, 72, 112, 73),
            [(81, 168, 174), (235, 126, 170), (247, 169, 89), (85, 104, 163)][i],
        )
        # Shelved goods, privacy fins and an illuminated counter identify street shops at eye level.
        counters = [(57, 137, 134), (160, 80, 57), (184, 139, 81), (75, 111, 146)]
        rect((38, 44, 117, 47), (144, 141, 122))
        for bay in range(3):
            px = 39 + bay * 26
            rect((px + 1, 50, px + 22, 62), counters[i])
            rect((px + 3, 60, px + 21, 61), tuple(int(v * 0.65) for v in counters[i]))
        for bay in (0, 2, 4):
            px = 40 + bay * 15
            rect((px, 30, px + 12, 31), (58, 48, 49))
            for item in range(3):
                bx = px + 1 + item * 4
                rect((bx, 24 + item % 2, bx + 2, 29), counters[(i + item) % 4])
        # Pool warm light on the lintel and sill rather than washing the entire wall.
        a = np.asarray(glazing(enamel(im, 453 + i), 173 + i), dtype=float).copy()
        yy, xx = np.mgrid[: a.shape[0], : a.shape[1]]
        field = np.exp(-(((xx / s - 76) / 42) ** 4) - ((yy / s - 41) / 11) ** 2)
        a += field[:, :, None] * np.array((83, 46, 12))
        im = room_light(Image.fromarray(np.uint8(np.clip(a, 0, 255))))
        paste(im, x, y)
    # Service panels and vent housings. Real seams and fins remain on the close models.
    for i in range(4):
        im = patch((0, 0, 128, 96), (40, 36, 50))
        d = ImageDraw.Draw(im)
        for j in range(3):
            x = 2 + j * 41
            d.rounded_rectangle(
                (x * s, 3 * s, (x + 39) * s, 92 * s),
                5 * s,
                fill=(57 + 2 * j, 50 + 2 * j, 65 + 2 * j),
                outline=(97, 85, 100),
                width=2 * s,
            )
            d.rounded_rectangle(
                ((x + 3) * s, 8 * s, (x + 36) * s, 87 * s),
                3 * s,
                outline=(27, 24, 34),
                width=2 * s,
            )
            if (j + i) % 3 == 0:
                for k in range(12):
                    d.line(
                        ((x + 7) * s, (17 + k * 5) * s, (x + 32) * s, (17 + k * 5) * s),
                        fill=(28, 27, 35),
                        width=2 * s,
                    )
            else:
                d.line(
                    ((x + 6) * s, 30 * s, (x + 17) * s, 19 * s, (x + 29) * s, 19 * s),
                    fill=(115, 101, 111),
                    width=s,
                )
            for dx, dy in [(5, 7), (34, 7), (5, 87), (34, 87)]:
                d.ellipse(
                    ((x + dx) * s, dy * s, (x + dx) * s + 3, dy * s + 3),
                    fill=(156, 146, 156),
                )
        shade = [
            ((4, 10, 11), (120, 139, 143)),
            ((8, 12, 13), (141, 154, 150)),
            ((12, 10, 7), (146, 129, 109)),
            ((5, 11, 15), (115, 134, 148)),
        ][i]
        panel = alloy(enamel(im, 72 + i), *shade)
        d = ImageDraw.Draw(panel)
        # Painted service doors with recessed kick plates and a district identification band.
        stripe = [(86, 151, 157), (148, 161, 139), (182, 125, 68), (108, 130, 162)][i]
        for j in range(3):
            x = (4 + j * 41) * s
            d.polygon(
                [(x, 11 * s), (x + 29 * s, 11 * s), (x + 23 * s, 18 * s), (x, 18 * s)],
                fill=stripe,
            )
            d.rectangle((x + 3 * s, 73 * s, x + 30 * s, 79 * s), fill=(37, 44, 46))
            d.line(
                (x + 3 * s, 73 * s, x + 30 * s, 73 * s), fill=(126, 133, 123), width=s
            )
        paste(panel, i * 128, 160)
    # Narrow repeatable materials for return faces, edges, louvers and neon inset lenses.
    for i, c in enumerate(
        [
            (14, 20, 23),
            (47, 59, 66),
            (133, 133, 121),
            (16, 235, 255),
            (255, 57, 161),
            (255, 201, 125),
            (114, 161, 180),
            (8, 12, 14),
        ]
    ):
        x = i * 64
        d = ImageDraw.Draw(sheet)
        for j in range(64):
            k = 0.85 + 0.16 * math.sin(j * math.pi / 64)
            d.line(
                (x * s, (258 + j) * s, (x + 63) * s, (258 + j) * s),
                fill=tuple(int(v * k) for v in c),
                width=s,
            )
    # Equipment bay, junction box, split air conditioning fan grille.
    d = ImageDraw.Draw(sheet)
    for i in range(4):
        x = i * 128 * s
        y = 324 * s
        d.rounded_rectangle(
            (x + 4, y + 4, x + 124 * s, y + 118 * s),
            8 * s,
            fill=(55, 49, 64),
            outline=(108, 98, 109),
            width=2 * s,
        )
        cx = x + 64 * s
        cy = y + 62 * s
        for r in range(41, 2, -4):
            d.ellipse(
                (cx - r * s, cy - r * s, cx + r * s, cy + r * s),
                outline=(91, 87, 99) if r % 3 else (26, 24, 33),
                width=2 * s,
            )
        for j in range(8):
            a = j * math.tau / 8
            d.line(
                (cx, cy, cx + 39 * s * math.cos(a), cy + 39 * s * math.sin(a)),
                fill=(37, 33, 43),
                width=2 * s,
            )
    arr = np.array(sheet).astype(np.int16)
    arr += (
        np.random.default_rng(84).normal(0, 1.7, (*arr.shape[:2], 1)).astype(np.int16)
    )
    Image.fromarray(np.uint8(np.clip(arr, 0, 255))).save(
        out / "shops.jpg", quality=92, subsampling=0
    )
