from pathlib import Path
import hashlib
import json
import struct
import sys

import numpy as np


def vault(b):
    m = b.M
    m.pack()
    m.F = [
        f for f in m.F if f[2] not in ("barrel", "rib", "tymp", "ocu", "ocud", "door")
    ]
    b.barrel(
        m,
        b.g,
        b.PPM,
        "x",
        -1.4,
        1.4,
        1.375,
        1.245,
        b.ZD,
        48,
        "barrel",
        "boards",
        "blue",
    )
    for side in (-1, 1):
        a, z = sorted([side * 1.375, side * 1.545])
        b.rib(
            m,
            b.g,
            b.PPM,
            "x",
            a,
            z,
            1.44,
            5.198 - b.ZD,
            1.225,
            1.055,
            b.ZD,
            48,
            "rib",
            side,
        )
        b.halfdisc(
            m,
            b.g,
            b.PPM,
            "x",
            side * 1.475,
            1.235,
            1.065,
            b.ZD,
            48,
            "tymp",
            side,
            "boards",
            "blue",
            flip=side,
        )
        b.oculus(
            m,
            b.g,
            b.PPM,
            "x",
            side * 1.475,
            4.445,
            0.325,
            0.195,
            0.065,
            48,
            side,
            "ocu",
            "louvre",
            "blue",
        )
    for side in (-1, 1):
        normal = b.V(side, 0, 0)
        end = b.V(side * 1.545, 0, b.ZD - 0.035)
        m.box(
            end,
            b.V(0, side, 0),
            normal,
            b.Z,
            2.91,
            0.13,
            0.028,
            "trim",
            None,
            b.PPM,
            key="ledge",
            bev=0.013,
        )
        face = [
            b.V(side * x, y, b.ZD)
            for x, y in ((1.46, -1.44), (1.545, -1.44), (1.545, 1.44), (1.46, 1.44))
        ]
        m.face(
            face,
            [(0.11, 0.025), (0.11, 0.11), (2.99, 0.11), (2.99, 0.025)],
            "ledge",
            n=b.Z,
        )
        for sign in (-1, 1):
            edge = [
                b.V(sign * x, side * 1.455, b.ZD + z)
                for x, z in (
                    (1.545, -0.0725),
                    (1.575, -0.0725),
                    (1.575, 0.0725),
                    (1.545, 0.0725),
                )
            ]
            m.face(
                edge,
                [(0.07, 0.04), (0.10, 0.04), (0.10, 0.185), (0.07, 0.185)],
                "ledge",
                n=b.V(0, -side, 0),
            )
    return m


def panels(m, b, side):
    xs = (0.0, 0.13, 0.435, 0.545, 0.85, 0.98)
    ys = (0.0, 0.14, 0.72, 0.76, 0.95, 1.22, 2.02, 2.215)

    def quad(q):
        points = [b.V(x - 1.415, -side * (2.105 - d), 0.185 + y) for x, y, d in q]
        m.face(points, [(x, y) for x, y, _ in q], "door", n=b.V(0, -side, 0))

    for i, (left, right) in enumerate(zip(xs, xs[1:])):
        for j, (a, z) in enumerate(zip(ys, ys[1:])):
            ring = [(left, a, 0), (right, a, 0), (right, z, 0), (left, z, 0)]
            if i % 2 and j % 2:
                e = 0.03
                inner = [
                    (left + e, a + e, 0.019),
                    (right - e, a + e, 0.019),
                    (right - e, z - e, 0.019),
                    (left + e, z - e, 0.019),
                ]
                for k in range(4):
                    quad([ring[k - 1], ring[k], inner[k], inner[k - 1]])
                ring = inner
            quad(ring)


def lantern(m, b, side):
    axis = b.V(1, 0, 0)
    front = b.V(0, -side, 0)

    def iron(x, z, w, h, d, inset, bevel):
        center = b.V(-0.1 + x, -side * (2.235 + inset), 2.01 + z)
        start = len(m.F)
        m.box(
            center, axis, front, b.Z, w, h, d, "iron", None, 300, key="hinge", bev=bevel
        )
        for k in range(start, len(m.F)):
            pos, uv, key, group, two, dup = m.F[k]
            mapped = [
                (0.045 + 0.075 * (u - d - 0.01) / w, 0.045 + 0.045 * (v - d - 0.01) / h)
                for u, v in uv
            ]
            mapped = [
                (max(0.02, min(0.145, u)), max(0.02, min(0.115, v))) for u, v in mapped
            ]
            m.F[k] = (pos, mapped, key, group, two, dup)

    for d in (-1, 1):
        iron(0.0, d * 0.115, 0.195, 0.029, 0.115, 0.0, 0.005)
        iron(d * 0.077, 0.0, 0.016, 0.205, 0.028, 0.079, 0.003)
    iron(0.0, 0.077, 0.15, 0.012, 0.011, 0.097, 0.0)


def streams(m):
    p, n, uv, mat, _, _ = m.arrays()
    names = np.array([f[2] for f in m.F])
    classes = dict(
        plaster=249,
        trim=249,
        conc=249,
        blue=251,
        iron=254,
        brass=254,
        glass=248,
        lamp=248,
    )
    tags = np.array([classes[m.mats[k]] for k in mat])
    tags[(names == "barrel") & (np.abs(p[:, :, 1].mean(1)) < 1.04)] = 249
    tags[names == "pipe"] = 252
    colors = np.full((*p.shape[:2], 4), 255.0)
    colors[:, :, 3] = tags[:, None]
    colors[tags == 251, :, :3] = [255, 245, 220]
    colors[names == "lamp", :, :3] = [255, 239, 212]
    colors[names == "pipe", :, :3] = [133, 132, 127]
    colors[names == "ocud", :, :3] = [196, 201, 202]
    colors[np.isin(names, ["shst", "shra", "sh2st", "sh2ra"]), :, :3] = [234, 228, 202]
    colors[names == "rib", :, :3] = [251, 248, 245]
    for key in ["barrel", "rib", "ocu"]:
        mask = names == key
        xyz = p[mask].copy()
        normal = n[mask].copy()
        if key == "barrel":
            normal[..., 0] = 0
            normal[..., 1] = xyz[..., 1] / 1.375**2
            normal[..., 2] = (xyz[..., 2] - 3.905) / 1.245**2
        else:
            center = 4.445 if key == "ocu" else 3.905
            yz = xyz[..., 1:].copy()
            yz[..., 1] -= center
            if key == "rib":
                outer = np.hypot(yz[..., 0], yz[..., 1]) > 1.265
                yz[..., 0] /= np.where(outer, 1.44, 1.225) ** 2
                yz[..., 1] /= np.where(outer, 1.293, 1.055) ** 2
            radial = np.sum(yz * normal[..., 1:], axis=2)
            yz /= np.linalg.norm(yz, axis=2, keepdims=True)
            axial = np.abs(normal[..., 0])
            slope = np.where(axial > 0.95, 0.0, np.where(axial < 0.09, 1.0, 0.70710678))
            normal[..., 1:] = yz * (np.sign(radial) * slope)[:, :, None]
            normal[..., 0] = np.sign(normal[..., 0]) * np.sqrt(1.0 - slope**2)
        n[mask] = normal / np.linalg.norm(normal, axis=2, keepdims=True)

    def conv(arr):
        return arr[..., [0, 2, 1]] * [1, 1, -1]

    rows = (
        np.concatenate([conv(p), conv(n), uv, colors], axis=2)
        .reshape(-1, 12)
        .astype("<f4")
    )
    _, first, index = np.unique(
        np.round(rows, 6), axis=0, return_index=True, return_inverse=True
    )
    mesh = rows[first]
    print(
        "faces",
        len(p),
        "vertices",
        len(mesh),
        "material faces",
        dict(zip(*np.unique(tags, return_counts=True))),
    )
    assert len(p) <= 4154 and len(mesh) <= 5340
    return [
        mesh[:, :3],
        mesh[:, 3:6],
        mesh[:, 6:8],
        mesh[:, 8:].astype("u1"),
        index.reshape(-1).astype("<u2"),
    ]


def save(src, dst, streams):
    base = src.read_bytes()
    assert (
        hashlib.sha256(base).hexdigest()
        == "d64397825679f7eefd047946d9aa43e58e46d8186fe2b0130e70c8538c032bbf"
    )
    end = 20 + struct.unpack_from("<I", base, 12)[0]
    j = json.loads(base[20:end])
    data = base[end + 8 :]
    out = bytearray()
    for k, view in enumerate(j["bufferViews"]):
        if k < 5:
            stream = streams[k]
            acc = j["accessors"][k]
            acc["count"] = len(stream)
            if not k:
                acc["min"] = stream.min(0).tolist()
                acc["max"] = stream.max(0).tolist()
            part = stream.tobytes()
        else:
            start = view["byteOffset"]
            part = data[start : start + view["byteLength"]]
        view.update(byteOffset=len(out), byteLength=len(part))
        out.extend(part)
        out.extend(bytes(-len(out) % 4))
    j["buffers"][0]["byteLength"] = len(out)
    header = json.dumps(j, separators=(",", ":")).encode()
    header += b" " * (-len(header) % 4)
    size = len(header) + len(out) + 28
    assert size <= len(base)
    dst.parent.mkdir(exist_ok=True, parents=True)
    dst.write_bytes(
        struct.pack("<4sIII4s", b"glTF", 2, size, len(header), b"JSON")
        + header
        + struct.pack("<I4s", len(out), b"BIN\0")
        + out
    )
    print(size, size - len(base))


if __name__ == "__main__":
    folder, src, dst = map(Path, sys.argv[1:])
    sys.path.insert(0, str(folder))
    import build

    assert src.resolve() != dst.resolve()
    model = vault(build)
    for side in (-1, 1):
        panels(model, build, side)
        lantern(model, build, side)
    save(src, dst, streams(model))
