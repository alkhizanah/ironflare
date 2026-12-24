import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[3]

sys.path.insert(0, str(ROOT / "tools/blender/midkit"))

from noon_cumulus import pack

SKY = ROOT / "src/client/assets/sky"
OUT = Path(sys.argv[1])
AIR = ((0, (52, 76, 106)), (256, (60, 86, 118)), (512, (92, 119, 148)), (700, (134, 157, 178)), (832, (170, 183, 192)), (900, (186, 191, 194)), (1023, (150, 152, 158)))


def ramp(low, high, value):
    value = np.clip((value - low) / (high - low), 0, 1)

    return value * value * (3 - 2 * value)


def ridge(width, seed, tall, step):
    rng = np.random.default_rng(seed)
    line = np.zeros(width)
    at = 0

    while at < width:
        span = int(rng.uniform(0.5, 1.6) * step)
        top = tall * rng.choice([0.22, 0.34, 0.62, 0.8, 1.0])
        line[at:at + span] = top + rng.uniform(-0.05, 0.05) * tall
        at += span

    line[-step // 2:] = line[0]
    spread = np.concatenate([np.linspace(0, 1, 9), np.linspace(1, 0, 9)[1:]])
    line = np.convolve(np.pad(line, 8, "wrap"), spread / spread.sum(), "valid")
    rough = np.convolve(np.pad(rng.normal(0, 1, width), 3, "wrap"), np.ones(7) / 7, "valid")

    return line + rough * 1.4


def mesas(out, horizon):
    rows = np.arange(out.shape[0])[:, None]

    for seed, tall, step, colour, weight in ((71, 40, 210, (142, 140, 156), 0.90), (72, 24, 300, (126, 108, 116), 0.94)):
        line = horizon - ridge(out.shape[1], seed, tall, step)[None]
        inside = np.clip(rows - line, 0, 1)
        beds = 1 + 0.07 * np.sin((rows - line) * 0.9)
        fade = 1 - 0.35 * np.clip((rows - line) / tall, 0, 1)
        paint = np.array(colour, float) * beds[..., None]
        out = out + (paint - out) * (inside * weight * fade)[..., None]

    return out


def main():
    photo = np.asarray(Image.open(Path(__file__).resolve().parent / "mesa_source.jpg").convert("RGB"), float)
    rows = np.arange(photo.shape[0])
    middle = np.median(photo, axis=1)
    middle = np.stack([np.convolve(np.pad(middle[:, k], 24, "edge"), np.ones(49) / 49, "valid") for k in range(3)], -1)[:, None]
    floor = np.minimum(middle[..., 0], np.interp(rows, (0, 700, 832, 900), (60, 88, 120, 150))[:, None])
    cloud = np.clip((photo[..., 0] - floor) / (238 - floor), 0, 1)[..., None]
    air = np.stack([np.interp(rows, [r for r, _ in AIR], [c[k] for _, c in AIR]) for k in range(3)], -1)[:, None]
    body = ramp(0.05, 0.62, cloud)
    light = np.clip(photo.mean(-1, keepdims=True) / 238, 0, 1)
    shade, lit = np.array([150, 156, 172.0]), np.array([255, 250, 240.0])
    white = shade + (lit - shade) * ramp(0.52, 0.97, light)
    grain = photo / np.maximum(middle, 1)
    sky = air * (1 + (np.clip(grain, 0.94, 1.06) - 1) * ramp(0.05, 0.0, cloud))
    out = sky + (white - sky) * body
    out[922:] = air[922:]
    out[:922] = mesas(out, 922)[:922]
    image = Image.fromarray(np.uint8(np.clip(out, 0, 255)))
    image.save(OUT / "mesa_cumulus.jpg", quality=88, optimize=True)
    (OUT / "mesa_cumulus.etc").write_bytes(pack(image))


if __name__ == "__main__":
    main()
