"""Root and crown shaping for Islands after the forest_canopy pass.

Pass the original and staging Islands directories. All tiers use the same
model-space plant form. Keep billboard quads and PNG coverage unchanged.
"""
import argparse
import json
from pathlib import Path
import struct
import zlib

import numpy as np

from alpine_form import smooth
from alpine_ridge import parts, deform

# Axis of the lowest trunk section, height and amount of the buttress.
ROOTS = {
    "lemon": (0.105, 0.096, 0.52, 0.50),
    "olive": (0.064, -0.067, 0.42, 0.32),
    "pine": (0.078, 0.016, 0.49, 0.32),
    "cypress": (0.079, 0.022, 0.34, 0.24),
}
BUSHES = {"bush": 1.48, "rbush": 1.31, "shrub": 1.41}
POTS = {"basil": 0.472, "geranium": 0.622}


def shape(name, pos):
    x, y, z = pos.astype(float).T
    direction = np.arctan2(z, x)
    r = np.hypot(x, z)
    step = np.zeros((len(x), 3))
    if name in ROOTS:
        cx, cz, depth, scale = ROOTS[name]
        a, b = x - cx, z - cz
        angle = np.arctan2(b, a)
        ribs = (0.5 + 0.5 * np.cos(5 * angle + y * 4)) ** 2
        flare = scale * smooth(1 - y / depth) * (0.48 + 0.52 * ribs)
        step[:, 0], step[:, 2] = a * flare, b * flare
        if name == "cypress":
            # Small gaps between the tiers of the upright sprays.
            pinch = smooth((r - 0.17) / 0.36) * (0.06 + 0.054 * np.cos(5.4 * y + 2 * direction))
            step[:, 0] -= x * pinch
            step[:, 2] -= z * pinch
        else:
            # Loaded fruit branches, sweeping olive sprays, umbrella pine rim.
            width, start, weight = {"lemon": (1.7, 1.32, 0.19), "olive": (2.5, 1.18, 0.22),
                                    "pine": (2.84, 3.9, 0.26)}[name]
            load = 0.62 + 0.38 * np.cos(3 * direction + 1.8 * y)
            step[:, 1] = -weight * smooth((r - 0.32) / width) * smooth(y - start) * load
        return step, 0.12
    if name in BUSHES:
        h = y / BUSHES[name]
        bend = smooth((r - 0.26) / 0.65) * smooth(h / 0.34)
        notch = 0.5 + 0.5 * np.cos(5 * direction + 1.8 * h)
        step[:, 1] = -0.13 * bend * (0.4 + 0.6 * notch)
        step[:, 0] = -x * bend * notch * 0.12
        step[:, 2] = -z * bend * notch * 0.12
        return step, 0.09
    if name == "bougain":
        # Let the side tendrils hang instead of following the lintel.
        step[:, 1] = -0.19 * smooth(abs(x + 0.34) / 1.85) * smooth(y / 1.9)
        step[:, 2] = 0.062 * np.sin(3.1 * x) * smooth((y - 1.2) / 1.5)
        return step, 0.083
    lip = POTS[name]
    if name == "basil":
        # Pull in the bottom of the rolled clay lip above the belly of the pot.
        collar = np.exp(-((y - 0.374) / 0.023) ** 2) * smooth((r - 0.252) / 0.028)
        step[:, 0], step[:, 2] = -0.044 * x * collar, -0.044 * z * collar
    else:
        # Taper the planter to the foot and stand the four relief bars proud.
        foot = 0.083 * smooth((0.57 - y) / 0.47)
        step[:, 0], step[:, 2] = -foot * x, -foot * z
        band = (abs(x) < 0.15) & (y > 0.21) & (y < 0.39) & (abs(z) > 0.26)
        step[band, 2] += 0.007 * np.sign(z[band])
    step[:, 1] = -0.045 * smooth((r - 0.09) / 0.21) * smooth((y - lip) / 0.12)
    return step, 0.023


def contact(name, pos, leaf, col):
    x, y, z = pos.T
    if leaf:
        if name not in BUSHES:
            return
        # More skylight on the outer sprays of the shaded bushes. Do not
        # brighten the low interior against the soil or cool masonry.
        reach = smooth((np.hypot(x, z) - 0.18) / 0.57)
        gain = 1 + 0.26 * smooth(y / 0.55) * reach - 0.14 * smooth((0.31 - y) / 0.25)
    else:
        depth = ROOTS[name][2] if name in ROOTS else 0.23
        if name in POTS:
            depth = 0.11
        gain = 1 - 0.29 * smooth(1 - y / depth)
        if name in POTS:
            # Soft occlusion directly under the projecting terracotta rim.
            under = 0.372 if name == "basil" else 0.561
            gain -= 0.13 * np.exp(-((y - under) / 0.013) ** 2)
    col[:, :3] = np.clip(np.rint(col[:, :3] * gain[:, None]), 0, 255)


def exposed_leaf_palette(raw, doc, off, name):
    # Preserve transparent edges, stems and bark. The deepest green samples
    # on the three hedge charts crush together under the arch in midday shade.
    patch = {"bush": 0.32, "rbush": 0.24, "shrub": 0.13, "bougain": 0.20}
    if name not in patch or not doc.get("images"):
        return
    assert len(doc["images"]) == 1
    view = doc["bufferViews"][doc["images"][0]["bufferView"]]
    i = off + view.get("byteOffset", 0) + 8
    while i < off + view.get("byteOffset", 0) + view["byteLength"]:
        length = struct.unpack_from(">I", raw, i)[0]
        if raw[i + 4:i + 8] == b"PLTE":
            rgb = np.frombuffer(raw, dtype="u1", count=length, offset=i + 8).reshape(-1, 3)
            red, green, blue = rgb.astype(float).T
            mask = smooth((green - red - 3) / 13) * smooth((green - blue) / 15)
            # A monotone shoulder keeps lit tips and dark twig gaps separate.
            leaves = mask * smooth(green / 64) * smooth((174 - green) / 109)
            rgb[:] = np.rint(rgb * (1 + patch[name] * leaves[:, None] * [1.14, 1, 0.86])).clip(0, 255)
            struct.pack_into(">I", raw, i + 8 + length, zlib.crc32(raw[i + 4:i + 8 + length]))
            return
        i += 12 + length
    raise ValueError("Expected indexed plant atlas")


def bake(path, name):
    raw = bytearray(path.read_bytes())
    off = 28 + struct.unpack_from("<I", raw, 12)[0]
    doc = json.loads(raw[20:off - 8])
    targets = parts(raw)
    for mesh in doc["meshes"]:
        for prim in mesh["primitives"]:
            tag = prim.get("material", 0)
            ac = doc["accessors"][prim["attributes"]["COLOR_0"]]
            view = doc["bufferViews"][ac["bufferView"]]
            assert ac["componentType"] == 5121 and ac["type"] == "VEC4"
            start = off + view.get("byteOffset", 0) + ac.get("byteOffset", 0)
            col = np.ndarray((ac["count"], 4), "u1", raw, start, (view.get("byteStride", 4), 1))
            p, n, tri = targets[tag]
            contact(name, p, tag == 1, col)
            step, width = shape(name, p)
            margin = np.where(step < 0, p - p.min(0), p.max(0) - p)
            step = np.sign(step) * np.minimum(abs(step), 0.67 * margin)
            deform(p, n, tri, step, width)
    exposed_leaf_palette(raw, doc, off, name)
    return raw


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("source", type=Path)
    ap.add_argument("output", type=Path)
    args = ap.parse_args()
    assert args.source.resolve() != args.output.resolve()
    args.output.mkdir(parents=True, exist_ok=True)
    for species in (*ROOTS, *BUSHES, *POTS, "bougain"):
        for path in sorted(args.source.glob(species + ".hd*.glb")):
            if ".impostor." in path.name:
                continue
            print(path.name, flush=True)
            (args.output / path.name).write_bytes(bake(path, species))
