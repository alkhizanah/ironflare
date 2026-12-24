import re
from pathlib import Path

import numpy as np
from PIL import Image

import core

NAMED = {"front": (0, 0), "right": (90, 0), "back": (180, 0), "left": (270, 0), "top": (0, 90), "bottom": (0, -90)}
SUFFIX = {".png", ".jpg", ".jpeg", ".webp"}
WORK = 1024


def angles(stem):
    if stem in NAMED:
        return NAMED[stem]

    found = re.fullmatch(r"az(-?\d+(?:\.\d+)?)_el(-?\d+(?:\.\d+)?)", stem)

    return (float(found[1]) % 360, float(found[2])) if found else None


def frame(az, el):
    a, e = np.radians(az), np.radians(el)
    right = np.array([np.cos(a), np.sin(a), 0.0])
    up = np.array([-np.sin(a) * np.sin(e), np.cos(a) * np.sin(e), np.cos(e)])

    return right, up, np.cross(right, up)


def flood(seed, allowed):
    reach = seed & allowed

    while True:
        grown = reach.copy()

        for axis in (0, 1):
            for flip in (False, True):
                a = np.flip(grown, axis) if flip else grown
                b = np.flip(allowed, axis) if flip else allowed
                a = np.moveaxis(a, axis, 0)
                b = np.moveaxis(b, axis, 0)

                for i in range(1, len(a)):
                    a[i] |= a[i - 1] & b[i]

        if (grown == reach).all():
            return reach

        reach = grown


def label(on):
    ids = np.where(on, np.arange(1, on.size + 1).reshape(on.shape), 0)

    while True:
        old = ids.copy()

        for axis in (0, 1):
            for step in (1, -1):
                a = np.moveaxis(ids, axis, 0)[::step]
                b = np.moveaxis(on, axis, 0)[::step]

                for i in range(1, len(a)):
                    a[i] = np.where(b[i], np.maximum(a[i], np.where(b[i - 1], a[i - 1], 0)), 0)

        if (ids == old).all():
            return ids


def pieces(on):
    ids = label(on)
    names, inverse, counts = np.unique(ids, return_inverse=True, return_counts=True)

    return inverse.reshape(on.shape), names, counts


def border(shape, width):
    edge = np.zeros(shape, bool)
    edge[:width] = edge[-width:] = True
    edge[:, :width] = edge[:, -width:] = True

    return edge


def cut_background(rgb, notes):
    h, w = rgb.shape[:2]
    edge = border((h, w), max(3, min(h, w) // 100))
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    x, y = x / w - 0.5, y / h - 0.5
    basis = np.stack([np.ones_like(x), x, y, x * x, y * y, x * y], -1)
    keep = edge.copy()

    for _ in range(4):
        fit, *_ = np.linalg.lstsq(basis[keep], rgb[keep], rcond=None)
        away = np.abs(rgb - basis @ fit).max(-1)
        spread = float(np.median(away[keep])) * 1.4826
        keep = edge & (away < max(0.02, 3 * spread))

    spread = float(away[keep].std()) if keep.any() else 0.05

    if keep.sum() < 0.6 * edge.sum():
        notes.append(f"background is not plain or the object touches the frame: only {keep.sum() / edge.sum():.0%} of the image border matches one backdrop")

    back = basis @ fit
    limit = max(0.045, 5 * spread)
    soft = core.blur(rgb, 1.0)
    away = np.abs(soft - back).max(-1)
    gap = soft - back
    tone = gap.mean(-1)
    tint = np.abs(gap - tone[..., None]).max(-1)
    gy, gx = np.gradient(soft.mean(-1))
    calm = np.hypot(gx, gy) < 0.006
    shadow = (tint < 0.025) & (tone < 0) & (tone > -0.45 * back.mean(-1)) & calm
    out = flood(edge, (away < limit) | shadow)
    plain = flood(edge, away < limit)
    shade = (out & ~plain).mean()

    if shade > 0.002:
        notes.append(f"soft ground shadow removed over {shade:.1%} of the image")

    flat = ~out & (away < max(0.02, 2.5 * spread))

    if flat.any():
        ids, names, counts = pieces(flat)

        for i, count in enumerate(counts):
            if names[i] and count > 2e-4 * h * w:
                out |= ids == i

    alpha = np.clip(core.blur((~out).astype(np.float32), 0.7), 0, 1)

    return alpha


def tidy(alpha, notes):
    on = alpha > 0.5
    small = Image.fromarray(on).resize((on.shape[1] // 2, on.shape[0] // 2), Image.NEAREST)
    ids, names, counts = pieces(np.array(small))
    counts = np.where(names > 0, counts, 0)
    biggest = counts.max() if len(counts) else 0
    drop = np.isin(ids, np.flatnonzero((counts < 0.0015 * biggest) & (names > 0)))
    gone = np.array(Image.fromarray(drop).resize((on.shape[1], on.shape[0]), Image.NEAREST)) & on

    alpha = np.where(gone, 0, alpha)
    on = alpha > 0.5
    ys, xs = np.nonzero(on)
    wide = max(np.ptp(xs), np.ptp(ys)) if len(xs) else 0
    ids, names, counts = pieces(~on)
    deep = core.edt(on)
    thick = np.zeros(len(names))
    np.maximum.at(thick, ids.ravel(), deep.ravel())
    slit = (names > 0) & (thick < 0.007 * wide)
    fill = slit[ids] & ~on

    if fill.sum() > 20:
        notes.append(f"{int(slit.sum())} thin see-through slits were closed ({fill.sum() / on.sum():.1%} of the outline)")

    return np.where(fill, 1, alpha)


def spread_colour(rgb, solid):
    colour = np.where(solid[..., None], rgb, 0).astype(np.float32)
    weight = solid.astype(np.float32)
    levels = []

    while min(weight.shape) > 2:
        levels.append((colour, weight))
        h, w = weight.shape
        c = np.pad(colour * weight[..., None], ((0, h % 2), (0, w % 2), (0, 0)))
        k = np.pad(weight, ((0, h % 2), (0, w % 2)))
        c = c[::2, ::2] + c[1::2, ::2] + c[::2, 1::2] + c[1::2, 1::2]
        k = k[::2, ::2] + k[1::2, ::2] + k[::2, 1::2] + k[1::2, 1::2]
        colour = c / np.maximum(k, 1e-6)[..., None]
        weight = np.minimum(k, 1)

    fill = colour

    for colour, weight in reversed(levels):
        h, w = weight.shape
        up = np.stack([np.array(Image.fromarray(fill[..., i]).resize((w, h), Image.BILINEAR)) for i in range(3)], -1)
        fill = colour * weight[..., None] + up * (1 - weight[..., None])

    return fill


class View:
    def __init__(self, name, az, el):
        self.name, self.az, self.el = name, az, el
        self.notes = []
        self.sx = self.sy = 1.0
        self.ox = self.oy = 0.0
        self.roll = self.daz = self.del_ = 0.0
        self.centre = np.zeros(3)

    @property
    def scale(self):
        return float(np.sqrt(self.sx * self.sy))

    def axes(self):
        return frame(self.az + self.daz, self.el + self.del_)

    def matrix(self):
        right, up, back = self.axes()
        c, s = np.cos(np.radians(self.roll)), np.sin(np.radians(self.roll))
        x = self.sx * (c * right + s * up)
        y = -self.sy * (c * up - s * right)

        return np.array([[*x, self.ox - x @ self.centre], [*y, self.oy - y @ self.centre], [*back, -(back @ self.centre)]])

    def rays(self, px, py):
        right, up, back = self.axes()
        c, s = np.cos(np.radians(self.roll)), np.sin(np.radians(self.roll))
        a, b = (np.asarray(px) - self.ox) / self.sx, -(np.asarray(py) - self.oy) / self.sy
        u, v = c * a - s * b, s * a + c * b
        p = self.centre + u[:, None] * right + v[:, None] * up

        return p, np.broadcast_to(back, p.shape)

    def project(self, p):
        q = p @ self.matrix()[:, :3].T + self.matrix()[:, 3]

        return q[:, 0], q[:, 1], q[:, 2]

    def box(self):
        ys, xs = np.nonzero(self.mask)

        return xs.min(), ys.min(), xs.max() + 1, ys.max() + 1

    def body(self):
        reach = 0.0025 * max(np.ptp(np.nonzero(self.mask), axis=1))
        kept = core.edt(~self.mask) > reach
        thick = core.edt(kept) <= reach if kept.any() else self.mask
        thick = thick if thick.sum() > 0.8 * self.mask.sum() else self.mask
        ys, xs = np.nonzero(thick)

        return xs.min(), ys.min(), xs.max() + 1, ys.max() + 1

    def prepare(self, rgb, alpha):
        self.rgb, self.alpha = rgb, alpha
        self.mask = alpha > 0.5
        inside, outside = core.edt(~self.mask), core.edt(self.mask)
        self.sdf = np.ascontiguousarray(core.blur(np.where(self.mask, 0.5 - inside, outside - 0.5), 0.8), np.float32)
        self.colour = spread_colour(rgb, self.sdf < -2.0 if (self.sdf < -2.0).sum() > 100 else self.mask)

    def turn(self, quarter):
        self.prepare(np.rot90(self.rgb, quarter).copy(), np.rot90(self.alpha, quarter).copy())

    def flip(self):
        self.prepare(self.rgb[:, ::-1].copy(), self.alpha[:, ::-1].copy())


def load(path, work=WORK):
    where = angles(path.stem)

    if where is None:
        return None

    view = View(path.stem, *where)
    img = Image.open(path)
    img = img.convert("RGBA" if "A" in img.getbands() or "transparency" in img.info else "RGB")
    view.size = img.size

    if max(img.size) < 700:
        view.notes.append(f"only {img.size[0]}x{img.size[1]} pixels; 1024 or more gives a sharper model")

    data = np.asarray(img, np.float32) / 255

    if data.shape[2] == 4 and (data[..., 3] < 0.05).mean() > 0.02:
        alpha = data[..., 3]
        half = ((alpha > 0.1) & (alpha < 0.9)).mean() / max((alpha > 0.1).mean(), 1e-6)

        if half > 0.08:
            view.notes.append(f"alpha is half transparent over {half:.0%} of the object: the cut-out is damaged, supply the original image")
    else:
        alpha = cut_background(data[..., :3], view.notes)

    alpha = tidy(alpha, view.notes)
    ys, xs = np.nonzero(alpha > 0.5)

    if len(xs) < 200:
        raise SystemExit(f"{path.name}: no object found")

    if min(xs.min(), ys.min()) == 0 or xs.max() == alpha.shape[1] - 1 or ys.max() == alpha.shape[0] - 1:
        view.notes.append("object touches the image border and may be cropped")

    x0, y0, x1, y1 = xs.min(), ys.min(), xs.max() + 1, ys.max() + 1
    pad = int(0.03 * max(x1 - x0, y1 - y0)) + 4
    wide = np.pad(np.dstack([data[..., :3], alpha]), ((pad, pad), (pad, pad), (0, 0)), mode="edge")
    wide[:pad, :, 3] = wide[-pad:, :, 3] = 0
    wide[:, :pad, 3] = wide[:, -pad:, 3] = 0
    crop = wide[y0 : y1 + 2 * pad, x0 : x1 + 2 * pad]
    view.crop = (x0 - pad, y0 - pad)
    k = work / max(crop.shape[:2])
    size = (round(crop.shape[1] * k), round(crop.shape[0] * k))
    filt = Image.LANCZOS if k < 1 else Image.BICUBIC
    pre = crop[..., :3] * 1.0
    chans = [np.asarray(Image.fromarray(pre[..., i]).resize(size, filt)) for i in range(3)]
    view.zoom = k
    view.prepare(np.clip(np.stack(chans, -1), 0, 1), np.clip(np.asarray(Image.fromarray(crop[..., 3]).resize(size, filt)), 0, 1))

    return view


def folder(path):
    views = [load(p) for p in sorted(Path(path).iterdir()) if p.suffix.lower() in SUFFIX]
    views = [v for v in views if v]
    order = list(NAMED)

    return sorted(views, key=lambda v: (order.index(v.name) if v.name in order else 9, v.az))
