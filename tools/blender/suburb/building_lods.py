"""Budget the Suburb's distant buildings by visible authored surface area.

General edge collapse can destroy a thin wall before its relatively small
window frames. Keep complete connected surface patches from the near model.
A recessed shell fills subpixel openings as their frames fall out of budget.
Run after finish.py with the original LOD chain as the budget directory.
"""

import argparse
import json
from pathlib import Path
import struct
import sys

import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "islandkit"))
from harbour import accessor, components

# Width, depth, parapet/eaves and gable rise from the authored building recipe.
BUILDINGS = {
    "corner": (4, 3.4, 9.4, 0),
    "shop3": (4, 3.4, 9.25, 0),
    "shop2": (4, 3.4, 5.8, 1.4),
    "wide": (8, 3.4, 5.8, 1.6),
    "parlour": (8, 3.4, 9.3, 0),
    "apartment": (12, 1.9, 8.9, 0),
    "tower": (12, 1.9, 17.3, 0),
    "konbini": (8, 3.4, 3.39, 0),
    "barhut": (4, 3, 2.35, 0.95),
}


def read(path):
    data = path.read_bytes()
    size = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20 : 20 + size])
    prim = doc["meshes"][0]["primitives"][0]

    def get(i):
        values = accessor(doc, data, size + 28, i)
        if doc["accessors"][i].get("normalized"):
            return values.astype(np.float32) / np.iinfo(values.dtype).max
        return values

    attrs = {k: get(i) for k, i in prim["attributes"].items()}
    return doc, attrs, get(prim["indices"]).reshape(-1, 3)


def coverage(pos, triangles, ids):
    # Visibility in the four elevations, from roofs and from eight diagonal
    # viewpoints. Count occupied pixels in metres so tall and low faces share
    # the same relative ranking regardless of projection.
    score = np.zeros(ids.max() + 1)
    for yaw, pitch in [
        (a, p) for p in (0.0, 0.33) for a in np.arange(8) * np.pi / 4
    ] + [(0, 1.53)]:
        direction = np.array(
            [np.sin(yaw) * np.cos(pitch), np.sin(pitch), np.cos(yaw) * np.cos(pitch)]
        )
        right = np.array([np.cos(yaw), 0, -np.sin(yaw)])
        vertical = np.cross(direction, right)
        coords = pos @ np.array([right, vertical]).T * 20
        coords -= coords.min(0) - 2
        pixel = np.rint(coords).astype(int)
        image = Image.new("I", tuple((pixel.max(0) + 3).tolist()))
        draw = ImageDraw.Draw(image)
        depth = (pos @ direction)[triangles].mean(1)
        for k in np.argsort(depth, kind="stable"):
            a, b, c = pixel[triangles[k]]
            if abs((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])) < 1:
                continue
            draw.polygon([tuple(a), tuple(b), tuple(c)], fill=int(ids[k]) + 1)
        score += np.bincount(np.asarray(image).ravel(), minlength=len(score) + 1)[1:]
    return score


def interior(name, attrs):
    pos, rgba = attrs["POSITION"], attrs["COLOR_0"]
    width, depth, height, rise = BUILDINGS[name]
    # jp.finish centres the authored mesh; locate the plinth to recover the
    # original plan centre after that translation.
    ground = pos[pos[:, 1] < pos[:, 1].min() + 0.13]
    cx, cz = ((ground.max(0) + ground.min(0)) * 0.5)[[0, 2]]
    if name in ("apartment", "tower"):
        cz -= 0.25
    x0, x1 = cx - width / 2 + 0.50, cx + width / 2 - 0.50
    z0, z1 = cz - depth / 2 + 0.50, cz + depth / 2 - 0.50
    h = height - 0.09
    base = 0.08
    poly = []

    def face(points):
        poly.append(np.array(points, np.float32))

    face([(x0, base, z0), (x0, h, z0), (x1, h, z0), (x1, base, z0)])
    face([(x1, base, z1), (x1, h, z1), (x0, h, z1), (x0, base, z1)])
    face([(x0, base, z1), (x0, h, z1), (x0, h, z0), (x0, base, z0)])
    face([(x1, base, z0), (x1, h, z0), (x1, h, z1), (x1, base, z1)])
    if rise:
        top = h + rise
        face([(x0, h, z0), (x0, top, cz), (x1, top, cz), (x1, h, z0)])
        face([(x1, h, z1), (x1, top, cz), (x0, top, cz), (x0, h, z1)])
        face([(x0, h, z1), (x0, top, cz), (x0, h, z0)])
        face([(x1, h, z0), (x1, top, cz), (x1, h, z1)])
    else:
        face([(x0, h, z0), (x0, h, z1), (x1, h, z1), (x1, h, z0)])
    positions = []
    normals = []
    colors = []
    uvs = []
    indices = []
    for i, points in enumerate(poly):
        normal = np.cross(points[1] - points[0], points[2] - points[0])
        normal /= np.linalg.norm(normal)
        # A darker inner face remains visible only where the selected window
        # detail no longer covers an opening.
        facade = rgba[(pos[:, 1] > height * 0.35) & (pos[:, 1] < height * 0.85), :3]
        shade = np.median(facade, axis=0) * (0.75 if i < 4 else 0.82)
        start = len(positions)
        positions.extend(points)
        normals.extend([normal] * len(points))
        colors.extend([np.r_[shade, 1.0]] * len(points))
        uvs.extend([(0, 0)] * len(points))
        for n in range(1, len(points) - 1):
            indices.append((start, start + n, start + n + 1))
    return {
        "POSITION": np.array(positions),
        "NORMAL": np.array(normals),
        "TEXCOORD_0": np.array(uvs),
        "COLOR_0": np.array(colors),
    }, np.array(indices)


def output(path, template, attrs, triangles, ao):
    views = []
    access = []
    blob = bytearray()

    def stream(a, ctype, kind, target):
        start = len(blob)
        blob.extend(a.tobytes())
        size = len(blob) - start
        blob.extend(b"\0" * (-size % 4))
        idx = len(views)
        views.append(
            {"buffer": 0, "byteOffset": start, "byteLength": size, "target": target}
        )
        entry = {
            "bufferView": idx,
            "componentType": ctype,
            "count": len(a),
            "type": kind,
        }
        access.append(entry)
        return idx

    prim = template["meshes"][0]["primitives"][0]
    prim["attributes"] = {}
    for k in ("POSITION", "NORMAL", "TEXCOORD_0", "COLOR_0"):
        a = attrs[k]
        if k == "COLOR_0":
            i = stream(
                np.rint(np.clip(a, 0, 1) * 255).astype("u1"), 5121, "VEC4", 34962
            )
            access[i]["normalized"] = True
        else:
            i = stream(
                a.astype("<f4"), 5126, "VEC2" if k == "TEXCOORD_0" else "VEC3", 34962
            )
            if k == "POSITION":
                access[i].update(min=a.min(0).tolist(), max=a.max(0).tolist())
        prim["attributes"][k] = i
    prim["indices"] = stream(triangles.ravel().astype("<u2"), 5123, "SCALAR", 34963)
    template.update(
        bufferViews=views, accessors=access, buffers=[{"byteLength": len(blob)}]
    )
    text = json.dumps(template, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    body = (
        struct.pack("<II", len(text), 0x4E4F534A)
        + text
        + struct.pack("<II", len(blob), 0x004E4942)
        + blob
    )
    path.write_bytes(struct.pack("<III", 0x46546C67, 2, len(body) + 12) + body)
    path.with_suffix(".ao").write_bytes(ao)


def bake(name, originals, dest):
    _, attrs, t = read(dest / (name + ".glb"))
    pos = attrs["POSITION"]
    ao = (dest / (name + ".ao")).read_bytes()
    assert len(ao) == len(pos) + 1
    groups = components(t, len(pos))
    ids = np.empty(len(pos), int)
    for i, g in enumerate(groups):
        ids[g] = i
    owner = ids[t[:, 0]]
    triangles = [[] for _ in groups]
    for j, index in enumerate(owner):
        triangles[index].append(j)
    importance = coverage(pos, t, owner)
    counts = np.maximum(1, np.array([len(a) for a in triangles]))
    order = np.argsort(-importance / counts**0.8)
    shell, si = interior(name, attrs)
    for old in sorted(originals.glob(name + ".lod[3-7].glb")):
        template, prev, pt = read(old)
        max_v, max_t = len(prev["POSITION"]), len(pt)
        left_v = int(max_v * 0.90) - len(shell["POSITION"])
        left_t = int(max_t * 0.90) - len(si)
        keep = []
        for i in order:
            nv, nt = len(groups[i]), len(triangles[i])
            if importance[i] > 0 and nv <= left_v and nt <= left_t:
                keep.extend(triangles[i])
                left_v -= nv
                left_t -= nt
        used, remap = np.unique(t[keep], return_inverse=True)
        result = {k: np.vstack((attrs[k][used], shell[k])) for k in shell}
        faces = np.vstack((remap.reshape(-1, 3), si + len(used)))
        assert len(result["POSITION"]) <= max_v and len(faces) <= max_t
        shades = np.frombuffer(ao[1:], np.uint8)[used].tobytes()
        output(
            dest / old.name,
            template,
            result,
            faces,
            ao[:1] + shades + bytes([0xF0]) * len(shell["POSITION"]),
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("originals", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    for building in BUILDINGS:
        bake(building, args.originals, args.output)
