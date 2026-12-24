import numpy as np
from PIL import Image, ImageDraw

import core
import images
import mesh

BACK = np.array([0.36, 0.38, 0.42], np.float32)


class Model:
    def __init__(self, v, n, uv, f, texture):
        self.v, self.n, self.uv, self.f, self.texture = v, n, uv, f, texture
        self.scene = core.Scene(v, f)

    def shade(self, p, d, clay=False):
        tri, bary, t = self.scene.cast(p, d)
        hit = tri >= 0
        out = np.broadcast_to(BACK, (len(p), 3)).copy()
        f, b = self.f[tri[hit]], bary[hit]
        w = np.stack([1 - b[:, 0] - b[:, 1], b[:, 0], b[:, 1]], 1)

        if clay:
            n = np.einsum("ij,ijk->ik", w, self.n[f])
            light = np.array([0.35, 0.3, 0.9]) @ np.eye(3) - 0.9 * d[0]
            light /= np.linalg.norm(light)
            out[hit] = (0.18 + 0.72 * np.clip(n @ light, 0, 1) ** 0.8)[:, None]
        else:
            uv = np.einsum("ij,ijk->ik", w, self.uv[f])
            h, k = self.texture.shape[:2]
            out[hit] = core.bilinear(self.texture, uv[:, 0] * k - 0.5, (1 - uv[:, 1]) * h - 0.5)

        return out, hit


def orbit(az, el, centre, span, res, reach):
    right, up, back = images.frame(az, el)
    y, x = np.mgrid[0:res, 0:res]
    a, b = ((x.ravel() + 0.5) / res - 0.5) * span, (0.5 - (y.ravel() + 0.5) / res) * span
    p = np.asarray(centre) + a[:, None] * right + b[:, None] * up + back * reach

    return p, np.broadcast_to(-back, p.shape)


def picture(model, az, el, centre, span, res, reach, clay=False, over=1):
    p, d = orbit(az, el, centre, span, res * over, reach)
    img, hit = model.shade(p, d, clay)
    img, hit = img.reshape(res * over, res * over, 3), hit.reshape(res * over, res * over)

    if over > 1:
        img = img.reshape(res, over, res, over, 3).mean((1, 3))
        hit = hit.reshape(res, over, res, over).mean((1, 3)) > 0.5

    return img, hit


def through(model, view, reach):
    h, w = view.mask.shape
    y, x = np.mgrid[0:h, 0:w]
    p, back = view.rays(x.ravel(), y.ravel())
    img, hit = model.shade(p + back * reach, -back)

    return img.reshape(h, w, 3), hit.reshape(h, w)


def scores(img, hit, want, mask):
    both = hit & mask
    overlap = float(both.sum() / max((hit | mask).sum(), 1))
    error = float(np.abs(img[both] - want[both]).mean() * 255) if both.any() else 255.0

    return overlap, error


def overlay(hit, mask):
    out = np.full((*mask.shape, 3), 0.12, np.float32)
    out[hit & mask] = (0.55, 0.57, 0.6)
    out[mask & ~hit] = (0.95, 0.35, 0.2)
    out[hit & ~mask] = (0.2, 0.6, 1.0)

    return out


def square(img, side):
    h, w = img.shape[:2]
    k = side / max(h, w)
    small = Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8)).resize((max(1, round(w * k)), max(1, round(h * k))), Image.LANCZOS)
    out = Image.new("RGB", (side, side), tuple(int(c * 255) for c in BACK))
    out.paste(small, ((side - small.width) // 2, (side - small.height) // 2))

    return out


def strip(tiles, captions, side):
    out = Image.new("RGB", (side * len(tiles), side + 26), (24, 25, 28))
    pen = ImageDraw.Draw(out)

    for i, (tile, text) in enumerate(zip(tiles, captions)):
        out.paste(square(tile, side), (i * side, 26))
        pen.text((i * side + 8, 7), text, fill=(225, 226, 230))

    return out


def stack(rows):
    out = Image.new("RGB", (max(r.width for r in rows), sum(r.height for r in rows)), (24, 25, 28))
    y = 0

    for r in rows:
        out.paste(r, (0, y))
        y += r.height

    return out


def over(rgb, alpha):
    return rgb * alpha[..., None] + BACK * (1 - alpha[..., None])


def sheets(model, views, size, folder, name):
    folder.mkdir(parents=True, exist_ok=True)
    reach = 2 * float(np.linalg.norm(list(size.values())))
    rows, table = [], {}

    for v in views:
        img, hit = through(model, v, reach)
        overlap, error = scores(img, hit, v.rgb, v.mask)
        table[v.name] = {"silhouette_overlap": round(overlap, 4), "colour_error_0_255": round(error, 2)}
        tiles = [over(v.rgb, v.alpha), img, overlay(hit, v.mask)]
        text = [f"{v.name}: input", f"model, colour error {error:.1f} of 255", f"overlap {overlap:.3f}   red: missing   blue: extra"]
        strip(tiles, text, 1024).save(folder / f"{name}_{v.name}.png")
        rows.append(strip(tiles, text, 480))

    half = (len(rows) + 1) // 2
    columns = [stack(rows[:half])] + ([stack(rows[half:])] if rows[half:] else [])
    full = Image.new("RGB", (sum(c.width for c in columns), max(c.height for c in columns)), (24, 25, 28))
    x = 0

    for c in columns:
        full.paste(c, (x, 0))
        x += c.width

    full.save(folder / f"{name}_sheet.png")
    centre = (0, 0, size["Z"] / 2)
    span = 1.08 * float(np.linalg.norm(list(size.values())))
    turns = [(30, 20), (75, 20), (120, 20), (165, 20), (210, 20), (255, 20), (300, 20), (345, 45)]
    rows = []

    for clay in (False, True):
        for part in (turns[:4], turns[4:]):
            tiles = [picture(model, az, el, centre, span, 640, reach, clay, 2)[0] for az, el in part]
            rows.append(strip(tiles, [f"azimuth {az}, elevation {el}" for az, el in part], 640))

    stack(rows).save(folder / f"{name}_turntable.png")

    return table
