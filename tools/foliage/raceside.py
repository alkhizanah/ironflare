import io
import os
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))

from foliage import compact, dilate, simplify
from gltf import Source, png_bytes, write_glb

SETS = {
    "forest_rocks": {"from": "rock_moss_set_01", "nodes": ["rock01", "rock03", "rock04", "rock06"], "tris": 6000},
    "forest_stones": {"from": "rock_moss_set_02", "nodes": ["rock07", "rock08", "rock10", "rock12"], "tris": 4200},
    "forest_log": {"from": "dead_tree_trunk_02", "nodes": ["trunk_02"], "tris": 9000, "px": 1024},
    "forest_branch": {"from": "dead_tree_trunk", "nodes": ["trunk"], "tris": 5000, "px": 512},
    "forest_stump": {"from": "tree_stump_01", "nodes": ["stump_01"], "tris": 8000, "px": 1024},
    "forest_fern": {"from": "fern_02", "nodes": ["_a", "_b", "_c", "_d"], "tris": 2400, "leafy": True, "px": 512},
}


def picture(src, slot, px, alpha):
    image = src.image(slot["index"]).convert("RGB")
    if alpha is not None:
        image = Image.merge("RGBA", (*image.split(), alpha.convert("L").resize(image.size)))
    if px and image.width > px:
        image = image.resize((px, px), Image.LANCZOS)
    if alpha is not None:
        return png_bytes(dilate(image))
    out = io.BytesIO()
    image.save(out, "JPEG", quality=84, optimize=True)
    return out.getvalue()


def smooth(lo, hi, v):
    k = np.clip((v - lo) / (hi - lo), 0, 1)
    return k * k * (3 - 2 * k)


def planted(p, leafy):
    low, high = p["pos"].min(0), p["pos"].max(0)
    centre = np.array([(low[0] + high[0]) / 2, low[1], (low[2] + high[2]) / 2])
    if leafy:
        foot = p["pos"][p["pos"][:, 1] < low[1] + 0.06 * (high[1] - low[1])]
        centre = np.array([foot[:, 0].mean(), low[1], foot[:, 2].mean()])
    p["pos"] = p["pos"] - centre
    tall = high[1] - low[1]
    shade = 0.5 + 0.5 * smooth(0, 0.45 * tall, p["pos"][:, 1])
    p["col"] = np.stack([shade, shade, shade, np.ones(len(shade))], 1)
    return p


def build(name, spec, source, out):
    src = Source(str(source / spec["from"] / (spec["from"] + ".gltf")))
    leafy = spec.get("leafy", False)
    prims = []
    for tail in spec["nodes"]:
        full = next(n["name"] for n in src.doc["nodes"] if "mesh" in n and n["name"].endswith(tail))
        part = src.parts(full)[0]
        material = part.pop("material")
        part = planted(part, leafy)
        whole = len(part["idx"])
        for level, share in enumerate((1, 0.24, 0.06)):
            want = min(spec["tris"], whole) * share
            step = part if want >= whole else simplify(part, want / whole, 0.35)
            if leafy and level:
                step = simplify(part, want / whole, 1.0)
            step = compact(step)
            print(name, tail, level, whole, "->", len(step["idx"]), len(step["pos"]), np.round(step["pos"].max(0) - step["pos"].min(0), 2))
            prims.append(dict(step, material=0))
    alpha = Image.open(source / spec["from"] / "alpha.png") if leafy else None
    images = [picture(src, material["pbrMetallicRoughness"]["baseColorTexture"], spec.get("px"), alpha), picture(src, material["normalTexture"], spec.get("px"), None)]
    entry = {"name": name, "pbrMetallicRoughness": {"baseColorTexture": {"index": 0}, "metallicFactor": 0, "roughnessFactor": 1}, "normalTexture": {"index": 1}}
    if leafy:
        entry |= {"alphaMode": "MASK", "alphaCutoff": 0.45, "doubleSided": True}
    target = out / f"{name}.pc.glb"
    if target.exists():
        os.unlink(target)
    write_glb(str(target), prims, [entry], images)
    print(target, os.path.getsize(target) >> 10, "KB", [len(i) >> 10 for i in images])


if __name__ == "__main__":
    source, out = Path(sys.argv[1]), Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    for key in sys.argv[3:] or SETS:
        build(key, SETS[key], source, out)
