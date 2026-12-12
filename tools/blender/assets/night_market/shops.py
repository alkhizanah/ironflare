"""The two interior roof masses, glazed storefronts and service alley cabinets."""

import math

smoked_glass, shutter, louvers, opal_glass = [
    (2 + (i % 2) * 128, 2 + (i // 2) * 80, 125 + (i % 2) * 128, 77 + (i // 2) * 80)
    for i in range(4)
]
rooms = [
    (258 + (i % 2) * 128, 2 + (i // 2) * 80, 381 + (i % 2) * 128, 77 + (i // 2) * 80)
    for i in range(4)
]
panels = [(i * 128 + 2, 162, i * 128 + 125, 253) for i in range(4)]
coal, metal, edge, cyan, pink, amber, blue, black = [
    (i * 64 + 3, 261, i * 64 + 61, 317) for i in range(8)
]
fan = (4, 327, 123, 440)


def face(m, x, y, z, w, h, tile):
    m.quad(
        [
            (x - w / 2, y, z),
            (x + w / 2, y, z),
            (x + w / 2, y, z + h),
            (x - w / 2, y, z + h),
        ],
        tile,
    )


def cabinet(m, x, y, z, w, h, tile):
    m.box(x, y, z, w, 0.38, h, metal)
    face(m, x, y - 0.195, z + 0.06, w - 0.12, h - 0.12, tile)


def chamfered(m, x, y, z, w, d, h, cut, side, top):
    # Top is split along the middle so the corners retain an actual bevel in silhouette.
    a, b = w / 2, d / 2
    around = [
        (-a + cut, -b),
        (a - cut, -b),
        (a, -b + cut),
        (a, b - cut),
        (a - cut, b),
        (-a + cut, b),
        (-a, b - cut),
        (-a, -b + cut),
    ]
    p = [(x + xx, y + yy, z) for xx, yy in around]
    q = [(xx, yy, z + h) for xx, yy, _ in p]
    for j in range(8):
        k = (j + 1) % 8
        m.quad([p[j], p[k], q[k], q[j]], side)
    m.quad([q[0], q[1], q[4], q[5]], top)
    m.quad([q[1], q[2], q[3], q[4]], top)
    m.quad([q[7], q[0], q[5], q[6]], top)


def rooftop(m, x, y, z):
    m.box(x, y, z, 1.65, 1.27, 0.68, panels[2], fan)
    m.box(x + 1.24, y + 0.15, z, 0.64, 1, 0.69, panels[0], metal)
    for j in range(3):
        m.box(x - 0.54 + j * 0.52, y - 0.65, z + 0.11, 0.36, 0.08, 0.36, black)
    m.box(x + 0.17, y + 0.77, z, 0.22, 0.3, 0.4, metal)


def pipes(m, x, y, z, h):
    for i in range(2):
        px = x + i * 0.3
        m.box(px, y, z, 0.16, 0.19, h - i * 0.48, edge)
        m.box(px + 0.34, y, z + h - i * 0.48 - 0.16, 0.84, 0.2, 0.16, edge)
        for t in (0.23, 0.67):
            m.box(px, y, z + h * t, 0.22, 0.24, 0.09, metal)


def exchange(Part):
    # Narrow, amber-windowed block to the left of the hanging ring.
    m = Part()
    chamfered(m, 0, 0, 0, 5.5, 6.2, 0.4, 0.35, metal, panels[0])
    for j in range(3):
        z = 0.4 + j * 2.66
        w = 5.42 if j != 1 else 5.62
        chamfered(m, 0, 0, z, w, 6.12, 2.42, 0.34, rooms[j], panels[1])
        chamfered(m, 0, 0, z + 2.42, w + 0.25, 6.42, 0.24, 0.36, edge, metal)
        for x in (-2.13, 2.13):
            m.box(x, -3.12, z, 0.23, 0.28, 2.45, panels[2])
    cabinet(m, -0.55, -3.36, 2.98, 3.2, 0.68, opal_glass)
    m.box(0, -3.27, 2.58, 5.2, 0.95, 0.18, metal)
    for j in range(2):
        m.box(2.75, 0.6 - j * 1.7, 5.7, 0.4, 1.15, 1.05, panels[3], metal)
    pipes(m, -2.42, -3.22, 0.36, 6.7)
    rooftop(m, 0, 0.57, 8.38)
    m.export("exchange", "shops")


def landing(Part):
    # The broad right-hand rooftop meets the upper gallery at its four-metre landing.
    m = Part()
    chamfered(m, 0, 0, 0, 7.4, 13, 3.72, 0.48, panels[1], panels[2])
    for y in (-4.25, 0, 4.25):
        for side in (-1, 1):
            x = side * 3.74
            m.box(x, y, 0.42, 0.18, 3.12, 2.45, rooms[0], metal)
    chamfered(m, 0, 0, 3.72, 7.65, 13.22, 0.27, 0.47, metal, panels[0])
    # Deliberately keep the eastern side clear where the walkway meets the roof.
    for x in (-3.7, 3.7):
        for y in (-5.15, 5.15):
            m.box(x, y, 3.99, 0.18, 2.1, 0.22, edge)
            m.box(x, y, 3.99, 0.21, 2.02, 0.07, cyan)
    rooftop(m, -1.65, 3.2, 4)
    m.box(-1.5, -2.14, 4, 2.78, 1.9, 0.12, panels[2], fan)
    m.box(-3.68, 1.14, 1, 0.15, 2, 0.12, pink)
    m.export("landing", "shops")


def retail(Part):
    # Stacked, offset equipment bays on the glazed retail tower.
    m = Part()
    chamfered(m, 0, 0, 0, 5.55, 5.36, 3, 0.56, rooms[2], metal)
    for j, (x, z, w, d, h) in enumerate(
        [
            (-0.36, 3, 5.25, 4.8, 3.3),
            (0.37, 6.3, 4.85, 4.3, 3),
            (0, 9.3, 4.8, 4.45, 2.8),
        ]
    ):
        chamfered(m, x, 0, z, w, d, h, 0.54, panels[j], metal)
        chamfered(
            m,
            x,
            0,
            z + 0.18,
            w + 0.15,
            d + 0.18,
            0.13,
            0.53,
            cyan if j != 1 else pink,
            metal,
        )
        cabinet(
            m,
            x,
            -d / 2 - 0.14,
            z + 0.45,
            w * 0.81,
            h * 0.7,
            [opal_glass, louvers, shutter][j],
        )
        # The rear elevation alternates glazing and shuttered service bays.
        rear = d / 2 + 0.1
        m.quad(
            [
                (x + w * 0.38, rear, z + 0.47),
                (x - w * 0.38, rear, z + 0.47),
                (x - w * 0.38, rear, z + h - 0.42),
                (x + w * 0.38, rear, z + h - 0.42),
            ],
            [rooms[0], shutter, louvers][j],
        )
        if j == 1:
            m.box(x + w * 0.29, -d / 2 - 0.35, z + 0.2, w * 0.31, 0.55, 0.49, amber)
            m.box(x + w * 0.28, -d / 2 - 0.65, z + 0.24, w * 0.29, 0.08, 0.4, cyan)
        # The wrapping side screen is visible from the approach along the gallery.
        xx = x + w / 2 + 0.03
        m.quad(
            [
                (xx, -d * 0.34, z + 0.5),
                (xx, d * 0.33, z + 0.5),
                (xx, d * 0.33, z + h - 0.45),
                (xx, -d * 0.34, z + h - 0.45),
            ],
            [shutter, smoked_glass, louvers][j],
        )
    pipes(m, -2.2, -2.31, 3.2, 4.7)
    rooftop(m, 0.55, 0.4, 12.1)
    m.export("retail", "shops")


def wayfinding(Part):
    m = Part()
    for z, directory in [(1.55, (2, 447, 189, 509)), (5.8, smoked_glass)]:
        m.box(0, -0.15, z + 1.2, 3.2, 3.4, 0.24, metal)
        cabinet(m, 0, -1.8, z, 5.8, 2.85, directory)
        for x in (-2.72, 2.72):
            m.box(x, -1.86, z + 0.12, 0.1, 0.34, 2.61, cyan)
    m.export("wayfinding", "shops")


def service_cart(Part):
    m = Part()
    chamfered(m, 0, 0, 0, 1.7, 1.15, 1.47, 0.12, panels[2], fan)
    cabinet(m, -0.1, -0.64, 0.38, 1.23, 0.75, shutter)
    m.box(0.58, -0.63, 0.17, 0.12, 0.12, 1.18, cyan)
    m.box(0, 0, 1.47, 1.8, 1.22, 0.08, metal, panels[1])
    m.export("terminal", "shops")


def freight(Part):
    m = Part()
    chamfered(m, 0, 0, 0, 2.4, 1.5, 1.3, 0.15, panels[2], panels[0])
    for x in (-0.85, 0.85):
        m.box(x, 0, 1.29, 0.18, 1.48, 0.12, edge)
        m.box(x, -0.73, 0.13, 0.18, 0.12, 1.16, metal)
    m.box(0, -0.77, 0.44, 0.84, 0.09, 0.42, black)
    m.box(-0.13, -0.82, 0.54, 0.34, 0.045, 0.075, amber)
    m.box(0.22, -0.82, 0.54, 0.17, 0.045, 0.075, cyan)
    m.box(0.38, 0.05, 1.31, 0.7, 0.71, 0.06, metal, fan)
    m.export("freight", "shops")
