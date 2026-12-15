import json
import os
import struct
import sys

sys.path.insert(0, os.environ.get("PYLIB", os.path.expanduser("~/.cache/battle/pylib")))

import etcpak
import numpy as np
from PIL import Image, ImageFilter

SIZE = int(os.environ.get("TERRAIN_SIZE", "1024"))
FLATTEN = 0.55
ROCK_FLATTEN = 0.3

MATERIALS = {
    "rock_sandstone": ("ph", "cliff_side"),
    "rock_limestone": ("acg", "Rock023"),
    "rock_basalt": ("acg", "Rock031"),
    "rock_quarry": ("acg", "Rock022"),
    "rock_mossy": ("acg", "Rock051"),
    "grass": ("acg", "Grass004"),
    "snow": ("acg", "Snow006"),
    "gravel": ("ph", "gravel_ground_01"),
    "sand": ("ph", "sand_01"),
    "frontier_sand": ("ph", "sandy_gravel_02"),
    "dry_ground": ("ph", "dry_ground_rocks"),
    "forest_floor": ("ph", "forest_leaves_04"),
    "dirt": ("ph", "dirt_floor"),
}


def sources(root, kind, ident):
    base = os.path.join(root, ident)

    if kind == "acg":
        stem = os.path.join(base, f"{ident}_2K-JPG")

        return f"{stem}_Color.jpg", f"{stem}_NormalGL.jpg", f"{stem}_AmbientOcclusion.jpg"

    return os.path.join(base, "diff.jpg"), os.path.join(base, "nor.jpg"), os.path.join(base, "ao.jpg")


def levels(im):
    out = [im]

    while min(out[-1].size) > 4:
        w, h = out[-1].size
        out.append(out[-1].resize((max(4, w // 2), max(4, h // 2)), Image.LANCZOS))

    return out


def write_etc(path, im):
    chain = levels(im.convert("RGBA"))
    w, h = im.size
    out = bytearray(b"DFE2")
    out += struct.pack("<HHBB", w, h, len(chain), 0)

    for level in chain:
        data = etcpak.compress_etc2_rgb(level.tobytes(), level.size[0], level.size[1])
        out += struct.pack("<I", len(data)) + data

    open(path, "wb").write(out)


def tiled_blur(im, radius):
    w, h = im.size
    big = Image.new(im.mode, (w * 3, h * 3))

    for i in range(3):
        for j in range(3):
            big.paste(im, (i * w, j * h))

    return big.filter(ImageFilter.GaussianBlur(radius)).crop((w, h, 2 * w, 2 * h))


def flatten(im, amount):
    p = np.asarray(im, dtype=np.float32)
    q = np.asarray(tiled_blur(im, im.size[0] / 10), dtype=np.float32)
    mean = q.reshape(-1, 3).mean(axis=0)
    out = p * (1 - amount + amount * mean / np.maximum(q, 1.0))

    return Image.fromarray(np.clip(out + 0.5, 0, 255).astype(np.uint8), "RGB")


def mean_rgb(im):
    small = im.resize((64, 64), Image.BOX)
    data = np.asarray(small, dtype=np.float64).reshape(-1, 3)

    return [round(float(data[:, c].mean()) / 255, 4) for c in range(3)]


def tangent_xy(name, normal):
    r, g, _ = normal.split()
    # The original gravel JPEG stores gamma-encoded normals. Leave linear
    # replacements alone and never apply this conversion to the AO channel.
    if name == "gravel" and min(mean_rgb(normal)[:2]) > 0.65:
        linear = [round(255 * (value / 255) ** 2.2) for value in range(256)]
        return r.point(linear), g.point(linear)
    return r, g


def pack(root, out_dir, name):
    kind, ident = MATERIALS[name]
    albedo_path, normal_path, ao_path = sources(root, kind, ident)
    albedo = Image.open(albedo_path).convert("RGB").resize((SIZE, SIZE), Image.LANCZOS)
    albedo = flatten(albedo, ROCK_FLATTEN if name.startswith("rock") else FLATTEN)
    normal = Image.open(normal_path).convert("RGB").resize((SIZE, SIZE), Image.LANCZOS)
    ao = Image.open(ao_path).convert("L").resize((SIZE, SIZE), Image.LANCZOS) if os.path.exists(ao_path) else Image.new("L", (SIZE, SIZE), 255)
    r, g = tangent_xy(name, normal)
    packed = Image.merge("RGB", (r, g, ao))

    albedo.save(os.path.join(out_dir, f"{name}_a.jpg"), quality=93)
    packed.save(os.path.join(out_dir, f"{name}_n.jpg"), quality=95)
    write_etc(os.path.join(out_dir, f"{name}_a.etc"), albedo)
    write_etc(os.path.join(out_dir, f"{name}_n.etc"), packed)

    return mean_rgb(albedo)


def main():
    root = sys.argv[1]
    out_dir = sys.argv[2]
    names = sys.argv[3:] or list(MATERIALS)
    os.makedirs(out_dir, exist_ok=True)
    means_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "terrainpack_means.json")
    means = json.load(open(means_path)) if os.path.exists(means_path) else {}

    for name in names:
        means[name] = pack(root, out_dir, name)
        print(name, means[name], flush=True)

    json.dump(means, open(means_path, "w"), indent=1, sort_keys=True)


if __name__ == "__main__":
    main()
