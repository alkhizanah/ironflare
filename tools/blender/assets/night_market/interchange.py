"""Street-scale ceramic rainscreens, tactile paving and the elevated transit line."""

import math
from PIL import ImageDraw


def facade(base, district):
    d = ImageDraw.Draw(base)
    ceramic, lip, gasket, ink = [
        ((75, 109, 118), (144, 174, 173), (24, 43, 49), (210, 167, 94)),
        ((130, 83, 55), (185, 139, 94), (56, 40, 35), (209, 186, 135)),
        ((76, 86, 113), (142, 153, 175), (32, 37, 53), (104, 183, 189)),
    ][district]
    # Alternating service cassettes and folded ceramic blades. Clip to the panel UV island.
    plate = base.crop((0, 0, 256, 256))
    d = ImageDraw.Draw(plate)
    for row in range(4):
        for col in range(2):
            x, y = col * 128, row * 64
            if (row + col + district) % 3 == 0:
                d.rounded_rectangle(
                    (x + 6, y + 7, x + 119, y + 55), 5, fill=gasket, outline=lip
                )
                for i in range(7):
                    yy = y + 13 + i * 5
                    d.polygon(
                        [
                            (x + 12, yy),
                            (x + 110, yy),
                            (x + 106, yy + 3),
                            (x + 10, yy + 3),
                        ],
                        fill=ceramic,
                    )
                d.rectangle((x + 115, y + 16, x + 117, y + 31), fill=ink)
            else:
                p = [
                    (x + 4, y + 3),
                    (x + 124, y + 3),
                    (x + 124, y + 39),
                    (x + 104, y + 57),
                    (x + 4, y + 57),
                ]
                d.polygon(p, fill=ceramic, outline=gasket)
                d.line(p[:2], fill=lip, width=2)
                d.line(p[2:4], fill=lip, width=2)
                for yy in (12, 45):
                    d.line((x + 10, y + yy, x + 16, y + yy), fill=gasket, width=2)
                if col == 1:
                    d.rectangle((x + 25, y + 44, x + 53, y + 46), fill=ink)
    base.paste(plate, (0, 0))


def tactile(paving):
    d = ImageDraw.Draw(paving)
    for top in range(0, 512, 64):
        d.rectangle(
            (18, top + 1, 38, top + 62), fill=(146, 126, 91), outline=(88, 82, 72)
        )
        for x in (22, 28, 34):
            d.line((x, top + 5, x, top + 58), fill=(185, 163, 119), width=2)
            d.line((x + 2, top + 5, x + 2, top + 58), fill=(108, 98, 77))
    for left, top in ((150, 172), (395, 327)):
        d.rounded_rectangle(
            (left, top, left + 76, top + 32),
            4,
            fill=(77, 83, 85),
            outline=(155, 155, 145),
            width=2,
        )
        for i in range(10):
            x = left + 7 + i * 7
            d.line((x, top + 6, x - 2, top + 25), fill=(44, 49, 52), width=3)


def skyline(sky):
    d = ImageDraw.Draw(sky)
    for center in (207, 899, 1691):
        for side in (-1, 1):
            x = center + side * 25
            d.polygon(
                [(x - 7, 450), (x - 5, 248), (x + 3, 227), (x + 6, 450)],
                fill=(24, 34, 45),
            )
            d.line((x + 2, 235, x + 2, 328), fill=(69, 116, 131), width=2)
        d.line((center - 30, 266, center + 30, 266), fill=(52, 66, 77), width=5)
        for dx in range(-110, 111):
            y = round(285 + 14 * math.sin(math.pi * dx / 220) ** 2)
            d.line((center + dx, y, center + dx, y + 6), fill=(34, 43, 55))
            if dx % 9 < 4:
                d.point((center + dx, y + 1), fill=(157, 124, 88))


def enclosure(size, kind):
    """Folded metal cabinets, recessed shutters and glazed transoms."""
    import numpy as np
    from PIL import Image
    from finishes import enamel

    w, h = size
    y, x = np.mgrid[:h, :w]
    u, v = x / w, y / h
    base, trim = [
        ((45, 65, 69), (95, 112, 111)),
        ((89, 77, 66), (135, 124, 103)),
        ((62, 68, 78), (110, 119, 126)),
        ((51, 63, 64), (102, 119, 116)),
    ][kind]
    if kind == 0:
        # Small changes in reflection across three framed panes of smoked glass.
        pane = np.minimum(2, np.floor(u * 3))
        reflection = np.exp(-(((u - 0.73 + v * 0.21) / 0.12) ** 2))
        pixels = np.asarray(base) + reflection[..., None] * (23, 37, 41)
        pixels += (pane * 4 - v * 17)[..., None]
    elif kind == 1:
        # Folded shutter blades with downward-facing lips and a dry highlight.
        blade = (v * 8) % 1
        roll = -19 * np.exp(-(((blade - 0.10) / 0.14) ** 2)) + 16 * np.exp(
            -(((blade - 0.41) / 0.20) ** 2)
        )
        pixels = np.asarray(base) + (roll + 5 * np.cos(u * 4))[..., None]
    elif kind == 2:
        # Vent louvers recede behind a projecting edge.
        blade = (v * 6) % 1
        roll = -29 * np.exp(-(((blade - 0.20) / 0.21) ** 2)) + 13 * np.exp(
            -(((blade - 0.65) / 0.15) ** 2)
        )
        pixels = np.asarray(base) + (roll - 7 * np.sin(u * 3))[..., None]
    else:
        # Opal ribbed glazing diffuses the warm light from the rooms behind it.
        glow = np.exp(-(((u - 0.4) / 0.45) ** 2) - ((v - 0.38) / 0.60) ** 2)
        ribs = 4 * np.cos(u * math.tau * 20)
        pixels = np.asarray(base) + glow[..., None] * (66, 49, 30) + ribs[..., None]
    im = Image.fromarray(np.uint8(np.clip(pixels, 0, 255)))
    frame = max(2, h // 28)
    pen = ImageDraw.Draw(im)
    pen.rectangle((0, 0, w - 1, h - 1), outline=(29, 38, 39), width=frame * 2)
    pen.line((frame, frame, w - frame, frame), fill=trim, width=frame)
    pen.line((frame, h - 2 * frame, w - frame, h - 2 * frame), fill=trim, width=frame)
    if kind in (0, 2):
        for t in (1 / 3, 2 / 3) if kind == 0 else (0.57,):
            px = round(t * w)
            pen.rectangle((px - frame, frame, px + frame, h - frame), fill=(39, 47, 47))
            pen.line((px - frame, frame, px - frame, h - frame), fill=trim)
    return enamel(im, 572 + kind)
