import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "near"))

import numpy as np
from PIL import Image

import textures

source = Path(os.environ.get("MESA_TEX", os.path.expanduser("~/ssd/mesa-r2/tex")))
textures.out = HERE.parents[2] / "src/client/assets/tracks/mesa"


def load(name, size, kind="diffuse"):
    path = next((source / name).glob(f"{kind}.*"))
    im = Image.open(path).convert("RGB").resize((size, size), Image.LANCZOS)

    return np.asarray(im, np.float32) / 255


def relief(name, size, saturation, contrast):
    rgb = textures.detail(load(name, size), saturation, contrast)
    n = load(name, size, "nor_gl") * 2 - 1
    light = np.array([0.45, 0.35, 0.82], np.float32)
    light /= np.linalg.norm(light)
    shade = np.clip(n @ light, 0, 1)
    shade = 0.55 + 0.45 * shade / max(float(shade.mean()), 0.05)

    return np.clip(rgb * shade[..., None], 0, 1)


def main():
    textures.out.mkdir(parents=True, exist_ok=True)
    big = 1024
    small = 512
    ground = {
        3: relief("dry_ground_01", big, 0.5, 1.3),
        6: relief("cliff_side", big, 0.75, 1.45),
        12: relief("sand_01", big, 0.55, 1.35),
        13: relief("cracked_red_ground", big, 0.6, 1.5),
    }
    solid = {
        4: textures.detail(load("weathered_plank_siding", small), 0.55, 1.35),
        7: textures.detail(load("weathered_planks", small), 0.5, 1.3),
    }

    for i, data in ground.items():
        textures.write(f"g{i}", data)

    for i, data in solid.items():
        textures.write(f"s{i}", data)

    plants = Image.open(source.parent / "plants_dry.png").convert("RGBA")
    plants = plants.crop(plants.getbbox()).resize((big, big), Image.LANCZOS)
    textures.write("a3", np.asarray(plants, np.float32) / 255, cover=True)

    print("mesa textures", sum(os.path.getsize(p) for p in textures.out.glob("*.etc")) / 1e6, "MB etc")


if __name__ == "__main__":
    main()
