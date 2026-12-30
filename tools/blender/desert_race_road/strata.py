"""Bake the hard ledge sandstone sheets of the Frontier circuit.

    python3 strata.py <output directory>

A height field of beds, joints and broken blocks is lit from the upper left
with cast shadows and occlusion. The fine grain comes from the CC0 sandstone
scan in textures/terrain. Shading and pigment stay apart until the last line:
STRENGTH sets how colourful the stone is and never touches the detail.
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[3]
TERRAIN = ROOT / "src/client/assets/textures/terrain"
STRENGTH = 1.0
SIZE = 2048
LUMA = np.array([0.24, 0.63, 0.13])
STONE = np.array([
    [160, 92, 66],
    [178, 112, 80],
    [130, 70, 52],
    [168, 98, 70],
    [190, 130, 94],
    [146, 80, 58],
    [174, 106, 76],
    [116, 60, 46],
], float)


def spectrum(seed, low, high, stretch=1.0, slope=1.6, size=SIZE):
    rng = np.random.default_rng(seed)
    fy = np.fft.fftfreq(size)[:, None] * size
    fx = np.fft.rfftfreq(size)[None] * size
    f = np.sqrt((fx * stretch) ** 2 + fy**2)
    band = np.exp(-((low / np.maximum(f, 1e-6)) ** 4)) * np.exp(-((f / high) ** 4))
    level = np.where(f > 0, np.maximum(f, 1) ** -slope, 0) * band
    out = np.fft.irfft2(level * np.exp(1j * rng.uniform(0, 2 * np.pi, level.shape)), (size, size))

    return out / out.std()


def blur(a, sigma):
    fy = np.fft.fftfreq(a.shape[0])[:, None]
    fx = np.fft.rfftfreq(a.shape[1])[None]

    return np.fft.irfft2(np.fft.rfft2(a) * np.exp(-2 * (np.pi * sigma) ** 2 * (fx**2 + fy**2)), a.shape)


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)

    return t * t * (3 - 2 * t)


def wrapped(d):
    return (d + 0.5) % 1 - 0.5


def beds(rng, count, thin):
    tall = rng.uniform(0.62, 1.30, count) ** 1.8
    tall[rng.choice(count, thin, replace=False)] *= 0.30
    tall /= tall.sum()

    return np.concatenate([[0], np.cumsum(tall)])


def courses(rng, y, x, edges, sway, chip, bend):
    count = len(edges) - 1
    height = np.zeros((SIZE, SIZE))
    tone = np.zeros((SIZE, SIZE))
    kind = np.zeros((SIZE, SIZE), int)
    v = (y + sway) % 1
    index = np.clip(np.searchsorted(edges, v, side="right") - 1, 0, count - 1)

    for bed in range(count):
        mask = index == bed
        tall = edges[bed + 1] - edges[bed]
        slim = tall < 0.035
        proud = rng.uniform(-40, -18) if slim else rng.uniform(-6, 52)
        wide = max(3, round(1 / (tall * rng.uniform(1.6, 3.4))))
        cuts = np.sort((np.arange(wide) + rng.uniform(-0.40, 0.40, wide)) / wide % 1)
        lean = rng.uniform(-0.35, 0.35, wide)
        push = rng.uniform(-20, 20, wide)
        push[rng.random(wide) < 0.16] -= 38
        pitch = rng.uniform(-34, 26, wide)
        roll = rng.uniform(-60, 60, wide)
        shade = rng.uniform(-1, 1, wide)
        lift = rng.uniform(-0.10, 0.16, wide)
        open_joint = rng.uniform(0.05, 1.0, wide) ** 1.6
        px, down = x[mask], (v[mask] - edges[bed]) / tall
        joint = px + 0.0018 * chip[mask] + 0.0028 * bend[mask]
        near = np.full(px.shape, 9.0)
        side = np.full(px.shape, 9.0)
        width = np.zeros(px.shape)
        owner = np.zeros(px.shape, int)

        for n, (cut, tilt) in enumerate(zip(cuts, lean)):
            d = wrapped(joint + tilt * (down - 0.5) * tall - cut)
            width = np.where(np.abs(d) < near, open_joint[n], width)
            near = np.minimum(near, np.abs(d))
            ahead = np.where(d >= 0, d, d + 1)
            pick = ahead < side
            owner = np.where(pick, n, owner)
            side = np.where(pick, ahead, side)

        low = lift[owner]
        face = proud + push[owner] + pitch[owner] * (down - 0.5) + roll[owner] * np.clip(side * wide - 0.5, -0.6, 0.6)
        crown = np.clip((down - low) * tall * SIZE / 26, 0, 1)
        foot = np.clip((1 - down) * tall * SIZE / 9, 0, 1)
        gap = near * SIZE
        crack = np.exp(-((gap / 3.2) ** 2)) * 26 * width + np.exp(-((gap / 14) ** 2)) * 9 * width
        height[mask] = face - (1 - np.sqrt(crown)) * 30 - (1 - foot) * 10 - crack * (0.35 if slim else 1)
        tone[mask] = shade[owner]
        kind[mask] = bed

    return height, tone, kind, v


def flakes(rng, x, y, cells, depth):
    gx, gy = np.floor(x * cells).astype(int), np.floor(y * cells * 1.7).astype(int)
    rows = round(cells * 1.7)
    jitter = rng.uniform(0.1, 0.9, (2, cells, rows))
    lean = rng.uniform(-1, 1, (3, cells, rows))
    best = np.full(x.shape, 9.0)
    out = np.zeros(x.shape)

    for ox in (-1, 0, 1):
        for oy in (-1, 0, 1):
            cx, cy = (gx + ox) % cells, (gy + oy) % rows
            dx = x * cells - (gx + ox) - jitter[0, cx, cy]
            dy = y * rows - (gy + oy) - jitter[1, cx, cy]
            reach = dx * dx + dy * dy
            near = reach < best
            best = np.where(near, reach, best)
            out = np.where(near, lean[0, cx, cy] * dx + lean[1, cx, cy] * dy * 1.2 + lean[2, cx, cy] * 0.35, out)

    return out * depth


def shadow(height, reach, dx, slope):
    lit = np.full_like(height, 1e9)

    for step in range(1, reach + 1):
        above = np.roll(height, (step, round(step * dx)), (0, 1))
        lit = np.minimum(lit, height + step * slope - above)

    return smooth(-3.0, 2.5, lit)


def ledge_lines(seed=711, count=15, thin=5):
    return beds(np.random.default_rng(seed), count, thin)


def bake(seed, count, thin, pale):
    rng = np.random.default_rng(seed)
    y, x = (np.indices((SIZE, SIZE)) + 0.5) / SIZE
    chip = spectrum(seed + 1, 24, 260, 1.0, 1.0)
    sway = 0.0085 * spectrum(seed + 2, 1, 7, 1.0) + 0.0016 * spectrum(seed + 3, 8, 70, 1.0) + 0.0007 * chip
    edges = beds(rng, count, thin)
    height, tone, kind, v = courses(rng, y, x, edges, sway, chip, spectrum(seed + 9, 6, 60, 0.8, 1.2))
    photo = np.asarray(Image.open(TERRAIN / "rock_sandstone_a.jpg").convert("RGB").resize((SIZE, SIZE), Image.LANCZOS), float) @ LUMA
    flat = photo / np.maximum(blur(photo, 40), 1) - 1
    fine = photo / np.maximum(blur(photo, 7), 1) - 1
    lamina = spectrum(seed + 4, 30, 320, 0.14, 0.7)
    steps = np.floor(2.2 * spectrum(seed + 5, 6, 90, 0.35, 1.2)) / 2.2
    facets = flakes(rng, x + 0.003 * chip, y, 11, 34)
    relief = height + facets + 2.0 * blur(steps, 1.5) + 0.5 * blur(lamina, 2) + 12 * np.clip(blur(flat, 4), -0.6, 0.6)
    dy = (np.roll(relief, -1, 0) - np.roll(relief, 1, 0)) / 2
    dx = (np.roll(relief, -1, 1) - np.roll(relief, 1, 1)) / 2
    normal = np.stack([-dx, dy, np.full_like(dx, 1.5)], -1)
    normal /= np.linalg.norm(normal, axis=-1, keepdims=True)
    sun = np.array([-0.42, 0.70, 0.58])
    sun /= np.linalg.norm(sun)
    direct = np.clip(normal @ sun, 0, 1)
    cast = shadow(relief, 90, 0.40, 0.80)
    sky = 0.5 + 0.5 * normal[..., 1]
    open_air = np.clip(1 - np.clip(blur(relief, 9) - relief, 0, 40) * 0.030 - np.clip(blur(relief, 28) - relief, 0, 60) * 0.012, 0.18, 1.15)
    shade = (0.34 * sky + 0.15) * open_air
    light = shade + 1.02 * direct * (0.12 + 0.88 * cast) * np.clip(open_air + 0.25, 0, 1)
    light *= (1 + 1.15 * np.clip(fine, -0.55, 0.7)) * (1 + 1.25 * np.clip(flat, -0.6, 0.6))
    pick = rng.permutation(np.resize(np.arange(len(STONE)), count))
    stone = STONE[pick][kind]
    band = rng.uniform(0, 1, 64)
    layer = np.floor((v + 0.0016 * chip) % 1 * 64).astype(int) % 64
    stone = stone * (1 + 0.20 * (band[layer] - 0.5))[..., None]
    buff = smooth(1 - pale, 1 - pale + 0.05, band[layer]) * smooth(-0.5, 0.6, spectrum(seed + 6, 1, 8, 1.2)) * 0.55
    stone = stone + (np.array([208, 140, 94.0]) - stone) * buff[..., None]
    stone = stone * (1 + 0.13 * tone)[..., None]
    rust = smooth(0.3, 1.8, spectrum(seed + 7, 2, 26, 0.7)) * 0.34
    stone = stone + (np.array([120, 44, 30.0]) - stone) * rust[..., None]
    drip = smooth(0.8, 2.2, spectrum(seed + 8, 6, 90, 0.10, 0.9)) * 0.26
    dust = smooth(0.35, 0.75, normal[..., 1]) * cast * 0.30
    stone = stone + (np.array([212, 146, 102.0]) - stone) * dust[..., None]
    deep = smooth(0.62, 0.20, light / np.median(light))[..., None]
    stone = stone * (1 + deep * [0.42, -0.02, -0.16])

    light = light * (1 - drip)
    light /= light.mean()

    return np.where(light < 1, light, 1 + 0.9 * (1 - np.exp(-(light - 1) / 0.9))), stone


def finish(light, pigment, mean, knee, floor):
    grey = pigment @ LUMA
    colour = grey[..., None] + (pigment - grey[..., None]) * STRENGTH
    rgb = colour * light[..., None]
    rgb = rgb.reshape(SIZE // 2, 2, SIZE // 2, 2, 3).mean((1, 3))
    level = np.array(mean, float)
    level = level @ LUMA + (level - level @ LUMA) * STRENGTH
    gain = np.ones(3)

    for _ in range(12):
        out = rgb * gain
        peak = out.max(-1, keepdims=True)
        out = out * np.where(peak > knee, (knee + (255 - knee) * (1 - np.exp(-(peak - knee) / (255 - knee)))) / np.maximum(peak, 1), 1)
        out = np.maximum(out, floor)
        gain *= level / out.reshape(-1, 3).mean(0)

    return np.uint8(np.clip(out, 0, 255))


def save(image, path, side=SIZE // 2):
    page = Image.fromarray(image)

    if side != page.width:
        page = page.resize((side, side), Image.BOX)

    page.save(path, quality=90, optimize=True)
    print(path.name, image.reshape(-1, 3).mean(0).round(1), (image @ LUMA).std().round(1), path.stat().st_size)


if __name__ == "__main__":
    out = Path(sys.argv[1])
    light, pigment = bake(711, 15, 5, 0.16)
    # Suppress the thin black micro-joints that strobe at driving speed.
    # Wrapped Gaussian bands keep both seams tileable. Reserve broad ledge
    # shadows and let fine grain show through on the lit rock.
    local = blur(light, 3.5)
    broad = blur(light, 15.0)
    cavity = smooth(0.04, 0.46, local - light)
    light = 0.21 * broad + 0.39 * local + 0.40 * light + 0.29 * cavity * (local - light)
    save(finish(light, pigment, (120, 80, 64), 214, 4), out / "frontier_rock.jpg")
    grey = (pigment @ LUMA)[..., None]
    chalk = np.full(3, 200.0) + (pigment - grey) * 0.10 + (grey - grey.mean()) * 0.8
    pale = finish(light, chalk, (146, 147.5, 147.7), 236, 4)
    save(pale, out / "frontier_rock_pale.jpg", 512)
    save(pale, out / "frontier_rock_pale.pc.jpg", 1024)
    if "--outcrops-only" in sys.argv:
        sys.exit(0)
    light, pigment = bake(918, 13, 4, 0.20)
    save(finish(light, pigment, (112, 78, 62), 214, 6), out / "frontier_racewall_a.jpg")
