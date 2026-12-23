import os
from pathlib import Path
import struct
import sys

sys.path.insert(0, os.environ.get("PYLIB", os.path.expanduser("~/.cache/battle/pylib")))

import etcpak
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[3]
SKY = ROOT / "src/client/assets/sky"
WIDTH, HEIGHT = 4096, 1024
POLAR = 0.572916
AIR = (
    (0.00, (54, 106, 194)),
    (0.30, (66, 122, 202)),
    (0.56, (86, 146, 214)),
    (0.64, (100, 161, 225)),
    (0.72, (111, 172, 234)),
    (0.80, (126, 183, 240)),
    (0.90, (150, 200, 247)),
    (1.00, (168, 210, 250)),
)
CLOUD = np.array([0.965, 0.945, 0.985])
LEAN = 0.30
SHEET = 2048


def smooth(low, high, x):
    t = np.clip((x - low) / (high - low), 0, 1)

    return t * t * (3 - 2 * t)


def noise(seed, along, across, slope, finest, turn=LEAN):
    rng = np.random.default_rng(seed)
    step = np.pi / SHEET
    fx, fy = np.fft.fftfreq(SHEET, step)[None], np.fft.fftfreq(SHEET, step)[:, None]
    gx, gy = fx * np.cos(turn) + fy * np.sin(turn), fy * np.cos(turn) - fx * np.sin(turn)
    reach = np.hypot(gx * along, gy * across)
    power = np.where(reach > 0.7, np.maximum(reach, 1e-6) ** -slope, 0) * np.exp(-((np.hypot(gx, gy) * finest) ** 2))
    field = np.fft.ifft2(np.fft.fft2(rng.standard_normal((SHEET, SHEET))) * power).real

    return ((field - field.mean()) / field.std()).astype(np.float32)


def sample(field, x, y):
    u, v = x / np.pi * SHEET, y / np.pi * SHEET
    i, j = np.floor(u).astype(int), np.floor(v).astype(int)
    fu, fv = (u - i).astype(np.float32), (v - j).astype(np.float32)
    at = lambda a, b: field[(j + b) % SHEET, (i + a) % SHEET]

    return (at(0, 0) * (1 - fu) + at(1, 0) * fu) * (1 - fv) + (at(0, 1) * (1 - fu) + at(1, 1) * fu) * fv


def veil():
    polar = np.minimum((np.arange(HEIGHT) + 0.5) / HEIGHT / POLAR, np.pi / 2)[:, None]
    high = np.cos(polar)
    x = ((np.arange(WIDTH) + 0.5) / WIDTH * 2 * np.pi)[None] + np.zeros_like(polar)
    y = 1.25 * np.log(np.tan(polar / 2)) + 0.9 * np.exp(-high / 0.22) + np.zeros_like(x)
    bend = sample(noise(11, 1.1, 0.8, 3.0, 0.12), x, y)
    comb = sample(noise(17, 0.20, 0.12, 2.6, 0.02), x, y)
    y = y + bend * 0.05 + comb * 0.004
    banks = sample(noise(29, 0.62, 0.22, 2.0, 0.03), x, y)
    tufts = sample(noise(37, 0.22, 0.085, 1.75, 0.005), x, y)
    threads = sample(noise(41, 0.24, 0.050, 1.55, 0.0050, LEAN + 0.14), x, y)
    ripples = sample(noise(53, 0.075, 0.045, 1.6, 0.005, LEAN + 0.62), x, y)
    band = 0.62 * np.exp(-(((high - 0.38 - 0.08 * bend) / 0.22) ** 2)) - 0.40
    place = smooth(-0.6, 2.4, banks + 1.3 * band)
    fibre = 0.50 * tufts + 0.52 * threads + 0.32 * ripples
    thick = place ** 1.45 * np.exp(0.98 * fibre) * 1.02
    cloud = 0.67 * (1 - np.exp(-thick)) * smooth(0.02, 0.15, high) * smooth(0.12, 0.45, polar)

    return np.where(cloud < 0.012, 0, cloud)


def paint():
    drop = np.clip((np.arange(HEIGHT) + 0.5) / HEIGHT / POLAR / (np.pi / 2), 0, 1)
    air = np.stack([np.interp(drop, [d for d, _ in AIR], [c[k] / 255 for _, c in AIR]) for k in range(3)], -1)[:, None]
    cloud = veil()[..., None]

    return air * (1 - cloud) + CLOUD * cloud


def pack(image):
    chain = []
    level = image

    while min(level.size) >= 4:
        chain.append(etcpak.compress_etc2_rgb(level.convert("RGBA").tobytes(), *level.size))
        level = level.resize((level.size[0] // 2, level.size[1] // 2), Image.BOX)

    blob = bytearray(b"DFE2") + struct.pack("<HHBB", *image.size, len(chain), 0)

    for part in chain:
        blob += struct.pack("<I", len(part)) + part

    return blob


def main():
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else SKY
    image = Image.fromarray(np.rint(np.clip(paint(), 0, 1) * 255).astype(np.uint8))
    image.save(out / "suburb_noon.jpg", quality=92, subsampling=0)
    (out / "suburb_noon.etc").write_bytes(pack(image))


if __name__ == "__main__":
    main()
