import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[0]
SOURCE = Path(__file__).resolve().parent / "snow_src"
SIZE = 1024
METRES = 3.4
WIND = -0.62
TONE = np.array([0.72, 0.735, 0.755])


def band(rng, low, high, stretch=1.0, angle=0.0):
    freq = np.fft.fftfreq(SIZE, METRES / SIZE)
    fx, fz = np.meshgrid(freq, freq)
    c, s = np.cos(angle), np.sin(angle)
    along = (fx * c + fz * s) * stretch
    across = -fx * s + fz * c
    reach = np.maximum(np.hypot(along, across), 1e-6)
    gate = np.exp(-((np.log(reach) - np.log((low * high) ** 0.5)) / (0.5 * np.log(high / low))) ** 2)
    gate[0, 0] = 0
    field = np.fft.ifft2(np.fft.fft2(rng.standard_normal((SIZE, SIZE))) * gate).real

    return field / field.std()


def blurred(field, sigma):
    freq = np.fft.fftfreq(SIZE)
    fx, fz = np.meshgrid(freq, freq)
    gate = np.exp(-2 * (np.pi * sigma) ** 2 * (fx * fx + fz * fz))

    return np.fft.ifft2(np.fft.fft2(field) * gate).real


def smooth(low, high, value):
    u = np.clip((value - low) / (high - low), 0, 1)

    return u * u * (3 - 2 * u)


def crests(rng, count, low, high, stretch, angle):
    ridge = np.zeros((SIZE, SIZE))

    for _ in range(count):
        ridge = np.maximum(ridge, 1 - np.abs(band(rng, low, high, stretch, angle)) * 1.1)

    return blurred(np.clip(ridge, 0, 1) ** 1.6, 2)


def lean(name, repeat=1):
    side = SIZE // repeat
    field = np.asarray(Image.open(SOURCE / f"{name}_n.jpg").convert("RGB").resize((side, side), Image.Resampling.LANCZOS), float) / 127.5 - 1
    field = np.tile(field, (repeat, repeat, 1))
    tilt = field[:, :, :2] / np.maximum(field[:, :, 2:], 0.25)

    return tilt - tilt.mean((0, 1))


def height(name, repeat=1):
    side = SIZE // repeat
    field = np.asarray(Image.open(SOURCE / f"{name}.jpg").convert("L").resize((side, side), Image.Resampling.LANCZOS), float)
    field = np.tile(field, (repeat, repeat))

    return (field - field.mean()) / field.std()


def powder(rng):
    drift = 0.011 * band(rng, 0.45, 1.1, 1.8, WIND) + 0.0065 * band(rng, 1.4, 3.2, 1.6, WIND + 0.5)
    x = (np.arange(SIZE) + 0.5) * METRES / SIZE
    line = 2.55 + 0.12 * np.sin(2 * np.pi * x / METRES)
    trail = np.exp(-(((x[None, :] - line[:, None]) / 0.42) ** 4))
    trail = trail * smooth(-1.4, -0.2, band(rng, 0.4, 1.0))
    tilt = 1.9 * lean("Snow010A") + 1.0 * lean("Snow006") * (1 - 0.6 * trail)[:, :, None] + 1.35 * lean("snow_01", 2) * trail[:, :, None]
    relief = drift + 0.012 * height("Snow010A") + 0.007 * height("Snow006") + 0.012 * height("snow_01", 2) * trail

    return drift, relief, tilt


def groove(relief, rng, centre, width, depth, chatter):
    x = (np.arange(SIZE) + 0.5) * METRES / SIZE
    z = x[:, None]
    line = centre + 0.025 * np.sin(z * 2 * np.pi / METRES) + 0.007 * band(rng, 0.8, 3)
    off = np.abs(x[None, :] - line)
    filled = smooth(-1.6, 0.9, band(rng, 0.35, 1.1, 1.0) + 0.35 * band(rng, 2, 6))
    inside = (1 - smooth(width * 0.28, width * 0.72, off)) * (0.12 + 0.88 * filled)
    berm = np.exp(-(((off - width * 0.9) / (width * 0.3)) ** 2)) * filled
    lumps = 0.7 + 0.3 * np.clip(band(rng, 2, 6), -1, 1)
    cut = blurred(relief, 26) + 0.4 * (relief - blurred(relief, 26)) - depth
    cut = cut + 0.0009 * chatter * np.sin(z * 2 * np.pi * 34 / METRES)

    return relief * (1 - inside) + cut * inside + berm * depth * 0.45 * lumps


def tracks(relief, rng):
    relief = blurred(relief, 7) * 0.6

    for centre in (0.75, 0.95):
        relief = groove(relief, rng, centre, 0.1, 0.015, 0)

    for centre in (2.2, 2.9):
        relief = groove(relief, rng, centre, 0.15, 0.019, 1)

    return relief


def save(path, field, quality):
    Image.fromarray(np.uint8(np.clip(field, 0, 1) * 255 + 0.5)).save(path, quality=quality, optimize=True, subsampling=0)


def normals(relief):
    step = METRES / SIZE
    gx = (np.roll(relief, -1, 1) - np.roll(relief, 1, 1)) / (2 * step)
    gz = (np.roll(relief, -1, 0) - np.roll(relief, 1, 0)) / (2 * step)

    return np.dstack([0.5 - 0.5 * gx, 0.5 + 0.5 * gz, np.full_like(gx, 0.97)])


def main(out):
    rng = np.random.default_rng(318)
    drift, relief, tilt = powder(rng)
    step = METRES / SIZE
    tilt[:, :, 0] -= (np.roll(drift, -1, 1) - np.roll(drift, 1, 1)) / (2 * step) * 1.1
    tilt[:, :, 1] += (np.roll(drift, -1, 0) - np.roll(drift, 1, 0)) / (2 * step) * 1.1
    tilt = tilt + 0.3 * (tilt - np.dstack([blurred(tilt[:, :, k], 12) for k in range(2)]))
    facing = -tilt[:, :, 0] * 0.657 - tilt[:, :, 1] * 0.753
    facing = facing + 0.35 * (facing - blurred(facing, 1.6))
    facing = facing + 0.75 * (blurred(facing, 1.5) - blurred(facing, 12))
    lit = np.tanh(facing * 1.5)
    hollow = np.clip((blurred(relief, 16) - relief) / 0.03, 0, 1)
    glint = np.clip(band(rng, 80, 170) - 1.7, 0, 1) * smooth(-0.1, 0.3, lit)
    warm = np.clip(lit, 0, 1)[:, :, None] * [0.38, 0.33, 0.29]
    cool = np.clip(-lit, 0, 1)[:, :, None] * [0.29, 0.225, 0.12]
    colour = 1 + warm - cool - hollow[:, :, None] * [0.07, 0.05, 0.02]
    colour = np.clip(colour + glint[:, :, None] * 0.35, 0.35, None)
    colour = colour * (TONE / colour.mean((0, 1)))
    print("mean", np.clip(colour, 0, 1).mean((0, 1)).round(4), "std", colour.std((0, 1)).round(4), "clip", (colour > 1).mean().round(4))
    flat = np.dstack([0.5 + 0.5 * tilt[:, :, 0], 0.5 + 0.5 * tilt[:, :, 1], np.full((SIZE, SIZE), 0.97)])
    save(out / "alpine_snow_a.jpg", colour, 80)
    save(out / "alpine_snow_n.jpg", flat, 75)
    save(out / "alpine_track_n.jpg", normals(blurred(tracks(relief, rng), 2.5)), 88)


main(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "src/client/assets/textures/terrain")
