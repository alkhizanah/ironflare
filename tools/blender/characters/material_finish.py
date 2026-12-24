"""Bake perceptual roughness into the existing skinned COLOR_0 alpha.

Run after mesh simplification, with the character asset directory as input.
Use --manifest tools/etcgen.json when updating the shipped GLBs. Only the
source hashes change, since the embedded albedo bytes stay intact.
"""
import argparse
from collections import defaultdict
import hashlib
import io
import json
import struct
from pathlib import Path

import numpy as np
from PIL import Image


def attribute(doc, data, start, index, components, dtype):
    accessor = doc["accessors"][index]
    view = doc["bufferViews"][accessor["bufferView"]]
    width = np.dtype(dtype).itemsize
    offset = start + view.get("byteOffset", 0) + accessor.get("byteOffset", 0)
    return np.ndarray((accessor["count"], components), dtype, buffer=data,
                      offset=offset, strides=(view.get("byteStride", components * width), width))


def glb(data):
    json_size, = struct.unpack_from("<I", data, 12)
    return json.loads(data[20:20 + json_size]), 28 + json_size


def albedo(path):
    data = path.read_bytes()
    doc, start = glb(data)
    view = doc["bufferViews"][doc["images"][0]["bufferView"]]
    offset = start + view.get("byteOffset", 0)
    with Image.open(io.BytesIO(data[offset:offset + view["byteLength"]])) as image:
        return np.asarray(image.convert("RGB"))


def sample(image, uv):
    # Four taps inside each triangle. Avoid UV island gutters and isolated
    # bright stitches that would otherwise make an entire panel glossy.
    centre = uv.mean(axis=1, keepdims=True)
    taps = np.concatenate((centre, centre * 0.5 + uv * 0.5), axis=1)
    size = np.array(image.shape[1::-1])
    x, y = np.clip((taps * size).astype(int), 0, size - 1).transpose(2, 0, 1)
    return image[y, x].mean(axis=1) / 255


def surface(name, centres, zones, paint):
    # The dye masks omit many untinted panels, including the SWAT helmet.
    # Work in the common rig's bind space, independent of the selected dye.
    cloth, gear, rubber = zones.T
    height = centres[:, 1]
    head = height > 1.54
    shell = np.where(head, 0.69, 0.83)
    fabric = {"hazmat": 0.82, "diver": 0.80, "neon_revenant": 0.83}.get(name, 0.91)
    equipment = np.where((height > 0.95) & ~head, 0.75, 0.66)
    if name == "swat":
        # Woven carrier and pouches, polymer holster, moulded knee caps.
        equipment = np.select([height > 1.53, height > 0.95, height > 0.66],
                              [0.68, 0.80, 0.73], default=0.63)
        red, green, blue = paint.T
        visor = head & (blue - red > 0.18) & (green > 0.36)
        shell[visor] = 0.49
        # Only the small, warm bare hardware in the grey webbing.
        buckle = (gear > 0.6) & (red > 0.43) & (red - blue > 0.035)
        equipment[buckle] = 0.46
    return (shell * np.maximum(0, 1 - zones.sum(axis=1)) +
            fabric * cloth + equipment * gear + 0.77 * rubber)


def smooth_sleeves(position, normals, cloth, counts, joints, weights):
    # SWAT has split normals across folded sleeve UV seams. Only join
    # co-located cloth with identical skinning and no sharp return or trim.
    groups = defaultdict(list)
    arm = (np.abs(position[:, 0]) > 0.15) & (np.abs(position[:, 0]) < 0.65)
    for i in np.flatnonzero(arm & (position[:, 1] > 1.25) & (cloth > 0.75)):
        groups[position[i].tobytes(), joints[i].tobytes(), weights[i].tobytes()].append(i)
    for group in groups.values():
        if len(group) < 2:
            continue
        n = normals[group]
        if not 0.32 < (n @ n.T).min() < 0.9999:
            continue
        direction = np.average(n, axis=0, weights=counts[group])
        normals[group] = direction / np.linalg.norm(direction)


def bake(path, name, mask, atlas):
    data = bytearray(path.read_bytes())
    doc, start = glb(data)
    for mesh in doc["meshes"]:
        for primitive in mesh["primitives"]:
            attrs = primitive["attributes"]
            indices = primitive["indices"]
            color_acc = doc["accessors"][attrs["COLOR_0"]]
            assert color_acc["type"] == "VEC4" and color_acc["componentType"] == 5123 and color_acc["normalized"]
            assert doc["accessors"][attrs["TEXCOORD_0"]]["componentType"] == 5126
            assert primitive.get("mode", 4) == 4
            index_type = {5121: "u1", 5123: "<u2", 5125: "<u4"}[doc["accessors"][indices]["componentType"]]
            tris = attribute(doc, data, start, indices, 1, index_type).reshape(-1, 3)
            uv = attribute(doc, data, start, attrs["TEXCOORD_0"], 2, "<f4")
            colors = attribute(doc, data, start, attrs["COLOR_0"], 4, "<u2")
            position = attribute(doc, data, start, attrs["POSITION"], 3, "<f4")
            zones = sample(mask, uv[tris])
            paint = sample(atlas, uv[tris]) if atlas is not None else None
            rough = surface(name, position[tris].mean(axis=1), zones, paint)
            counts = np.bincount(tris.ravel(), minlength=len(colors))

            def per_vertex(values):
                total = np.bincount(tris.ravel(), weights=values.repeat(3), minlength=len(colors))
                return total / np.maximum(counts, 1)

            # Match raylib's RGBA8 representation. Alpha 1 is reserved for
            # unbaked meshes, including the separate first-person hands.
            alpha = np.rint(255 * np.clip(per_vertex(rough), 0.45, 0.95)).astype(np.uint16)
            colors[:, 3] = alpha * 257
            if name == "swat":
                assert "TANGENT" not in attrs
                normals = attribute(doc, data, start, attrs["NORMAL"], 3, "<f4")
                joints = attribute(doc, data, start, attrs["JOINTS_0"], 4, "u1")
                weights = attribute(doc, data, start, attrs["WEIGHTS_0"], 4, "<f4")
                smooth_sleeves(position, normals, per_vertex(zones[:, 0]), counts, joints, weights)
    if data != path.read_bytes():
        path.write_bytes(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("names", nargs="*")
    parser.add_argument("--masks", type=Path, help="source directory for staged LOD builds")
    parser.add_argument("--manifest", type=Path)
    args = parser.parse_args()
    root = args.directory
    source = args.masks or root
    names = args.names or sorted(p.stem for p in root.glob("*.glb")
                                 if (source / f"{p.stem}.mask.png").exists())
    revisions = {}
    for name in names:
        body = root / f"{name}.glb"
        before = hashlib.sha256(body.read_bytes()).hexdigest()
        with Image.open(source / f"{name}.mask.png") as image:
            mask = np.asarray(image.convert("RGB"))
        atlas = albedo(body) if name == "swat" else None
        for suffix in ("", ".lod1", ".lod2", ".lod3"):
            bake(root / f"{name}{suffix}.glb", name, mask, atlas)
        revisions[before] = hashlib.sha256(body.read_bytes()).hexdigest()
    if args.manifest:
        text = args.manifest.read_text()
        for old, new in revisions.items():
            text = text.replace(f'"s":"{old}"', f'"s":"{new}"')
        if text != args.manifest.read_text():
            args.manifest.write_text(text)


if __name__ == "__main__":
    main()
