"""Paint the bark of the Forest Camp logs as a tile that repeats in both directions.

The tile covers about 1.2 m along the trunk (x) and 0.94 m around it (y). The kit shader takes
its relief from the brightness of the atlas, so the gaps between the plates are the dark values.
moss_tile() is a cut of the same tile with tufts on it, so a face can use either one without a seam.
"""
import numpy as np
from PIL import Image

W, H = 496, 304
SIDE = H / 3
CUT = (128, 0)
MOSSY = 240
FINE = 2
LAP = 72
CROP = (300, 890, 760, 1240)
TONE = 92
LUMA = np.array([.27, .6, .13])


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)

    return t * t * (3 - 2 * t)


def filtered(data, sx, sy):
    h, w = data.shape
    fy, fx = np.fft.fftfreq(h)[:, None], np.fft.fftfreq(w)[None]
    keep = np.exp(-2 * np.pi ** 2 * ((fx * sx) ** 2 + (fy * sy) ** 2))

    return np.fft.ifft2(np.fft.fft2(data) * keep).real


def noise(shape, sx, sy, seed):
    out = filtered(np.random.default_rng(seed).normal(size=shape), sx, sy)

    return (out - out.mean()) / out.std()


def crop(folder, name, kind):
    x, y, w, h = CROP
    data = np.asarray(Image.open(f'{folder}/{name}.{kind}.jpg').convert('L' if kind in ('ao', 'h') else 'RGB').resize((2048, 2048), Image.Resampling.LANCZOS), float)
    data = np.rot90(data[np.ix_(np.arange(y, y + h) % 2048, np.arange(x, x + w) % 2048)])
    bands = [data] if data.ndim == 2 else list(np.moveaxis(data, -1, 0))
    size = ((W + LAP) * FINE, (H + LAP) * FINE)
    out = [np.asarray(Image.fromarray(k.astype(np.float32)).resize(size, Image.Resampling.LANCZOS), float) for k in bands]

    return out[0] if data.ndim == 2 else np.stack(out, -1)


def join(layers, height):
    for axis in (0, 1):
        span = height.shape[axis] - LAP * FINE
        first, last = (np.take(height, range(*r), axis) for r in ((0, LAP * FINE), (span, span + LAP * FINE)))
        t = ((np.arange(LAP * FINE) + .5) / (LAP * FINE)).reshape((-1, 1) if axis == 0 else (1, -1))
        mix = smooth(.42, .58, t + (first - last) * 4 * t * (1 - t))

        def close(data):
            m = mix[..., None] if data.ndim == 3 else mix
            head = np.take(data, range(0, LAP * FINE), axis) * m + np.take(data, range(span, span + LAP * FINE), axis) * (1 - m)

            return np.concatenate((head, np.take(data, range(LAP * FINE, span), axis)), axis)

        layers = [close(k) for k in layers]
        height = close(height)

    return layers, height


def flat(data, radius):
    near = filtered(np.pad(data, 200, mode='reflect'), radius, radius)[200:-200, 200:-200]

    return data - near


def tile(folder):
    height = crop(folder, 'bark_brown_01', 'h') / 255
    color = crop(folder, 'bark_brown_01', 'd')
    shade = crop(folder, 'bark_brown_01', 'ao') / 255
    height = flat(height, 15 * FINE)
    height = np.clip(height / (np.percentile(np.abs(height), 90) * 2), -1, 1)
    level = np.log(np.maximum(color @ LUMA, 4))
    level = flat(level, 9 * FINE)
    (level, shade), height = join([level, shade], height)
    shape = height.shape
    ridge = height + .16 * noise(shape, 40 * FINE, 9 * FINE, 75)
    gap = smooth(-.02, -.62, ridge)
    crest = smooth(.02, .42, ridge)
    rise = np.clip(filtered(ridge, 1.2 * FINE, 1.2 * FINE) - filtered(ridge, 4.5 * FINE, 4.5 * FINE), -.4, .4)
    age = noise(shape, 60 * FINE, 24 * FINE, 76)
    tone = np.exp(1.15 * level + .8 * rise + .05 * age)
    tone *= .70 + .52 * crest
    tone *= np.clip(shade, .2, 1) ** .7
    tone *= 1 - .66 * gap
    tone /= tone.mean()
    tone = np.where(tone > 1, 1 + .72 * np.tanh((tone - 1) / .72), tone) * TONE
    warm = np.array([1.17, .96, .76])
    gray = np.array([1.08, .985, .86])
    mix = np.clip(.45 + .45 * crest + .22 * noise(shape, 26 * FINE, 8 * FINE, 77), 0, 1)[..., None]
    out = (warm * (1 - mix) + gray * mix) * tone[..., None]
    out *= 1 - gap[..., None] * np.array([0, .08, .18])
    small = out.reshape(H, FINE, W, FINE, 3).mean((1, 3))
    small += (small - np.stack([filtered(small[..., i], .9, .9) for i in range(3)], -1)) * .5

    return np.clip(small, 8, 230), gap.reshape(H, FINE, W, FINE).mean((1, 3))


def wrap(data, top, left):
    return np.pad(data, ((top, top), (left, left), (0, 0)), mode='wrap')


def tufts(shape, cover, seed):
    rng = np.random.default_rng(seed)
    h, w = shape
    y, x = np.mgrid[:h, :w] + .5
    out, tone = np.zeros(shape), np.zeros(shape)
    spots = np.argwhere(cover > .02)

    for cy, cx in spots[rng.permutation(len(spots))[:int(cover.sum() * .62)]]:
        lean = rng.normal(0, .8)
        long = rng.uniform(1.8, 4.6)
        near = (slice(max(cy - 8, 0), cy + 9), slice(max(cx - 8, 0), cx + 9))
        dy, dx = y[near] - cy - rng.uniform(), x[near] - cx - rng.uniform()
        along = dx * np.sin(lean) + dy * np.cos(lean)
        side = -dx * np.cos(lean) + dy * np.sin(lean)
        blade = np.exp(-(side / .75) ** 2) * np.exp(-(along / long) ** 4)
        shine = rng.uniform(.25, 1) * (.75 - .35 * np.clip(along / long, -1, 1))
        tone[near] = np.where(blade > out[near] * .8, shine, tone[near])
        out[near] = np.maximum(out[near], blade)

    return out, tone


def moss_tile(bark, dark):
    left, top = CUT
    size = MOSSY + 16
    rows, cols = (np.arange(size) - 8 + top) % H, (np.arange(size) - 8 + left) % W
    out, pit = bark[np.ix_(rows, cols)].copy(), dark[np.ix_(rows, cols)]
    y, x = np.mgrid[:size, :size] - 7.5
    lump = noise((size, size), 7, 3.5, 12) * .30 + noise((size, size), 2.6, 1.8, 13) * .17
    field = np.full((size, size), -9.0)

    for cy, cx, tall, wide in ((46, 104, 23, 46), (62, 150, 12, 26), (28, 70, 8, 15), (150, 118, 26, 38), (134, 168, 11, 20), (174, 84, 9, 18)):
        field = np.maximum(field, 1 - np.hypot((y - cy) / tall, (x - cx) / wide))

    cover = smooth(.02, .42, field + lump * smooth(-.7, .1, field) + .16 * pit)
    blades, shine = tufts((size, size), cover, 21)
    bed = np.clip(filtered(cover, 2.4, 2.4), 0, 1)
    out *= 1 - .50 * bed[..., None]
    tone = np.array([50, 58, 20.]) + np.array([112, 112, 34.]) * shine[..., None]

    return out + (tone - out) * (smooth(.18, .55, blades) * np.clip(cover * 2.2, 0, 1))[..., None]


if __name__ == '__main__':
    import sys

    made, deep = tile(sys.argv[1])
    Image.fromarray(np.uint8(wrap(made, 8, 8))).save(sys.argv[2])
    Image.fromarray(np.uint8(np.clip(moss_tile(made, deep), 0, 255))).save(sys.argv[3])
