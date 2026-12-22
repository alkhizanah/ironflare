#!/usr/bin/env python3
import re
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

WIDTH, HEIGHT = 3072, 768
FOCAL, CENTRE_X, CENTRE_Y, PITCH = 560.72, 836.0, 470.5, 0.11
ANCHOR = 0.1875
TAU = 2 * np.pi
EDGE = 0.96
TILES = 5
PERIOD = TAU / TILES
HALF = 0.75
OFFSETS = (0.0, 0.12, -0.10, 0.14, -0.13)

RIDGE = [
    (0, 388), (134, 400), (198, 318), (217, 320), (260, 378), (365, 359), (501, 348), (567, 365),
    (627, 323), (701, 291), (763, 280), (858, 320), (913, 339), (950, 340), (993, 374), (1053, 363),
]

SKIES = {
    "dawn": {
        "ref": "01-Dawn.png",
        "sun": 0.33,
        "ridge": RIDGE + [(1136, 341), (1213, 331), (1261, 324), (1370, 286), (1672, 280)],
        "median": 0,
        "size": (4096, 1024),
        "panel": "evening_road_01_puresky.jpg",
        "warm": True,
    },
    "golden_hour": {
        "ref": "02-Golden-Hour.png",
        "sun": -0.85,
        "ridge": RIDGE + [(1136, 338), (1213, 322), (1300, 318), (1370, 282), (1440, 268), (1672, 268)],
        "median": 0,
        "size": (4096, 1024),
        "panel": "citrus_orchard_road_puresky.jpg",
        "warm": True,
    },
    "rainy": {
        "ref": "04-Rainy.png",
        "sun": 0.4,
        "ridge": RIDGE + [(1136, 336), (1213, 326), (1300, 296), (1400, 274), (1672, 258)],
        "median": 0,
        "size": (4096, 1024),
        "panel": "overcast_soil_puresky.jpg",
    },
}


def ramp(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)

    return t * t * (3 - 2 * t)


def wrap(a):
    return (a + np.pi) % TAU - np.pi


def bilinear(image, x, y):
    h, w = image.shape[:2]
    x = np.clip(x, 0, w - 1.001)
    y = np.clip(y, 0, h - 1.001)
    x0 = np.floor(x).astype(int)
    y0 = np.floor(y).astype(int)
    fx = x - x0
    fy = y - y0

    if image.ndim == 3:
        fx = fx[..., None]
        fy = fy[..., None]

    top = image[y0, x0] * (1 - fx) + image[y0, x0 + 1] * fx
    bottom = image[y0 + 1, x0] * (1 - fx) + image[y0 + 1, x0 + 1] * fx

    return top * (1 - fy) + bottom * fy


def blur(image, radius_x, radius_y):
    out = image.astype(np.float32)

    for axis, radius in ((1, int(radius_x)), (0, int(radius_y))):
        if radius < 1:
            continue

        kernel = np.hanning(2 * radius + 3)[1:-1]
        kernel /= kernel.sum()
        pad = [(0, 0)] * out.ndim
        pad[axis] = (radius, radius)
        padded = np.pad(out, pad, mode="edge")
        acc = np.zeros_like(out)
        count = out.shape[axis]

        for i, k in enumerate(kernel):
            acc += k * padded.take(range(i, i + count), axis)

        out = acc

    return out


def smooth(line, radius):
    kernel = np.hanning(2 * radius + 3)[1:-1]
    kernel /= kernel.sum()

    return np.convolve(np.pad(line, radius, mode="edge"), kernel, mode="valid")


def slide(line, radius, pick):
    padded = np.pad(line, radius, mode="edge")
    stack = np.stack([padded[i : i + line.size] for i in range(2 * radius + 1)])

    return pick(stack, axis=0)


def column(az):
    return (az / TAU + 0.5) * WIDTH - 0.5


def observe(spec, source):
    az = ((np.arange(WIDTH) + 0.5) / WIDTH - 0.5) * TAU
    h = (np.arange(HEIGHT) + 0.5) / HEIGHT
    a, hh = np.meshgrid(az, h)
    horiz = np.sqrt(np.maximum(0, 1 - hh * hh))
    z = np.cos(a) * horiz
    depth = z * np.cos(PITCH) + hh * np.sin(PITCH)
    safe = np.maximum(depth, 0.01)
    x = CENTRE_X + FOCAL * np.sin(a) * horiz / safe
    y = CENTRE_Y - FOCAL * (hh * np.cos(PITCH) - z * np.sin(PITCH)) / safe
    ridge = np.array(spec["ridge"], dtype=float)
    edge = np.interp(x, ridge[:, 0], ridge[:, 1])
    valid = (depth > 0.05) & (x > 6) & (x < 1665) & (y > 4) & (y < edge - 3) & (np.abs(a) < 1.02)

    return bilinear(source, x, y).astype(np.float32), valid


def limits(valid):
    any_valid = valid.any(axis=0)
    low = np.where(any_valid, np.argmax(valid, axis=0), HEIGHT // 2)
    high = np.where(any_valid, HEIGHT - 1 - np.argmax(valid[::-1], axis=0), HEIGHT // 2)

    return low.astype(np.float32), high.astype(np.float32)


def trend(soft, valid):
    step = np.ones((HEIGHT, 3), dtype=np.float32)
    both = valid[1:] & valid[:-1]
    held = np.ones(3, dtype=np.float32)
    seen = both.sum(axis=1)

    for row in range(HEIGHT - 1):
        if seen[row] >= 30:
            held = (soft[row + 1][both[row]].mean(axis=0) + 2) / (soft[row][both[row]].mean(axis=0) + 2)

        step[row] = held

    first = int(np.flatnonzero(seen >= 30)[0])
    last = int(np.flatnonzero(seen >= 30)[-1])

    for row in range(first - 1, -1, -1):
        step[row] = 1 + (step[row + 1] - 1) * 0.97

    for row in range(last + 1, HEIGHT):
        step[row] = 1 + (step[row - 1] - 1) * 0.97

    return blur(step[:, None, :], 0, 12)[:, 0, :]


def base(spec, obs, valid, low, high, first):
    mask = valid.astype(np.float32)
    weight = blur(mask, 90, 36)
    soft = blur(obs * mask[..., None], 90, 36) / np.maximum(weight, 1e-4)[..., None]
    step = trend(soft, valid)
    filled = soft.copy()
    usable = valid.sum(axis=0) >= 24
    cols = np.arange(obs.shape[1])
    lo = np.clip(low + 6, 0, HEIGHT - 1).astype(int)
    hi = np.clip(high - 6, 0, HEIGHT - 1).astype(int)
    away = wrap((cols + first + 0.5) / WIDTH * TAU - np.pi - spec["sun"])
    pull = (0.35 + 0.65 * np.exp(-((away / 0.6) ** 2))).astype(np.float32)

    for row in range(HEIGHT - 2, -1, -1):
        under = row < lo
        filled[row, under] = (filled[row + 1, under] + 2) / (1 + (step[row] - 1)[None, :] * pull[under, None]) - 2

    for row in range(1, HEIGHT):
        over = row > hi
        filled[row, over] = (filled[row - 1, over] + 2) * step[row - 1] - 2

    for c in range(3):
        for row in range(HEIGHT):
            filled[row, :, c] = np.interp(cols, cols[usable], filled[row, usable, c])

    calm = blur(filled, 80, 10)
    keep = ramp(0.5, 1.0, blur(mask, 14, 14))[..., None]

    return np.clip(soft * keep + calm * (1 - keep), 0, 255), soft


def around(spec, window, first):
    sun = spec["sun"]
    az = ((np.arange(WIDTH) + 0.5) / WIDTH - 0.5) * TAU
    delta = wrap(az - sun)
    feather = 0.12

    def inside(a):
        return ramp(0, feather, np.minimum(a + EDGE, EDGE - a))

    def sample(a):
        px = np.clip(column(a) - first, 0, window.shape[1] - 1.001)
        x0 = np.floor(px).astype(int)
        fx = (px - x0)[None, :, None]

        return window[:, x0] * (1 - fx) + window[:, x0 + 1] * fx

    true = sun + delta
    mirror = sun - delta
    nearest = min(abs(-EDGE - sun), abs(EDGE - sun)) if abs(sun) > EDGE else 0.0
    farthest = max(abs(-EDGE - sun), abs(EDGE - sun))
    held = np.clip(np.abs(delta), nearest, farthest)
    sign = np.where(delta < 0, -1.0, 1.0)
    same = sun + sign * held
    side = np.where((same >= -EDGE - 1e-6) & (same <= EDGE + 1e-6), sign, -sign)
    clamp = np.clip(sun + side * held, -EDGE, EDGE)
    w_true = inside(true)[None, :, None]
    w_mirror = inside(mirror)[None, :, None]
    rest = sample(np.clip(mirror, -EDGE, EDGE)) * w_mirror + sample(clamp) * (1 - w_mirror)

    even = spec.get("even", 0.0)

    if even:
        mean = window[:, int(column(-0.8)) - first : int(column(0.8)) - first].mean(axis=1)[:, None, :]
        outside = np.maximum(np.abs(az) - EDGE, 0)
        blend = (even * ramp(0, 0.6, outside))[None, :, None]
        rest = rest * (1 - blend) + mean * blend

    return sample(np.clip(true, -EDGE, EDGE)) * w_true + rest * (1 - w_true)


def tiles(detail, first, low, high):
    az = ((np.arange(WIDTH) + 0.5) / WIDTH - 0.5) * TAU
    overlap = 2 * HALF - PERIOD
    parts = []
    floor = np.zeros(WIDTH, dtype=np.float32)
    roof = np.zeros(WIDTH, dtype=np.float32)

    for k in range(TILES):
        local = wrap(az - k * PERIOD)
        weight = (1 - ramp(HALF - overlap, HALF, np.abs(local))).astype(np.float32)
        px = np.clip(column(local + OFFSETS[k]) - first, 0, detail.shape[1] - 1.001)
        lo = np.interp(px, np.arange(low.size), low)
        hi = np.interp(px, np.arange(high.size), high)
        floor += weight * lo
        roof += weight * hi
        parts.append((weight, px, lo, hi))

    def field(shift, t):
        cols = (np.arange(WIDTH) + int(round(shift / TAU * WIDTH))) % WIDTH
        out = np.zeros((HEIGHT, WIDTH, 3), dtype=np.float32)
        norm = np.zeros(WIDTH, dtype=np.float32)

        for weight, px, lo, hi in parts:
            w = weight[cols]
            rows = lo[cols][None, :] + t * (hi[cols] - lo[cols])[None, :]
            out += w[None, :, None] * bilinear(detail, np.broadcast_to(px[cols][None, :], rows.shape), rows)
            norm += w * w

        return out / np.sqrt(np.maximum(norm, 1e-6))[None, :, None]

    return field, floor, roof


def synth(spec, detail, first, low, high):
    field, floor, roof = tiles(detail, first, low, high)
    rows = np.arange(HEIGHT, dtype=np.float32)[:, None]
    h = (rows + 0.5) / HEIGHT
    start = 0.03 * HEIGHT
    end = 0.97 * HEIGHT
    band = 18.0
    lo = floor[None, :]
    hi = roof[None, :]
    main = field(0.0, np.clip((rows - lo) / (hi - lo), 0, 1))
    lower = field(PERIOD / 2, np.clip((rows - start) / (lo - start), 0, 1)) * (spec.get("low", 1.0) * ramp(0.03, 0.14, h))[..., None]
    upper = field(0.2 - PERIOD / 2, np.clip((rows - hi) / (end - hi), 0, 1)) * (0.85 * (1 - ramp(0.80, 0.95, h)))[..., None]
    w_low = 1 - ramp(lo - band, lo + band, rows)
    w_up = ramp(hi - band, hi + band, rows)
    w_main = (1 - w_low) * (1 - w_up)
    norm = np.sqrt(w_main**2 + w_low**2 + w_up**2)

    return (main * w_main[..., None] + lower * w_low[..., None] + upper * w_up[..., None]) / norm[..., None]


def cubic(image, x, y):
    h, w = image.shape[:2]
    x = np.clip(x, 1, w - 2.001)
    y = np.clip(y, 1, h - 2.001)
    x0 = np.floor(x).astype(int)
    y0 = np.floor(y).astype(int)

    def weights(f):
        return [
            f * (-0.5 + f * (1 - 0.5 * f)), 1 + f * f * (1.5 * f - 2.5),
            f * (0.5 + f * (2 - 1.5 * f)), f * f * (0.5 * f - 0.5),
        ]

    out = np.zeros(x.shape + (3,), dtype=np.float32)

    for j, wy in enumerate(weights(y - y0)):
        for i, wx in enumerate(weights(x - x0)):
            out += (wx * wy)[..., None] * image[np.clip(y0 + j - 1, 0, h - 1), np.clip(x0 + i - 1, 0, w - 1)]

    return out


def unstreak(source):
    stack = np.stack([np.roll(source, k, axis=1) for k in range(-4, 5)])
    calm = np.median(stack, axis=0)

    return np.minimum(source, calm + 2)


def luma(image):
    return image @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)


def panorama(path, width, height):
    image = np.asarray(Image.open(path).convert("RGB").resize((width, width // 2), Image.LANCZOS), dtype=np.float32)
    row = (0.5 - np.arcsin((np.arange(height) + 0.5) / height) / np.pi) * image.shape[0] - 0.5
    row = np.clip(row, 0, image.shape[0] - 1.001)
    r0 = np.floor(row).astype(int)
    f = (row - r0)[:, None, None].astype(np.float32)

    return image[r0] * (1 - f) + image[r0 + 1] * f


def grade(image, sample):
    levels = np.linspace(0.001, 0.999, 512)
    light = luma(image)
    out = np.interp(light, np.quantile(light[: int(light.shape[0] * 0.8)], levels), np.quantile(luma(sample), levels))
    order = np.argsort(luma(sample))
    parts = np.array_split(sample[order], 48)
    knots = np.array([luma(part).mean() for part in parts])
    tints = np.array([part.mean(axis=0) for part in parts])

    return np.stack([np.interp(out, knots, tints[:, c]) * out / np.maximum(np.interp(out, knots, knots), 1) for c in range(3)], axis=2).astype(np.float32)


def warmth(image):
    return image[..., 0] - image[..., 2] + 0.25 * luma(image)


def tint(image, front, valid):
    height = image.shape[0]
    rows = np.flatnonzero(valid.sum(axis=1) > 400)
    knots = np.linspace(rows[0] + 12, rows[-1] - 12, 14).astype(int)
    levels = np.linspace(0.004, 0.996, 96)
    heat = warmth(image)
    calm = ringed(heat, 5)
    edge = np.abs(calm - ringed(heat, 14))
    heat = calm + (heat - calm) * ramp(4, 16, edge)
    layers = []

    for row in knots:
        band = slice(max(row - 34, 0), row + 35)
        sample = front[band][valid[band]]
        sample = sample[np.argsort(warmth(sample))]
        spots = np.linspace(0, len(sample), 98).astype(int)
        palette = np.array([sample[spots[i] : spots[i + 2]].mean(axis=0) for i in range(96)])
        palette = blur(palette[:, None, :], 0, 3)[:, 0, :]
        layers.append((np.quantile(heat[band], levels), palette))

    out = np.zeros_like(image)

    for row in range(height):
        at = np.interp(row, knots, np.arange(len(knots)))
        low = min(int(at), len(knots) - 2)

        for index, share in ((low, 1 - at + low), (low + 1, at - low)):
            marks, palette = layers[index]
            place = np.interp(heat[row], np.quantile(heat[row], levels) * 0.5 + marks * 0.5, np.arange(96))

            for c in range(3):
                out[row, :, c] += share * np.interp(place, np.arange(96), palette[:, c])

    return out


def ringed(image, radius):
    pad = [(0, 0), (radius, radius)] + [(0, 0)] * (image.ndim - 2)

    return blur(np.pad(image, pad, mode="wrap"), radius, radius)[:, radius:-radius]


def blend(front, back, mask):
    out = np.zeros_like(back)
    a, b = front, back

    for radius in (4, 12, 36, 90):
        weight = ringed(mask, radius)[..., None]
        weight = np.clip(weight * 2 - 1, 0, 1)
        next_a, next_b = ringed(a, radius), ringed(b, radius)
        out += (a - next_a) * weight + (b - next_b) * (1 - weight)
        a, b = next_a, next_b

    weight = np.clip(ringed(mask, 150)[..., None] * 1.6 - 0.6, 0, 1)

    return out + a * weight + b * (1 - weight)


def storm(spec, source, panel):
    width, height = spec["size"]
    az = ((np.arange(width) + 0.5) / width - 0.5) * TAU
    h = (np.arange(height) + 0.5) / height
    a, hh = np.meshgrid(az, h)
    horiz = np.sqrt(np.maximum(0, 1 - hh * hh))
    z = np.cos(a) * horiz
    depth = z * np.cos(PITCH) + hh * np.sin(PITCH)
    safe = np.maximum(depth, 0.01)
    x = CENTRE_X + FOCAL * np.sin(a) * horiz / safe
    y = CENTRE_Y - FOCAL * (hh * np.cos(PITCH) - z * np.sin(PITCH)) / safe
    ridge = np.array(spec["ridge"], dtype=float)
    valid = (depth > 0.05) & (x > 8) & (x < 1663) & (y > 5) & (y < np.interp(x, ridge[:, 0], ridge[:, 1]) - 12)
    front = cubic(source if spec.get("warm") else unstreak(source), x, y)
    back = panorama(panel, width, height)
    back = tint(back, front, valid) if spec.get("warm") else grade(back, front[valid][::7])
    small = valid[::16, ::16]
    rim = small & ~(ringed(small.astype(np.float32), 5) > 0.98)
    want = luma(ringed(front, 24))[::16, ::16]
    have = luma(ringed(back, 24))[::16, ::16]
    turn = min(range(have.shape[1]), key=lambda s: np.abs(np.roll(have, s, axis=1) - want)[rim].mean())
    back = np.roll(back, turn * 16, axis=1)
    near = ringed(valid.astype(np.float32), 40)[..., None]
    fill = ringed(np.where(valid[..., None], front, 0), 40) / np.maximum(near, 0.02)
    front = np.where(valid[..., None], front, np.where(near > 0.02, fill, back))
    field = blend(front, back, valid.astype(np.float32))
    crown = field[int(height * 0.95) : int(height * 0.97)].mean(axis=(0, 1))
    cap = ramp(0.94, 0.998, h)[:, None, None]

    return field * (1 - cap) + crown[None, None, :] * cap


def bake(name, spec, refs, out):
    image = Image.open(refs / spec["ref"]).convert("RGB")

    if image.size != (1672, 941):
        raise SystemExit(f"expected a 1672 x 941 reference at {spec['ref']}")

    if spec["median"]:
        image = image.filter(ImageFilter.MedianFilter(spec["median"]))

    source = np.asarray(image, dtype=np.float32)

    if spec.get("panel"):
        field = storm(spec, source, refs / spec["panel"])
        field = np.roll(field, int(round((ANCHOR - spec["sun"]) / TAU * field.shape[1])), axis=1)
        Image.fromarray(np.clip(field + 0.5, 0, 255).astype(np.uint8)).save(out / f"{name}.jpg", quality=90, optimize=True)
        print(out / f"{name}.jpg")

        return

    obs, valid = observe(spec, source)
    first = int(np.floor(column(-1.02)))
    last = int(np.ceil(column(1.02))) + 1
    obs = obs[:, first:last]
    valid = valid[:, first:last]
    low, high = limits(valid)
    window, soft = base(spec, obs, valid, low, high, first)
    smooth_sky = around(spec, window, first)
    h = (np.arange(HEIGHT) + 0.5) / HEIGHT
    crown = smooth_sky[int(HEIGHT * 0.88) : int(HEIGHT * 0.92)].mean(axis=(0, 1))
    cap = ramp(0.86, 0.99, h)[:, None, None]
    smooth_sky = smooth_sky * (1 - cap) + crown[None, None, :] * cap
    detail = np.where(valid[..., None], obs - soft, 0).astype(np.float32)
    band_low = smooth(slide(low, 40, np.max), 40) + 4
    band_high = smooth(slide(high, 40, np.min), 40) - 4
    extra = synth(spec, detail, first, band_low, band_high)
    az = ((np.arange(WIDTH) + 0.5) / WIDTH - 0.5) * TAU
    seen = np.zeros((HEIGHT, WIDTH), dtype=np.float32)
    seen[:, first:last] = valid
    keep = ramp(0.55, 0.98, blur(seen, 8, 8)) * (1 - ramp(0.84, 0.95, np.abs(az)))[None, :]
    true = np.zeros((HEIGHT, WIDTH, 3), dtype=np.float32)
    true[:, first:last] = detail
    field = smooth_sky + true * keep[..., None] + extra * (1 - keep[..., None])
    shift = int(round((ANCHOR - spec["sun"]) / TAU * WIDTH))
    field = np.roll(field, shift, axis=1)
    Image.fromarray(np.clip(field + 0.5, 0, 255).astype(np.uint8)).save(out / f"{name}.jpg", quality=92, optimize=True)
    print(out / f"{name}.jpg")


def harmonics(path):
    image = Image.open(path).convert("RGB").resize((512, 128), Image.BILINEAR)
    light = (np.asarray(image, dtype=np.float64) / 255) ** 2.2
    rows, cols, _ = light.shape
    y = ((np.arange(rows) + 0.5) / rows)[:, None] * np.ones(cols)[None, :]
    turn = ((np.arange(cols) + 0.5) / cols - 0.5) * TAU
    flat = np.sqrt(1 - y * y)
    x = flat * np.cos(turn)[None, :]
    z = flat * np.sin(turn)[None, :]
    solid = TAU / cols / rows
    basis = [
        0.282095 * np.ones_like(x), 0.488603 * x, 0.488603 * y, 0.488603 * z, 1.092548 * x * z,
        1.092548 * x * y, 1.092548 * y * z, 0.315392 * (3 * y * y - 1), 0.546274 * (x * x - z * z),
    ]

    return [(light * (b * solid)[:, :, None]).sum((0, 1)) for b in basis]


def brightness(bands):
    luma = [float(np.dot(band, (0.2126, 0.7152, 0.0722))) for band in bands]

    return luma[0] * 0.282095 + luma[2] * 0.488603 * 2 / 3 + luma[7] * 0.315392 * 0.25


def nominal(out):
    line = next(row for row in (out.parent / "skysh.zig").read_text().splitlines() if '"alpine_day"' in row)
    values = [float(v) for v in re.findall(r"-?\d+\.\d+", line)]

    return brightness([values[i : i + 3] for i in range(0, 27, 3)])


def table(out):
    target = nominal(out)
    lines = ["pub const Sky = struct {", "    name: []const u8,", "    sh: [9][3]f32,", "};", "", "pub const table = [_]Sky{"]

    for name in SKIES:
        bands = harmonics(out / f"{name}.jpg")
        gain = target / brightness(bands)
        rows = ", ".join(".{ " + ", ".join(f"{v * gain:.5f}" for v in band) + " }" for band in bands)
        lines.append(f'    .{{ .name = "{name}", .sh = .{{ {rows} }} }},')

    lines += [
        "};", "", "pub fn find(name: []const u8) ?*const Sky {",
        '    for (&table) |*m| if (@import("std").mem.eql(u8, m.name, name)) return m;', "", "    return null;", "}", "",
    ]
    (out.parent / "daysh.zig").write_text("\n".join(lines))


def main():
    refs = Path(sys.argv[1])
    out = Path(sys.argv[2])
    names = sys.argv[3:] or list(SKIES)

    for name in names:
        bake(name, SKIES[name], refs, out)

    if out.name == "baked":
        table(out)


if __name__ == "__main__":
    main()
