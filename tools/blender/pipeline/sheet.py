import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

SHOTS, OUT, TITLE = sys.argv[1:4]
REFS = sys.argv[4:]
BG = (14, 15, 22)
FONT = "/usr/share/fonts/noto/NotoSans-Regular.ttf"
F = ImageFont.truetype(FONT, 26) if os.path.exists(FONT) else ImageFont.load_default()
BIG = ImageFont.truetype(FONT, 40) if os.path.exists(FONT) else F
PARTS = {"head": (0.0, 0.2, 0.2, 0.8), "chest": (0.17, 0.45, 0.1, 0.9), "hands": (0.38, 0.62, 0.0, 1.0), "legs": (0.55, 0.85, 0.1, 0.9), "boots": (0.82, 1.0, 0.1, 0.9)}


def shot(name):
    path = os.path.join(SHOTS, name + ".png")

    return Image.open(path).convert("RGB") if os.path.exists(path) else None


def figure(name):
    a = shot(name)
    e = shot("empty")

    if a is None:
        return None

    if e is None:
        w, h = a.size

        return a.crop((w // 4, 0, w * 3 // 4, h))

    d = np.abs(np.asarray(a, np.int16) - np.asarray(e, np.int16)).max(2) > 24
    d = np.asarray(Image.fromarray((d * 255).astype(np.uint8)).filter(ImageFilter.MedianFilter(5))) > 127
    w = d.shape[1]
    d[:, : int(w * 0.3)] = False
    d[:, int(w * 0.7) :] = False
    d[: int(d.shape[0] * 0.22)] = False

    def run(profile):
        on = np.flatnonzero(profile > 0.05 * profile.max())

        if len(on) == 0:
            return None

        groups = np.split(on, np.flatnonzero(np.diff(on) > 8) + 1)
        best = max(groups, key=lambda g: profile[g].sum())

        return best.min(), best.max()

    xr = run(d.sum(0))

    if xr is None:
        return a

    d[:, : xr[0]] = False
    d[:, xr[1] + 1 :] = False
    yr = run(d.sum(1))

    if yr is None:
        return a

    x0, x1 = xr
    y0, y1 = yr
    pad = int((y1 - y0) * 0.04)
    cx = (x0 + x1) / 2
    hw = max((x1 - x0) / 2, (y1 - y0) * 0.32) + pad

    return a.crop((int(cx - hw), int(max(0, y0 - pad)), int(cx + hw), int(min(a.height, y1 + pad))))


def label(im, text):
    out = Image.new("RGB", (im.width, im.height + 38), BG)
    out.paste(im, (0, 38))
    ImageDraw.Draw(out).text((6, 4), text, (230, 230, 230), font=F)

    return out


def fit(im, h):
    return im.resize((max(1, int(im.width * h / im.height)), h), Image.LANCZOS)


def row(ims, gap=14):
    ims = [i for i in ims if i is not None]
    w = sum(i.width for i in ims) + gap * (len(ims) - 1)
    out = Image.new("RGB", (w, max(i.height for i in ims)), BG)
    x = 0

    for i in ims:
        out.paste(i, (x, 0))
        x += i.width + gap

    return out


def column(ims, gap=24):
    ims = [i for i in ims if i is not None]
    out = Image.new("RGB", (max(i.width for i in ims), sum(i.height for i in ims) + gap * (len(ims) - 1)), BG)
    y = 0

    for i in ims:
        out.paste(i, (0, y))
        y += i.height + gap

    return out


def ref_crop(path):
    im = Image.open(path).convert("RGB")
    a = np.asarray(im, np.int16)
    e = max(4, a.shape[1] // 25)
    bg = np.median(np.concatenate((a[:, e : e + 6].reshape(-1, 3), a[:, -e - 6 : -e].reshape(-1, 3))), 0)
    m = np.abs(a - bg).max(2) > 30
    m[:, :e] = m[:, -e:] = False
    ys, xs = np.nonzero(m)
    pad = 10

    if len(xs) < 100:
        return im

    return im.crop((max(0, xs.min() - pad), max(0, ys.min() - pad), min(im.width, xs.max() + pad), min(im.height, ys.max() + pad)))


def part(im, k, scale=2):
    y0, y1, x0, x1 = PARTS[k]
    w, h = im.size
    c = im.crop((int(x0 * w), int(y0 * h), int(x1 * w), int(y1 * h)))

    return c.resize((c.width * scale, c.height * scale), Image.LANCZOS)


def main():
    h = 520
    rank = {"front": 0, "back": 1, "left": 2, "right": 3}
    refs_sorted = sorted(REFS, key=lambda p: rank.get(p.split("=", 1)[0], 9))
    refs = [label(fit(ref_crop(p.split("=", 1)[1]), h), "reference " + p.split("=", 1)[0]) for p in refs_sorted]
    views = ("front", "back", "left", "right")
    far = [figure(f"idle_3_{v}") for v in views]
    near = [shot(f"idle_1.5_{v}") for v in views]
    poses = [figure(f"{c}_3_front") for c in ("run", "aim")]
    blocks = [Image.new("RGB", (10, 60), BG)]
    blocks.append(row(refs + [label(fit(f, h), f"game 3 m {v}") for f, v in zip(far, views) if f is not None]))
    blocks.append(row([label(fit(n.crop((n.width // 5, 0, n.width * 4 // 5, n.height)), 470), f"game 1.5 m {v}") for n, v in zip(near, views) if n is not None]))
    blocks.append(row([label(fit(p, h), f"game 3 m {c}") for p, c in zip(poses, ("run", "aim")) if p is not None] + ([label(fit(shot("fp"), 400), "first person")] if shot("fp") else [])))
    crops = []
    front = far[0]
    back = far[1]
    ref = ref_crop(refs_sorted[0].split("=", 1)[1]) if REFS else None
    ref_back = next((ref_crop(p.split("=", 1)[1]) for p in refs_sorted if p.startswith("back=")), None)

    for k in PARTS:
        cells = []

        if ref is not None:
            cells.append(label(fit(part(ref, k, 1), 300), f"{k}: reference"))

        if front is not None:
            cells.append(label(fit(part(front, k), 300), f"{k}: game front 200%"))

        if ref_back is not None and k not in ("hands",):
            cells.append(label(fit(part(ref_back, k, 1), 300), f"{k}: reference back"))

        if back is not None and k not in ("hands",):
            cells.append(label(fit(part(back, k), 300), f"{k}: game back 200%"))

        crops.append(row(cells))

    half = (len(crops) + 1) // 2
    blocks.append(row([column(crops[:half]), column(crops[half:])], 48))
    sheet = column(blocks, 28)
    ImageDraw.Draw(sheet).text((10, 6), TITLE, (240, 240, 240), font=BIG)
    sheet.save(OUT, optimize=True)
    print("SHEET", OUT, sheet.size)


main()
