import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from PIL import Image

CELL, FRAMES, KINDS = 192, 16, 4
WIDE, TALL, SHOTS = 1024, 256, 12
LONG, LOW, HIGH = 2.4, -0.35, 1.35


def ease(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def take(f, x, y):
    h, w = f.shape[:2]
    i, j = np.floor(x).astype(np.int32), np.floor(y).astype(np.int32)
    a, b = (x - i).astype(np.float32), (y - j).astype(np.float32)
    i, j = i % w, j % h
    r, d = (i + 1) % w, (j + 1) % h
    return (f[j, i] * (1 - a) + f[j, r] * a) * (1 - b) + (f[d, i] * (1 - a) + f[d, r] * a) * b


def noise(rng, shape, size, slope, stretch=1.0, low=0.6):
    h, w = shape
    ky = np.fft.fftfreq(h, size[1] / h)[:, None]
    kx = np.fft.rfftfreq(w, size[0] / w)[None]
    k = np.sqrt((kx * stretch) ** 2 + ky**2)
    k[0, 0] = 1
    gain = k**-slope * ease(0.5 * low, 1.5 * low, k) * np.exp(-((k / 90) ** 2))
    gain[0, 0] = 0
    f = np.fft.irfft2(np.fft.rfft2(rng.standard_normal(shape)) * gain, shape).astype(np.float32)
    return f / f.std()


class Air:
    def __init__(self, shape, size):
        h, w = shape
        self.shape, self.size = shape, size
        self.cell = (size[0] / w, size[1] / h)
        self.ky = 2 * np.pi * np.fft.fftfreq(h, self.cell[1])[:, None]
        self.kx = 2 * np.pi * np.fft.rfftfreq(w, self.cell[0])[None]
        self.k2 = self.kx**2 + self.ky**2
        self.k2[0, 0] = 1
        self.jj, self.ii = np.mgrid[0:h, 0:w].astype(np.float32)
        self.dx = np.zeros(shape, np.float32)
        self.dy = np.zeros(shape, np.float32)
        self.spin = np.zeros(shape, np.float32)

    def wind(self):
        p = np.fft.rfft2(self.spin) / self.k2
        p[0, 0] = 0
        u = np.fft.irfft2(1j * self.ky * p, self.shape).astype(np.float32)
        v = np.fft.irfft2(-1j * self.kx * p, self.shape).astype(np.float32)
        return u, v

    def step(self, dt, lift=None, drift=(0, 0), thin=0.0):
        if lift is not None:
            self.spin += dt * np.fft.irfft2(1j * self.kx * np.fft.rfft2(lift), self.shape).astype(np.float32)

        u, v = self.wind()
        u, v = u + drift[0], v + drift[1]
        mid = (self.ii - 0.5 * dt * u / self.cell[0], self.jj - 0.5 * dt * v / self.cell[1])
        x = self.ii - dt * take(u, *mid) / self.cell[0]
        y = self.jj - dt * take(v, *mid) / self.cell[1]
        self.spin = take(self.spin, x, y) * np.exp(-thin * dt)
        self.dx = take(self.dx, x, y) + (x - self.ii)
        self.dy = take(self.dy, x, y) + (y - self.jj)

    def origin(self, f):
        return take(f, self.ii + self.dx, self.jj + self.dy)


def trail(seed):
    rng = np.random.default_rng(seed)
    size = (LONG, (HIGH - LOW) * 1.15)
    shape = (768, 1024)
    air = Air(shape, size)
    y = LOW + (air.jj + 0.5) * air.cell[1]
    silk = noise(rng, shape, size, 1.35, 5.5, 2.2)
    hair = noise(rng, shape, size, 0.9, 9.0)
    lump = noise(rng, shape, size, 1.7, 1.5, 2.4)
    fine = noise(rng, shape, size, 1.15, 1.3)
    along = np.sin(2 * np.pi * air.ii / shape[1] * 3 + 1.1) * 0.5 + np.sin(2 * np.pi * air.ii / shape[1] * 7 + 4) * 0.5
    edge = 0.965 + 0.018 * along
    fuel = ease(0.10, 0.88, y + 0.08 * lump) * (1 - ease(edge - 0.035, edge + 0.020, y))
    dense = fuel * (0.58 + 0.17 * silk + 0.09 * hair + 0.15 * lump)
    gusts = ease(-0.1, 0.4, y) * (1 - ease(1.02, 1.2, y))
    air.spin = (11 * noise(rng, shape, size, 0.55, 1.2, 5) + 7 * noise(rng, shape, size, 0.9, 1.2, 2)) * gusts
    air.spin += 16 * np.exp(-(((y - 0.95) / 0.05) ** 2)) * (1 + 0.9 * noise(rng, shape, size, 0.8, 1, 4))
    air.spin -= air.spin.mean()
    frames, span, per = [], 0.52, 9
    dt = span / (SHOTS - 1) / per

    for n in range(SHOTS):
        if n:
            for _ in range(per):
                air.step(dt, drift=(0, 0.10), thin=1.2)

        k = n / (SHOTS - 1)
        body = air.origin(dense)
        grain = air.origin(fine)
        strand = air.origin(hair)
        cool = 0.05 + 1.02 * k**0.85
        heat = np.clip((body * (1.18 + 0.16 * grain * min(1, 3 * k)) - cool * (0.60 + 0.10 * strand)) * 1.25, 0, 1)
        heat *= 1 - 0.35 * k
        sooty = np.clip(body * 1.15 - 0.55 * heat, 0, 1) * ease(0.06, 0.35, k) * (1 - ease(0.60, 1.0, k)) * (0.75 + 0.20 * grain)
        both = np.stack([heat, np.clip(sooty, 0, 1)], -1)[: round(shape[0] / 1.15)]
        frames.append(shrink(both, (WIDE, TALL)))

    return frames


def trails():
    a, b = trail(5), trail(29)
    out = []

    for x, y in zip(a, b):
        x, y = x.astype(np.float32), np.roll(y, WIDE // 3, 1).astype(np.float32)
        out.append(np.clip(np.maximum(x, 0.62 * y) + 0.20 * np.minimum(x, y), 0, 255).astype(np.uint8))

    return out


def shrink(both, size):
    out = []

    for c in range(2):
        im = Image.fromarray((np.clip(both[..., c], 0, 1) * 65535).astype(np.uint16).astype(np.int32), "I").convert("F")
        out.append(np.asarray(im.resize(size, Image.LANCZOS)))

    return (np.clip(np.stack(out, -1) / 65535, 0, 1) * 255 + 0.5).astype(np.uint8)


def puff(seed):
    rng = np.random.default_rng(seed)
    size, shape = (2.0, 2.0), (512, 512)
    sheets = []

    for layer in range(2):
        air = Air(shape, size)
        x = (air.ii + 0.5) * air.cell[0] - 1
        y = (air.jj + 0.5) * air.cell[1]
        lump = noise(rng, shape, size, 1.5, 1, 1.5)
        fine = noise(rng, shape, size, 1.1, 1, 3)
        lean = rng.uniform(-0.35, 0.35)
        up = y - 0.62
        side = x - lean * up + 0.07 * lump
        half = 0.25 * np.sqrt(np.clip(1 - (up / 0.40) ** 2, 0.01, 1)) * (1 - 0.55 * up)
        fuel = (1 - ease(0.25, 1.15, np.abs(side) / half)) * (1 - ease(0.24, 0.42, np.abs(up + 0.05 * lump)))
        fuel = np.clip(fuel * (0.88 + 0.19 * lump + 0.09 * fine), 0, 1.3)
        near = 1 - ease(0.35, 0.8, np.sqrt(side**2 + (0.6 * up) ** 2))
        air.spin = (8 * noise(rng, shape, size, 0.7, 1, 3) + 8 * noise(rng, shape, size, 0.9, 1, 1.3)) * near
        air.spin -= air.spin.mean()
        out, span, per, mass = [], 0.50, 8, fuel
        dt = span / (FRAMES - 1) / per

        for n in range(FRAMES):
            if n:
                for _ in range(per):
                    air.step(dt, lift=mass * 14, thin=0.6)
                    mass = air.origin(fuel) * (1 - 0.6 * n / FRAMES)

            k = n / (FRAMES - 1)
            body, grain = air.origin(fuel), air.origin(fine)
            born = 0.55 + 0.45 * ease(0, 0.16, k)
            heat = np.clip((body * (1.05 + 0.18 * grain) * born - 0.14 - 0.98 * k**0.95) * 1.35, 0, 1) * (1 - 0.25 * k)
            sooty = np.clip(body - 0.7 * heat, 0, 1) * ease(0.15, 0.5, k) * (1 - ease(0.66, 1.0, k)) * 0.5
            out.append(np.stack([heat, sooty], -1))

        sheets.append(out)

    rim = np.minimum(np.minimum(x + 0.62, 0.62 - x), np.minimum(y - 0.16, 1.40 - y))
    rim = ease(0, 0.08, rim)[..., None]
    both = [(np.clip(np.maximum(a, 0.7 * b) + 0.25 * np.minimum(a, b), 0, 1) * rim)[41:359, 97:415][::-1] for a, b in zip(*sheets)]

    return [shrink(shot, (CELL - 4, CELL - 4)) for shot in both]


def torch(seed):
    rng = np.random.default_rng(seed)
    size, shape = (1.0, 0.5), (512, 1024)
    air = Air(shape, size)
    y = (air.jj + 0.5) * air.cell[1]
    up = y - 0.035
    heat = np.zeros(shape, np.float32)
    dt, loop, fade, warm = 1 / 240, 16 * 8, 6, 120
    shots = []
    bed = 1 - ease(0.008, 0.034, np.abs(up))
    lid = 1 - ease(0.38, 0.47, y)
    low = ease(0.0, 0.012, y)
    waves = np.arange(shape[1] // 2 + 1)[None]
    small = ease(3, 9, waves)
    feed = [noise(rng, shape, size, 0.5, 1, 11) for _ in range(7)]
    hot = [ease(-0.9, 0.9, take(f, air.ii, np.full(shape, 40, np.float32))) for f in feed]

    for n in range(warm + loop + fade * 8):
        phase = n / 22
        a, b, k = int(phase) % 7, (int(phase) + 1) % 7, ease(0, 1, phase % 1)
        beat = hot[a] * (1 - k) + hot[b] * k
        heat = np.maximum(heat, bed * (0.62 + 0.58 * beat))
        air.spin += 0.9 * (feed[a] * (1 - k) + feed[b] * k) * (1 - ease(0.1, 0.4, y))
        air.dx[:], air.dy[:] = 0, 0
        air.step(dt, lift=heat * 46, drift=(0, 1.05), thin=3.5)
        heat = take(heat, air.ii + air.dx, air.jj + air.dy)
        heat = np.clip(heat - dt * (1.7 + 9.5 * y), 0, 1.25) * lid * low
        air.spin = np.fft.irfft(np.fft.rfft(air.spin, axis=1) * small, shape[1], axis=1).astype(np.float32) * (0.1 + 0.9 * lid)

        if n >= warm and (n - warm) % 8 == 0:
            sharp = np.clip(heat * 1.12 - 0.07, 0, 1)
            sooty = np.clip(0.55 * ease(0.01, 0.14, heat) - 0.8 * heat, 0, 1)
            shots.append(np.stack([sharp, sooty], -1)[14:442])

    out = []

    for i in range(16):
        f = shots[i]

        if i < fade:
            k = (i + 0.5) / fade
            f = np.maximum(f * ease(0, 0.6, k), shots[16 + i] * (1 - ease(0.4, 1, k)))

        out.append(shrink(f[::-1], (512, 128)))

    return out


def main(folder):
    folder = Path(folder)

    with Pool(5) as pool:
        strip = pool.apply_async(trails)
        line = pool.apply_async(torch, (7,))
        kinds = pool.map(puff, (11, 23, 46, 77))
        strip = strip.get()
        line = line.get()

    sheet = np.zeros((CELL * 8, CELL * 8, 2), np.uint8)

    for kind, shots in enumerate(kinds):
        for i, shot in enumerate(shots):
            n = kind * FRAMES + i
            y, x = n // 8 * CELL + 2, n % 8 * CELL + 2
            sheet[y : y + CELL - 4, x : x + CELL - 4] = shot

    Image.fromarray(sheet, "LA").save(folder / "flames.png", optimize=True)
    Image.fromarray(np.concatenate(line, 0), "LA").save(folder / "fireline.png", optimize=True)
    Image.fromarray(np.concatenate(strip, 0), "LA").save(folder / "firetrail.png", optimize=True)


if __name__ == "__main__":
    main(sys.argv[1])
