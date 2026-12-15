"""Bake timber, bark, snow and contact relief into the existing northern prop kits.

Supply a frozen pre-bake assets tree, a separate staging tree, and the active
placement counts. Copy the two original kits into staging before packaging.
Changed ETC recipes are written as a separate JSON array for integration.
Example from the repository root:
  python3 tools/foliage/northern_finish.py BASE STAGE --counts GEOMETRY/*-counts.csv \
      --manifest tools/etcgen.json --updates changes.json
"""

import argparse
import csv
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from gltf import png_bytes
from PIL import Image, ImageFilter
from woodland import accessor, etcgen, save, streams

TREES = {
    "pine",
    "pine_hp",
    "pines",
    "birch",
    "young",
    "bush",
    "maple",
    "oak",
    "dead",
    "spruce",
    "rowan",
    "larch",
}
ROCK = {"slab", "outcrop", "cairn", "boulders", "rock", "spire", "boulder"}
LOGS = {"cordwood", "logs", "firewood", "woodshed", "stump", "fallen", "roots"}
CLOTH = {"dome", "tent", "walltent"}


def bark(path, doc, blob, species):
    # The source has a tangent-space bark normal alongside the albedo. Bake
    # very local relief before compression. Leave the tangent map and needle
    # image byte-identical. Roll over both seams so repeating bark stays continuous.
    raw = np.array(etcgen.glb_image(path, 0).convert("RGB"), float)
    normal = np.array(etcgen.glb_image(path, 1).convert("RGB"), float) / 127.5 - 1
    grey = raw.mean(2)

    def blur(a, r):
        pad = 4 * r
        im = Image.fromarray(np.rint(np.pad(a, pad, mode="wrap")).clip(0, 255).astype("uint8"))
        return np.asarray(im.filter(ImageFilter.GaussianBlur(r)), float)[pad:-pad, pad:-pad]

    broad = blur(grey, 3)
    dx, dy = normal[:, :, 0], normal[:, :, 1]
    relief = np.roll(dx, -1, 1) - np.roll(dx, 1, 1) - np.roll(dy, -1, 0) + np.roll(dy, 1, 0)
    ridge = np.clip(0.27 * (grey - broad) + 10 * dy + 8 * relief, -23, 23)
    value = grey + ridge
    if species in ("birch", "rowan", "young", "bush"):
        # Cool lenticels against an ivory surface, keeping the pale bark legible.
        value = 0.97 * value + 0.14 * (grey - broad)
        tint = [1.025, 1.0, 0.955]
    elif species in ("oak", "maple", "dead"):
        value += 0.18 * (grey - blur(grey, 7))
        tint = [1.015, 0.99, 0.955]
    elif species in ("pines", "spruce") or grey.mean() < 60:
        value = 1.28 * value + 2
        tint = [1.24, 1.01, 0.755]
    else:
        tint = [1.19, 1.0, 0.82]
    # A small shared palette retains plate edges while compressing smoothly
    # on both the GLB and ETC paths.
    step = 5 if grey.mean() < 90 else 4
    rgb = (np.round(value / step) * step)[:, :, None] * tint
    image = Image.fromarray(np.rint(rgb).clip(0, 255).astype(np.uint8))
    packed = png_bytes(image)
    v = doc["bufferViews"][doc["images"][0]["bufferView"]]
    start = v["byteOffset"]
    old = (v["byteLength"] + 3) & ~3
    v["byteLength"] = len(packed)
    packed += b"\0" * (-len(packed) % 4)
    delta = len(packed) - old
    for view in doc["bufferViews"]:
        if view.get("byteOffset", 0) > start:
            view["byteOffset"] += delta
    doc["buffers"][0]["byteLength"] += delta
    return blob[:start] + packed + blob[start + old :]


def reveal(p, normal, tri):
    # Weld split face corners for curvature only. Positive values are exposed
    # edges. Negative values are inside joints. Keep the original normals and
    # indices for rendering.
    _, ids = np.unique(np.rint(p * 5000).astype(np.int32), axis=0, return_inverse=True)
    size = ids.max() + 1
    a, b, c = ids[tri].T
    left, right = np.r_[a, b, c, b, c, a], np.r_[b, c, a, a, b, c]
    pos = np.empty((size, 3))
    pos[ids] = p
    d = pos[right] - pos[left]
    d /= np.maximum(0.0001, np.linalg.norm(d, axis=1))[:, None]
    bend = np.column_stack([np.bincount(left, w, minlength=size) for w in d.T])
    bend /= np.maximum(1, np.bincount(left, minlength=size))[:, None]
    return np.clip(-np.sum(bend[ids] * normal, axis=1) * 2.6, -1, 1)


def surface(name, alpine, p, normal, c, tri, uv, ao, bark_part):
    x, y, z = p.T
    height = max(0.05, y.max())
    h = np.clip(y / height, 0, 1)
    ny = normal[:, 1]
    occlusion = 1 - (ao >> 4) / 15
    feet = (ao & 15) / 15
    maximum = np.iinfo(c.dtype).max
    rgb = c[:, :3].astype(float) * (255.0 / maximum)
    if name in TREES:
        if not bark_part:
            return
        # Uneven cool root staining, shaded branch collars and fluted highlights.
        base = np.exp(-np.maximum(0, y) / (0.12 * height))
        flute = np.sin(7 * np.arctan2(x, z) + 0.8 * y + 1.4 * np.sin(2 * y))
        grain = 0.62 * np.sin(17 * x + 8 * z + 1.8 * y) + 0.38 * np.sin(22 * z - 0.65 * y)
        shade = 1.06 - 0.18 * occlusion - 0.19 * base + 0.085 * flute + 0.066 * grain
        rgb *= shade[:, None]
        rgb += base[:, None] * [-9, 1, 3]
        if name == "pine_hp":
            rgb *= [1.06, 1.0, 0.94]
    else:
        edge = reveal(p, normal, tri)
        ripple = np.sin(3 * x - 2 * z + 0.88 * y) * np.cos(4.21 * z + 1.9 * y)
        # One directional field per material, in object space across all LODs.
        light = 1.018 + 0.095 * edge - 0.192 * occlusion - 0.105 * feet + 0.046 * ripple
        if name in ROCK:
            light += 0.095 * np.sin(8 * y + 1.2 * x - 2.2 * z) + 0.08 * ny
            if not alpine:
                moss = np.clip(0.62 * ny + 0.35 * ripple + 0.4 * feet, 0, 1)
                rgb += moss[:, None] * [-8, 13, -8]
        if name in CLOTH:
            light += 0.036 * np.cos(16 * x + 0.61 * y + 1.3 * z) - 0.07 * (1 - h) ** 3
        if name == "tuft":
            rgb *= [1.04, 0.84, 0.91]
        if name == "flower":
            rgb[h > 0.86] *= [1.19, 1.12, 0.89]
        if name == "fern":
            light += 0.065 * np.sin(12 * x - 9 * z + 7 * y)
        if name == "lily":
            light += 0.085 * np.cos(9 * np.arctan2(x, z))
        if uv is not None and name not in ("tent", "walltent"):
            assert uv.dtype == np.uint16
            sheet = np.array([1024, 1024 if alpine else 512])
            xy = uv.astype(float) / 65535 * sheet
            if alpine:
                tile = (xy[:, 0] // 256) + 4 * (xy[:, 1] // 192)
                snow = tile == 9
                # Cool contact ice in setbacks, chalky upper faces on ridges.
                rgb[snow] += (occlusion[snow] + 0.47 * (1 - ny[snow]))[:, None] * [-23, -11, 1]
                light[snow] += 0.055 * ny[snow] + 0.023 * np.sin(8 * x[snow] + 5 * z[snow])
                timber = np.isin(tile, [0, 1, 2, 17, 21])
                if name == "firepit":
                    # Flame tips had been mapped onto fir needles. Use the
                    # existing white rough plaster tile and warm graduated tint.
                    fire = tile == 8
                    xy[fire, 1] += 192
                    rgb[fire] = [255, 213, 85] + h[fire, None] * [0, -126, -65]
                    light[fire] = 1.11
                if name in (
                    "akja",
                    "drum",
                    "boards",
                    "chair",
                    "mast",
                    "pylon",
                    "flood",
                    "rope",
                    "top",
                    "base",
                    "probe",
                ):
                    metal = tile == 12
                    light[metal] += 0.13 * edge[metal] + 0.065 * ny[metal]
                    rgb[metal] += feet[metal, None] * [9, -2, -6]
                if name in ("chalet", "cabin", "logcabin", "refuge", "patrol", "lookout", "starthut"):
                    pane = tile == 11
                    light[pane] += 0.14 * ((xy[pane, 1] - 384) / 192 - 0.5) * -1
            else:
                tile = xy[:, 0] // 128 + 8 * (xy[:, 1] // 128)
                timber = np.isin(tile, [0, 1, 2, 3, 25, 27])
                # The old solid-colour sample was directly on the boundary
                # between stained wood and the white strip. Keep the bilinear
                # footprint in the white inset through the early mips.
                solid = (tile == 26) & (np.abs(xy[:, 0] - 320) < 0.1) & (np.abs(xy[:, 1] - 448) < 0.1)
                timber |= (tile == 26) & ~solid
                xy[solid] = [320, 456]
                if name in ("well", "firepit"):
                    stone = tile == 18
                    xy[stone] += [128, -128]
                    rgb[stone] *= [0.91, 0.94, 0.97]
                    if name == "firepit":
                        light -= 0.17 * np.clip(1.1 - np.hypot(x, z) * 1.52, 0, 1)
                if name in ("cooler", "toadstool", "tripod", "barrel", "lantern", "rack"):
                    # Subtle mottling from an unstained inset within the camp canvas.
                    # Object projection keeps the patina continuous across face splits.
                    u = 0.5 + 0.42 * np.sin(3.2 * x + 1.82 * z)
                    v = 0.5 + 0.44 * np.sin(3.7 * y - 1.28 * z)
                    xy[solid] = np.column_stack([44 + u * 56, 279 + v * 75])[solid]
                    rgb[solid] *= [1.21, 1.39, 1.58]
                    light[solid] += 0.125 * edge[solid] + 0.065 * ny[solid]
                    if name == "toadstool":
                        cap = solid & (rgb[:, 0] > rgb[:, 1] * 1.33)
                        rgb[cap] *= [1.14, 0.84, 0.76]
                    if name == "lantern":
                        lens = solid & (y < 2.78) & (y > 2.46) & (np.abs(ny) < 0.3) & (rgb[:, 0] > 100)
                        rgb[lens] = [243, 200, 108]
                if name in ("bridge", "dock", "fence", "table", "bench"):
                    # Damp planks beneath the walkway, sunbleached upper grain.
                    rgb[timber] += np.maximum(0, ny[timber, None]) * [4, 7, 9]
                    light[timber] -= 0.13 * (1 - h[timber]) ** 2
            # Round to eighth-texel UV increments at 1024px. The farthest
            # possible displacement is 1/16 pixel, well within every inset.
            uv[:] = (8 * np.rint(xy / sheet * 65535 / 8)).clip(0, 65535)
            # Split tones on hewn courses, dark splash under exposed end grain.
            layer = np.sin(11.8 * y + 0.73 * x + 1.6 * z) + 0.53 * np.sin(5.6 * x - 3.4 * z)
            light[timber] += 0.061 * layer[timber] - 0.072 * feet[timber]
            if name in LOGS:
                light[timber] += 0.063 * np.sin(17.4 * x[timber] - 6.2 * z[timber] + 11.3 * y[timber])
                rgb[timber] += feet[timber, None] * [-8, 2, 3]
        rgb *= light[:, None]
    step = 8
    c[:, :3] = np.rint(np.clip(np.round(rgb / step) * step, 0, 255) * (maximum / 255))


def bake(item):
    src, out, rel = item
    name = rel.name.split(".")[0]
    path = src / rel
    doc, binary = etcgen.read_glb(path)
    blob = bytearray(binary)
    ao_file = path.with_suffix(".ao")
    side = ao_file.read_bytes() if ao_file.is_file() else None
    offset = 1
    for prim, pos, n, c, tri in streams(doc, blob):
        p = pos.astype(float) * doc["nodes"][0].get("scale", [1, 1, 1])
        normal = n.astype(float) / (127 if n.dtype.kind == "i" else 1)
        uv = (
            accessor(doc, blob, 0, prim["attributes"]["TEXCOORD_0"])
            if "TEXCOORD_0" in prim["attributes"]
            else None
        )
        if side:
            assert side[0] == 2
            ao = np.frombuffer(side, np.uint8, len(p), offset=offset)
            offset += len(p)
        else:
            ao = np.full(len(p), 240, np.uint8)
        surface(name, rel.parent.name == "alpine", p, normal, c, tri, uv, ao, prim["material"] == 0)
    if side:
        assert len(side) == offset
    if name in TREES and name != "pine_hp" and doc.get("images"):
        blob = bark(path, doc, blob, name)
    (out / rel).parent.mkdir(parents=True, exist_ok=True)
    save(out / rel, doc, blob)
    return str(rel)


def run(args):
    if args.source.resolve() == args.stage.resolve():
        raise ValueError("stage the output separately from the frozen source")
    props = set()
    for counts in args.counts:
        with counts.open() as f:
            for row in csv.DictReader(f):
                if row["prop_file"].startswith(("forest/", "alpine/")):
                    props.add(Path("props") / row["prop_file"])
    tasks = []
    for rel in sorted(props):
        meshes = sorted((args.source / rel.parent).glob(rel.stem + ".lod*.glb"))
        tasks.extend(
            (args.source, args.stage, p.relative_to(args.source)) for p in [args.source / rel, *meshes]
        )
    with ProcessPoolExecutor(args.workers) as pool:
        files = set(pool.map(bake, tasks))
    print("Baked", len(props), "props across", len(files), "GLBs")
    recipes = []
    for e in json.loads(args.manifest.read_text())["entries"]:
        name = e["src"][0]
        if name not in files:
            continue
        # Accept an already refreshed manifest on repeat runs, while leaving
        # alternate recipes for earlier variants of the source alone.
        digest = etcgen.sha((args.stage / name).read_bytes())
        if e["s"] not in (digest, etcgen.sha((args.source / name).read_bytes())):
            continue
        e["s"] = digest
        data = etcgen.encode(e, str(args.stage))
        e["o"] = etcgen.sha(data)
        (args.stage / e["p"]).write_bytes(data)
        recipes.append(e)
    args.updates.write_text(json.dumps(recipes, indent=2) + "\n")
    print("Refreshed", len(recipes), "ETC recipes")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("stage", type=Path)
    parser.add_argument("--counts", type=Path, nargs="+", required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--updates", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=4)
    run(parser.parse_args())
