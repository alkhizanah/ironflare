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


LUMA = np.array([0.2126, 0.7152, 0.0722], np.float32)


def box(field, reach):
    for axis, mode in ((0, "edge"), (1, "wrap")):
        pad = [(0, 0), (0, 0)]
        pad[axis] = (reach + 1, reach)
        total = np.cumsum(np.pad(field, pad, mode=mode), axis=axis, dtype=np.float64)
        size = field.shape[axis]
        field = ((np.take(total, np.arange(size) + 2 * reach + 1, axis=axis) - np.take(total, np.arange(size), axis=axis)) / (2 * reach + 1)).astype(np.float32)

    return field


def guided(field, reach, edge):
    mean = box(field, reach)
    spread = box(field * field, reach) - mean * mean
    share = spread / (spread + edge)

    return box(share, reach) * field + box(mean * (1 - share), reach)


def sculpt(image, detail, range_):
    level = np.log2(np.maximum(image @ LUMA, 1e-4))
    unit = image.shape[0] / 1024
    broad = guided(level, round(48 * unit), 0.35)
    fine = guided(level, round(5 * unit), 0.02)
    middle = np.median(level)
    shaped = middle + (broad - middle) * range_ + (fine - broad) * detail + (level - fine) * (detail + 0.35)

    return image * np.exp2(shaped - level)[..., None]


def convert(image, sun, exposure, saturation, knee, mirror=False, blue=(1, 1, 1), horizon=None, detail=1.0, range_=1.0, size=4096):
    if mirror:
        image = image[:, ::-1]

    height, width = image.shape[:2]
    tall = size // 4
    unit = tall / 1024
    top = image[: height // 2]
    row, column = np.unravel_index(np.argmax(top @ LUMA), top.shape[:2])
    image = np.roll(image, round((sun * width - column)), axis=1)
    rows = np.clip((np.arange(tall) + 0.5) / tall / SPAN / np.pi * height - 0.5, 0, height * 0.497)
    low = rows.astype(int)
    part = (rows - low)[:, None, None].astype(np.float32)
    image = image[low] * (1 - part) + image[np.minimum(low + 1, height - 1)] * part

    if width != size:
        columns = (np.arange(size) + 0.5) / size * width - 0.5
        left = np.floor(columns).astype(int)
        part = (columns - left)[None, :, None].astype(np.float32)
        image = image[:, left % width] * (1 - part) + image[:, (left + 1) % width] * part

    if detail != 1 or range_ != 1:
        image = sculpt(image, detail, range_)

    image *= exposure / np.median(image[: round(560 * unit)] @ LUMA)
    luma = (image @ LUMA)[..., None]
    glow = np.clip((luma - knee) / (2.5 - knee), 0, 1)
    image = np.maximum(luma + (image - luma) * saturation * (1 - glow), 0)
    clear = np.clip(1.4 * (image[..., 2:] - image[..., :1]) / np.maximum(image[..., 2:], 1e-6), 0, 1)
    image *= 1 + (np.array(blue, np.float32) - 1) * clear

    if horizon:
        haze = np.clip((np.arange(tall) / unit - 640) / 230, 0, 1)[:, None, None] ** 1.5 * 0.85
        level = (image @ LUMA)[..., None]
        image = image * (1 - haze) + np.array(horizon, np.float32) * (0.55 + 0.45 * np.minimum(level / 0.5, 1.6)) * haze

    peak = image.max(axis=2, keepdims=True)
    held = np.where(peak > knee, knee + (1 - knee) * (1 - np.exp(-(peak - knee) / (1 - knee))), peak)
    image = image * held / np.maximum(peak, 1e-6)
    spread = np.fft.rfftfreq(size, 1 / size)[:, None]
    line = np.fft.irfft(np.fft.rfft(image[round(850 * unit) : round(884 * unit)].mean(axis=0), axis=0) * np.exp(-((spread / 5) ** 2)), size, axis=0)
    drop = np.clip((np.arange(tall) / unit - 850) / 42, 0, 1)[:, None, None]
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
    parser.add_argument("--width", type=int, default=8192)
    parser.add_argument("--phone", type=int, default=4096)
    parser.add_argument("--quality", type=int, default=88)
    parser.add_argument("--detail", type=float, default=1.0)
    parser.add_argument("--range", type=float, default=1.0)
    parser.add_argument("--mirror", action="store_true")
    args = parser.parse_args()
    image = convert(read_hdr(args.source), args.sun, args.exposure, args.saturation, args.knee, args.mirror, args.blue, args.horizon, args.detail, args.range, args.width)
    phone = image if args.phone == args.width else image.resize((args.phone, args.phone // 4), Image.LANCZOS)

    image.save(args.out / f"{args.name}.jpg", quality=args.quality, subsampling=2, optimize=True)
    (args.out / f"{args.name}.etc").write_bytes(pack(phone))
