import math
from contextlib import contextmanager

import numpy as np

N = 192
U = N / 24

_base_y, _base_x = (np.mgrid[0:N, 0:N] + 0.5) / U
X = _base_x.copy()
Y = _base_y.copy()


@contextmanager
def rotated(deg, cx=12.0, cy=12.0):
    global X, Y
    ox, oy = X, Y
    a = math.radians(-deg)
    dx, dy = ox - cx, oy - cy
    X = cx + dx * math.cos(a) - dy * math.sin(a)
    Y = cy + dx * math.sin(a) + dy * math.cos(a)
    try:
        yield
    finally:
        X, Y = ox, oy


@contextmanager
def mirrored():
    global X
    ox = X
    X = 24 - ox
    try:
        yield
    finally:
        X = ox


@contextmanager
def scaled(k, cx=12.0, cy=12.0):
    global X, Y
    ox, oy = X, Y
    X = cx + (ox - cx) / k
    Y = cy + (oy - cy) / k
    try:
        yield k
    finally:
        X, Y = ox, oy


@contextmanager
def shifted(dx, dy):
    global X, Y
    ox, oy = X, Y
    X, Y = ox - dx, oy - dy
    try:
        yield
    finally:
        X, Y = ox, oy


def union(*ds):
    out = ds[0]
    for d in ds[1:]:
        out = np.minimum(out, d)
    return out


def inter(*ds):
    out = ds[0]
    for d in ds[1:]:
        out = np.maximum(out, d)
    return out


def sub(a, b, gap=0.0):
    return np.maximum(a, -(b - gap))


def circle(cx, cy, r):
    return np.hypot(X - cx, Y - cy) - r


def seg(a, b):
    px, py = X - a[0], Y - a[1]
    bx, by = b[0] - a[0], b[1] - a[1]
    h = np.clip((px * bx + py * by) / (bx * bx + by * by), 0, 1)
    return np.hypot(px - bx * h, py - by * h)


def line(*pts):
    return union(*[seg(pts[i], pts[i + 1]) for i in range(len(pts) - 1)])


def cap(a, b, r):
    return seg(a, b) - r


def box(x0, y0, x1, y1, r=0.0):
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    hx, hy = (x1 - x0) / 2, (y1 - y0) / 2
    r = min(r, hx, hy)
    qx = np.abs(X - cx) - hx + r
    qy = np.abs(Y - cy) - hy + r
    return np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - r


def poly(pts):
    pts = [tuple(p) for p in pts]
    d = (X - pts[0][0]) ** 2 + (Y - pts[0][1]) ** 2
    s = np.ones_like(X)
    n = len(pts)
    j = n - 1
    for i in range(n):
        vi, vj = pts[i], pts[j]
        ex, ey = vj[0] - vi[0], vj[1] - vi[1]
        wx, wy = X - vi[0], Y - vi[1]
        h = np.clip((wx * ex + wy * ey) / (ex * ex + ey * ey), 0, 1)
        bx, by = wx - ex * h, wy - ey * h
        d = np.minimum(d, bx * bx + by * by)
        c1 = Y >= vi[1]
        c2 = Y < vj[1]
        c3 = ex * wy > ey * wx
        flip = (c1 & c2 & c3) | (~c1 & ~c2 & ~c3)
        s = np.where(flip, -s, s)
        j = i
    return s * np.sqrt(d)


def outline(pts, closed=True):
    pts = list(pts)
    if closed:
        pts = pts + [pts[0]]
    return line(*pts)


def bez(p0, p1, p2, p3=None, n=20):
    out = []
    for i in range(n + 1):
        t = i / n
        if p3 is None:
            x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0]
            y = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]
        else:
            x = (1 - t) ** 3 * p0[0] + 3 * (1 - t) ** 2 * t * p1[0] + 3 * (1 - t) * t * t * p2[0] + t ** 3 * p3[0]
            y = (1 - t) ** 3 * p0[1] + 3 * (1 - t) ** 2 * t * p1[1] + 3 * (1 - t) * t * t * p2[1] + t ** 3 * p3[1]
        out.append((x, y))
    return out


def rounded(pts, r, closed=True, n=8):
    pts = [tuple(p) for p in pts]
    count = len(pts)
    radii = r if isinstance(r, (list, tuple)) else [r] * count
    out = []
    for i in range(count):
        p = pts[i]
        if not closed and (i == 0 or i == count - 1):
            out.append(p)
            continue
        a = pts[i - 1]
        b = pts[(i + 1) % count]
        ra = radii[i]
        if ra <= 0:
            out.append(p)
            continue
        ux, uy = a[0] - p[0], a[1] - p[1]
        vx, vy = b[0] - p[0], b[1] - p[1]
        la, lb = math.hypot(ux, uy), math.hypot(vx, vy)
        ux, uy, vx, vy = ux / la, uy / la, vx / lb, vy / lb
        cosang = max(-0.9999, min(0.9999, ux * vx + uy * vy))
        theta = math.acos(cosang)
        t = min(ra / math.tan(theta / 2), la * 0.5, lb * 0.5)
        s = (p[0] + ux * t, p[1] + uy * t)
        e = (p[0] + vx * t, p[1] + vy * t)
        out.extend(bez(s, p, e, n=n))
    return out


def arcpts(cx, cy, r, a0, a1, n=48):
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)), cy + r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


def arc(cx, cy, r, a0, a1):
    lo, hi = min(a0, a1), max(a0, a1)
    span = hi - lo
    ang = np.degrees(np.arctan2(Y - cy, X - cx))
    rel = np.mod(ang - lo, 360)
    inside = rel <= span
    ring = np.abs(np.hypot(X - cx, Y - cy) - r)
    e0 = np.hypot(X - (cx + r * math.cos(math.radians(lo))), Y - (cy + r * math.sin(math.radians(lo))))
    e1 = np.hypot(X - (cx + r * math.cos(math.radians(hi))), Y - (cy + r * math.sin(math.radians(hi))))
    return np.where(inside, ring, np.minimum(e0, e1))


def arc_end(cx, cy, r, a0, a1):
    a = math.radians(a1)
    end = (cx + r * math.cos(a), cy + r * math.sin(a))
    sign = 1 if a1 > a0 else -1
    direction = (-math.sin(a) * sign, math.cos(a) * sign)
    return end, direction


def chevron(tip, direction, arm=3.6, spread=45):
    dx, dy = direction
    out = []
    for s in (-1, 1):
        a = math.radians(180 + s * spread)
        ax = dx * math.cos(a) - dy * math.sin(a)
        ay = dx * math.sin(a) + dy * math.cos(a)
        out.append((tip[0] + ax * arm, tip[1] + ay * arm))
    return [out[0], tip, out[1]]


def head(tip, direction, length=4.6, half=3.4, back=0.0):
    dx, dy = direction
    px, py = -dy, dx
    bx, by = tip[0] - dx * length, tip[1] - dy * length
    return [tip, (bx + px * half, by + py * half), (bx - dx * -back, by - dy * -back), (bx - px * half, by - py * half)]


def ucap(a, b, ra, rb):
    ax, ay = a
    bx, by = b
    l = math.hypot(bx - ax, by - ay)
    ux, uy = (bx - ax) / l, (by - ay) / l
    px, py = X - ax, Y - ay
    along = px * ux + py * uy
    across = np.abs(px * -uy + py * ux)
    k1 = (ra - rb) / l
    k2 = math.sqrt(max(0.0, 1 - k1 * k1))
    k = across * -k1 + along * k2
    d_a = np.hypot(across, along) - ra
    d_b = np.hypot(across, along - l) - rb
    d_m = across * k2 + along * k1 - ra
    return np.where(k < 0, d_a, np.where(k > k2 * l, d_b, d_m))


def halfplane(a, b):
    nx, ny = b[1] - a[1], -(b[0] - a[0])
    l = math.hypot(nx, ny)
    return ((X - a[0]) * nx + (Y - a[1]) * ny) / l


def coverage(d):
    return np.clip(0.5 - d * U, 0, 1)


def ys():
    return Y
