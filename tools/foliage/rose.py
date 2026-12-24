"""Dusty rose leaves for the Suburb maples, with their far card and ETC textures.

python3 tools/foliage/rose.py SOURCE_FOLDER OUTPUT_FOLDER

SOURCE_FOLDER holds maple.glb, maple.lod1.glb and maple.lod2.glb as tools/blender/suburb/paints.py
leaves them. It recolours once, so never point it at its own output. Copy the printed lines into
tools/etcgen.json.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tools/foliage")]
import assetdeps

assetdeps.ensure()
import blossom
import etcgen
import numpy as np
from forest_canopy import save
from PIL import Image

PETAL = np.array([238.0, 206.0, 214.0])
DEEP = np.array([174.0, 130.0, 152.0])
SOFT = np.array([214.0, 175.0, 194.0])
BARK = np.array([1.04, 1.42, 1.42])


def atlas(image):
    a = np.asarray(image.convert("RGBA")).astype(float)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    x = np.arange(a.shape[1])[None, :]
    leaf = x >= 64
    level = np.clip(a[..., :3].max(-1) / 253, 0, 1)
    vein = np.clip((b / np.maximum(r, 1) - 0.2) / 0.25, 0, 1)
    rose = PETAL * (level ** 0.75)[..., None] * (1 - 0.1 * vein[..., None])
    a[..., :3] = np.where(leaf[..., None], np.rint(rose / 5) * 5, a[..., :3])

    return Image.fromarray(np.uint8(np.clip(a, 0, 255)))


def tones(tree):
    leaf = tree.uv[:, 0] % 1 > blossom.BARK_EDGE
    x, y, z = tree.pos[leaf].astype(float).T
    big = np.sin(x * 1.7 + z * 1.1 + 0.6) * np.sin(z * 1.5 - y * 1.2) * 0.5 + 0.5
    fine = np.sin(x * 5.3 + y * 4.1) * np.sin(z * 4.9 + x * 2.7) * 0.5 + 0.5
    t = np.clip(0.55 * big + 0.25 * fine + 0.28 * (y - 2.8) / 3.5, 0, 1)[:, None]
    old = tree.col[leaf, 0].astype(float)[:, None] / 141
    tree.col[leaf, :3] = np.uint8(np.clip((DEEP + (SOFT - DEEP) * t) * old, 0, 255) + 0.5)
    tree.col[~leaf, :3] = np.uint8(np.clip(tree.col[~leaf, :3] * BARK, 0, 255) + 0.5)


def main():
    source, out = Path(sys.argv[1]), Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)

    for level in ("", ".lod1", ".lod2"):
        name = f"maple{level}.glb"
        tree = blossom.Tree(source / name)
        tones(tree)
        (out / name).write_bytes(tree.data)

        if level:
            continue

        image = atlas(etcgen.glb_image(source / name, 0))
        doc, blob = etcgen.read_glb(out / name)
        save(out / name, doc, bytes(blob[: doc["buffers"][0]["byteLength"]]), image)
        blossom.card(blossom.Tree(out / name), image, out / "maple")

    for entry in json.load(open(ROOT / "tools/etcgen.json"))["entries"]:
        if not entry["p"].startswith("props/japan/maple."):
            continue

        src = out / Path(entry["src"][0]).name
        chain = etcgen.mip_chain(etcgen.glb_image(src, 0).convert("RGBA"), entry["n"], entry["mf"])
        data = etcgen.encode_chain(chain, entry["rgba"], entry["flag"])
        (out / Path(entry["p"]).name).write_bytes(data)
        entry["s"], entry["o"] = etcgen.sha(src.read_bytes()), etcgen.sha(data)
        print(json.dumps(entry, separators=(",", ":")))


if __name__ == "__main__":
    main()
