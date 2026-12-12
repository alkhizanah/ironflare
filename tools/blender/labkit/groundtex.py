from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE.parent / "islandkit"))
from harbour import etc_mips

N = 512
rng = np.random.default_rng(1208)
y, x = np.mgrid[:N, :N]
f = np.fft.fftfreq(N) * 2 * np.pi


def field(sx, sy):
    filt = np.exp(-0.5 * ((f[None, :] * sx * 2) ** 2 + (f[:, None] * sy * 2) ** 2))
    signal = np.fft.ifft2(np.fft.fft2(rng.normal(size=x.shape)) * filt).real

    return signal / signal.std()


def wrap_lines(pen, count, seed, values, width, length):
    tufts = np.random.default_rng(seed)

    for _ in range(count):
        px, py = tufts.uniform(0, N * 2, 2)
        direction = tufts.uniform(0, 2 * np.pi)
        size = tufts.uniform(*length)
        tip = np.array([np.cos(direction), np.sin(direction)]) * size
        value = int(tufts.choice(values))

        for dx in (0, N * 2, -N * 2):
            for dy in (0, N * 2, -N * 2):
                x0, y0 = px + dx, py + dy

                if -40 < x0 < N * 2 + 40 and -40 < y0 < N * 2 + 40:
                    pen.line((x0, y0, x0 + tip[0], y0 + tip[1]), fill=value, width=width)


def grass():
    base = 126 + 9 * field(0.55, 0.55) + 8 * field(2.5, 2.5) + 5 * field(10, 10)
    blades = Image.fromarray(np.uint8(np.clip(base, 0, 255))).resize((N * 2, N * 2))
    pen = ImageDraw.Draw(blades)

    wrap_lines(pen, 34000, 4417, [70, 92, 112, 150, 178, 196], 2, (5, 16))
    clover = np.random.default_rng(91)

    for _ in range(900):
        cx, cy = clover.uniform(0, N * 2, 2)
        r = clover.uniform(3, 7)
        pen.ellipse((cx - r, cy - r, cx + r, cy + r), fill=int(clover.choice([150, 165, 85])))

    return np.asarray(blades.resize((N, N), Image.Resampling.LANCZOS)).astype(float)


def soil():
    s = 128 + 14 * field(0.8, 0.8) + 9 * field(3, 5) + 5 * field(12, 12)
    pebbles = Image.fromarray(np.uint8(np.clip(s, 0, 255)))
    pen = ImageDraw.Draw(pebbles)
    stones = np.random.default_rng(77)

    for _ in range(1400):
        cx, cy = stones.uniform(4, N - 4, 2)
        r = stones.uniform(1.2, 3.6)
        v = int(stones.uniform(150, 200))
        pen.ellipse((cx - r, cy - r, cx + r, cy + r), fill=v)
        pen.arc((cx - r, cy - r + 1, cx + r, cy + r + 1), 20, 160, fill=70)

    return np.asarray(pebbles).astype(float)


def sand():
    return 128 + 9 * field(1, 1) + 6 * field(6, 6) + 4 * field(20, 20)


def pavers():
    px = (x + 128 * ((y // 128) % 2)) % 256
    py = y % 128
    seam = np.minimum(np.minimum(px, 255 - px), np.minimum(py, 127 - py))
    col = ((x + 128 * ((y // 128) % 2)) // 256) % 2
    slabs = rng.uniform(-14, 14, size=(4, 2))
    tint = slabs[y // 128, col]
    p = 139 + tint + 7 * field(1.4, 1.1) + 5 * field(8, 9) + 4 * field(24, 24)
    p -= 46 * np.exp(-0.5 * (seam / 2.6) ** 2)
    bevel = np.minimum(px, py)
    p += 14 * np.exp(-0.5 * ((bevel - 5) / 1.8) ** 2)
    far = np.maximum(px, py * 2)
    p -= 8 * np.exp(-0.5 * ((255 - far) / 3) ** 2)
    stain = np.clip(field(3, 3) - 1.1, 0, None)
    p -= 16 * stain
    grit = rng.random(x.shape) < 0.012
    p[grit] -= rng.uniform(12, 30, grit.sum())
    img = Image.fromarray(np.uint8(np.clip(p, 0, 255)))
    pen = ImageDraw.Draw(img)
    cracks = np.random.default_rng(33)

    for _ in range(7):
        cx, cy = cracks.uniform(20, N - 20, 2)
        pts = [(cx, cy)]
        a = cracks.uniform(0, 2 * np.pi)

        for _ in range(int(cracks.integers(4, 9))):
            a += cracks.uniform(-0.7, 0.7)
            cx += np.cos(a) * cracks.uniform(5, 12)
            cy += np.sin(a) * cracks.uniform(5, 12)
            pts.append((cx, cy))

        pen.line(pts, fill=92, width=1)

    chips = np.random.default_rng(57)

    for _ in range(40):
        cy = chips.uniform(0, N)
        parity = int(cy // 128) % 2
        cx = (256 - 128 * parity) % 256 + chips.integers(0, 2) * 256 + chips.uniform(-3, 3)
        r = chips.uniform(2, 5)
        pen.ellipse((cx - r, cy - r, cx + r, cy + r), fill=100)

    return np.asarray(img).astype(float)


def main():
    out = ROOT / "src/client/assets/textures"
    detail = Image.fromarray(np.uint8(np.clip(np.stack([grass(), soil(), sand(), pavers()], axis=2), 0, 255)))
    detail.save(out / "lab_ground.png", optimize=True)
    etc_mips(out / "lab_ground.etc", detail, True)


if __name__ == "__main__":
    main()
