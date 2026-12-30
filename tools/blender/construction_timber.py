import hashlib
import io
import json
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image


def mesh(raw):
    n = struct.unpack_from("<I", raw, 12)[0]
    doc = json.loads(raw[20 : 20 + n])

    def attr(idx):
        v = doc["accessors"][idx]
        b = doc["bufferViews"][v["bufferView"]]
        dt = np.dtype(
            {5126: "<f4", 5121: "u1", 5123: "<u2", 5125: "<u4"}[v["componentType"]]
        )
        count = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[v["type"]]
        return np.ndarray(
            (v["count"], count),
            dt,
            raw,
            n + 28 + b.get("byteOffset", 0) + v.get("byteOffset", 0),
            strides=(b.get("byteStride", dt.itemsize * count), dt.itemsize),
        )

    return [
        tuple(
            attr(m["attributes"][a])
            for a in ["POSITION", "NORMAL", "TEXCOORD_0", "COLOR_0"]
        )
        + (attr(m["indices"]).reshape(-1, 3),)
        for m in doc["meshes"][0]["primitives"]
    ]


def parts(t):
    d = {}
    for a in t:
        r = set(a)
        for x in a:
            r.update(d.get(x, ()))
        for x in r:
            d[x] = r
    return sorted({tuple(sorted(a)) for a in d.values()})


def far(src, dest, raw, cap):
    hd = ".hd." in src.name
    tier = "hd" if hd else "ph"
    pts = []
    norm = []
    uv = []
    colors = []
    faces = []

    def quad(lo, hi, axis, side, rect, rgb=235, metal=False):
        ix = len(pts)
        axes = [i for i in range(3) if i != axis]
        if axis == 0:
            axes.reverse()
        for u, v in [(0, 0), (1, 0), (1, 1), (0, 1)]:
            a = list(lo)
            if side > 0:
                a[axis] = hi[axis]
            if u:
                a[axes[0]] = hi[axes[0]]
            if v:
                a[axes[1]] = hi[axes[1]]
            pts.append(a)
            norm.append(np.eye(3)[axis] * side)
            uv.append((rect[2 * u], rect[1 + 2 * v]))
            colors.append([rgb, rgb, rgb, 254 if metal and hd else 255])
        for tri in [(0, 1, 2), (2, 3, 0)]:
            i, j, k = tri
            a, b, c = np.array(pts[-4:])[[i, j, k]]
            if np.dot(np.cross(b - a, c - a), norm[-1]) < 0:
                j, k = k, j
            faces.append([ix + i, ix + j, ix + k])

    def box(lo, hi, row, col, width, depth=1, base=False):
        for dim, sign in [(0, -1), (0, 1), (1, 1), (2, -1), (2, 1)]:
            r = (row * 3 + col * 7 + 4 * (dim == 2) + (sign < 0)) % 10
            u = 8 + 90 * ((row + 2 * col + sign) % max(1, 8 - width))
            v = 120 + 60 * (row % max(1, 7 - depth))
            rect = (
                (u, v, u + 90 * min(7, width) - 10, v + 60 * depth - 10)
                if dim == 0
                else (18, 510 + 52 * r, 748, 550 + 52 * r)
            )
            if base:
                rect = (787, 830, 945, 1004)
            quad(
                lo,
                hi,
                dim,
                sign,
                rect,
                207 if base else 229 + int(17 * np.sin(row * 2.9 + col * 4.4)),
            )

    if cap == 28:
        box((-2.03, 0.18, -1.016), (1.98, 0.798, 1.016), 0, 0, 8, 4)
        box((-1.94, 0.798, -1.016), (1.90, 0.946, 0.254), 4, 0, 5)
        for dim, sign in [(2, -1), (2, 1), (0, -1), (0, 1)]:
            quad(
                (-1.72, 0, -0.9),
                (1.72, 0.18, 0.9),
                dim,
                sign,
                (787, 830, 945, 1004),
                195,
            )
    else:
        for row in range(5):
            a = [0.19, 0.38, 0.521, 0.662, 0.803, 0.944]
            splits = (
                ([1] * 8 if row < 4 else [1] * 5)
                if hd
                else ([3, 2, 3] if row < 4 else [2, 3])
                if cap == 200
                else ([8] if row < 4 else [5])
            )
            col = 0
            for width in splits:
                r = 0.086 * np.sin(53 * row + 16 * col + 0.44)
                box(
                    (-2.016 + r, a[row], -1.016 + col * 0.254),
                    (1.981 + r, a[row + 1], -1.016 + (col + width) * 0.254),
                    row,
                    col,
                    width,
                )
                col += width
        quad(
            (-1.94, 0.19, -1.016), (1.89, 0.19, 1.016), 1, -1, (18, 510, 748, 550), 178
        )
        for x in [-1.096, 0.996]:
            rect = (10, 480, 557, 492)
            for dim, side, y, z, h, d in [
                (2, -1, 0.188, -1.029, 0.953, -1.029),
                (1, 1, 0.953, -1.029, 0.953, 0.263),
                (2, 1, 0.813, 0.263, 0.953, 0.263),
                (1, 1, 0.813, 0.263, 0.813, 1.029),
                (2, 1, 0.188, 1.029, 0.813, 1.029),
            ]:
                quad((x - 0.042, y, z), (x + 0.042, h, d), dim, side, rect, 225, True)
        for x in [-1.65, 0, 1.64] if cap > 94 else [-1.65, 1.64]:
            box((x - 0.125, 0, -0.96), (x + 0.125, 0.19, 0.96), 0, 0, 1, base=True)
    assert len(faces) <= cap
    arrays = [
        np.array(pts, "<f4"),
        np.array(norm, "<f4"),
        np.array(uv, "<f4") / 1024,
        np.array(colors, "u1"),
        np.array(faces, "<u2"),
    ]
    l = struct.unpack_from("<I", raw, 12)[0]
    doc = json.loads(raw[20 : 20 + l])
    fixed = bytearray()
    for i, data in enumerate(arrays):
        acc = doc["accessors"][i]
        acc["count"] = len(data) if i != 4 else data.size
        view = doc["bufferViews"][acc["bufferView"]]
        view["byteOffset"] = len(fixed)
        view["byteLength"] = data.nbytes
        fixed += data.tobytes()
        if not i:
            acc["min"] = data.min(0).tolist()
            acc["max"] = data.max(0).tolist()
    doc["buffers"][0]["byteLength"] = len(fixed)
    meta = json.dumps(doc, separators=(",", ":")).encode()
    meta += b" " * (-len(meta) % 4)
    data = (
        struct.pack(
            "<5I", 0x46546C67, 2, len(meta) + len(fixed) + 28, len(meta), 0x4E4F534A
        )
        + meta
        + struct.pack("<II", len(fixed), 0x004E4942)
        + fixed
    )
    ((p, n, _, _, _),) = mesh((src.parent / f"timber.{tier}.glb").read_bytes())
    ao = (src.parent / f"timber.{tier}.ao").read_bytes()
    assert len(ao) == len(p) + 1 and ao[0] == 2
    values = bytearray([2])
    for point, direction in zip(pts, norm):
        score = ((p - point) ** 2).sum(1) + 0.04 * (1 - (n @ direction))
        values.append(ao[1 + int(score.argmin())])
    dest.with_suffix(".ao").write_bytes(values)
    print(src.name, len(faces), "tris", len(data) - len(raw), "bytes")
    return data


def plate():
    rng = np.random.default_rng(819)
    boards = []
    normals = []
    s = 3
    y, x = np.mgrid[: 52 * s, : 768 * s].astype(float) / s
    for i in range(10):

        def noise(w, h=1):
            a = rng.standard_normal((max(2, int(52 / h)), max(2, int(768 / w)))).astype(
                np.float32
            )
            return np.array(
                Image.fromarray(a).resize((768 * s, 52 * s), Image.Resampling.BICUBIC)
            )

        wide = noise(174, 34)
        d = (
            y
            + rng.uniform(-0.011, 0.011) * x
            + 2.6 * wide
            + noise(66, 11) * 0.52
            + noise(17, 3) * 0.27
        )
        gap = np.zeros_like(x)
        ring = np.zeros_like(x)
        loss = np.zeros_like(x)
        for j in range(1 + (i % 3 == 1)):
            u = rng.uniform(150, 600) if i % 3 != 1 else rng.uniform(95, 306) + j * 348
            v = rng.uniform(12, 44)
            rad = rng.uniform(3.7, 7.8) if i % 4 != 1 else 3.2
            dx = (x - u) / rng.uniform(1.18, 2.11)
            dy = y - v
            r = np.sqrt(dx**2 + dy**2) / rad
            d += (
                np.tanh(dy / rad * 0.78)
                * np.exp(-((dx / (rad * 5)) ** 2 + (dy / (rad * 2.2)) ** 2))
                * rad
                * 0.94
            )
            r += (
                0.104 * noise(5, 5)
                + 0.052 * noise(1, 1)
                + 0.21 * dy / rad * np.sin(dx / 8.0)
            )
            ring += (9 * np.sin(r * 10.2) + 14 * np.cos(r * 6.6)) * np.exp(-0.22 * r**2)
            gap += np.exp(-1.88 * r**2) + 0.58 * np.exp(-(((r - 1) / 0.14) ** 2))
            loss += np.exp(-1.4 * r**2)
        v = 1.45 * d + noise(95, 5) * 0.50 + noise(15, 3) * 0.24
        grain = (np.sin(v) + 0.32 * np.sin(2.1 * v) + 0.38 * np.cos(3.2 * v)) * (
            0.8 + noise(88, 6) * 0.38
        )
        fibers = (
            noise(17, 0.68) * 6.5
            + noise(33, 1.7) * 4
            + noise(4, 0.55) * 6
            + noise(0.6, 0.58) * 7
        )
        micro = noise(1.0, 1.0)
        contrast = (
            grain * 13.2
            + fibers * 1.45
            + 3.9 * np.sin(x * 1.5 + 0.11 * d)
            + wide * 7
            + noise(134, 8) * 8
            + noise(63, 2.6) * 4.35
            + 4.4 * micro
        )
        contrast = contrast * (1 - loss * 0.82) + ring - 50 * gap
        for j in range(13):
            start = rng.uniform(0, 450)
            length = rng.uniform(15, 198)
            edge = d - rng.uniform(6, 48)
            contrast -= np.exp(
                -(((x - start) / length) ** 2) - (edge / rng.uniform(0.27, 0.79)) ** 2
            ) * rng.uniform(17, 60)
        contrast -= np.maximum(0, -noise(1.65, 0.87) - 1.57) * 59
        contrast -= np.maximum(0, -noise(6, 3) - 1.31) * 19
        rgb = (
            np.array([188.0, 153.0, 116.0])
            + contrast[..., None] * [1.0, 1.02, 0.99]
            + rng.uniform(-16, 13)
            + noise(90, 13)[..., None] * [1.8, 0.1, -2.8]
        )
        b = Image.fromarray(np.rint(rgb).clip(0, 255).astype("u1")).resize(
            (768, 52), Image.Resampling.LANCZOS
        )
        boards.append(np.array(b))
        hgt = (
            0.024 * grain
            + 0.0013 * fibers
            + 0.0035 * micro
            - 0.091 * gap
            + 0.0019 * ring
        )
        hgt = np.array(
            Image.fromarray(hgt.astype("f4")).resize(
                (768, 52), Image.Resampling.LANCZOS
            )
        )
        dy, dx = np.gradient(hgt)
        v = np.dstack((-dx, -dy, np.full_like(dx, 0.72)))
        normals.append(
            np.rint(127.5 + 127.5 * v / np.linalg.norm(v, axis=2, keepdims=True))
            .clip(0, 255)
            .astype("u1")
        )
    return [Image.fromarray(np.vstack(x)) for x in (boards, normals)]


def encode(raw, plates, f):
    l = struct.unpack_from("<I", raw, 12)[0]
    doc = json.loads(raw[20 : 20 + l])
    if not doc.get("images"):
        return raw
    offset = l + 28
    fixed = raw[
        offset : offset
        + doc["bufferViews"][doc["images"][0]["bufferView"]]["byteOffset"]
    ]
    for i, img in enumerate(doc["images"]):
        v = doc["bufferViews"][img["bufferView"]]
        start = offset + v["byteOffset"]
        tex = Image.open(io.BytesIO(raw[start : start + v["byteLength"]])).convert(
            "RGB"
        )
        s = 1024 // tex.width
        tex.paste(
            plates[i].resize((768 // s, 520 // s), Image.Resampling.LANCZOS),
            (0, 504 // s),
        )
        for quality in range(90, 50, -1):
            buffer = io.BytesIO()
            tex.save(
                buffer,
                format="JPEG",
                quality=quality,
                optimize=True,
                subsampling=0 if i else 2,
            )
            blob = buffer.getvalue()
            if len(blob) <= v["byteLength"]:
                break
        print(f.name, i, quality, len(blob), v["byteLength"])
        assert len(blob) <= v["byteLength"]
        v["byteOffset"] = len(fixed)
        v["byteLength"] = len(blob)
        fixed += blob + bytes(-len(blob) % 4)
    doc["buffers"][0]["byteLength"] = len(fixed)
    meta = json.dumps(doc, separators=(",", ":")).encode()
    meta += b" " * (-len(meta) % 4)
    return (
        struct.pack(
            "<5I", 0x46546C67, 2, len(meta) + len(fixed) + 28, len(meta), 0x4E4F534A
        )
        + meta
        + struct.pack("<II", len(fixed), 0x004E4942)
        + fixed
    )


def adapt(raw):
    ((p, n, u, c, t),) = mesh(raw)
    count = 0
    for k in parts(t):
        k = list(k)
        a = p[k].astype(float)
        ext = np.ptp(a, axis=0)
        if ext[0] < 2.8:
            continue
        count += 1
        _x, y, z = (a.max(0) + a.min(0)) / 2
        normal = n[k].mean(0)
        row = int(np.clip(round((y - normal[1] * 0.055 - 0.287) / 0.142), 0, 4))
        col = int(np.clip(round((z - normal[2] * 0.089 + 0.89) / 0.254), 0, 7))
        chart = (
            row * 3 + col * 7 + int(abs(normal[2]) > 0.7) * 4 + int(normal[2] < -0.7)
        ) % 10
        if ext[1] < 0.05 and ext[2] < 0.05:
            top = 4 if col <= 4 else 3
            if (normal[1] > 0.1 and row < top) or normal[1] < -0.1:
                factor = 0.65 if row != 0 else 0.76
            else:
                factor = 0.92
            c[k, :3] = np.rint(c[k, :3] * factor)
        elif normal[1] > 0.85 and row < (4 if col <= 4 else 3):
            c[k, :3] = np.rint(c[k, :3] * 0.79)
        orig = u[k].astype(float) * 1024
        if np.ptp(orig[:, 1]) > np.ptp(orig[:, 0]):
            orig = np.column_stack((orig[:, 1], -orig[:, 0]))
        span = np.maximum(np.ptp(orig, axis=0), 0.001)
        xy = (orig - (orig.min(0) + orig.max(0)) / 2) / span
        height = np.clip(np.linalg.norm(ext[1:]) * 155, 1.4, 42)
        xy *= np.array([ext[0] * 175, height])
        shift = 8 * np.sin((col + 1) * 2 + row * 5)
        u[k] = (xy + [384 + shift, 530 + chart * 52]) / 1024
    return count


def run(src, dst):
    if src.resolve() == dst.resolve():
        raise ValueError("Use a separate staging folder.")
    files = sorted(
        f
        for f in src.glob("timber.*")
        if f.suffix in (".glb", ".ao") and (".hd." in f.name or ".ph." in f.name)
    )
    if (
        hashlib.sha256(b"".join(f.read_bytes() for f in files)).hexdigest()
        != "b6c4e94e8f2c1e6d89c04e6c2698043b0edda8aed2543e9beccade7e49cc9e79"
    ):
        raise ValueError(
            "Expected the original HD and phone meshes with their AO sidecars."
        )
    dst.mkdir(exist_ok=True, parents=True)
    plates = plate()
    for f in (f for f in files if f.suffix == ".glb"):
        raw = bytearray(f.read_bytes())
        cap = len(mesh(raw)[0][-1])
        if cap in (28, 94, 200, 424):
            (dst / f.name).write_bytes(far(f, dst / f.name, raw, cap))
            continue
        count = adapt(raw)
        if count:
            out = encode(raw, plates, f)
            print(f.name, count, len(out) - len(raw))
            (dst / f.name).write_bytes(out)
    for srcfile in files:
        if srcfile.suffix != ".glb":
            continue
        dstfile = dst / srcfile.name
        ((a, b, d, e, g),) = mesh(srcfile.read_bytes())
        ((p, n, u, c, t),) = mesh(dstfile.read_bytes())
        assert len(t) <= len(g) and dstfile.stat().st_size <= srcfile.stat().st_size
        assert np.isfinite(u).all() and u.min() > 0 and u.max() < 1
        assert p[:, 1].min() == 0 and np.allclose(
            np.linalg.norm(n, axis=1), 1, atol=0.001
        )

        def signed(uv, idx):
            x, y, z = uv[idx].astype(float).transpose(1, 0, 2)
            return np.linalg.det(np.stack([y - x, z - x], 1))

        if len(g) > 424:
            for x, y in ((p, a), (n, b), (c[:, 3], e[:, 3]), (t, g)):
                assert np.array_equal(x, y)
            old = signed(d, g)
            new = signed(u, t)
            assert np.all(old * new >= 0) and np.count_nonzero(new) >= np.count_nonzero(
                old
            )
        else:
            assert (signed(u, t) != 0).all()
            x, y, z = p[t].transpose(1, 0, 2)
            assert (np.sum(np.cross(y - x, z - x) * n[t[:, 0]], axis=1) > 0).all()
            assert dstfile.with_suffix(".ao").stat().st_size == len(p) + 1
        print(srcfile.name, len(g), "->", len(t), "triangles, verified")


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
