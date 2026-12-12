import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import io

import numpy as np
from PIL import Image

sys.path.insert(0, str(HERE.parent / "near"))

import repack
import textures

ROOT = HERE.parents[2]
PACK = Path(os.environ.get("FROST_PACK", os.path.expanduser("~/ssd/frostline/pack/props")))
DEST = ROOT / "src/client/assets/props/frost"
ALPINE = ROOT / "src/shared/maps/alpine_kit.zig"
OUT = ROOT / "src/shared/maps/frost_kit.zig"

PROPS = [
    ("fir", "fir_a", 1024, ".trunk", ".tree", True),
    ("sapling", "sapling", 1024, ".trunk", ".tree", True),
    ("boulder", "rock_boulder", 512, ".box", ".rock"),
    ("stone", "rock_stone", 512, ".box", ".rock"),
    ("crag", "rock_crag", 512, ".box", ".rock"),
    ("slabrock", "rock_slab", 512, ".box", ".rock"),
    ("cliff", "rock_cliff", 1024, ".box", ".rock"),
    ("stump", "stump", 512, ".box", ".street"),
    ("log", "log", 512, ".box", ".street"),
    ("chalet_big", "chalet_big", 1024, ".none", ".building"),
    ("chalet_small", "chalet_small", 1024, ".none", ".building"),
    ("hut", "cabin", 512, ".none", ".building"),
    ("snowbank", "snowbank", 512, ".none", ".ground"),
    ("snowfence", "snowfence", 512, ".box", ".street"),
    ("avalanche", "avalanche", 512, ".box", ".street"),
]

DEST.mkdir(parents=True, exist_ok=True)
textures.out = DEST


def sidecars(glb):
    j, blob = repack.read(glb)
    stem = glb.name[:-4]

    for k, m in enumerate(j.get("materials", []), 1):
        refs = [("", m.get("pbrMetallicRoughness", {}).get("baseColorTexture")), ("n", m.get("normalTexture"))]

        for tag, ref in refs:
            if not ref:
                continue

            view = j["bufferViews"][j["images"][j["textures"][ref["index"]]["source"]]["bufferView"]]
            data = blob[view["byteOffset"] : view["byteOffset"] + view["byteLength"]]
            im = Image.open(io.BytesIO(data))
            alpha = tag == "" and im.mode == "RGBA"
            arr = np.asarray(im.convert("RGBA" if alpha else "RGB"), np.float32) / 255
            textures.write(f"{stem}.m{k}{tag}", arr, cover=alpha)

            for ext in (".png", ".jpg"):
                (DEST / f"{stem}.m{k}{tag}{ext}").unlink(missing_ok=True)


src = ALPINE.read_text()
enum_end = src.index("};", src.index("pub const K = enum {"))
table_end = src.index("};", src.index("pub const table = [_]api.Info{"))
names = "".join(f"    {n},\n" for n, *_ in PROPS)
rows = ""

for name, file, size, collide, group, *flags in PROPS:
    dst = DEST / f"{name}.glb"
    repack.repack(PACK / f"{file}.glb", dst, size)
    steps = sorted(PACK.glob(f"{file}.lod[0-9].glb"))

    for k, lod in enumerate(steps):
        repack.repack(lod, DEST / f"{name}.lod{k + 1}.glb", 256 if k == 0 else 128)

    if steps:
        (DEST / f"{name}.lods").write_text(" ".join(["0.01000", "0.04500", "0.12000"][: len(steps)]) + "\n")

    lo, hi = repack.bounds(dst)
    rows += f'    .{{ .file = "frost/{name}.glb", .scale = 1.00, .collide = {collide}, .group = {group}, {'.foliage = true' if flags else '.foliage = false'}, .min = .{{ {lo[0]:.3f}, {lo[1]:.3f}, {lo[2]:.3f} }}, .max = .{{ {hi[0]:.3f}, {hi[1]:.3f}, {hi[2]:.3f} }} }},\n'

for glb in sorted(DEST.glob("*.glb")):
    sidecars(glb)

out = src[:enum_end] + names + src[enum_end:table_end] + rows + src[table_end:]
OUT.write_text(out)
print("frost kit", len(PROPS), "props", sum(p.stat().st_size for p in DEST.glob("*.glb")) / 1e6, "MB")
