"""Shape the Frontier buttes, sandstone blocks, scrub and weathered yard timber.

Input is the saved polish-20261230/frontier-shale/ desktop kit. Bake to a
separate staging directory. No UV, image, index, AO, or alpha changes.
"""
import argparse
import hashlib
from pathlib import Path

import numpy as np

from alpine_frontier_relief import decode

MODELS = ("bench", "fence", "mesa_0", "mesa_1", "mesa_2", "pillar", "rock_0", "rock_1",
          "rock_2", "rock_3", "rock_4", "sage", "tumbleweed")
SIGNATURE = "45d961a0153e529dc0f516bb1a9709a51d015776cb698b460e63bf0f96b0116a"


def smooth(t):
    x = np.clip(t, 0, 1)
    return x * x * (3 - 2 * x)


def landform(name, u):
    x, y, z = u.T
    t = y + 0.5
    phase = MODELS.index(name) * 2.39996323
    mesa = name.startswith("mesa")
    spire = name in ("pillar", "rock_3")
    # Recess narrow weathering channels down through successive beds. The
    # erosion is strongest on the exposed cliff, weaker on the talus below.
    a = 0.84 * x - 0.54 * z + 0.055 * y
    b = 0.54 * x + 0.84 * z - 0.043 * y
    rift = np.exp(-((a + 0.19 - 0.04 * np.sin(5 * b + phase)) / 0.061) ** 2)
    rift += 0.82 * np.exp(-((b - 0.13 + 0.075 * np.sin(4 * a + phase)) / 0.049) ** 2)
    rift += 0.55 * np.exp(-((a - 0.23 + 0.035 * np.cos(7 * b + phase)) / 0.052) ** 2)
    exposure = smooth(t * 3.4) * (0.83 + 0.17 * np.cos(8 * t + phase))
    shelf = np.tanh(28 * (y - 0.15 * x + 0.11 * z - 0.083 * np.sin(phase)))
    if mesa or spire:
        # Offset the cap along a tilted fracture, relieving the cylindrical
        # outline of the original loft without moving the base.
        radial = -0.125 * rift * exposure + 0.023 * shelf
        dx = radial * x + 0.034 * shelf * t
        dz = radial * z - 0.022 * shelf * t
        dy = 0.018 * np.sin(9 * a + phase) * t + 0.018 * b
        if mesa:
            # Collapse one shoulder of the upper beds along a fault plane.
            ledge = smooth((t - 0.42) * 2.1) * smooth((a * np.cos(phase) + b * np.sin(phase) + 0.15) * 4)
            dy -= 0.057 * ledge
            dx -= 0.019 * ledge
    else:
        # Cut a slanted plane across the shoulder of each rounded boulder.
        c, s = np.cos(phase), np.sin(phase)
        cut = smooth((0.72 * (c * x + s * z) + 0.69 * y - 0.16) / 0.32)
        radial = -0.098 * rift * exposure + 0.055 * shelf
        dx = radial * x - 0.080 * c * cut + 0.019 * shelf
        dz = radial * z - 0.080 * s * cut
        dy = -0.046 * cut + 0.023 * a * np.sin(phase)
    return np.stack((dx, dy, dz), axis=1)


def movement(name, u):
    x, y, z = u.T
    t = y + 0.5
    if name == "sage":
        # Bow outward under the weight of the seed clusters. Adjacent fans
        # have different lean, but leaf cards and twigs use the same field.
        dx = t * (0.126 * x + 0.084 * np.sin(6.2 * z + 0.6))
        dz = t * (0.083 * z - 0.079 * np.sin(5.8 * x))
        dy = t * (0.055 * np.sin(9 * x - 5 * z) - 0.37 * (x * x + z * z))
    elif name == "tumbleweed":
        dx = 0.062 * np.sin(5.8 * y + 2.2 * z) * t
        dz = 0.045 * np.sin(6.3 * x + 1.2) * np.cos(4.4 * y)
        dy = 0.071 * np.sin(4.2 * z - 4.8 * x) * t
    elif name == "fence":
        dx = 0.013 * np.sin(9.1 * x + 0.5) * t
        dy = 0.017 * np.sin(6.4 * x + 1.7) * t
        dz = 0.082 * np.sin(7 * x + 2.1) * t
    elif name == "bench":
        dx = 0.004 * np.sin(7.2 * x) * t
        dy = -0.008 * (1 + np.cos(6.28 * x)) * (1 - t)
        dz = 0.015 * np.sin(7.8 * x + 1.4) * t
    else:
        return landform(name, u)
    return np.stack((dx, dy, dz), axis=1)


def finish(name, u, n, rgb):
    x, y, z = u.T
    t = y + 0.5
    if name in ("sage", "tumbleweed"):
        # The HD atlas has all the tip colour. LOD exports lost the leaf
        # gradient, leaving the inner canopy much too bright at a distance.
        outer = smooth(t * 0.94 + (x * x + z * z) * 2.0)
        gain = (0.76 + 0.29 * outer) * (1 + 0.045 * np.sin(10 * x - 7 * z))
        tone = [0.99, 1.019, 1.035] if name == "sage" else [1.022, 0.976, 0.905]
    elif name in ("bench", "fence"):
        # Moisture stains around buried post ends and below the seat.
        gain = 1 - 0.24 * smooth((0.38 - t + 0.034 * np.sin(x * 19)) * 5.5)
        gain *= 0.973 + 0.027 * np.sin(12.6 * x + 3.1 * y)
        tone = [1.0, 0.984, 0.969]
    else:
        # Cold mineral deposits in undercuts, worn pale shoulders and
        # irregular runoff. Keep the baked AO channel and material untouched.
        seed = MODELS.index(name) * 2.39996323
        cut = smooth(-n[:, 1] * 1.75)
        runoff = np.sin(16 * x - 11 * z + 1.3 * y + seed)
        runoff *= np.sin(7.3 * x + 8.7 * z + 1.15 * y)
        gain = 0.952 + 0.058 * runoff - 0.147 * cut + 0.059 * smooth(n[:, 1] * 1.5)
        gain *= 1 - 0.105 * smooth((0.24 - t) * 4)
        tone = [0.948, 0.995, 1.023]
    rgb[:] = np.clip(np.rint(rgb * gain[:, None] * tone), 0, 255)


def shape(name, position, normal, colour, tri, strength):
    p, n = position.astype("f8"), normal.astype("f8")
    extent = np.ptp(p, axis=0)
    centre = (p.min(0) + p.max(0)) * 0.5

    def map_points(q):
        u = (q - centre) / extent
        # The envelope fixes the six original limits, without clipping or
        # moving the support plane of even the most reduced mesh.
        lock = 1 - (2 * u) ** 4
        return q + strength * movement(name, u) * extent * lock

    q = map_points(p).astype("f4")
    assert np.array_equal(q.min(0), p.min(0)) and np.array_equal(q.max(0), p.max(0))
    a, b, c = tri.T

    def area(v):
        return np.cross(v[b] - v[a], v[c] - v[a])

    old = area(p)
    new = area(q.astype("f8"))
    old_size = np.linalg.norm(old, axis=1)
    new_size = np.linalg.norm(new, axis=1)
    keep = old_size > 1e-11
    agreement = np.sum(old * new, axis=1)[keep] / np.maximum(old_size[keep] * new_size[keep], 1e-18)
    if agreement.min() < 0.48 or np.min(new_size[keep] / old_size[keep]) < 0.36:
        return False
    jac = np.stack([(map_points(p + e) - map_points(p - e)) / (2 * step)
                    for e, step in zip(np.diag(extent * 1e-5), extent * 1e-5)], axis=1)
    if np.min(np.linalg.det(jac)) < 0.3:
        return False
    transformed = np.linalg.solve(jac, n[..., None])[..., 0]
    transformed /= np.linalg.norm(transformed, axis=1, keepdims=True)
    if not np.all(np.isfinite(transformed)):
        raise ValueError("Non-finite normal")
    # A smooth differential can turn the shading normal away from a
    # long, thin triangle. Constrain only newly back-facing corners without
    # changing vertex ownership or flattening the rest of the mesh.
    old_dir = old / np.maximum(old_size[:, None], 1e-14)
    new_dir = new / np.maximum(new_size[:, None], 1e-14)
    previous = np.sum(old_dir * n[tri].mean(axis=1), axis=1)
    for _ in range(12):
        current = np.sum(new_dir * transformed[tri].mean(axis=1), axis=1)
        bad = (previous > 0.0) & (current < 0.005) & keep
        if not bad.any():
            break
        delta = new_dir[bad] * (0.014 - current[bad, None])
        np.add.at(transformed, tri[bad], delta[:, None, :])
        transformed /= np.linalg.norm(transformed, axis=1, keepdims=True)
    else:
        return False
    position[:] = q
    normal[:] = transformed
    finish(name, (p - centre) / extent, transformed, colour[:, :3])
    return True


def bake(name, raw, strength):
    doc, data = decode(raw)
    result = bytearray(raw)

    def view(index):
        ac = doc["accessors"][index]
        bv = doc["bufferViews"][ac["bufferView"]]
        width = {"VEC3": 3, "SCALAR": 1, "VEC4": 4}[ac["type"]]
        offset = len(raw) - len(data) + bv.get("byteOffset", 0) + ac.get("byteOffset", 0)
        dtype = np.dtype({5126: "<f4", 5123: "<u2", 5125: "<u4", 5121: "u1"}[ac["componentType"]])
        assert bv.get("byteStride", width * dtype.itemsize) == width * dtype.itemsize
        return np.ndarray((ac["count"], width), dtype, result, offset)

    for mesh in doc["meshes"]:
        for pr in mesh["primitives"]:
            a = pr["attributes"]
            ok = shape(name, view(a["POSITION"]), view(a["NORMAL"]), view(a["COLOR_0"]),
                       view(pr["indices"]).reshape(-1, 3), strength)
            if not ok:
                return None
    return bytes(result)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("source", type=Path)
    ap.add_argument("output", type=Path)
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    if args.source.resolve() == args.output.resolve():
        ap.error("Use a separate output root")
    models = {name: sorted(f for f in args.source.glob(name + ".hd*.glb") if "impostor" not in f.name)
              for name in MODELS}
    h = hashlib.sha256()
    for files in models.values():
        for p in files:
            h.update(p.read_bytes())
    if h.hexdigest() != SIGNATURE:
        raise ValueError("Different Frontier export")
    for name, files in models.items():
        # Use a common deformation across every LOD. Reduce the movement
        # for the whole model if a sliver would collapse in any mesh.
        for scale in (1.0, 0.8, 0.6, 0.4, 0.25, 0.125, 0.0625, 0.0):
            baked = [bake(name, f.read_bytes(), scale) for f in files]
            if all(baked):
                break
        else:
            raise ValueError("Invalid surface " + name)
        print(name, scale)
        for f, data in zip(files, baked):
            out = args.output / f.name
            if args.check:
                assert out.read_bytes() == data, f
            else:
                if out.exists() and out.read_bytes() not in (f.read_bytes(), data):
                    raise ValueError("Edited output " + f.name)
                out.parent.mkdir(exist_ok=True, parents=True)
                out.write_bytes(data)


if __name__ == "__main__":
    main()
