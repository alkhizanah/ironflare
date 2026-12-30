"""Shape existing Japanese leaf cards about fixed roots, preserving the wood and vertex order.

Usage: python japan_crowns.py original/props/japan stage/japan
Use the original set after japan_leaf_lods.py. Requires NumPy. The three atlas
files and all impostors are left untouched. Low-detail levels use the same leaf
charts as the primary model but have their own expanded geometry.
"""

import hashlib
import json
import struct
import sys
from pathlib import Path

import numpy as np

ORIGINAL = "85d24a522e0d4b96080e321dcafe749d45d17516561d3bb1a8fe7327934c22e5"


def read(file):
    raw = bytearray(file.read_bytes())
    n = struct.unpack_from("<I", raw, 12)[0]
    doc = json.loads(raw[20 : 20 + n])

    def data(k):
        a = doc["accessors"][k]
        b = doc["bufferViews"][a["bufferView"]]
        dt = np.dtype({5126: "<f4", 5123: "<u2", 5125: "<u4"}[a["componentType"]])
        size = {"SCALAR": 1, "VEC2": 2, "VEC3": 3}[a["type"]]
        return np.ndarray(
            (a["count"], size),
            dt,
            raw,
            n + 28 + b.get("byteOffset", 0) + a.get("byteOffset", 0),
            strides=(b.get("byteStride", size * dt.itemsize), dt.itemsize),
        )

    part = doc["meshes"][0]["primitives"][-1]
    assert (
        doc["materials"][part["material"]].get("alphaMode") == "MASK"
        or ".lod" in file.name
    )
    p, uv = (data(part["attributes"][k]) for k in ("POSITION", "TEXCOORD_0"))
    tris = data(part["indices"]).reshape(-1, 3)
    # Bark occupies the left strip of each atlas. Find the two triangles
    # per spray and identify the base edge by decreasing glTF V.
    is_leaf = uv[:, 0] > 0.225
    assert np.all(is_leaf[tris].any(1) == is_leaf[tris].all(1))
    links = {}
    for tri in tris[is_leaf[tris].all(1)]:
        card = set(tri)
        for i in tri:
            card.update(links.get(i, ()))
        for i in card:
            links[i] = card
    cards = np.array(sorted({tuple(sorted(v)) for v in links.values()}))
    assert cards.shape[1] == 4 and len(np.unique(cards)) == is_leaf.sum() == cards.size
    cards = np.array([x[np.lexsort((uv[x, 0], -uv[x, 1]))] for x in cards])
    return raw, p, cards, tris


def clamp(x):
    return np.clip(x, 0, 1)


def shape(p, cards, species):
    q = p[cards].astype(float)
    foot = q[:, :2].mean(1)
    tip = q[:, 2:].mean(1)
    side = (q[:, 1] - q[:, 0]) * 0.5
    axis = tip - foot
    assert np.allclose(side * 2, q[:, 3] - q[:, 2], atol=1e-5)
    y = foot[:, 1] / p[:, 1].max()
    r = np.linalg.norm(foot[:, [0, 2]], axis=1) / p[:, 1].max()
    low = clamp((0.72 - y) / 0.33)
    inner = clamp((0.34 - r) / 0.16)
    down = clamp(0.5 - axis[:, 1] / np.linalg.norm(axis, axis=1))
    thinning = low * (0.30 + 0.40 * inner + 0.30 * down)
    # Shorten the reach of each spray, especially over the low forks.
    reach, trim, breadth, roll = {
        "cherry": (0.83, 0.205, 1.035, 0.54),
        "tree": (0.79, 0.21, 1.00, 0.63),
        "maple": (0.89, 0.24, 1.015, 0.47),
    }[species]
    scale = reach - trim * thinning
    width = breadth - 0.31 * thinning
    up = down * low * 0.155
    end = axis * scale[:, None]
    end[:, 1] += np.linalg.norm(axis, axis=1) * up
    # Vary the angle of the cards around their stems, reducing the chance
    # that many cutouts appear edge-on all along a single branch.
    angle = roll * np.sin(foot @ np.array([5.39, 3.27, -4.73]))
    direction = axis / np.linalg.norm(axis, axis=1)[:, None]
    wide = (
        side * np.cos(angle[:, None])
        + np.cross(direction, side) * np.sin(angle[:, None])
    ) * width[:, None]
    out = foot[:, None, :] + np.stack([-wide, wide, end - wide, end + wide], axis=1)
    # Keep original accessor extrema.
    a, b = p.min(0), p.max(0)
    pin = ((q == a) | (q == b) | (out < a) | (out > b)).any(axis=(1, 2))
    out[pin] = q[pin]
    p[cards] = out


def run(src, dst):
    dst.mkdir(parents=True, exist_ok=True)
    if src.resolve() == dst.resolve():
        raise ValueError("Use a separate staging directory")
    files = sorted(
        src / (name + level + ".glb")
        for name in ("cherry", "maple", "tree")
        for level in ("", ".lod1", ".lod2")
    )
    if hashlib.sha256(b"".join(f.read_bytes() for f in files)).hexdigest() != ORIGINAL:
        raise ValueError(
            "Expected the original nine Japanese models, after japan_leaf_lods.py"
        )
    for species in ["cherry", "maple", "tree"]:
        for ext in ["", ".lod1", ".lod2"]:
            f = src / (species + ext + ".glb")
            raw, p, cards, tris = read(f)
            old = p.copy()
            shape(p, cards, species)

            def face(x, tris=tris):
                a, b, c = x[tris].astype(float).transpose(1, 0, 2)
                return np.cross(b - a, c - a)

            old_n, new_n = face(old), face(p)
            changed = np.any(old != p, axis=1)
            subset = changed[tris].any(1)
            m, n = old_n[subset], new_n[subset]
            min_area = np.min(np.linalg.norm(n, axis=1) / np.linalg.norm(m, axis=1))
            anchor_error = np.max(abs((old[cards[:, :2]] - p[cards[:, :2]]).mean(1)))
            print(
                f.name,
                "triangles",
                len(tris),
                "sprays",
                len(cards),
                "adjusted",
                changed.sum() // 4,
                "min_area_ratio",
                round(float(min_area), 4),
                "root_error",
                float(anchor_error),
            )
            assert min_area > 0.30
            assert (np.sum(m * n, axis=1) > 0).all()
            assert (p.min(0) == old.min(0)).all() and (p.max(0) == old.max(0)).all()
            assert anchor_error < 1e-6
            # Restoring only leaf positions must restore every original byte.
            new = p[cards].copy()
            p[cards] = old[cards]
            assert raw == f.read_bytes()
            p[cards] = new
            if (dst / f.name).exists() and (dst / f.name).read_bytes() not in (
                raw,
                f.read_bytes(),
            ):
                raise ValueError("Unexpected staged asset: " + f.name)
            (dst / f.name).write_bytes(raw)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
