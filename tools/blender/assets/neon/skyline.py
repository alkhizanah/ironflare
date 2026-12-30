import math

from pieces import piece

ICE = (0.12, 0.65, 1.0)
COBALT = (0.08, 0.34, 1.0)
ROSE = (1.0, 0.15, 0.38)
HONEY = (1.0, 0.56, 0.23)
MINT = (0.09, 0.88, 0.83)
ALLOY = (0.54, 0.65, 0.83)
RECESS = (0.22, 0.28, 0.36)
GLASS = (0.58, 0.76, 1.0)


def course(m, x, z, w, d, y, top, col, *, floor=0, lit=False, cut=0, base=True):
    a, b = w / 2, d / 2
    ring = [(-a + cut, b), (a - cut, b), (a, b - cut), (a, -b + cut),
            (a - cut, -b), (-a + cut, -b), (-a, -b + cut), (-a, b - cut)] if cut else [(-a, b), (a, b), (a, -b), (-a, -b)]
    low = [(x + u, y, z + v) for u, v in ring]
    high = [(x + u, top, z + v) for u, v in ring]
    for i, (u, v) in enumerate(ring):
        j = (i + 1) % len(ring)
        length = math.dist((u, v), ring[j])
        offices = floor and (not cut or i % 2 == 0)
        s = 16 + (m.address * 7 + i) * 19 if offices else -3 if lit else -1
        t = 7 + int(y * 0.43) if offices else 0
        end = s + max(1, round(length / (1.04 + m.address % 3 * 0.105))) if offices else s
        up = t + max(1, round((top - y) / floor)) if offices else 1
        m.push([low[i], low[j], high[j], high[i]], [(s, t), (end, t), (end, up), (s, up)], 21, col if offices or not floor else ALLOY)
    if base:
        m.push(low[::-1], [(-1, 0)] * len(low), 21, RECESS)


def antenna(m, x, z, y, height):
    course(m, x, z, 1.6, 1.8, y, y + 1.7, ALLOY)
    course(m, x, z, 0.46, 0.46, y + 1.7, y + 0.61 * height, ALLOY, base=False)
    course(m, x, z, 0.18, 0.18, y + 0.61 * height, y + height, ALLOY, base=False)
    course(m, x, z, 0.32, 0.32, y + height - 0.44, y + height + 0.1, (1, 0.06, 0.04), lit=True, base=False)
    if m.q:
        for k in (0.48, 0.58):
            course(m, x, z, 1.18, 1.18, y + k * height, y + k * height + 0.14, ALLOY)


def deck(m, x, z, w, d, y, col=None):
    course(m, x, z, w, d, y - 0.35, y + 0.48, ALLOY, cut=0.44)
    if col:
        course(m, x, z, w - 0.23, d - 0.23, y - 0.59, y - 0.35, col, lit=True, cut=0.4, base=False)
    if m.q:
        course(m, x, z, w - 0.25, d - 0.25, y + 0.48, y + 0.83, RECESS)
        course(m, x, z, w - 0.18, d - 0.18, y + 0.83, y + 0.95, ALLOY)


def offices(m, x, z, w, d, y, top, col, style, cut=0.75):
    pitch = (2.95, 3.35, 2.7)[style % 3]
    course(m, x, z, w, d, y, top, GLASS, floor=pitch, cut=cut, base=y > 0)
    if style % 2 == 0:
        for side in (-1, 1):
            rib = x + side * (w / 2 - 0.46)
            course(m, rib, z, 1.02, d + 0.42, y, top + 0.75, ALLOY)
            if col and side == 1:
                for end in (-1, 1):
                    course(m, rib, z + end * (d / 2 + 0.23), 0.21, 0.12, y + 1.0, top + 0.52, col, lit=True, base=False)
    elif style == 1:
        course(m, x - w * 0.23, z, 1.25, d + 1.03, y, top + 1.32, RECESS)
        course(m, x - w * 0.23, z, 0.62, d + 1.22, y + 0.32, top + 1.55, ALLOY)
    if m.q:
        for end in (-1, 1):
            for k in range(1, max(2, round(w / 3))):
                rib = x + (k / max(2, round(w / 3)) - 0.5) * (w - cut * 2)
                course(m, rib, z + end * d / 2, 0.15, 0.45, y, top, ALLOY)
        for i in range(1, round((top - y) / pitch)):
            line = y + (top - y) * i / round((top - y) / pitch)
            course(m, x, z, w + 0.36, d + 0.36, line - 0.14, line + 0.06, ALLOY, cut=cut)
    elif top - y > 15.0 and m.address not in (2, 6):
        line = y + (top - y) * (round((top - y) / pitch) // 2) / round((top - y) / pitch)
        course(m, x, z, w + 0.27, d + 0.29, line - 0.21, line + 0.21, ALLOY)


def highrise(m, index, w, d, top, col, plan):
    m.address = index
    m.plain = True
    if plan == 3:
        offices(m, -4.94, 0, 6.5, d - 1, 0, top, col, 1)
        offices(m, 5.12, 1, 6.8, d - 3, 0, top * 0.76, col, 2)
        deck(m, 5.12, 1, 8.4, d - 1.4, top * 0.76, col)
        for cross in (top * 0.36, top * 0.64):
            course(m, 0, 0.2, 5.3, 4.2, cross, cross + 3.2, GLASS, floor=3.2)
            course(m, 0, 0.2, 5.4, 4.5, cross - 0.54, cross, ALLOY)
            course(m, 0, 0.2, 5.4, 4.5, cross + 3.2, cross + 3.5, ALLOY)
        deck(m, -4.94, 0, 7.6, d, top, col)
        antenna(m, -5.7, 1, top, 7.4)
        return
    lower = round(top * (0.32, 0.60, 0.45, 0, 0.23)[plan])
    upper = round(top * (0.78, 0.85, 0.69, 0, 0.80)[plan])
    offices(m, 0, 0, w, d, 0, lower, None, (1, 3, 0, 0, 3)[plan])
    deck(m, 0, 0, w + 1.05, d + 1.03, lower, col if plan != 2 else None)
    x = (0.06, -0.06, -0.14, 0.0, 0.06)[plan] * w
    width = (0.84, 0.87, 0.65, 0.0, 0.73)[plan] * w
    depth = d * (0.91 if plan in (0, 2) else 0.77)
    offices(m, x, 0, width, depth, lower, upper, col, (0, 1, 3, 0, 2)[plan])
    if plan in (2, 4):
        wing = x + width * 0.5 + 0.43
        course(m, wing, -0.4, 2.7, depth * 0.76, lower, upper + 1.6, ALLOY)
        course(m, wing + 1.24, -0.4, 0.48, depth * 0.49, lower, upper + 2.5, RECESS)
        course(m, wing + 1.52, -0.4, 0.12, 0.42, lower + 1, upper + 2.4, col, lit=True)
    cap = (0.75, 0.64, 0.92, 0, 1.0)[plan]
    cx = (0.13, -0.14, 0.08, 0.0, 0.0)[plan] * w
    deck(m, cx, 0, w * cap + 1.5, d * cap + 1.5, upper, col if plan != 0 else None)
    offices(m, cx, 0, w * cap, d * cap, upper, top - 2.8, col if plan == 1 else None, (3, 2, 1, 0, 3)[plan])
    course(m, cx, 0, w * cap + 0.27, d * cap + 0.27, top - 2.82, top - 2.38, ALLOY)
    capw, capd = w * cap, d * cap
    if plan == 2:
        course(m, cx - 0.8, 0.32, capw - 2.4, capd - 1.25, top - 2.38, top + 1.1, ALLOY)
        course(m, cx - 0.8, 0.32, capw - 2.2, capd - 1.12, top + 0.42, top + 0.73, col, lit=True)
        course(m, cx + 0.4, -0.4, capw * 0.42, capd * 0.72, top + 1.1, top + 2.46, RECESS)
    elif plan == 4:
        course(m, cx, 0, capw - 1.1, capd - 1.1, top - 2.38, top + 0.5, GLASS, floor=2.9)
        for end in (-1, 1):
            course(m, cx + end * (capw * 0.5 - 0.54), 0, 1.05, capd, top - 2.38, top + 4.2, ALLOY)
        course(m, cx, 0, capw + 0.48, capd + 0.42, top + 3.64, top + 4.66, ALLOY)
        course(m, cx, 0, capw + 0.54, capd + 0.52, top + 3.64, top + 3.98, col, lit=True, base=False)
        if index == 3:
            antenna(m, cx - 0.35 * capw, 0, top + 4.66, 7.8)
    elif plan == 1:
        course(m, cx, 0, capw - 0.82, capd - 0.8, top - 2.38, top + 0.36, GLASS, floor=2.74)
        course(m, cx, 0, capw, capd, top + 0.36, top + 0.92, ALLOY)
        course(m, cx + 0.6, -0.18, capw * 0.57, capd * 0.68, top + 0.92, top + 3.4, ALLOY)
        for i, end in enumerate((-1, 1)):
            antenna(m, cx + 0.6 + end * capw * 0.14, 0, top + 3.4, 5.7 - i * 1.55)
    else:
        course(m, cx, 0, capw - 1.2, capd - 1.2, top - 2.38, top, GLASS, floor=2.38)
        deck(m, cx, 0, capw + 0.42, capd + 0.42, top, col)
        course(m, cx - 0.7, -0.32, capw * 0.52, capd * 0.6, top + 0.45, top + 2.5, RECESS)
        antenna(m, cx - 0.7, 0, top + 2.5, 6.0)
    if m.q and plan != 4:
        for i in range(3):
            course(m, cx + 0.12 + i * 0.43, -0.68, 0.21, 0.21, top + 0.32, top + 3.7 + i * 0.8, ALLOY)



SPECS = {
    "sky_a": (15, 14, 57, ICE, 0),
    "sky_b": (13, 16, 68, ROSE, 1),
    "sky_c": (18, 12, 39, HONEY, 2),
    "sky_d": (14, 14, 83, COBALT, 4),
    "sky_e": (17, 16, 49, MINT, 3),
    "sky_f": (16, 12, 62, HONEY, 4),
    "sky_g": (12, 10, 50, ICE, 2),
    "stack_ink": (12, 10, 32, ICE, 0),
    "stack_plum": (10, 10, 26, ROSE, 2),
    "stack_ox": (12, 10, 40, HONEY, 1),
    "stack_green": (8, 10, 28, MINT, 4),
}

for index, (name, (w, d, top, col, plan)) in enumerate(SPECS.items()):
    group = "tower" if name.startswith("stack_") else "skyline"
    piece(name, far=True, group=group, note=f"{w} x {d} office tower, roof at {top}m", index=index, w=w, d=d, top=top, col=col, plan=plan)(highrise)
