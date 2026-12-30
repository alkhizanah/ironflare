"""Bake the Japan street fittings. Supply an original props root and a separate output root."""

import io
import json
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image


def ridge(d, r, w=1):
    a = np.clip((r + w * 0.5 - abs(d)) / w, 0, 1)
    return a * a * (3 - 2 * a)


def cycle(d, p):
    return (d + p * 0.5) % p - p * 0.5


def texture(color, h):
    dy, dx = np.gradient(h)
    vec = np.stack((-dx, -dy, np.ones_like(dx)), -1)
    vec /= np.linalg.norm(vec, axis=-1, keepdims=True)
    return [Image.fromarray(np.uint8(np.clip(c, 0, 255))) for c in (color, 127.5 + 127.5 * vec)]


def street(name, v, n, u, t):
    roundlid = name == "manhole"
    if roundlid:
        q = np.arange(52) * np.pi * 2 / 52
        a = np.sin(q)
        b = np.cos(q)
        for i, (r, y, sl) in enumerate(((0.36, 0, 0.97), (0.354, 0.014, 0.24), (0.312, 0.0135, 0.08))):
            slc = slice(i * 52, i * 52 + 52)
            v[slc] = np.column_stack([r * a, np.full_like(a, y), r * b])
            n[slc] = np.column_stack([sl * a, np.full_like(a, np.sqrt(1 - sl * sl)), sl * b])
        v[156:175] = [0, 0.0135, 0]
        n[156:175] = [0, 1, 0]
        cap = []
        for i in range(52):
            j = (i + 1) % 52
            for k in (0, 52):
                cap.extend([(k + i, k + j, k + 52 + i), (k + j, k + 52 + j, k + 52 + i)])
            cap.append((104 + i, 104 + j, 156 + i % 19))
        t = np.vstack([np.array(cap, dtype="<u2"), t[(t >= 175).all(1)]])
        size = (512, 512)
        scale = 682
    else:
        size = (384, 256)
        scale = 612
        for i in range(13):
            a = slice(60 + i * 20, 80 + i * 20)
            v[a, 0] += (0.58 / 12 - 0.0477) * i
    u[:] = 0.5 + v[:, [0, 2]] * scale / size
    y, x = np.indices(size[::-1], dtype="f4")
    x += 0.5 - size[0] * 0.5
    y += 0.5 - size[1] * 0.5
    rng = np.random.default_rng(290)
    pits = rng.normal(0, 1, x.shape).astype("f4")
    rust = np.clip(
        0.45 * np.sin(x * 0.053 + y * 0.031)
        + 0.23 * np.cos(0.13 * y - 0.041 * x)
        + 0.17 * np.cos(0.31 * x + 0.17 * y)
        + 0.13 * pits,
        0,
        1,
    )
    if roundlid:
        r = np.hypot(x, y)
        th = np.arctan2(y, x)
        bezel = ridge(r - 228, 11, 4)
        seat = ridge(r - 204, 6, 4)
        lugs = ridge(np.hypot(r - 228, cycle(th, np.pi / 4) * 228), 5.2, 1.9)
        screws = lugs * ridge(cycle(th, np.pi / 4) * 228, 0.92, 1.1)
        grip = ridge(cycle(x + y, 24), 2.1, 2.7) + ridge(cycle(x - y, 24), 2.1, 2.7)
        petals = ridge(r - 176 - 5 * np.cos(18 * th), 1.65, 2)
        key = ridge(np.hypot(np.maximum(abs(x) - 6, 0), abs(y) - 177), 4.1, 2)
        rail = ridge(cycle(y, 47.74), 8.4, 3) * ridge(r, 163.7, 5)
        rib = ridge(cycle(x, 10.5), 1.1, 1.8) * rail
        trim = ridge(r - 195, 2.5, 2) + ridge(r - 216, 1.9, 2) + ridge(r - 239, 1.5, 1.7)
        cast = grip * ridge(r, 166, 6) * (1 - rail)
        h = (
            1.35 * cast
            + 1.88 * trim
            - 2.7 * seat
            + 1.1 * bezel
            + 1.43 * petals
            + 1.61 * lugs
            - 1.28 * screws
            - 2.4 * key
            + 1.07 * rib
        )
        value = (
            65
            + 13 * bezel
            + 12 * trim
            - 34 * seat
            + 10 * petals
            + 15 * cast
            + 18 * lugs
            - 24 * screws
            - 38 * key
            + 14 * rail
            + 11 * rib
        )
    else:
        a = cycle(x, 0.58 / 12 * scale)
        b = abs(y) - 0.175 * scale
        rail = ridge(b, 8.8, 2)
        bar = ridge(a, 6, 2) * ridge(y, 99, 2)
        fluted = ridge(cycle(y, 8.7), 1.05, 2) * bar
        heel = ridge(abs(y) - 84, 2, 2) * bar
        lug = ridge(np.hypot(abs(x) - 165, b), 4, 2)
        depth = ridge(abs(a) - 5.1, 1.1, 2) * bar
        h = 1.5 * rail + 1.7 * bar + 0.71 * fluted + 0.61 * depth + 1.2 * lug + 0.92 * heel
        value = 24 + 50 * rail + 53 * bar + 16 * fluted + 13 * depth + 24 * lug + 9 * heel
    value += pits * 5 - 5 * rust
    col = np.stack([value + 16 * rust, value + 2 + 4 * rust, value + 4 - 4 * rust], axis=-1)
    return t, texture(col, h + 0.055 * pits)


def goods(v, n, u, ims):
    x0 = 376
    assert len(v) == 1416 and np.isclose(v[376, 1], 0.13)
    for k in range(16):
        a = slice(x0 + 65 * k, x0 + 65 * k + 65)
        part = v[a].reshape(5, 13, 3)
        theta = np.arange(13) * np.pi / 6
        fx = np.sin(theta)
        fy = np.cos(theta)
        radius = (abs(fx) ** 4 + abs(fy) ** 4) ** -0.25
        rr = np.array([1, 0.92, 0.812, 0.632, 0])[:, None]
        xy = np.stack([fx * radius, fy * radius], -1)
        u[a] = ((np.array([384, 128]) + rr[:, :, None] * xy[None, :, :] * 121) / [512, 256]).reshape(-1, 2)
        part[3, :, 1] += 0.0019 * np.cos(4 * theta + k * 1.6) + 0.002 * np.sin(3 * theta - k)
        part[1:4, :, 1] += 0.002 * np.sin(2 * theta + k * 2)
        part[4, :, 0] += 0.009 * np.sin(k)
        part[4, :, 2] += 0.012 * np.cos(k)
        nn = n[a].reshape(5, 13, 3)
        nn[4] = [0, 1, 0]
        nn[3, :, 0] = 0.26 * fx
        nn[3, :, 2] = 0.26 * fy
        nn[3, :, 1] = 0.966
        for ring in (0, 1, 2, 3):
            nn[ring, 0] = nn[ring, -1] = (nn[ring, 0] + nn[ring, -1]) * 0.5
        nn /= np.linalg.norm(nn, axis=2, keepdims=True)
    y, x = np.indices((256, 256), dtype="f4") - 127.5
    q = (abs(x) ** 4 + abs(y) ** 4) ** 0.25
    u0 = x + 0.68 * np.cos(0.09 * y) + 0.45 * np.sin(0.12 * x)
    weft = 0.5 * (np.cos(2.25 * u0) + np.cos(2.17 * y + 0.85 * np.sin(0.17 * x)))
    fold = (
        np.cos(0.134 * x + 0.042 * y) + 0.5 * np.cos(0.16 * y + 0.07 * x) + 0.37 * np.cos(0.198 * x - 0.197 * y)
    )
    seam = ridge(q - 106, 1.5, 2)
    band = ridge(abs(u0) - 62, 4.6, 1.8) + ridge(abs(u0) - 72, 1.45, 1.7)
    wear = np.random.default_rng(607).normal(0, 1, x.shape)
    tone = 188 + 6 * weft + 7 * fold + 3.7 * wear + 6 * seam - 12 * ridge(q - 113, 7, 8)
    h = 0.09 * weft + 0.67 * fold + 1.06 * seam + 0.44 * ridge(q - 116, 2, 2) + 0.07 * wear
    wrap = texture(
        np.stack(
            [tone + 5 - 117 * band, tone - 4 - 91 * band, tone - 16 - 63 * band],
            axis=-1,
        ),
        h,
    )
    for im, patch in zip(ims, wrap):
        im.paste(patch, (256, 0))


def finish(name, v, n, u, c, t, ims):
    w, h = ims[0].size
    y, x = np.indices((h, w), dtype="f4") + 0.5
    tone = np.zeros_like(y)
    z = np.zeros_like(y)

    def stud(a, b, r):
        q = np.hypot(a, b)
        return (
            ridge(q, r, 1.8)
            - 0.55 * ridge(q - r - 0.6, 0.78, 1.3)
            - 0.68 * ridge(a - 0.33 * b, 0.63, 0.91) * ridge(q, r * 0.78, 1.8)
        )

    if name in ("planks", "goods", "shelter"):
        size = 256 if name != "shelter" else 512
        mask = (x < size) & (y < size)
        strength = 1 if name == "planks" else 0.68
        grain = y + 1.52 * np.sin(x * 0.042 + 0.12 * y) + 0.9 * np.sin(0.085 * x - 0.091 * y)
        joint = ridge(abs(cycle(y - size + 1, 32)) - 1, 1, 2)
        nails = stud(cycle(x - 8, 119.5), cycle(y - 238, 31.8), 2.3)
        z += (
            mask
            * (0.21 * np.cos(grain * 1.05) + 0.085 * np.cos(grain * 2.1) - 0.96 * joint + 1.15 * nails)
            * strength
        )
        tone += mask * (3 * np.cos(grain * 1.05) - 18 * joint - 36 * np.abs(nails)) * strength
        if name == "shelter":
            r = cycle(x - 4, 18.9)
            edge = ridge(r, 2.1, 3.4)
            seam = ridge(cycle(y - 518, 84), 2, 3)
            mask = (x < 119) & (y > 512)
            z += mask * (edge * 1.53 + 0.82 * np.cos(r * 0.333) + 0.78 * seam)
            tone += mask * (12 * edge - 9 * seam)
    if name == "rooftank":
        mask = (x < 384) & (y > 549)
        a = cycle(x - 3, 31.62)
        rib = ridge(a, 1.22, 2.3) * ridge(y - 655, 78, 12)
        ring = ridge(y - 693, 2.6, 4) + ridge(y - 756, 2.3, 3.7)
        collar = stud(a, y - 755, 2.45)
        z += mask * (1.88 * ring + 0.81 * rib + 1.26 * collar)
        tone += mask * (14 * ring + 8 * rib - 14 * abs(collar))
        mask = (x >= 386) & (y < 384)
        b = cycle(x - 386, 47.5)
        weld = ridge(b, 1.4, 2.3) + ridge(y - 369, 4, 4)
        z += mask * (0.77 * weld + 1.13 * stud(b - 6, y - 369, 2.1))
        tone += mask * (12 * weld - 13 * ridge(y - 362, 2, 4))
    if name == "terrace":
        a = (x - 1.5) / 253 * 2 * np.pi
        r = abs(y - 70)
        mask = (x < 256) & (y >= 70) & (y <= 157)
        p = r * np.sin(a)
        q = r * np.cos(a)
        border = ridge(r - 78, 2.7, 3) + ridge(r - 68, 1.45, 2.2)
        flower = ridge(r - 42 - 12 * np.cos(a * 6), 2.5, 3) + ridge(r - 19, 2, 2.7)
        mesh = ridge(cycle(p + q, 10), 1.2, 2) * ridge(r, 63, 7)
        z += mask * (0.84 * border + 0.73 * flower - 0.33 * mesh)
        tone += mask * (21 * border + 13 * flower - 8 * mesh + 18)
    if name == "walllamp":
        lip = ridge(y - 124, 1.33, 2) + ridge(y - 108, 1.08, 1.71)
        seam = ridge(cycle(x - 1, 15.73), 1.5, 2.6) * ridge(y - 117, 5, 3)
        mask = (x < 128) & (y >= 103)
        z += mask * (0.93 * lip + 0.38 * seam)
        tone += mask * (26 * lip + 11 * seam + 10)
    if name == "pipe":
        a = cycle(y - 5, 31)
        mask = (x >= 13) & (x < 40)
        rim = ridge(a, 1.15, 1.8) + ridge(a - 4, 1.15, 1.8)
        seam = ridge(x - 24, 1.45, 2)
        tone += mask * (21 * rim - 9 * seam - 21 * ridge(a - 2, 1.3, 2))
        z += mask * (0.78 * rim + 0.42 * seam)
    if name in ("guardrail_black", "guardrail_white", "gate"):
        xx = x - (256 if name == "guardrail_white" else 0)
        a = cycle(xx - 9, 127.0)
        heel = stud(a, y - 246, 2.4)
        lip = ridge(y - 242, 1.3, 2) + ridge(y - 252, 1, 2)
        upright = ridge(xx - 4, 1, 1.8) + ridge(xx - 18, 1.25, 2)
        mask = (xx >= 0) & (xx < 256) & (y < 256)
        z += mask * (0.47 * lip + 0.39 * upright + 0.94 * heel)
        tone += mask * (13 * lip + 10 * upright + 14 * heel + 5)
    dy, dx = np.gradient(z)
    normals = np.asarray(ims[1]).astype("f4") / 127.5 - 1
    normals[:, :, 0] -= dx
    normals[:, :, 1] -= dy
    norm = np.linalg.norm(normals, axis=-1, keepdims=True)
    normals /= np.maximum(norm, 1e-6)
    albedo = np.array(ims[0]).astype("f4") + tone[:, :, None]
    ims[:] = [Image.fromarray(np.clip(a, 0, 255).astype("u1")) for a in (albedo, 127.5 + 127.5 * normals)]


def lod(src, dst, key):
    data = bytearray(src.read_bytes())
    length = struct.unpack_from("<I", data, 12)[0]
    j = json.loads(data[20 : 20 + length])

    def view(i, dim):
        f = j["bufferViews"][i]
        return np.frombuffer(
            data,
            offset=length + 28 + f["byteOffset"],
            dtype="<f4",
            count=f["byteLength"] // 4,
        ).reshape(-1, dim)

    v = view(0, 3)
    uv = view(2, 2)
    if key == "goods":
        mask = uv[:, 0] > 0.5
        xy = uv[mask] * [512, 256]
        a = (xy[:, 0] - 257.5) * 2 * np.pi / 253
        f = np.sin(a)
        g = np.cos(a)
        r = np.interp(xy[:, 1], [26.8, 64.8, 114.1, 154.3, 160.4], [1, 0.92, 0.812, 0.632, 0])
        uv[mask] = (
            [384, 128] + np.stack([f, g], axis=-1) * (r * (abs(f) ** 4 + abs(g) ** 4) ** -0.25 * 121)[:, None]
        ) / [512, 256]
    else:
        s = np.array([682 / 512, 682 / 512]) if key == "manhole" else np.array([612 / 384, 612 / 256])
        uv[:] = 0.5 + v[:, [0, 2]] * s
    dst.write_bytes(data)


def pack(src, dst):
    data = src.read_bytes()
    length = struct.unpack_from("<I", data, 12)[0]
    j = json.loads(data[20 : 20 + length])
    body = data[length + 28 :]
    b = [body[w.get("byteOffset", 0) : w.get("byteOffset", 0) + w["byteLength"]] for w in j["bufferViews"]]
    v, n, u, c, t = [
        np.frombuffer(a, dtype=d).reshape(-1, w).copy()
        for a, d, w in zip(b, ("f4", "f4", "f4", "u1", "u2"), (3, 3, 2, 4, 3))
    ]
    ims = [Image.open(io.BytesIO(b[w["bufferView"]])).convert("RGB") for w in j["images"]]
    name = src.name.split(".")[0]
    if name in ("manhole", "grate"):
        t, ims = street(name, v, n, u, t)
    elif name == "goods":
        goods(v, n, u, ims)
        finish(name, v, n, u, c, t, ims)
    else:
        finish(name, v, n, u, c, t, ims)
    assert (
        len(t) * 3 <= j["accessors"][4]["count"]
        and np.allclose(v.min(0), j["accessors"][0]["min"])
        and np.allclose(v.max(0), j["accessors"][0]["max"])
    )
    j["accessors"][4]["count"] = len(t) * 3
    b[:5] = [a.tobytes() for a in (v, n, u, c, t)]
    for w, im in zip(j["images"], ims):
        out = io.BytesIO()
        im.save(out, "JPEG", quality=90, subsampling=0, optimize=True)
        b[w["bufferView"]] = out.getvalue()
    binary = bytearray()
    for w, chunk in zip(j["bufferViews"], b):
        w.update(byteOffset=len(binary), byteLength=len(chunk))
        binary += chunk + b"\0" * (-len(chunk) % 4)
    j["buffers"][0]["byteLength"] = len(binary)
    doc = json.dumps(j, separators=(",", ":")).encode()
    doc += b" " * (-len(doc) % 4)
    dst.parent.mkdir(exist_ok=True, parents=True)
    dst.write_bytes(
        struct.pack("<4sIII4s", b"glTF", 2, len(doc) + 28 + len(binary), len(doc), b"JSON")
        + doc
        + struct.pack("<I4s", len(binary), b"BIN\0")
        + binary
    )
    print(name, len(t), dst.stat().st_size - len(data))


if __name__ == "__main__":
    source, output = map(Path, sys.argv[1:])
    if source.resolve() == output.resolve():
        raise ValueError("Use unmodified assets as the source")
    for key in (
        "manhole",
        "grate",
        "goods",
        "planks",
        "shelter",
        "rooftank",
        "terrace",
        "walllamp",
        "pipe",
        "guardrail_black",
        "guardrail_white",
        "gate",
    ):
        f = Path("japan") / (key + ".hd.glb")
        pack(source / f, output / f)
        if key in ("manhole", "grate", "goods"):
            for q in sorted((source / "japan").glob(key + ".hd.lod*.glb")):
                lod(q, output / "japan" / q.name, key)
