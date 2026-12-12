import numpy as np
from PIL import Image, ImageFilter

SIZE = 512


def noise(size, scale, seed, power=2.0):
    rng = np.random.default_rng(seed)
    white = rng.standard_normal(size)
    fy = np.fft.fftfreq(size[0])[:, None]
    fx = np.fft.fftfreq(size[1])[None, :]
    f = np.sqrt(fx * fx + fy * fy) * scale
    spectrum = np.fft.fft2(white) / (1 + f**power)
    spectrum[0, 0] = 0
    field = np.real(np.fft.ifft2(spectrum))
    return (field - field.mean()) / (field.std() + 1e-6)


def blur(field, radius):
    h, w = field.shape
    fy = np.fft.fftfreq(h)[:, None]
    fx = np.fft.fftfreq(w)[None, :]
    kernel = np.exp(-2 * (np.pi * radius) ** 2 * (fx * fx + fy * fy))
    return np.real(np.fft.ifft2(np.fft.fft2(field) * kernel))


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def grain(photo):
    luma = np.asarray(photo.convert("L"), float)
    luma = luma[: int(luma.shape[0] * 0.78)]
    tall = np.concatenate([luma, luma[::-1]], axis=0)
    img = Image.fromarray(np.clip(tall, 0, 255).astype(np.uint8)).resize((SIZE, SIZE), Image.Resampling.LANCZOS)
    tall = np.asarray(img, float)
    fine = tall - np.asarray(img.filter(ImageFilter.GaussianBlur(9)), float)
    wide = np.asarray(img.filter(ImageFilter.GaussianBlur(9)), float)
    wide = wide - wide.mean()
    return fine / (fine.std() + 1e-6), wide / (wide.std() + 1e-6)


def relief(color, height, depth, light=(-0.35, 0.55)):
    gy, gx = np.gradient(height * depth)
    shade = 1 + np.clip(light[0] * gx + light[1] * gy, -0.35, 0.3)
    return color * shade[:, :, None]


def lime(photo, stone, seed=3, band=None, tint=(239, 240, 238), chips=1.0, grime=1.0, drips=1.0):
    h = w = SIZE
    y = np.linspace(0, 1, h)[:, None] * np.ones((1, w))
    fine, wide = grain(photo)
    blotch = noise((h, w), 170, seed, 2.4)
    blotch2 = noise((h, w), 55, seed + 1, 2.2)
    cool = noise((h, w), 240, seed + 2, 2.6)
    base = np.array(tint, float)[None, None, :] * np.ones((h, w, 1))
    warm = np.array([233, 229, 218], float)
    grey = np.array([212, 211, 206], float)
    wt = smooth(-0.2, 1.8, blotch + 0.35 * blotch2) * 0.6
    gt = smooth(0.2, 2.0, cool) * 0.5
    color = base * (1 - wt[..., None]) + warm * wt[..., None]
    color = color * (1 - gt[..., None]) + grey * gt[..., None]
    color *= (1 + 0.03 * wide + 0.012 * fine)[..., None]
    streak = noise((h, w), 14, seed + 5, 2.0)
    streak = np.repeat(streak[:1], h, 0)
    drip = smooth(0.7, 2.4, streak) * np.exp(-y * 4.0) * 0.08 * drips
    color *= (1 - drip)[..., None]
    base_dirt = smooth(0.72, 1.0, y) * (0.06 + 0.05 * smooth(-0.5, 1.5, blotch2)) * grime
    color *= (1 - base_dirt)[..., None] * np.array([1.0, 0.99, 0.97])
    height = 0.18 * blur(fine, 1.2) + 0.12 * wide + 0.25 * blotch2
    if chips > 0:
        field = noise((h, w), 60, seed + 7, 2.2) + 0.3 * noise((h, w), 12, seed + 8, 1.8)
        edge = np.minimum(np.minimum(y, 1 - y), np.minimum(np.linspace(0, 1, w)[None, :], 1 - np.linspace(0, 1, w)[None, :]))
        bias = 3.4 - chips * (1.5 * smooth(0.12, 0.0, edge) + 0.9 * smooth(0.7, 0.98, y))
        hole = smooth(bias - 0.08, bias + 0.08, field)
        under = np.asarray(stone.resize((w, h), Image.Resampling.LANCZOS), float)
        under = under * 0.45 + np.array([214, 206, 190]) * 0.55
        rim = np.clip(blur(hole, 1.6) - hole, 0, 1)
        lip = np.clip(hole - blur(hole, 2.2), 0, 1)
        color = color * (1 - hole[..., None]) + under * hole[..., None]
        height = height - 2.4 * hole
        color *= (1 - 0.22 * rim)[..., None]
        color *= (1 - 0.15 * lip)[..., None]
    if band is not None:
        pigment, top = band
        wobble = 3.0 * noise((1, w), 120, seed + 11, 2.0)[0] + 0.8 * noise((1, w), 20, seed + 12, 2.0)[0]
        edge_y = (h - top) + wobble[None, :]
        rows = np.arange(h)[:, None]
        paint = smooth(-1.2, 1.2, rows - edge_y)
        flake = noise((h, w), 16, seed + 13, 2.0) + 0.5 * noise((h, w), 70, seed + 14, 2.0)
        worn = smooth(1.55, 1.9, flake) * paint
        shade = 1 + 0.05 * blotch2 + 0.02 * fine - 0.10 * smooth(h - top * 0.4, h, rows)
        paint_col = np.array(pigment, float)[None, None, :] * shade[..., None]
        p = (paint * (1 - worn))[..., None]
        color = color * (1 - p) + paint_col * p
        height = height + 0.5 * paint
    color = relief(color, height, 1.0)
    return np.clip(color, 0, 255)


def flat_lime(photo, seed=21, squash=None):
    color = lime(photo, Image.new("RGB", (8, 8), (200, 192, 176)), seed=seed, tint=(236, 234, 228), chips=0.0, grime=0.0, drips=0.0)
    if squash is not None:
        top, bottom = squash
        strip = Image.fromarray(color.astype(np.uint8)).resize((SIZE, bottom - top), Image.Resampling.LANCZOS)
        color[top:bottom] = np.asarray(strip, float)
    return color


def stones(pave, seed=5):
    rgb = np.asarray(pave, float)
    hsv = np.asarray(pave.convert("HSV"), float)
    value = rgb.mean(axis=2)
    sat = hsv[..., 1]
    local = value - blur(value, 6)
    joint = (local > 9) & (sat < 70) | (value > 205)
    joint = blur(joint.astype(float), 1.2) > 0.35
    labels = np.zeros(joint.shape, int)
    current = 0
    h, w = joint.shape
    for sy in range(h):
        for sx in range(w):
            if joint[sy, sx] or labels[sy, sx]:
                continue
            current += 1
            stack = [(sy, sx)]
            labels[sy, sx] = current
            while stack:
                cy, cx = stack.pop()
                for ny, nx in ((cy + 1, cx), (cy - 1, cx), (cy, cx + 1), (cy, cx - 1)):
                    ny %= h
                    nx %= w
                    if not joint[ny, nx] and not labels[ny, nx]:
                        labels[ny, nx] = current
                        stack.append((ny, nx))
    rng = np.random.default_rng(seed)
    tints = np.ones((current + 1, 3))
    palette = np.array([
        [1.00, 1.00, 1.00],
        [1.05, 1.00, 0.93],
        [1.08, 1.02, 0.91],
        [0.97, 0.99, 1.02],
        [0.92, 0.94, 0.97],
        [1.02, 1.01, 0.98],
    ])
    for i in range(1, current + 1):
        tints[i] = palette[rng.integers(len(palette))] * rng.uniform(0.88, 1.07)
    tint = tints[labels]
    tint = np.stack([blur(tint[..., c], 0.8) for c in range(3)], axis=2)
    grey = rgb.mean(axis=2, keepdims=True)
    out = (grey + (rgb - grey) * 0.72) * tint * np.array([1.03, 1.0, 0.95])
    mortar = (~joint)
    inner = blur(mortar.astype(float), 2.5)
    edge = np.clip(1 - inner, 0, 1) * mortar
    out *= (1 - 0.16 * edge)[..., None]
    out[joint] = out[joint] * 0.55 + np.array([214, 204, 184]) * 0.45
    return np.clip(out, 0, 255), labels, joint


def ashlar(stone):
    rgb = np.asarray(stone, float)
    grey = rgb.mean(axis=2, keepdims=True)
    out = grey + (rgb - grey) * 0.62
    out = (out - 128) * 1.12 + 128 + np.array([10, 9, 8])
    return np.clip(out, 0, 255)


def terracotta(clay, seed=31):
    rgb = np.asarray(clay.resize((SIZE, SIZE), Image.Resampling.LANCZOS), float)
    h = w = SIZE
    rows = np.arange(h)[:, None] * np.ones((1, w))
    detail = rgb.mean(axis=2) - blur(rgb.mean(axis=2), 6)
    mottle = noise((h, w), 90, seed, 2.2)
    speck = noise((h, w), 10, seed + 1, 2.0)
    base = np.array([172, 100, 66], float)
    light = np.array([196, 132, 94], float)
    dark = np.array([138, 76, 50], float)
    t = smooth(-1.2, 1.6, mottle)[..., None]
    color = dark * (1 - t) + light * t
    color = color * 0.55 + base * 0.45
    color *= (1 + 0.012 * detail + 0.03 * speck)[..., None]
    bloom = smooth(0.9, 1.8, noise((h, w), 70, seed + 2, 2.0) + 0.4 * noise((h, w), 14, seed + 3, 2.0) - 0.5 * rows / h)
    color = color * (1 - 0.55 * bloom[..., None]) + np.array([212, 192, 170]) * 0.55 * bloom[..., None]
    for at in (0.2, 0.44, 0.66):
        wobble = 1.5 * noise((1, w), 80, seed + int(at * 100), 2.0)[0][None, :]
        d = rows - (at * h + wobble)
        groove = np.exp(-(d / 2.2) ** 2)
        lip = np.exp(-((d + 4) / 2.5) ** 2)
        color *= (1 - 0.32 * groove)[..., None]
        color *= (1 + 0.10 * lip)[..., None]
    return np.clip(color, 0, 255)


def whiten(photo, target=(240, 238, 231)):
    rgb = np.asarray(photo, float)
    hi = rgb.max(axis=2)
    lo = rgb.min(axis=2)
    sat = (hi - lo) / np.maximum(hi, 1)
    wall = smooth(0.32, 0.18, sat) * smooth(120, 175, hi)
    luma = rgb.mean(axis=2, keepdims=True)
    neutral = np.array(target, float) * (luma / max(np.median(luma[wall > 0.5]), 1))
    return np.clip(rgb * (1 - wall[..., None]) + neutral * wall[..., None], 0, 255)
