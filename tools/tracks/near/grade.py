import numpy as np
from PIL import Image


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def summer(rgb, amount=1.0):
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    mx = rgb.max(-1)
    mn = rgb.min(-1)
    v = mx
    s = (mx - mn) / np.maximum(mx, 1e-4)
    d = np.maximum(mx - mn, 1e-4)
    h = np.where(mx == r, ((g - b) / d) % 6, np.where(mx == g, (b - r) / d + 2, (r - g) / d + 4)) * 60
    veg = smooth(18, 34, h) * (1 - smooth(78, 110, h)) * smooth(0.10, 0.24, s) * (1 - smooth(0.78, 0.92, v))
    greenish = smooth(60, 80, h) * (1 - smooth(150, 175, h)) * smooth(0.08, 0.2, s)
    shift = veg * 27 * amount
    h2 = h + shift
    s2 = np.clip(s * (1 + 0.16 * veg * amount + 0.04 * greenish * amount), 0, 1)
    v2 = v * (1 - 0.13 * veg * amount)
    pale = (1 - smooth(0.08, 0.2, s)) * smooth(0.55, 0.95, v)
    v2 = v2 * (1 - 0.26 * pale * amount)
    c = v2 * s2
    hp = (h2 % 360) / 60
    x = c * (1 - np.abs(hp % 2 - 1))
    z = np.zeros_like(c)
    sel = [(hp < 1), (hp < 2), (hp < 3), (hp < 4), (hp < 5), (hp >= 0)]
    choices = [np.stack(t, -1) for t in ((c, x, z), (x, c, z), (z, c, x), (z, x, c), (x, z, c), (c, z, x))]
    out = np.select([np.repeat(m[..., None], 3, -1) for m in sel], choices) + (v2 - c)[..., None]
    warm = np.array([1.04, 0.99, 0.91])
    out = out * (1 + (warm - 1) * pale[..., None] * amount)
    lum = out @ np.array([0.2126, 0.7152, 0.0722])
    out = lum[..., None] + (out - lum[..., None]) * (1 + 0.06 * amount)
    out = out + (out * out * (3 - 2 * out) - out) * 0.12 * amount
    return np.clip(out, 0, 1)



def heath(rgb, amount=1.0):
    from PIL import ImageFilter
    lum = rgb @ np.array([0.3, 0.59, 0.11], np.float32)
    mx = rgb.max(-1)
    s = (mx - rgb.min(-1)) / np.maximum(mx, 1e-4)
    im = Image.fromarray((lum * 255).astype(np.uint8))
    mean = np.asarray(im.filter(ImageFilter.BoxBlur(3)), np.float32) / 255
    sq = Image.fromarray((np.clip(lum * lum, 0, 1) * 255).astype(np.uint8))
    var = np.maximum(np.asarray(sq.filter(ImageFilter.BoxBlur(3)), np.float32) / 255 - mean * mean, 0)
    rough = smooth(0.025, 0.065, np.sqrt(var))
    pale = (1 - smooth(0.1, 0.22, s)) * smooth(0.4, 0.62, lum) * rough
    target = lum[..., None] * np.array([0.92, 0.98, 0.72]) * 0.88
    return rgb + (target - rgb) * (pale * 0.8 * amount)[..., None]
