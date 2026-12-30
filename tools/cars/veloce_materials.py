"""Generate the shared supercar material masks and matching ETC2 recipes."""

import importlib
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

tools = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(tools))
etcgen = importlib.import_module("etcgen")

assets = tools.parent / "src/client/assets"
paints = {"veloce": (0.245, 0.48), "longtail": (0.205, 0.64), "biomanta": (0.225, 0.56)}
recipes = {}


def save(car, tag, pixels):
    path = car / f"body.{tag}.png"
    image = Image.fromarray(pixels)
    image.save(path)
    src = path.relative_to(assets).as_posix()
    dst = path.with_suffix(".etc").relative_to(assets).as_posix()
    entry = dict(
        p=dst,
        src=[src],
        s=etcgen.sha(path.read_bytes()),
        w=image.width,
        h=image.height,
        n=min(image.size).bit_length() - 2,
        flag=0,
        rgba=False,
        rf="-",
        mf="L",
    )
    payload = etcgen.encode(entry, str(assets))
    entry["o"] = etcgen.sha(payload)
    recipes[dst] = entry
    (assets / dst).write_bytes(payload)


def mask(car, tag, roughness, metallic, size=4):
    rgb = np.empty((size, size, 3), dtype=np.uint8)
    rgb[:] = [round(255 * roughness), round(255 * metallic), 255]
    save(car, tag, rgb)


def rubber(car):
    v, u = (np.indices((128, 128), dtype=float) + 0.5) / 128
    tread = np.clip((0.30 - np.abs(v - 0.5)) * 80, 0, 1)
    groove = np.minimum.reduce([np.abs(v - g) for g in (0.30, 0.435, 0.565, 0.70)])
    channels = np.clip((0.013 - groove) * 155, 0, 1)
    tread_angle = 20 * u + 3.9 * np.abs(v - 0.5)
    sipes = np.clip((0.095 - np.abs((tread_angle % 1) - 0.5)) * 13, 0, 1)
    cut = np.maximum(channels, 0.72 * sipes) * tread
    dx = np.roll(cut, -1, 1) - np.roll(cut, 1, 1)
    dy = np.roll(cut, -1, 0) - np.roll(cut, 1, 0)
    n = np.stack((0.32 * dx, -0.54 * dy, np.ones_like(dx)), axis=-1)
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    save(car, "n2", np.rint(127.5 * (1 + n)).astype(np.uint8))
    rgba = np.stack((186 - 18 * tread + 31 * cut, np.zeros_like(u), 255 - 70 * cut), axis=-1)
    save(car, "k2", np.rint(rgba).astype(np.uint8))


def make(car, roughness, metallic):
    car.mkdir(exist_ok=True, parents=True)
    mask(car, "mat", 0.82, 0)
    save(car, "nrm", np.full((4, 4, 3), 128, dtype=np.uint8))
    mask(car, "k1", roughness, metallic, 8)
    rubber(car)
    for i, (rough, metal) in enumerate(
        (
            (0.25, 0.84),
            (0.48, 0.36),
            (0.46, 0.70),
            (0.23, 0.92),
            (0.33, 0.62),
            (0.36, 0.32),
            (0.18, 0.12),
            (0.24, 0.08),
            (0.21, 0.08),
        ),
        3,
    ):
        mask(car, f"k{i}", rough, metal)
    (car / "body.coat").write_text("1 0.94 0.135\n")


def main():
    for name, params in paints.items():
        make(assets / "cars" / name, *params)
    manifest = Path(etcgen.MANIFEST)
    lines = manifest.read_text().splitlines(keepends=True)
    for name in paints:
        prefix = f"cars/{name}/"
        lines = [line for line in lines if not line.startswith('{"p":"' + prefix + "body.")]
        start = next(
            i
            for i, line in enumerate(lines)
            if line.startswith('{"p":"cars/') and json.loads(line.rstrip(",\n"))["p"] >= prefix
        )
        lines[start:start] = [
            json.dumps(recipes[path], separators=(",", ":")) + ",\n"
            for path in sorted(recipes)
            if path.startswith(prefix)
        ]
    manifest.write_text("".join(lines))


if __name__ == "__main__":
    main()
