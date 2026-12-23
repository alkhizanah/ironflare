import hashlib
import io
import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

ROOT = Path(__file__).resolve().parents[3]
TERRAIN = "src/client/assets/textures/terrain/"
LUMA = (0.2126, 0.7152, 0.0722)
sys.path.insert(0, str(ROOT / "tools"))


def original(name):
    data = subprocess.run(["git", "show", f"HEAD:{TERRAIN}{name}"], cwd=ROOT, check=True, capture_output=True).stdout

    return np.asarray(Image.open(io.BytesIO(data)).convert("RGB"), float)


def soft(a, radius):
    f = np.fft.fftfreq(a.shape[0]) * 2 * np.pi
    kernel = np.exp(-0.5 * radius**2 * (f[None, :] ** 2 + f[:, None] ** 2))

    if a.ndim == 2:
        return np.fft.ifft2(np.fft.fft2(a) * kernel).real

    return np.stack([soft(a[..., k], radius) for k in range(a.shape[-1])], -1)


def grow(mask, size):
    wide = Image.fromarray(np.pad(mask, 16, mode="wrap"))

    return np.asarray(wide.filter(ImageFilter.MaxFilter(size)))[16:-16, 16:-16]


def stones(a):
    lum = soft(a @ (0.2126, 0.7152, 0.0722), 1.2)
    tone = soft(a, 1.2)
    blue = tone[..., 2] / np.maximum(tone[..., 0], 1)
    rise = lum - soft(lum, 24)
    pale = ((rise > 26) & (blue > 0.62)) | (rise > 50)

    return grow(np.uint8(pale) * 255, 9) > 0


def patched(a, mask, radius):
    keep = (~mask).astype(float)
    base = soft(a * keep[..., None], radius) / np.maximum(soft(keep, radius), 1e-3)[..., None]
    detail = a - base
    out, open_ = a.copy(), mask.copy()

    for dx, dy in ((311, 197), (-173, 401), (457, -263), (89, 613), (-397, -131), (223, 787)):
        fill = np.roll(detail, (dy, dx), (0, 1))
        clear = open_ & ~np.roll(mask, (dy, dx), (0, 1))
        out[clear] = (base + fill)[clear]
        open_ &= ~clear

    out[open_] = base[open_]
    edge = np.clip(soft(mask.astype(float), 1.5) * 2, 0, 1)[..., None]

    return a * (1 - edge) + out * edge


def save(a, name):
    Image.fromarray(np.uint8(np.clip(np.rint(a), 0, 255))).save(ROOT / TERRAIN / name, quality=90, subsampling=0)


def pin(names):
    from etcgen import encode, sha

    path = ROOT / "tools/etcgen.json"
    text = path.read_text()
    root = ROOT / "src/client/assets"

    for entry in json.loads(text)["entries"]:
        if entry["p"] not in names:
            continue

        source = sha((root / entry["src"][0]).read_bytes())
        output = sha(encode(entry, root))
        line = next(row for row in text.splitlines() if f'"p":"{entry["p"]}"' in row)
        fresh = re.sub(r'"s":"\w+"', f'"s":"{source}"', re.sub(r'"o":"\w+"', f'"o":"{output}"', line))
        text = text.replace(line, fresh)

    path.write_text(text)


def halved(a):
    small = np.asarray(
        Image.fromarray(np.uint8(np.clip(np.rint(a), 0, 255))).resize((a.shape[1] // 2, a.shape[0] // 2), Image.LANCZOS),
        float,
    )

    return np.tile(small, (2, 2) + (1,) * (a.ndim - 2))


def read(name):
    return np.asarray(Image.open(ROOT / TERRAIN / name).convert("RGB"), float)


def thinned(mask, share, seed):
    tone = soft(np.random.default_rng(seed).normal(size=mask.shape), 26)

    return mask * np.clip((tone - np.quantile(tone, 1 - share)) / tone.std() * 5, 0, 1)


def main():
    scan, scan_normal = original("dry_ground_a.jpg"), original("dry_ground_n.jpg")
    mean = scan.mean((0, 1))
    grit = read("gravel_a.jpg") @ LUMA
    fine, middle = grit - soft(grit, 3), soft(grit, 3) - soft(grit, 22)
    filled = patched(scan, stones(scan), 14)
    patchy = soft(filled, 9)
    tone = 1 + (fine * 1.1 + middle * 0.8) / grit.mean()
    earth = (mean + (patchy - mean) * 0.8) * np.clip(tone, 0.3, 1.8)[..., None]

    relief = read("gravel_n.jpg")
    level = relief.mean((0, 1))
    relief[..., :2] = level[:2] + (relief[..., :2] - level[:2]) * 0.8
    whole = np.clip(soft(stones(scan).astype(float), 0.8), 0, 1)
    small = halved(np.repeat(stones(scan)[..., None] * 255.0, 3, -1))[..., 0] / 255
    layers = (
        (scan, scan_normal, thinned(whole, 0.55, 3)),
        (halved(scan), halved(scan_normal), thinned(np.clip(soft(small, 0.6), 0, 1), 0.75, 7)),
    )
    share = 0

    for color, bump, cover in layers:
        cover = cover[..., None]
        pebble = mean * 1.3 * np.array([0.99, 1.0, 1.0]) * (0.3 + 0.7 * (color @ LUMA) / 150)[..., None]
        bump = bump.copy()
        bump[..., 2] = np.clip(bump[..., 2] * 1.7, 0, 255)
        earth = earth * (1 - cover) + pebble * cover
        relief = relief * (1 - cover) + bump * cover
        share += float(cover.mean())

    earth *= mean / earth.mean((0, 1))
    relief[..., 2] *= 0.72

    save(earth, "dry_ground_a.jpg")
    save(relief, "dry_ground_n.jpg")
    pin(("textures/terrain/dry_ground_a.etc", "textures/terrain/dry_ground_n.etc"))
    print("contrast", scan.std((0, 1)).round(1), earth.std((0, 1)).round(1), "stones", round(share, 3))


main()
