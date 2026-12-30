"""Reshape Frontier's recurring rock shoulders and the broad race skyline.

Usage: python3 frontier_rock_shoulders.py ORIGINAL_PROPS STAGING_PROPS
Requires NumPy. Use the original, unmodified GLB files from this pass.
Keeps the base ring, bounding box, index buffer and vertex order unchanged.
"""

import json
import struct
import sys
from hashlib import sha256
from pathlib import Path

import numpy as np

RINGS = ("frontier_ph/shelf", "frontier_bend/bend_cliff", "frontier_ph/escarpment")
FILES = [p + s + ".glb" for p in RINGS for s in (".lod1", ".lod1.lod1", ".lod2")] + [
    "desert_race_road/mesa_a.hd" + s + ".glb" for s in ("", ".lod1", ".lod2", ".lod")
]


def arrays(raw):
    n = struct.unpack_from("<I", raw, 12)[0]
    j = json.loads(raw[20 : 20 + n])

    def attr(i):
        a = j["accessors"][i]
        v = j["bufferViews"][a["bufferView"]]
        dt = np.dtype({5121: "u1", 5123: "<u2", 5126: "<f4"}[a["componentType"]])
        c = {"VEC3": 3, "VEC4": 4, "VEC2": 2, "SCALAR": 1}[a["type"]]
        return np.ndarray(
            (a["count"], c),
            dt,
            raw,
            28 + n + v.get("byteOffset", 0) + a.get("byteOffset", 0),
            strides=(v.get("byteStride", dt.itemsize * c), dt.itemsize),
        )

    pr = j["meshes"][0]["primitives"][0]
    return [
        attr(pr["attributes"][name])
        for name in ("POSITION", "NORMAL", "TEXCOORD_0", "COLOR_0")
    ] + [attr(pr["indices"]).reshape(-1, 3)]


def unit(v):
    return v / np.maximum(1e-12, np.linalg.norm(v, axis=-1, keepdims=True))


def face(p, t):
    x, y, z = p[t].transpose(1, 0, 2)
    return np.cross(y - x, z - x)


def field(p, t, w):
    tri = p[t]
    n = np.zeros_like(p)
    v = unit(face(p, t))
    for k in range(3):
        x, y = unit(tri[:, k - 1] - tri[:, k]), unit(tri[:, (k + 1) % 3] - tri[:, k])
        theta = np.arccos(np.clip((x * y).sum(1), -1, 1))
        np.add.at(n, t[:, k], v * theta[:, None])
    r = n[:-1].reshape(-1, w, 3)
    r[:-1, 0, :] = r[:-1, -1, :] = r[:-1, 0, :] + r[:-1, -1, :]
    return unit(n)


def smooth(x):
    x = x.clip(0, 1)
    return x * x * (3 - 2 * x)


# Local form of fr_sandstone_lods.relax_uv with a shorter relaxation pass.
def relax_uv(p, tex, faces, width, strips):
    """Unstretch steep faces without sliding the painted courses off the rock."""
    points = p[faces]
    ab, ac = points[:, 1] - points[:, 0], points[:, 2] - points[:, 0]
    tangent = unit(ab)
    bitangent = unit(np.cross(np.cross(ab, ac), ab))
    local = np.empty((len(faces), 2, 2))
    for k, axis in enumerate((tangent, bitangent)):
        local[:, 0, k] = np.sum(axis * ab, axis=1)
        local[:, 1, k] = np.sum(axis * ac, axis=1)
    # Gradients of the three corner weights in each triangle's local plane.
    grad = np.linalg.inv(local) @ np.array([[-1.0, 1.0, 0.0], [-1.0, 0.0, 1.0]])
    src = tex.astype(float)
    work = src.copy()
    corner_norm = np.sum(grad * grad, axis=1)
    wrap = np.arange(strips - 1) * width
    for _ in range(12):
        jac = grad @ work[faces]
        area = np.linalg.det(jac)
        # Conformal energy: (stretch + 1/stretch) / 2.
        energy = np.sum(jac * jac, axis=(1, 2)) / (2 * np.abs(area))
        cofactor = jac[:, ::-1, ::-1].copy()
        cofactor[:, 0, 1] *= -1
        cofactor[:, 1, 0] *= -1
        derivative = (
            jac - cofactor * (energy * np.sign(area))[:, None, None]
        ) / np.abs(area)[:, None, None]
        forces = grad.transpose(0, 2, 1) @ derivative
        weights = corner_norm * (energy / np.abs(area))[:, None]
        move = np.zeros_like(work)
        mass = np.zeros(len(work))
        for k in range(3):
            np.add.at(move, faces[:, k], forces[:, k])
            np.add.at(mass, faces[:, k], weights[:, k])
        for buf in (move, mass):
            buf[wrap] = buf[wrap + width - 1] = buf[wrap] + buf[wrap + width - 1]
        delta = -0.23 * move / mass[:, None] + 0.012 * (src - work)
        for _ in range(10):
            trial = work + delta
            if np.all(np.linalg.det(grad @ trial[faces]) * area > 0):
                work = trial
                break
            delta *= 0.5
    tex[:] = work


def shape(data, rel):
    raw = bytearray(data)
    p, n, u, c, t = arrays(raw)
    old = p.astype(float)
    w = int(t[0, 1])
    nr = (len(p) - 1) // w
    assert len(p) == nr * w + 1
    rows = old[:-1].reshape(nr, w, 3)
    assert np.array_equal(rows[:-1, 0], rows[:-1, -1])
    dup = np.where(np.all(rows[1:] == rows[:-1], axis=(1, 2)))[0]
    top = dup[-1]
    large = "mesa_a" in rel
    shelf = "shelf" in rel
    h = np.ptp(old[:, 1])
    lo = old.min(0)
    hi = old.max(0)
    theta = np.linspace(0, 2 * np.pi, w)
    theta[-1] = 0
    phase = 0.65 if large else -1.3 if shelf else 1.81 if "bend" in rel else -0.18
    # The lip recedes along vertical faults. The long, shallow side of the
    # mesa gets deeper runnels than the forward edge of the roadside ledges.
    profile = (
        np.sin(theta * 6 + phase)
        + 0.69 * np.sin(theta * 9 - 1.2 * phase)
        + 0.51 * np.sin(3 * theta + 2.8)
    )
    crack = smooth((profile + 0.25) / 2.12)
    x = np.cos(theta)
    if large:
        bite = (
            0.096 * smooth((-0.37 - x) / 0.25)
            + 0.132 * np.exp(-(((x - 0.03) / 0.22) ** 2))
            + 0.06 * np.exp(-(((x - 0.72) / 0.105) ** 2))
        )
    elif shelf:
        bite = 0.061 * np.exp(-(((x - 0.36) / 0.21) ** 2)) + 0.07 * np.exp(
            -(((x + 0.71) / 0.18) ** 2)
        )
    else:
        bite = 0.072 * np.exp(-(((x + 0.48) / 0.115) ** 2)) + 0.063 * np.exp(
            -(((x - 0.15) / 0.20) ** 2)
        )
        if "bend" in rel:
            bite = 0.068 * np.exp(-(((x + 0.35) / 0.14) ** 2)) + 0.054 * np.exp(
                -(((x - 0.68) / 0.19) ** 2)
            )
    tongue = np.clip(-profile, 0, 1.5)
    cut = old.copy()
    mass = cut[:-1].reshape(nr, w, 3)
    height = (rows[:, :, 1] - lo[1]) / h
    radial = unit(rows[:, :, [0, 2]] - rows[:, :-1, [0, 2]].mean(axis=1)[:, None, :])
    amount = (0.115 if large else 0.044 if shelf else 0.037) * h
    for i in range(1, nr - 1):
        tip = smooth((height[i] - 0.37) / 0.59)
        run = (0.18 * tongue - crack) * amount
        mass[i, :, 1] -= h * tip * (bite + crack * (0.055 if large else 0.028))
        if large:
            mass[i, :, 1] -= 2.0 * np.sin(np.pi * height[i])
            run *= 0.59
        elif shelf:
            run *= 0.37
        mass[i, :, 0] += radial[i, :, 0] * run
        mass[i, :, 2] += radial[i, :, 1] * run
    if large:
        cut[-1, 1] -= 2.35
    # Smooth the lip in the short direction. In the wide profile, retain
    # stronger undercuts. Avoid crossing the UV seam at the foot of the wall.
    if not shelf:
        for i in range(dup[0] + 2, top):
            avg = 0.5 * (rows[i - 1] + rows[i + 1])
            blend = (0.11 + 0.39 * smooth((abs(x) - 0.54) / 0.37)) * (
                0.25 if large else 1.0
            )
            mass[i, :, 0] += (avg[:, 0] - rows[i, :, 0]) * blend
            mass[i, :, 2] += (avg[:, 2] - rows[i, :, 2]) * blend
        for i in [top, top + 1]:
            blend = (0.16 + 0.24 * smooth((abs(x) - 0.54) / 0.37)) * (
                0.25 if large else 1.0
            )
            for k in (0, 2):
                mass[i, :, k] += blend * (rows[top - 1, :, k] - rows[i, :, k])
    # Lock the footprint and the original extent on all three axes.
    cut = np.clip(cut, lo, hi)
    cut[(old == lo) | (old == hi)] = old[(old == lo) | (old == hi)]
    oldface = face(old, t)
    mix = 0.45 if shelf else 0.52 if "bend" in rel else 0.61 if not large else 0.90
    while True:
        p[:] = old + (cut - old) * mix
        nf = face(p.astype(float), t)
        ratio = np.linalg.norm(nf, axis=1) / np.linalg.norm(oldface, axis=1)
        agree = (unit(nf) * unit(oldface)).sum(1)
        if ratio.min() > 0.46 and ratio.max() < 1.85 and agree.min() > 0.66:
            break
        mix *= 0.85
        assert mix > 0.05
    # Reconstruct split cap normals from angles, with partial continuity
    # across the hard lip. The old wrap seam stays welded.
    normals = field(p.astype(float), t, w)
    normal_rings = normals[:-1].reshape(nr, w, 3)
    for a in dup:
        v = normal_rings[a : a + 2]
        v[:] = unit(0.84 * v + 0.16 * v[::-1])
    n[:] = unit(0.32 * n + 0.68 * normals)
    # Restrained cavity pigment follows the same cuts at all distances.
    shade = np.ones((nr, w))
    shade[1:-1] = 1 + (0.055 * tongue - 0.10 * crack - 0.35 * bite)[None, :]
    for d in dup:
        shade[d : d + 2] *= 0.935 if d != top else 1.0
    if shelf and nr == 11:
        shade[3] *= 0.92
        shade[5] *= 0.93
    if large:
        if nr > 8:
            shade[6] *= 0.90
        # Smaller rock grain on the apron. Its circumferential coordinate
        # must still make an integer number of turns around the UV seam.
        u[: (dup[0] + 1) * w] *= 2
    if shelf:
        u[: (top + 1) * w] *= 1.4
        u[(top + 1) * w : (nr - 1) * w] *= 1.4
        u[-1] *= 1.4
    if not shelf:
        sl = slice((dup[0] + 1) * w, (top + 1) * w)
        u[sl, 1] -= (p[sl, 1] - old[sl, 1]) * (
            0.022 if large else 0.114 if "bend" in rel else 0.078
        )
    start = 0
    for row in dup:
        stop = (row + 1) * w
        wall = t[(t.min(1) >= start) & (t.max(1) < stop)]
        relax_uv(
            p[start:stop].astype(float),
            u[start:stop],
            wall.astype(int) - start,
            w,
            (stop - start) // w + 1,
        )
        start = stop
    c[:-1, :3] = np.rint(c[:-1, :3] * shade.reshape(-1, 1)).clip(0, 255)
    post = (unit(nf) * n[t].mean(1)).sum(1)
    print(
        rel,
        len(t),
        "mix",
        round(mix, 2),
        "face",
        round(post.min(), 3),
        "area",
        round(ratio.min(), 3),
        round(ratio.max(), 3),
        "max",
        round(np.max(np.linalg.norm(p - old, axis=1)), 3),
    )
    assert (
        (post > 0).all()
        and np.array_equal(old.min(0), p.min(0))
        and np.array_equal(old.max(0), p.max(0))
    )
    _, source_idx, source_inv = np.unique(
        old, axis=0, return_index=True, return_inverse=True
    )
    assert np.array_equal(p[source_idx][source_inv.ravel()], p) and len(
        np.unique(p, axis=0)
    ) == len(source_idx)
    p0, _, u0, c0, t0 = arrays(data)
    assert np.array_equal(t, t0) and np.array_equal(c[:, 3], c0[:, 3])
    assert np.array_equal(p[:w], p0[:w]) and np.allclose(
        np.linalg.norm(n, axis=1), 1, atol=1e-5
    )

    def det(uv):
        a, b, c = uv[t].astype(float).transpose(1, 0, 2)
        return np.linalg.det(np.stack((b - a, c - a), axis=1))

    assert np.all(det(u) * det(u0) > 0)
    rows_uv = u[:-1].reshape(nr, w, 2)
    delta = rows_uv[:-1, 0] - rows_uv[:-1, -1]
    assert np.allclose(delta, np.rint(delta), atol=2e-6, rtol=0)
    assert len(data) == len(raw)
    return raw


def main(src, dst):
    if src.resolve() == dst.resolve():
        raise ValueError("Select a separate staging directory.")
    key = sha256(b"".join((src / x).read_bytes() for x in FILES)).hexdigest()
    if key != "793e8773255c385986e2d591b277147e9ba5ef4a9850ce6cc59945ebde14f727":
        raise ValueError("Expected the original 13 Frontier rock meshes.")
    outputs = {}
    for rel in FILES:
        data = (src / rel).read_bytes()
        out = shape(data, rel)
        dest = dst / rel
        if dest.exists() and dest.read_bytes() != out:
            raise ValueError(f"Refusing to replace modified output {dest}")
        outputs[dest] = out
    for dest, data in outputs.items():
        dest.parent.mkdir(exist_ok=True, parents=True)
        dest.write_bytes(data)


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
