#!/usr/bin/env python3
import argparse
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "blender/midkit"))

from noon_cumulus import pack

SPAN = 0.572916


def read_hdr(path):
    raw = Path(path).read_bytes()
    at = raw.index(b"\n\n") + 2
    end = raw.index(b"\n", at)
    fields = raw[at:end].split()
    height, width = int(fields[1]), int(fields[3])
    data = np.frombuffer(raw, np.uint8)
    at = end + 1
    out = np.empty((height, 4, width), np.uint8)

    for y in range(height):
        at += 4

        for c in range(4):
            x = 0

            while x < width:
                n = int(data[at])

                if n > 128:
                    out[y, c, x : x + n - 128] = data[at + 1]
                    x += n - 128
                    at += 2
                else:
                    out[y, c, x : x + n] = data[at + 1 : at + 1 + n]
                    x += n
                    at += n + 1

    rgb = out[:, :3].transpose(0, 2, 1).astype(np.float32)
    scale = np.exp2(out[:, 3].astype(np.float32) - 136)

    return rgb * scale[..., None]


def convert(image, sun, exposure, saturation, knee, mirror=False, blue=(1, 1, 1), horizon=None):
    if mirror:
        image = image[:, ::-1]

    height, width = image.shape[:2]
    top = image[: height // 2]
    bright = top @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    row, column = np.unravel_index(np.argmax(bright), bright.shape)
    image = np.roll(image, round((sun * width - column)), axis=1)
    rows = np.clip((np.arange(1024) + 0.5) / 1024 / SPAN / np.pi * height - 0.5, 0, height * 0.497)
    low = rows.astype(int)
    part = (rows - low)[:, None, None]
    image = image[low] * (1 - part) + image[np.minimum(low + 1, height - 1)] * part
    image = np.asarray([np.interp((np.arange(4096) + 0.5) / 4096 * width - 0.5, np.arange(width), line, period=width) for line in image.transpose(0, 2, 1).reshape(-1, width)])
    image = image.reshape(1024, 3, 4096).transpose(0, 2, 1)
    image *= exposure / np.median(image[:560] @ np.array([0.2126, 0.7152, 0.0722]))
    luma = (image @ np.array([0.2126, 0.7152, 0.0722]))[..., None]
    glow = np.clip((luma - knee) / (2.5 - knee), 0, 1)
    image = np.maximum(luma + (image - luma) * saturation * (1 - glow), 0)
    clear = np.clip(1.4 * (image[..., 2:] - image[..., :1]) / np.maximum(image[..., 2:], 1e-6), 0, 1)
    image *= 1 + (np.array(blue, np.float32) - 1) * clear

    if horizon:
        haze = np.clip((np.arange(1024) - 640) / 230, 0, 1)[:, None, None] ** 1.5 * 0.85
        level = (image @ np.array([0.2126, 0.7152, 0.0722]))[..., None]
        image = image * (1 - haze) + np.array(horizon, np.float32) * (0.55 + 0.45 * np.minimum(level / 0.5, 1.6)) * haze

    peak = image.max(axis=2, keepdims=True)
    held = np.where(peak > knee, knee + (1 - knee) * (1 - np.exp(-(peak - knee) / (1 - knee))), peak)
    image = image * held / np.maximum(peak, 1e-6)
    spread = np.fft.rfftfreq(4096, 1 / 4096)[:, None]
    line = np.fft.irfft(np.fft.rfft(image[850:884].mean(axis=0), axis=0) * np.exp(-((spread / 5) ** 2)), 4096, axis=0)
    drop = np.clip((np.arange(1024) - 850) / 42, 0, 1)[:, None, None]
    drop = drop * drop * (3 - 2 * drop)
    image = image * (1 - drop) + line[None] * drop

    print("sun elevation", round(float(np.pi / 2 - (row + 0.5) / height * np.pi), 4))

    return Image.fromarray((np.clip(image, 0, 1) ** (1 / 2.2) * 255 + 0.5).astype(np.uint8))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source")
    parser.add_argument("name")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--sun", type=float, required=True)
    parser.add_argument("--exposure", type=float, default=0.3)
    parser.add_argument("--saturation", type=float, default=1.1)
    parser.add_argument("--knee", type=float, default=0.6)
    parser.add_argument("--blue", type=float, nargs=3, default=(1, 1, 1))
    parser.add_argument("--horizon", type=float, nargs=3)
    parser.add_argument("--width", type=int, default=4096)
    parser.add_argument("--mirror", action="store_true")
    args = parser.parse_args()
    image = convert(read_hdr(args.source), args.sun, args.exposure, args.saturation, args.knee, args.mirror, args.blue, args.horizon)

    if args.width != 4096:
        image = image.resize((args.width, args.width // 4), Image.LANCZOS)

    image.save(args.out / f"{args.name}.jpg", quality=88, subsampling=2, optimize=True)
    (args.out / f"{args.name}.etc").write_bytes(pack(image))
