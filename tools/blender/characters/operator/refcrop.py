import json
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
PANELS = json.load(open(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "panels.json")))
OUT = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, "ref")
SHEET = os.path.expanduser(PANELS.get("sheet", ""))


def background(a, box, fg=None):
    x0, y0, x1, y1 = box
    sub = a[y0:y1, x0:x1].astype(np.float64)
    h, w = sub.shape[:2]

    if fg is None:
        margin = np.concatenate((sub[:, :6], sub[:, -6:]), 1)
        rows = np.median(margin, 1)

        return np.broadcast_to(rows[:, None, :], (h, w, 3))

    yy, xx = np.mgrid[0:h, 0:w]
    u, v = xx / w - 0.5, yy / h - 0.5
    terms = [np.ones_like(u), u, v, u * u, u * v, v * v, u ** 3, u * u * v, u * v * v, v ** 3, u ** 4, v ** 4, u * u * v * v]
    A = np.stack([t[~fg] for t in terms], 1)
    full = np.stack([t.ravel() for t in terms], 1)
    out = np.zeros((h, w, 3))

    for c in range(3):
        coef, *_ = np.linalg.lstsq(A, sub[..., c][~fg], rcond=None)
        out[..., c] = (full @ coef).reshape(h, w)

    return out


def grow(seed, allowed):
    cur = seed & allowed

    while True:
        im = Image.fromarray(cur.astype(np.uint8) * 255, "L").filter(ImageFilter.MaxFilter(3))
        nxt = (np.asarray(im) > 127) & allowed

        if (nxt == cur).all():
            return cur

        cur = nxt


def box_blur(v, k):
    p = np.pad(v, k, mode="edge")
    c = np.cumsum(np.cumsum(p, 0), 1)
    c = np.pad(c, ((1, 0), (1, 0)))
    n = 2 * k + 1

    return (c[n:, n:] - c[:-n, n:] - c[n:, :-n] + c[:-n, :-n]) / (n * n)


def local_std(lum, k):
    mean = box_blur(lum, k)

    return np.sqrt(np.maximum(box_blur(lum * lum, k) - mean * mean, 0))


def binop(m, f, k):
    return np.asarray(Image.fromarray(m.astype(np.uint8) * 255, "L").filter(f(k))) > 127


def matte(a, box, ground, threshold, erase, floor_top):
    x0, y0, x1, y1 = box
    sub = a[y0:y1, x0:x1].astype(np.float32)
    bg = background(a, box).astype(np.float32)
    d = np.sqrt(((sub - bg) ** 2).sum(2))
    rough = binop(d > threshold, ImageFilter.MaxFilter, 9)
    bg = background(a, box, rough).astype(np.float32)
    d = np.sqrt(((sub - bg) ** 2).sum(2))
    fg = d > threshold
    ft = floor_top - y0
    cols = binop(fg[ft - 40 : ft - 10, :].mean(0)[None, :].repeat(3, 0) > 0.6, ImageFilter.MaxFilter, PANELS["toe"])[1]
    lum = sub @ np.array((0.3, 0.59, 0.11), np.float32)
    lbg = bg @ np.array((0.3, 0.59, 0.11), np.float32)
    fg[ft:, :] = ((lum[ft:] < lbg[ft:] - PANELS["floor_threshold"]) | (lum[ft:] > lbg[ft:] + 40)) & cols[None, :]
    fg[:2, :] = fg[-2:, :] = False
    fg[:, :2] = fg[:, -2:] = False
    gl = ground - y0
    fg[gl + 1 :, :] = False

    for ex in erase:
        fg[ex[1] - y0 : ex[3] - y0, ex[0] - x0 : ex[2] - x0] = False

    k = PANELS["close"]
    fg = binop(binop(fg, ImageFilter.MaxFilter, k), ImageFilter.MinFilter, k)
    fg[:2, :] = fg[:, :2] = fg[:, -2:] = False
    fg = fill_small(fg, PANELS["hole"])
    fg = binop(binop(fg, ImageFilter.MinFilter, 3), ImageFilter.MaxFilter, 3)
    fg[gl + 1 :, :] = False

    return largest(fg)


def components(m):
    h, w = m.shape
    lab = np.full(m.shape, -1, np.int32)
    sizes = []

    for y, x in zip(*np.nonzero(m)):
        if lab[y, x] >= 0:
            continue

        k = len(sizes)
        stack = [(y, x)]
        lab[y, x] = k
        n = 0

        while stack:
            cy, cx = stack.pop()
            n += 1

            for ny, nx in ((cy + 1, cx), (cy - 1, cx), (cy, cx + 1), (cy, cx - 1)):
                if 0 <= ny < h and 0 <= nx < w and m[ny, nx] and lab[ny, nx] < 0:
                    lab[ny, nx] = k
                    stack.append((ny, nx))

        sizes.append(n)

    return lab, sizes


def largest(m):
    lab, sizes = components(m)
    keep = [k for k, n in enumerate(sizes) if n >= max(sizes) * PANELS.get("keep_frac", 1.0)]

    return np.isin(lab, keep)


def fill_small(fg, limit):
    lab, sizes = components(~fg)
    small = [k for k, n in enumerate(sizes) if n < limit]

    return fg | np.isin(lab, small)


def main():
    os.makedirs(OUT, exist_ok=True)
    size = (int(PANELS["out_width"]), int(PANELS["out_height"] + 2 * PANELS["pad"]))
    meta = {"ground_y": size[1] - PANELS["pad"], "height_px": PANELS["out_height"], "views": {}}

    for name, p in PANELS["views"].items():
        src = Image.open(os.path.expanduser(p.get("file", SHEET))).convert("RGB")
        k = p.get("down", 1)
        a = np.asarray(src.resize((src.width // k, src.height // k), Image.LANCZOS) if k > 1 else src)
        box = p.get("box", [0, 0, a.shape[1], a.shape[0]])
        ground = p.get("ground", PANELS.get("ground"))
        m = matte(a, box, ground, PANELS["threshold"], p.get("erase", []), p.get("floor_top", PANELS.get("floor_top")))
        ys, xs = np.nonzero(m)
        y0, y1, x0, x1 = ys.min(), ys.max(), xs.min(), xs.max()
        scale = PANELS["out_height"] / (y1 - y0 + 1)
        cx = (x0 + x1) / 2
        colour = Image.fromarray(a[box[1] : box[3], box[0] : box[2]])
        mat = Image.fromarray((m * 255).astype(np.uint8), "L")
        w, h = colour.size
        nw, nh = round(w * scale), round(h * scale)
        colour = colour.resize((nw, nh), Image.LANCZOS)
        mat = mat.resize((nw, nh), Image.LANCZOS)
        ox = round(size[0] / 2 - cx * scale)
        oy = round(size[1] - PANELS["pad"] - (y1 + 1) * scale)
        cimg = Image.new("RGB", size, tuple(int(v) for v in a[4, 4]))
        cimg.paste(colour, (ox, oy))
        mimg = Image.new("L", size, 0)
        mimg.paste(mat, (ox, oy))
        cimg.save(os.path.join(OUT, f"{name}.png"))
        mimg.point(lambda v: 255 if v > 127 else 0).save(os.path.join(OUT, f"{name}_matte.png"))
        meta["views"][name] = {"source_scale": scale, "width_px": int((x1 - x0 + 1) * scale), "ox": ox, "oy": oy, "down": k, "box": [int(v) for v in box], "file": p.get("file", "")}

    json.dump(meta, open(os.path.join(OUT, "crops.json"), "w"), indent=1)
    print(json.dumps(meta, indent=1))


main()
