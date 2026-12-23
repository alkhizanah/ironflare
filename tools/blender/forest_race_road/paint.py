import numpy as np
from PIL import Image, ImageDraw

SIZE = 512
AA = 4
NEEDLES = [(66, 78, 66), (72, 85, 70), (80, 93, 76), (68, 83, 73), (87, 96, 77), (59, 72, 62)]
DRY = (128, 106, 70)
BARK = [(80, 68, 57), (107, 92, 76), (56, 48, 42)]


def noise(rng, w, h, cells, wrap=True):
    cx, cy = cells
    g = rng.random((cy + 1, cx + 1))
    if wrap:
        g[-1], g[:, -1] = g[0], g[:, 0]
    x, y = np.linspace(0, cx, w, endpoint=False), np.linspace(0, cy, h, endpoint=False)
    ix, iy = x.astype(int), y.astype(int)
    fx, fy = x - ix, y - iy
    fx, fy = fx * fx * (3 - 2 * fx), (fy * fy * (3 - 2 * fy))[:, None]
    top = g[np.ix_(iy, ix)] * (1 - fx) + g[np.ix_(iy, ix + 1)] * fx
    low = g[np.ix_(iy + 1, ix)] * (1 - fx) + g[np.ix_(iy + 1, ix + 1)] * fx
    return top * (1 - fy) + low * fy


def needles(draw, rng, a, b, length, step, shade, dry=0.03, wide=5):
    a, b = np.array(a, float), np.array(b, float)
    axis = b - a
    span = np.hypot(*axis)
    if span < 1:
        return
    axis /= span
    side = np.array([-axis[1], axis[0]])
    base = np.array(DRY if rng.random() < dry else NEEDLES[rng.integers(len(NEEDLES))], float)
    for t in np.arange(0, span + step, step):
        for s in (-1, 1):
            root = a + axis * min(t, span)
            lean = rng.uniform(0.45, 1.05) + 0.7 * (t / span) ** 4
            reach = length * rng.uniform(0.55, 1.15)
            tip = root + unit2(axis * lean + side * s * rng.uniform(0.55, 0.95)) * reach
            mid = root + (tip - root) * 0.5
            color = base * 0.72 + np.array(NEEDLES[rng.integers(len(NEEDLES))]) * 0.28
            tone = shade * rng.uniform(0.80, 1.20)
            draw.line([tuple(root), tuple(mid)], fill=ink(color * tone * 0.72), width=wide)
            draw.line([tuple(mid), tuple(tip)], fill=ink(color * tone * 1.12), width=wide - 1)


def unit2(v):
    return v / max(np.hypot(*v), 1e-6)


def ink(c):
    return tuple(int(min(255, max(0, v))) for v in c) + (255,)


def twig(draw, rng, a, b, fine, shade, sub, gap):
    a, b = np.array(a, float), np.array(b, float)
    span = np.hypot(*(b - a))
    axis = unit2(b - a)
    side = np.array([-axis[1], axis[0]])
    shoots = []
    t = span * rng.uniform(0.16, 0.26)
    s = rng.choice([-1, 1])
    while t < span * 0.92:
        if rng.random() > gap:
            root = a + axis * t
            r = max(sub * span * rng.uniform(0.65, 1.15) * (1 - 0.50 * t / span), fine * 1.6)
            tip = root + unit2(axis * rng.uniform(1.0, 1.35) + side * s * rng.uniform(0.60, 0.90)) * r
            shoots.append((root, tip, shade * rng.uniform(0.82, 1.18) * (0.50 + 0.85 * t / span)))
        s = -s
        t += rng.uniform(34, 52)
    shoots.append((a + (b - a) * 0.12, b, shade * 1.15))
    for root, tip, _ in shoots:
        draw.line([tuple(root), tuple(tip)], fill=ink(np.array([13, 17, 13])), width=int(fine * (1.7 if shade > 0.5 else 0.9)))
    draw.line([tuple(a), tuple(b)], fill=ink(np.array([64, 53, 43]) * (0.4 + 0.3 * shade)), width=6)
    for root, tip, tone in shoots:
        half = root + (tip - root) * 0.45
        needles(draw, rng, root, half, fine, 7, tone * 0.62, wide=6)
        needles(draw, rng, half, tip, fine, 6, tone * 1.28, wide=7)


def spray(rng, w, h, fill):
    w, h = w * AA, h * AA
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    spine = 3 * AA
    fine = 7.4 * AA
    for layer in range(2):
        x = w * (0.015 if layer == 0 else 0.045)
        jobs = []
        while x < w * 0.93:
            u = x / w
            full = min(1, 0.42 + u * 2.2) * (1 - max(0, u - 0.34) / 0.72) ** 0.80
            reach = (h - spine - fine) * full * rng.choice([0.50, 0.78, 1.0, 1.10]) * rng.uniform(0.94, 1.02)
            ang = rng.uniform(0.84, 1.10) - 0.26 * u
            end = (min(x + np.cos(ang) * reach, w * 0.985 - fine), spine + np.sin(ang) * reach)
            if rng.random() < 0.80 + 0.20 * fill:
                jobs.append(((x, spine), end, u))
            x += w * rng.uniform(0.060, 0.082) / (0.55 + 0.45 * fill)
        for a, b, u in jobs[::-1]:
            twig(draw, rng, a, b, fine, 0.30 if layer == 0 else rng.uniform(0.92, 1.12), 0.30, 0.10)
    needles(draw, rng, (w * 0.05, spine), (w * 0.955, spine), fine * 1.1, 9, 0.98)
    draw.line([(0, spine), (w * 0.90, spine)], fill=(60, 49, 40, 255), width=2 * AA)
    a = np.asarray(img).astype(float)
    yy, xx = np.mgrid[0:h, 0:w]
    out = np.hypot((yy - spine) / h * 0.9, xx / w * 0.80)
    a[..., :3] *= (0.38 + 1.05 * np.clip(out / 0.72, 0, 1))[..., None]
    img = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGBA")
    return img.resize((w // AA, h // AA), Image.LANCZOS)


def snag(rng, w, h):
    w, h = w * AA, h * AA
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    mid = h / 2
    draw.line([(0, mid), (w * 0.9, mid + h * 0.05)], fill=(50, 43, 37, 255), width=12)
    for _ in range(24):
        x = rng.uniform(0.08, 0.86) * w
        s = rng.choice([-1, 1])
        r = h * rng.uniform(0.14, 0.44)
        end = (x + r * rng.uniform(0.4, 1.1), mid + s * r)
        draw.line([(x, mid), end], fill=(54, 47, 40, 255), width=6)
        if rng.random() < 0.35:
            needles(draw, rng, (x + (end[0] - x) * 0.5, mid + s * r * 0.5), end, 5 * AA, 8, 0.5, 0.25)
    return img.resize((w // AA, h // AA), Image.LANCZOS)


def bark(rng, w, h):
    v = noise(rng, w, h, (18, 26)) * 0.55 + noise(rng, w, h, (64, 44)) * 0.45
    v += (noise(rng, w, h, (8, 3)) - 0.5) * 0.35
    v = np.clip((v - 0.28) * 2.1, 0, 1)[..., None]
    lo, mid, hi = (np.array(BARK[i], float) for i in (2, 0, 1))
    rgb = np.where(v < 0.5, lo + (mid - lo) * v * 2, mid + (hi - mid) * (v * 2 - 1))
    moss = np.clip((noise(rng, w, h, (6, 4)) - 0.72) * 3, 0, 0.3)[..., None]
    rgb = rgb * (1 - moss) + np.array([74, 78, 56]) * moss
    return Image.fromarray(np.dstack([rgb, np.full((h, w), 255)]).astype(np.uint8), "RGBA")


def box(a, r):
    k = 2 * r + 1
    for axis in (0, 1):
        pad = [(0, 0)] * a.ndim
        pad[axis] = (r + 1, r)
        c = np.cumsum(np.pad(a, pad, mode="edge"), axis=axis)
        a = (np.take(c, range(k, c.shape[axis]), axis) - np.take(c, range(0, c.shape[axis] - k), axis)) / k
    return a


def bleed(img):
    a = np.asarray(img).astype(float)
    rgb, alpha = a[..., :3], a[..., 3:] / 255
    seen = alpha > 0.4
    out = np.where(seen, rgb, 0)
    for r in (2, 5, 12, 30, 80):
        base = box(alpha, r)
        fill = ~seen & (base > 1e-3)
        out = np.where(fill, box(rgb * alpha, r) / np.maximum(base, 1e-3), out)
        seen |= fill
    return Image.fromarray(np.dstack([np.clip(out, 0, 255), a[..., 3]]).astype(np.uint8), "RGBA")


def atlas(seed=5):
    rng = np.random.default_rng(seed)
    sheet = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    sheet.paste(spray(rng, SIZE, 188, 1.0), (0, 0))
    sheet.paste(spray(rng, SIZE, 160, 0.72), (0, 192))
    sheet.paste(snag(rng, SIZE, 54), (0, 356))
    sheet = bleed(sheet)
    strip = bark(rng, SIZE // 2, 100)
    sheet.paste(strip, (0, 412))
    sheet.paste(strip, (SIZE // 2, 412))
    return sheet


REGIONS = {"full": (3, 187), "thin": (195, 351), "snag": (357, 409), "bark": (414, 510)}


def stones(seed=9, w=512, h=160):
    rng = np.random.default_rng(seed)
    W, H = w * 2, h * 2
    yy, xx = np.mgrid[0:H, 0:W].astype(float)
    pts = []
    y = 0
    row = 0
    while y < H:
        rh = rng.uniform(42, 66)
        x = rng.uniform(-20, 20)
        while x < W + 10:
            rw = rng.uniform(52, 128)
            pts.append((x + rw / 2, y + rh / 2, rw / 2, rh / 2, rng.uniform(0.82, 1.16), rng.integers(4)))
            x += rw
        y += rh
        row += 1
    warp = (noise(rng, W, H, (30, 10)) - 0.5) * 16
    warq = (noise(rng, W, H, (28, 11)) - 0.5) * 14
    best = np.full((H, W), 9e9)
    idx = np.zeros((H, W), int)
    for i, (cx, cy, rx, ry, _, _) in enumerate(pts):
        dx = np.abs(((xx + warp - cx + W / 2) % W) - W / 2) / rx
        dy = np.abs(yy + warq - cy) / ry
        d = np.maximum(dx, dy) * 0.7 + np.hypot(dx, dy) * 0.3
        near = d < best
        best = np.where(near, d, best)
        idx = np.where(near, i, idx)
    tones = np.array([[118, 114, 106], [104, 102, 98], [128, 120, 106], [92, 92, 90]], float)
    tone = np.array([p[4] for p in pts])[idx][..., None]
    base = tones[np.array([p[5] for p in pts])[idx]] * tone
    grain = noise(rng, W, H, (160, 50)) * 0.5 + noise(rng, W, H, (60, 20)) * 0.5
    lit = 0.72 + 0.50 * grain
    rim = np.clip((1.02 - best) * 3.6, 0, 1)
    dome = box(np.clip(1 - np.clip(best, 0, 1) ** 4, 0, 1) + noise(rng, W, H, (48, 15)) * 0.35, 3)
    lit = lit + np.clip(np.gradient(dome, axis=0) * 3.2 + np.gradient(dome, axis=1) * 1.4, -0.24, 0.26)
    rgb = base * (lit * (0.20 + 0.80 * rim))[..., None]
    lichen = np.clip((noise(rng, W, H, (22, 8)) * 0.6 + grain * 0.4 - 0.60) * 5, 0, 0.55)[..., None] * rim[..., None]
    rgb = rgb * (1 - lichen) + np.array([112, 116, 86]) * lichen
    rgb *= (1.0 - 0.34 * np.clip((yy / H - 0.62) / 0.38, 0, 1))[..., None]
    return Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8)).resize((w, h), Image.LANCZOS)


def scrub(seed=3, size=256):
    rng = np.random.default_rng(seed)
    S = size * AA
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    leaf = [(70, 78, 48), (86, 92, 56), (56, 66, 42), (104, 100, 62), (62, 70, 50)]
    half = S // 2
    for k in range(150):
        ang = np.clip(rng.normal(0, 0.62), -1.25, 1.25)
        r = half * 0.92 * rng.uniform(0.35, 1.0) * (1 - 0.22 * abs(ang))
        root = (S / 2 + rng.normal(0, S * 0.055), half - 6)
        tip = (root[0] + np.sin(ang) * r * 1.35, root[1] - np.cos(ang) * r)
        draw.line([root, tip], fill=(78, 64, 50, 255), width=5)
        for t in np.linspace(0.3, 1.0, 16):
            x = root[0] + (tip[0] - root[0]) * t + rng.normal(0, 11)
            y = root[1] + (tip[1] - root[1]) * t + rng.normal(0, 11)
            c = leaf[rng.integers(len(leaf))]
            tone = (0.55 + 0.55 * k / 150) * rng.uniform(0.85, 1.15) * (0.62 + 0.45 * (1 - y / half))
            d = rng.uniform(7, 14)
            draw.ellipse([x - d, y - d * 0.62, x + d, y + d * 0.62], fill=tuple(int(min(255, v * tone)) for v in c) + (255,))
    straw = [(98, 88, 62), (84, 77, 54), (112, 101, 72), (74, 72, 49), (66, 70, 45)]
    tufts = [(0.17, 0.62), (0.40, 0.95), (0.62, 0.74), (0.84, 0.88)]
    for k in range(430):
        centre, tall = tufts[rng.integers(len(tufts))]
        lean = rng.normal(0, 0.42)
        x = S * (centre + rng.normal(0, 0.020) + lean * 0.018)
        r = half * tall * rng.uniform(0.35, 0.92) * (1 - 0.32 * abs(lean))
        c = np.array(straw[rng.integers(len(straw))]) * rng.uniform(0.86, 1.14)
        p = [(x + np.sin(lean) * r * t * (0.45 + t * 0.75), S - 6 - r * t * (1 - 0.16 * t * abs(lean))) for t in np.linspace(0, 1, 7)]
        for i in range(6):
            tone = 0.50 + 0.62 * (i / 5)
            draw.line(p[i:i + 2], fill=tuple(int(v * tone) for v in c) + (255,), width=7 if i < 4 else 5)
    return bleed(img.resize((size, size), Image.LANCZOS))


if __name__ == "__main__":
    import sys
    for name, im in (("atlas", atlas()), ("stones", stones()), ("scrub", scrub())):
        back = Image.new("RGBA", im.size, (150, 170, 190, 255))
        back.alpha_composite(im.convert("RGBA"))
        back.convert("RGB").save(f"{sys.argv[1]}/{name}.png")
