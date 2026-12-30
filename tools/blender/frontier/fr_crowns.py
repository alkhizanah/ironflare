import argparse
import json
import os
import struct
import sys
from pathlib import Path

import numpy as np
from numpy import abs, clip, cos, pi, sin

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "meshlod"))
os.environ.setdefault("MESHOPT_LIB", str(Path.home() / ".cache/battle/libmeshopt.so"))
import meshlod as ml


def radius(tris, y, theta):
    keep = (tris[:, :, 1].min(1) < y) & (tris[:, :, 1].max(1) >= y)
    tris = tris[keep]
    nxt = np.roll(tris, 1, axis=1)
    has = (tris[:, :, 1] < y) ^ (nxt[:, :, 1] < y)
    a, b = tris[has].astype(float), nxt[has].astype(float)
    p = a + (b - a) * ((y - a[:, 1]) / (b[:, 1] - a[:, 1]))[:, None]
    A, B = p.reshape(-1, 2, 3).transpose(1, 0, 2)
    dx, dz = (B - A)[:, 0], (B - A)[:, 2]
    tx, tz = np.cos(theta)[:, None], np.sin(theta)[:, None]
    den = tx * dz - tz * dx
    den[abs(den) < 1e-10] = 1e-10
    u = (A[:, 0] * tz - A[:, 2] * tx) / den
    r = (A[:, 0] * dz - A[:, 2] * dx) / den
    r[(u < -0.0001) | (u > 1.0001) | (r < 0)] = 0
    return r.max(1)


def unit(p):
    return p / np.maximum(1e-13, np.linalg.norm(p, axis=-1, keepdims=True))


def normals(p, f):
    a, b, c = p[f].transpose(1, 0, 2)
    face_normals = np.cross(b - a, c - a)
    assert np.linalg.norm(face_normals, axis=1).min() > 1.0e-8
    n = np.zeros_like(p)
    for i in range(3):
        np.add.at(n, f[:, i], face_normals / np.sqrt(np.linalg.norm(face_normals, axis=1, keepdims=True)))
    return unit(n), unit(face_normals)


def box(p, q):
    return np.ascontiguousarray(
        (p - p.min(0)) / np.ptp(p, axis=0) * np.ptp(q.astype(float), axis=0) + q.min(0), np.float32
    )


def smooth(x):
    t = clip(x, 0, 1)
    return t * t * (3 - 2 * t)


def rock(kind, q, triangles):
    spire = kind == 3
    profile = {
        1: [
            (0, 1),
            (0.15, 0.985),
            (0.24, 0.93),
            (0.34, 0.845),
            (0.4, 0.81),
            (0.44, 0.78),
            (0.46, 0.79),
            (0.52, 0.71),
            (0.57, 0.708),
            (0.60, 0.69),
            (0.616, 0.707),
            (0.628, 0.732),
            (0.68, 0.723),
            (0.703, 0.685),
            (0.72, 0.652),
            (0.768, 0.651),
            (0.785, 0.679),
            (0.805, 0.691),
            (0.824, 0.681),
            (0.835, 0.643),
            (0.861, 0.638),
            (0.874, 0.69),
            (0.89, 0.708),
            (0.93, 0.703),
            (0.946, 0.67),
            (0.953, 0.661),
            (0.961, 0.663),
            (0.978, 0.617),
            (0.99, 0.506),
            (0.997, 0.35),
            (1, 0.11),
        ],
        2: [
            (0, 0.99),
            (0.17, 1),
            (0.31, 0.88),
            (0.42, 0.77),
            (0.465, 0.756),
            (0.49, 0.706),
            (0.56, 0.696),
            (0.59, 0.724),
            (0.615, 0.736),
            (0.633, 0.70),
            (0.654, 0.685),
            (0.67, 0.663),
            (0.70, 0.627),
            (0.758, 0.615),
            (0.78, 0.629),
            (0.792, 0.674),
            (0.822, 0.68),
            (0.845, 0.656),
            (0.858, 0.615),
            (0.881, 0.609),
            (0.894, 0.634),
            (0.914, 0.64),
            (0.94, 0.622),
            (0.952, 0.598),
            (0.96, 0.607),
            (0.977, 0.56),
            (0.989, 0.48),
            (0.996, 0.339),
            (1, 0.12),
        ],
        3: [
            (0, 1),
            (0.133, 0.984),
            (0.201, 0.89),
            (0.246, 0.9),
            (0.285, 0.862),
            (0.328, 0.858),
            (0.36, 0.817),
            (0.436, 0.801),
            (0.48, 0.805),
            (0.51, 0.76),
            (0.561, 0.77),
            (0.602, 0.73),
            (0.665, 0.737),
            (0.682, 0.68),
            (0.697, 0.687),
            (0.735, 0.68),
            (0.766, 0.645),
            (0.79, 0.68),
            (0.817, 0.663),
            (0.841, 0.589),
            (0.855, 0.606),
            (0.89, 0.59),
            (0.919, 0.564),
            (0.93, 0.50),
            (0.943, 0.526),
            (0.974, 0.465),
            (0.988, 0.345),
            (1, 0.18),
        ],
    }[kind]
    shape = np.array(profile)
    n = 180 if spire else 208
    heights = np.unique(np.r_[shape[:, 0], np.linspace(0.01, 0.49, 24), np.linspace(0.495, 0.999, 97)])
    heights = heights[np.r_[True, np.diff(heights) > 0.0013]]
    h, t = np.meshgrid(heights, np.arange(n) * 2 * pi / n, indexing="ij")
    seed = kind * 5.79
    radius_scale = np.interp(h, *shape.T)
    tip = smooth((h - 0.965) / 0.044)
    exposed = smooth((h - 0.06) / 0.30)
    t = t + 0.006 * sin(17 * t + 4 * h + seed) + 0.003 * sin(53 * t - 12 * h + 2 * seed)
    phi = t + 0.034 * sin(3 * t + 5 * h + seed) + 0.012 * sin(5 * t - 12 * h + 0.4 * seed)
    c, s = cos(phi), sin(phi)
    m = [0, 3.35, 3.08, 2.32][kind]
    g = (abs(c) ** m + abs(s) ** m) ** (-1 / m)
    u, v = c * g, s * g
    arc = (
        1.0
        + 0.032 * sin(3 * t + seed + 2 * h)
        + 0.038 * sin(5 * t + seed * 0.4 - 2 * h)
        + 0.018 * cos(8 * t + seed * 2.1 + h)
    )
    if spire:
        arc += 0.031 * sin(4 * t + 6 * h) + 0.019 * cos(9 * t - 16 * h)
    rng = np.random.default_rng(498 + kind)
    cut = np.zeros_like(t)
    joints = 15 if spire else 23
    for a in range(joints):
        angle = (a + rng.uniform(0.1, 0.88)) * 2 * pi / joints
        center = rng.uniform(0.38, 1.1)
        width = rng.uniform(0.05, 0.46)
        w = rng.uniform(0.029, 0.092)
        span = rng.uniform(0.03, 0.13)
        pivot = angle + rng.uniform(-0.42, 0.42) * (h - center) + 0.013 * sin(45 * h + angle * 3)
        dist = abs(2 * sin((t - pivot) * 0.5)) / w
        occ = smooth(1.44 - abs(h - center) / width)
        cut += occ * span * (clip(1 - dist, 0, 1) + 0.24 * clip(1 - 0.44 * dist, 0, 1))
    seams = {
        1: [0.345, 0.441, 0.531, 0.591, 0.645, 0.699, 0.765, 0.831, 0.865, 0.917, 0.951, 0.979],
        2: [0.35, 0.449, 0.515, 0.573, 0.622, 0.693, 0.728, 0.781, 0.833, 0.866, 0.895, 0.945, 0.975],
        3: [0.228, 0.319, 0.392, 0.482, 0.552, 0.677, 0.761, 0.843, 0.927, 0.964],
    }[kind]
    joint = np.zeros_like(t)
    for i, k in enumerate(seams):
        d = (h - k + 0.0025 * sin(7 * t + i + seed) + 0.0028 * sin(3 * t + seed)) / 0.006
        joint += clip(1.22 - abs(d), 0, 1) * (
            0.022 + 0.014 * sin(3 * t + 2.8 * i + seed) + 0.012 * cos(8 * t + seed + 4 * i)
        )
    grain = (
        0.011 * sin(12 * t - 15 * h + seed)
        + 0.007 * sin(27 * t + 12 * h + seed)
        + 0.006 * cos(14 * t + 88 * h + seed) * sin(5 * t - 33 * h)
    )
    chip = 0.004 * sin(51 * t - 43 * h + seed) * cos(57 * h + 22 * t) + 0.003 * sin(62 * t + 262 * h + seed)
    chunks = 0.011 * np.tanh(
        2.8 * (sin(13 * t + seed + 4.5 * h) + 0.32 * sin(19 * t - 24 * h + seed) + 0.3 * cos(83 * h - 3 * t))
    )
    if spire:
        grain *= 1.25
        grain += (
            0.022 * sin(5 * t + 63 * h + seed) * sin(9 * t - 35 * h)
            + 0.018 * cos(2 * t - 99 * h + seed) * sin(6 * t + 17 * h)
            + 0.014 * cos(19 * t + 63 * h) * cos(3 * t - 73 * h + seed)
        )
        chip *= 1.95
        chunks *= 0.95
        cut *= 0.67
        joint *= 1.85
    radius_scale = radius_scale * (arc + grain + chip + chunks - cut - joint)
    slope = [0, -0.034, 0.021, 0.021][kind]
    layer = exposed * (
        slope * u
        + 0.008 * sin(2 * t + seed)
        + 0.004 * sin(5 * t + seed - 3 * h)
        + 0.002 * sin(12 * t + seed + 8 * h)
        + 0.0015 * cos(25 * t + seed + 7 * h)
    )
    if spire:
        layer += exposed * (0.019 * sin(2 * t + 6 * h) + 0.01 * sin(5 * t + 3 * h) + 0.006 * sin(11 * t + 3 * h))
    layer *= 1 - (0.54 if spire else 0.58) * tip
    if spire:
        layer *= 0.65 * (1 - 0.84 * smooth((h - 0.78) / 0.21))
    y = h + layer
    assert np.diff(y, axis=0).min() > 0
    x = u * radius_scale + exposed * (0.062 * sin(h * 3 + seed) + (0.08 if spire else 0.043) * h)
    z = v * radius_scale + exposed * (0.042 * cos(5 * h + seed) + (0.066 if spire else 0.033) * h)
    grid = np.stack([x, y, z], -1)
    p = np.vstack([grid.reshape(-1, 3), grid[0].mean(0), grid[-1].mean(0)])
    p[-1, 1] = np.mean(y[-1]) + 0.001
    p[-2, 1] -= 0.005
    p = box(p, q)
    plane = np.linspace(-1.17 if spire else -4.99, 5.1 if spire else 18.7, 65)
    rays = np.arange(480) * 2 * np.pi / 480
    limits = np.stack([radius(triangles, Y, rays) for Y in plane], axis=0)
    assert limits.min() > 0
    sel = p[:, 1] < plane[-1]
    lower = p[sel]
    angle = (np.arctan2(lower[:, 2], lower[:, 0]) / (2 * np.pi) * len(rays)) % len(rays)
    height = np.clip((lower[:, 1] - plane[0]) / (plane[-1] - plane[0]) * (len(plane) - 1), 0, len(plane) - 1.001)
    lo = height.astype(int)
    left = angle.astype(int) % len(rays)
    right = (left + 1) % len(rays)
    u = angle - np.floor(angle)
    v = height - lo
    outline = (1 - u) * ((1 - v) * limits[lo, left] + v * limits[lo + 1, left]) + u * (
        (1 - v) * limits[lo, right] + v * limits[lo + 1, right]
    )
    r = np.linalg.norm(lower[:, ::2], axis=1)
    relief = np.r_[(grain + chip + chunks * 0.59 - cut * 0.49 - joint * 0.69).ravel(), 0.0, 0.0]
    outline *= 1 + relief[sel] * (0.95 if spire else 0.52)
    weight = (1 - smooth((lower[:, 1] - (2.1 if spire else 10.75)) / (2.95 if spire else 7.75))) * (
        0.80 if spire else 0.937
    )
    weight[(r < 0.5) | (np.flatnonzero(sel) >= len(p) - 2)] = 0
    lower[:, ::2] *= (1 + weight * (outline / np.maximum(0.1, r) - 1))[:, None]
    p[sel] = lower
    p = box(p, q)

    a = np.arange((len(h) - 1) * n)
    b = a + 1 - n * (a % n == n - 1)
    alternate = np.linalg.norm(p[a + n] - p[b], axis=-1) < np.linalg.norm(p[b + n] - p[a], axis=-1)
    f = np.where(
        alternate[:, None],
        np.stack([a, a + n, b, b, a + n, b + n], 1),
        np.stack([a, a + n, b + n, a, b + n, b], 1),
    ).reshape(-1, 3)
    bot = np.arange(n)
    top = bot + (len(h) - 1) * n
    f = np.vstack(
        [
            f,
            np.stack([bot, (bot + 1) % n, np.full(n, len(p) - 2)], 1),
            np.stack([top, np.full(n, len(p) - 1), np.roll(top, -1)], 1),
        ]
    ).astype("I")
    surface_normals, _ = normals(p, f)
    ao = np.zeros_like(t)
    surface = p[:-2].reshape(grid.shape)
    vertex_normals = surface_normals[:-2].reshape(grid.shape)
    for i, j in [(1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)]:
        shade = np.zeros_like(t)
        for step in [1, 2, 4, 7]:
            vec = np.roll(surface, (step * i, step * j), axis=(0, 1)) - surface
            lt = np.linalg.norm(vec, axis=-1)
            reach = clip(1 - lt / (1.7 if not spire else 0.61), 0, 1)
            angle = (vec * vertex_normals).sum(axis=2) / np.maximum(0.0001, lt)
            shade = np.maximum(shade, clip(angle, 0, 1) * reach)
        ao += shade * 0.125
    ao = clip(1 - 1.9 * ao - 1.2 * cut - 1.7 * joint, 0, 1)
    tone = (
        0.967
        + 0.021 * sin(24 * h + seed + sin(t * 4) * 0.32)
        + 0.011 * cos(95 * h + seed)
        + 0.015 * sin(17 * t + seed + 5 * h)
    )
    tone *= 1 - 0.43 * (1 - ao)
    tone = np.r_[tone.ravel(), 0.8, 0.95]
    ao = np.r_[ao.ravel(), 0.7, 1.0]
    return p, f, surface_normals, ao, tone


def project(kind, used, idx, norm, face_normals, p):
    u0, v0, du, dv, r = {
        1: (0.17, 0.76, 0.0071, 0.0109, 0.5),
        2: (0.374, 0.66, 0.0099, 0.0074, 0.23),
        3: (0.75, 0.75, 0.066, 0.0446, 0.44),
    }[kind]
    nx, ny, nz = face_normals.T
    side = abs(nz - r * nx)
    edge = abs(nx + r * nz)
    vertical = abs(ny)
    plane = np.where(side > (0.30 if kind == 1 else 0.32), 0, np.where(edge > vertical, 1, 2))
    keys = idx + plane[:, None] * len(used)
    rows, remap = np.unique(keys.ravel(), return_inverse=True)
    source = rows % len(used)
    axis = rows // len(used)
    points = used[source]
    x, y, z = p[points].T
    center = [0, 11, 12.5, 3.5][kind]
    u = np.where(axis == 1, z - r * x, x + r * z)
    v = np.where(axis == 2, z - r * x, y - center)
    uv = np.stack([u0 + u * du, v0 - v * dv], axis=1).astype("f")
    assert uv.min() >= 0 and uv.max() <= 1
    return points, remap.reshape(-1, 3), norm[source], uv


def save(target, d, blob, arrays):
    packed = bytearray()
    for i, bv in enumerate(d["bufferViews"]):
        if i < 5:
            data = arrays[i].tobytes()
            a = d["accessors"][i]
            a["count"] = len(arrays[i])
            for key, op in [("min", np.min), ("max", np.max)]:
                if key in a:
                    a[key] = op(arrays[i], axis=0).tolist()
        else:
            data = blob[bv["byteOffset"] : bv["byteOffset"] + bv["byteLength"]]
        bv["byteOffset"] = len(packed)
        bv["byteLength"] = len(data)
        packed += data
        packed += b"\0" * (-len(packed) % 4)
    d["buffers"][0]["byteLength"] = len(packed)
    js = json.dumps(d, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    target.write_bytes(
        struct.pack("<4sIII4s", b"glTF", 2, 28 + len(js) + len(packed), len(js), b"JSON")
        + js
        + struct.pack("<I4s", len(packed), b"BIN\0")
        + packed
    )


def generate(kind, root, dest, source):
    name = "mesa_" + ("spire" if kind == 3 else str(kind)) + ".hd"
    q = source[f"points{kind}"]
    triangles = q[source[f"tris{kind}"]]
    p, f, surface_normals, ao, tone = rock(kind, q, triangles)
    lock = np.zeros(len(p), np.uint8)
    lock[np.r_[p.argmin(0), p.argmax(0)]] = 1
    lock[-2:] = 1
    ml.COLOR_WEIGHT = 0.001 if kind != 3 else 0.0005
    for level, tris in zip(
        ["", ".lod1", ".lod2", ".lod"], [17960, 6480, 2230, 530] if kind != 3 else [17500, 6960, 2080, 438]
    ):
        path = root / (name + level + ".glb")
        doc, buf = ml.read_glb(path)
        assert len(doc["accessors"]) == 5
        assert [a["bufferView"] for a in doc["accessors"]] == list(range(5))
        assert [a["componentType"] for a in doc["accessors"]] == [5126, 5126, 5126, 5121, 5123]
        assert doc["meshes"][0]["primitives"][0]["attributes"] == {
            "POSITION": 0,
            "NORMAL": 1,
            "TEXCOORD_0": 2,
            "COLOR_0": 3,
        }
        protect = lock.copy()
        for attempt in range(10):
            result, err = ml.simplify(p, surface_normals, f.ravel(), tris * 3, 1000, lock=protect, prune=False)
            reduced = result.reshape(-1, 3)
            edges = np.stack([result, np.roll(reduced, 1, axis=1).ravel()], 1)
            unique, counts = np.unique(np.sort(edges, axis=1), axis=0, return_counts=True)
            if np.all(counts == 2) and len(np.unique(result)) - len(unique) + len(reduced) == 2:
                break
            problem = unique[counts != 2].ravel()
            neighbours = np.isin(f, problem).any(axis=1)
            protect[f[neighbours]] = 1
        else:
            raise RuntimeError(f"Open or pinched mesh in {path.name}")
        used, remap = np.unique(result, return_inverse=True)
        pos = p[used]
        idx = remap.reshape(-1, 3)
        if level in ("", ".lod2") or (kind == 2 and level == ".lod1"):
            adjacent = np.column_stack((idx.ravel(), np.roll(idx, 1, axis=1).ravel()))
            adjacency = np.zeros_like(pos)
            np.add.at(adjacency, adjacent[:, 0], pos[adjacent[:, 1]])
            weights = np.bincount(adjacent[:, 0], minlength=len(pos))
            average = adjacency / np.maximum(weights[:, None], 1)
            allowed = (pos[:, 1] > q[:, 1].min() + 0.3) & (weights < 16)
            strength = 0.145 if level == ".lod1" else 0.245
            pos[allowed] += strength * (average[allowed] - pos[allowed])
            pos = box(pos, q)
        vertex_normals, face_normals = normals(pos, idx)
        norm = unit(0.78 * vertex_normals + 0.22 * surface_normals[used])
        alignment = (norm[idx] * face_normals[:, None, :]).sum(axis=2)
        corners = np.flatnonzero(alignment.ravel() < 0.10)
        old = idx.ravel()[corners]
        idx.ravel()[corners] = np.arange(len(corners)) + len(pos)
        norm = np.vstack([norm, unit(face_normals[corners // 3] * 0.55 + 0.45 * norm[old])])
        surface = p.copy()
        surface[used] = pos
        used = np.r_[used, used[old]]
        used, idx, norm, uv = project(kind, used, idx, norm, face_normals, surface)
        pos = surface[used]
        assert len(pos) < 65535 and np.array_equal(pos.min(0), q.min(0)) and np.array_equal(pos.max(0), q.max(0))
        rgb = np.full((len(pos), 4), 255, np.uint8)
        rgb[:, :3] = np.round(clip(tone[used, None] * 255, 0, 255))
        arrays = [pos, norm.astype("f"), uv, rgb, idx.reshape(-1, 1).astype("H")]
        target = dest / path.name
        save(target, doc, buf, arrays)
        visibility = ao[used]
        if kind != 3:
            target.with_suffix(".ao").write_bytes(
                b"\x02"
                + (
                    (np.round(visibility * 15).astype("B") << 4) | np.round((1 - visibility) * 10).astype("B")
                ).tobytes()
            )
        print(target.name, len(idx), len(pos), "error", round(err, 4), "bytes", target.stat().st_size, flush=True)


def main():
    parser = argparse.ArgumentParser(
        description="Rebuild the desktop Frontier mesa and spire GLBs using the existing embedded textures and the archived lower contours. Set MESHOPT_LIB to the repo meshoptimizer library."
    )
    parser.add_argument("source", type=Path, help="Frontier GLB directory")
    parser.add_argument("output", type=Path, help="Empty output directory for the HD overlay")
    args = parser.parse_args()
    if args.source.resolve() == args.output.resolve() or (args.output.exists() and any(args.output.iterdir())):
        parser.error("Use a separate empty output directory")
    args.output.mkdir(exist_ok=True, parents=True)
    with np.load(HERE / "fr_crowns_footprints.npz", allow_pickle=False) as data:
        for kind in (1, 2, 3):
            generate(kind, args.source, args.output, data)


if __name__ == "__main__":
    main()
