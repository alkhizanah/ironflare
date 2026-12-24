"""Clear blue repaint of the midday sky shared by Islands and Frontier Town.

python3 tools/blender/islandkit/clear_noon.py SOURCE_JPG SHADING_JPG OUTPUT_FOLDER

SOURCE_JPG is tools/blender/islandkit/plates/kloofendal_clouds.jpg, the same clouds at twice the size.
SHADING_JPG is the first tropic_cumulus.jpg, from the initial commit, which keeps the soft grey undersides.
Clouds, horizon and sun keep their place. The strip below the horizon is never seen directly;
blurred water reflections sample it, and its dark blue keeps the far sea darker than the sky.
"""

import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "suburb")]
from noon_sky import pack
from weathered_atlas import blur, step

REACH = 0.5556
SUN = (0.6, 0.445)
TOP = np.array([28, 86, 172]) / 255
MIDDLE = np.array([44, 118, 206]) / 255
RIM = np.array([138, 190, 234]) / 255
BELOW = np.array([6, 44, 96]) / 255


def directions(height, width):
    theta = (np.arange(height) + 0.5)[:, None] / height * np.pi * REACH
    phi = ((np.arange(width) + 0.5)[None] / width - 0.5) * 2 * np.pi

    return np.stack(np.broadcast_arrays(np.sin(theta) * np.cos(phi), np.cos(theta), np.sin(theta) * np.sin(phi)), -1)


def backdrop(rgb):
    height, width = rgb.shape[:2]
    y = np.linspace(0, 1, height)[:, None] * np.ones((1, width))
    phi = np.linspace(-np.pi, np.pi, width, endpoint=False)[None] * np.ones((height, 1))
    rings = [np.ones_like(y), np.cos(phi), np.sin(phi), np.cos(2 * phi), np.sin(2 * phi)]
    basis = np.stack([ring * y**power for ring in rings for power in range(4)], -1)
    chroma = rgb[..., 2] - rgb[..., 0]
    keep = (y < 0.86) & (chroma > np.quantile(chroma[: int(height * 0.8)], 0.45))

    for _ in range(6):
        fit = np.linalg.lstsq(basis[keep][::7], rgb[keep][::7], rcond=None)[0]
        sky = basis @ fit
        blue = sky[..., 2] - sky[..., 0]
        keep = (y < 0.86) & (chroma > 0.93 * blue)

    return np.clip(sky, 0.02, 1)


def enclosed(cover, reach):
    height, width = cover.shape
    wide = np.pad(cover, ((1, 1), (width // 4, width // 4)), mode="wrap")
    wide[0] = wide[-1] = 0
    image = Image.fromarray(np.where(wide > 0.42, 255, 0).astype("u1"))
    image = image.filter(ImageFilter.MaxFilter(reach))
    ImageDraw.floodfill(image, (0, 0), 128)
    ImageDraw.floodfill(image, (0, height + 1), 128)
    inside = Image.fromarray(np.where(np.asarray(image) == 128, 0, 255).astype("u1"))
    inside = inside.filter(ImageFilter.MinFilter(reach))

    return np.asarray(inside, float)[1:-1, width // 4 : -(width // 4)] / 255


def billow(rng, way):
    total = np.zeros(way.shape[:2])

    for size, gain in ((2.6, 1.0), (5.4, 0.62), (11.0, 0.36), (23.0, 0.2), (47.0, 0.1)):
        for _ in range(7):
            axis = rng.normal(size=3)
            axis /= np.linalg.norm(axis)
            total += gain * np.sin(way @ axis * size * rng.uniform(0.75, 1.3) + rng.uniform(0, 6.28) + 0.6 * total) / 2.6

    return total / total.std()


def repaint(rgb, shading, seed=7):
    height, width = rgb.shape[:2]
    y = (np.arange(height) + 0.5)[:, None] / height
    way = directions(height, width)
    old = backdrop(rgb)
    chroma = (rgb[..., 2] - rgb[..., 0]) / np.maximum(old[..., 2] - old[..., 0], 0.05)
    cover = np.clip(1 - chroma, 0, 1)
    raw = cover
    cover = step(raw, 0.06, 0.96) ** 0.9
    firm = step(raw, 0.05, 0.66)

    for reach in (3, 5):
        inside = enclosed(firm, reach)
        cover = np.maximum(cover, 0.95 * step(blur(inside, 3.5), 0.55, 1.0))

    light = np.clip(shading.max(-1), 0, 1)

    phi = (SUN[0] - 0.5) * 2 * np.pi
    theta = SUN[1] * np.pi * REACH
    sun = np.array([np.sin(theta) * np.cos(phi), np.cos(theta), np.sin(theta) * np.sin(phi)])
    near = np.clip(way @ sun, 0, 1)[..., None]
    cover = cover * (1 - step(near[..., 0], 0.86, 0.965) * (1 - step(y, 0.50, 0.56)))
    gaps = billow(np.random.default_rng(seed), way)
    crest = light - blur(light, 24)
    bank = 1 - step(y, 0.36, 0.52)
    open_sky = step(gaps + 2.2 * crest / crest.std() * 0.22, -0.15, 1.15)
    cover = cover * (1 - bank * (1 - open_sky))

    above = np.zeros_like(cover)

    for reach in (6, 12, 20, 30):
        above += np.vstack([np.repeat(cover[:1], reach, 0), cover[:-reach]]) / 4

    depth = np.clip(blur(above, 4), 0, 1)
    core = step(blur(cover, 6), 0.62, 0.98)
    calm = light * (1 - 0.45 * core) + blur(light, 7) * 0.45 * core
    own = step(calm, 0.55, 0.97)
    lift = np.clip(-0.04 + 0.64 * own + 0.42 * (1 - depth**1.3) + 1.4 * core * (light - blur(light, 4)), 0, 1)[..., None]
    ink = np.array([0.64, 0.72, 0.85]) * (1 - lift) + np.array([1.0, 0.995, 0.985]) * lift
    far = 0.35 * step(y, 0.62, 0.86)[..., None]
    ink = ink * (1 - far) + np.array([0.93, 0.955, 0.985]) * far
    cover = cover * (1 - 0.25 * step(y, 0.72, 0.84)) * (1 - step(y, 0.835, 0.893))

    drop = np.clip(y / 0.89, 0, 1)[..., None]
    clear = np.where(drop < 0.55, TOP + (MIDDLE - TOP) * step(drop, 0.0, 0.55), MIDDLE + (RIM - MIDDLE) * step(drop, 0.50, 1.04))
    clear = clear + (1 - clear) * (0.10 * near**4 + 0.35 * near**60 + 0.5 * near**900)
    out = clear * (1 - cover[..., None]) + ink * cover[..., None]
    under = step(y, 0.902, 0.912)[..., None]

    return np.clip(out * (1 - under) + BELOW * under, 0, 1), cover


def main():
    source, shading, folder = (Path(value) for value in sys.argv[1:4])
    folder.mkdir(parents=True, exist_ok=True)
    pictures = [Image.open(path).convert("RGB").resize((2048, 512), Image.Resampling.LANCZOS) for path in (source, shading)]
    painted, _ = repaint(*(np.asarray(picture, float) / 255 for picture in pictures))
    grain = np.random.default_rng(4).uniform(-0.5, 0.5, painted.shape)
    image = Image.fromarray(np.clip(np.rint(painted * 255 + grain), 0, 255).astype("u1"))
    image.save(folder / "tropic_cumulus.jpg", quality=90, subsampling=0, optimize=True)
    (folder / "tropic_cumulus.etc").write_bytes(pack(image))


if __name__ == "__main__":
    main()
