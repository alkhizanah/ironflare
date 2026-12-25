#!/usr/bin/env python3
import argparse
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "blender/midkit"))

from noon_cumulus import pack

Image.MAX_IMAGE_PIXELS = None
SPAN = 0.572916
LUMA = np.array([0.2126, 0.7152, 0.0722], np.float32)
AIR = (
    (0.0, (38, 88, 160)),
    (0.35, (52, 112, 184)),
    (0.6, (84, 148, 210)),
    (0.75, (128, 178, 224)),
    (0.84, (168, 201, 230)),
    (1.0, (176, 206, 232)),
)


def ramp(low, high, x):
    k = np.clip((x - low) / (high - low), 0, 1)

    return k * k * (3 - 2 * k)


def paint(photo, sun, size, sun_up):
    tall = size // 4
    crop = photo.crop((0, 0, photo.width, round(photo.height * SPAN))).resize((size, tall), Image.LANCZOS)
    small = np.asarray(photo.resize((720, 360), Image.BOX), np.float32)
    bright = np.unravel_index(np.argmax((small @ LUMA)[: 180]), (180, 720))
    image = np.asarray(crop, np.float32) / 255
    image = np.roll(image, round(sun * size - bright[1] / 720 * size), axis=1)
    level = image @ LUMA
    calm = np.asarray(Image.fromarray(np.rint(image * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(size / 4096)), np.float32) / 255
    warm = calm[..., 0] / np.maximum(calm[..., 2], 0.02)
    down = (np.arange(tall)[:, None] + 0.5) / tall
    around = ((np.arange(size)[None] + 0.5) / size - sun) * 2 * np.pi
    polar = down * SPAN * np.pi
    near = np.cos(polar) * np.sin(sun_up) + np.sin(polar) * np.cos(sun_up) * np.cos(around)
    lift = 0.16 * np.exp((near - 1) * 7)
    low = ramp(0.6, 0.86, down) * 0.05
    cover = ramp(0.8 + lift + low, 0.97 + lift + low, warm) * ramp(0.4, 0.52, level)
    cover *= 1 - ramp(0.855, 0.875, down)
    tone = ramp(0.42, 0.93, level - 0.1 * np.exp((near - 1) * 7))
    dark = np.array([0.50, 0.555, 0.64], np.float32)
    white = np.array([0.985, 0.98, 0.97], np.float32)
    cloud = dark + (white - dark) * tone[..., None]
    stops = np.array([a for a, _ in AIR])
    sky = np.stack([np.interp(down[:, 0], stops, [c[i] / 255 for _, c in AIR]) for i in range(3)], 1)[:, None].astype(np.float32)
    glow = (0.3 * np.exp((near - 1) * 22) + 0.7 * np.exp((near - 1) * 420))[..., None]
    sky = sky + (np.array([1.0, 0.985, 0.94], np.float32) - sky) * glow
    haze = (0.42 * ramp(0.66, 0.86, down))[..., None]
    cloud = cloud * (1 - haze) + np.array([0.80, 0.86, 0.92], np.float32) * haze
    out = sky * (1 - cover[..., None]) + cloud * cover[..., None]
    out += (1 - out) * ramp(0.99985, 0.99994, near)[..., None]

    return Image.fromarray(np.rint(np.clip(out, 0, 1) * 255).astype(np.uint8))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source")
    parser.add_argument("name")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--sun", type=float, default=0.6005)
    parser.add_argument("--up", type=float, default=0.7509)
    parser.add_argument("--width", type=int, default=8192)
    parser.add_argument("--quality", type=int, default=86)
    args = parser.parse_args()
    image = paint(Image.open(args.source).convert("RGB"), args.sun, args.width, args.up)

    image.save(args.out / f"{args.name}.jpg", quality=args.quality, subsampling=2, optimize=True)
    (args.out / f"{args.name}.etc").write_bytes(pack(image.resize((4096, 1024), Image.LANCZOS)))
