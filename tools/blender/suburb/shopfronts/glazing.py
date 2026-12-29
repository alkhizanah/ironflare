"""Bake the street-facing finish into the Suburb storefront charts."""
import numpy as np
from PIL import Image


def glaze(room, index):
    # The door and window muntins in the room render divide the opening
    # into four lights. Keep reflections off the woodwork and tiled apron.
    y, x = np.indices(room.shape[:2])
    edge = np.minimum(x % 128, 128 - x % 128)
    inset = np.where((x < 64) | (x > 448), 18, 6)
    inset = np.where(abs(x - 255) < 64, 8, inset)
    distance = np.minimum(edge - inset, np.minimum(y - 68, 247 - y))
    glass = distance >= 0
    # A slightly misaligned reflection on each pane. The neighbouring
    # houses have pitched roofs and recessed ribbons of upper windows.
    centre = 45 * (index % 5) + 28
    w = x + 2.5 * np.sin(index * 17 + x // 128 * 3.1)
    height = y + .048 * (w - 256) * (-1 if index % 2 else 1)
    gable = 99 + 6 * (index % 3) + abs(w - centre) * .39
    eave = 127 + (index % 4) * 7
    skyline = np.minimum(gable, np.where(w > centre + 153, eave, 210))
    below = height - skyline
    sky = np.clip(.5 - below / 3, 0, 1)
    pane = abs((w + 13 * index) % 79 - 40)
    window = (pane > 4) & (pane < 29) & (height > eave + 17) & (height < eave + 55)
    wall = 83 + 44 * np.clip(below / 34, 0, 1) - 68 * window - 41 * np.exp(-abs(below - 6) / 3)
    wall -= 70 * np.clip((height - 196) / 49, 0, 1)
    reflection = wall[..., None] * [1.08, 1.05, 1.] * (1 - sky[..., None]) + sky[..., None] * [147, 197, 219]
    wire = 93 + index * 3 + .055 * w - .00068 * (w - 189) ** 2
    reflection *= (1 - .55 * np.exp(-abs(y - wire) / 1.05) - .31 * np.exp(-abs(y - wire - 7) / .88))[..., None]
    mix = .16 + .065 * sky + .028 * np.sin(2 * index + x // 128 * 4.7)
    room[glass] = (room * (1 - mix[..., None]) + reflection * mix[..., None])[glass]
    # Internal rubber seal and a fine bright secondary reflection.
    room[glass] *= (1 - .32 * np.exp(-abs(distance) / 2.4))[glass, None]
    room[distance == 2] += [13, 17, 18]


def weather(sheet, order, cell, parts):
    out = np.array(sheet, np.float32)
    rng = np.random.default_rng(227)
    for i, name in enumerate(order):
        u, v = i % 2 * cell[0], i // 2 * cell[1]

        def chart(key):
            a, b = parts[key]
            return out[v + a:v + b, u:u + cell[0]]

        room = chart("room")
        if name == "tailor":
            y, x = np.indices(room.shape[:2])
            ribs = (y - 2) % 10.7
            zinc = 1 + .105 * np.exp(-ribs / 1.85) - .17 * np.exp((ribs - 10.7) / 1.4)
            oxide = np.clip((y - 263) / 61, 0, 1) * rng.uniform(.45, 1, (1, cell[0]))
            room *= zinc[..., None] - oxide[..., None] * [.07, .18, .23]
        elif name != "greens":
            glaze(room, i)
        # Oxidation runs down from the fixings on each enamelled panel.
        sign = chart("sign")
        y, x = np.indices(sign.shape[:2])
        for pin in (14, 160, 177, 332, 349, 497):
            drip = np.exp(-abs(x - pin) / 1.9) * np.exp(-abs(y - 17) / 16)
            sign *= 1 - drip[..., None] * [.10, .21, .28]
        if name == "tailor":
            continue
        cloth = chart("cloth")
        y, x = np.indices(cloth.shape[:2])
        length = rng.uniform(.4, 1, (1, cell[0]))
        dirt = length * np.exp((y - 79) / 11) + .42 * np.exp(-y / 6)
        cloth *= [1., .97, .90] - dirt[..., None] * [.20, .24, .25]
        cloth *= (1 + .034 * np.cos(x * .104 + .012 * y) + rng.normal(0, .014, x.shape))[..., None]
        cloth[72:74] *= .77
        cloth[74, (x[0] % 5) < 3] += 21
    return Image.fromarray(np.uint8(np.clip(out, 0, 255)))
