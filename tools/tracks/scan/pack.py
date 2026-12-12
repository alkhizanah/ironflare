import os
import struct
import sys

import numpy as np

sys.path.insert(0, os.environ.get("PYLIB", os.path.expanduser("~/.cache/battle/pylib")))

from PIL import Image

VERSION = 3
VERSION_PACKED = 4


def planes(arr):
    a = np.ascontiguousarray(arr)
    b = a.view(np.uint8).reshape(len(a), -1)

    return b.T.tobytes()


def delta(q):
    d = np.diff(q.astype(np.int64), axis=0, prepend=np.zeros((1,) + q.shape[1:], np.int64))

    return d


def zigzag(d, bits):
    half = 1 << (bits - 1)
    d = ((d + half) % (1 << bits)) - half

    return ((d << 1) ^ (d >> (bits - 1))) & ((1 << bits) - 1)


def octahedral(n):
    n = n / np.maximum(np.abs(n).sum(1, keepdims=True), 1e-9)
    x, y, z = n[:, 0].copy(), n[:, 1].copy(), n[:, 2]
    sx = np.where(x >= 0, 1.0, -1.0)
    sy = np.where(y >= 0, 1.0, -1.0)
    neg = z < 0
    ox = np.where(neg, (1 - np.abs(y)) * sx, x)
    oy = np.where(neg, (1 - np.abs(x)) * sy, y)

    return np.round(np.clip(np.stack([ox, oy], 1), -1, 1) * 127).astype(np.int8)


def group_bytes(g):
    pos = np.asarray(g["pos"], np.float64)
    uv = np.asarray(g["uv"], np.float64)
    lo = pos.min(0)
    span = np.maximum(pos.max(0) - lo, 1e-6)
    ulo = uv.min(0)
    uspan = np.maximum(uv.max(0) - ulo, 1e-6)
    q = np.round((pos - lo) / span * 65535).astype(np.int64)
    uq = np.round((uv - ulo) / uspan * 65535).astype(np.int64)
    out = bytearray(struct.pack("<II", len(pos), g["texture"]))
    out += struct.pack("<10f", *lo, *(span / 65535), *ulo, *(uspan / 65535))
    out += planes(zigzag(delta(q), 16).astype("<u2"))
    out += planes(octahedral(np.asarray(g["nrm"], np.float64)))
    out += planes(zigzag(delta(uq), 16).astype("<u2"))
    out += np.ascontiguousarray(g["mask"], np.uint8).tobytes()

    return out


def write_track_packed(path, texture_count, chunks):
    out = bytearray(b"DFTK")
    out += struct.pack("<III", VERSION_PACKED, texture_count, len(chunks))

    for chunk in chunks:
        cx, cy, cz, radius = chunk["sphere"]
        levels = len(chunk["errors"])
        out += struct.pack("<ffffII", cx, cy, cz, radius, levels, len(chunk["groups"]))
        out += struct.pack(f"<{levels}f", *chunk["errors"])

        for g in chunk["groups"]:
            out += group_bytes(g)

            for parts in g["levels"]:
                out += struct.pack("<I", len(parts))

                for idx in parts:
                    idx = np.asarray(idx, np.int64).reshape(-1)
                    out += struct.pack("<I", len(idx))
                    out += planes(zigzag(delta(idx), 32).astype("<u4"))

    with open(path + ".tmp", "wb") as f:
        f.write(out)

    os.replace(path + ".tmp", path)

    return len(out)


def write_track(path, texture_count, chunks):
    out = bytearray(b"DFTK")
    out += struct.pack("<III", VERSION, texture_count, len(chunks))

    for chunk in chunks:
        cx, cy, cz, radius = chunk["sphere"]
        out += struct.pack("<ffffI", cx, cy, cz, radius, len(chunk["lods"]))

        for level, parts in enumerate(chunk["lods"]):
            out += struct.pack("<If", len(parts), chunk["errors"][level])

            for part in parts:
                pos = np.ascontiguousarray(part["pos"], "<f4")
                nrm = np.ascontiguousarray(part["nrm"], "<f4")
                uv = np.ascontiguousarray(part["uv"], "<f4")
                idx = np.ascontiguousarray(part["idx"], "<u2").reshape(-1)

                assert len(pos) <= 65535
                out += struct.pack("<III", part["texture"], len(pos), len(idx))
                mask = np.ascontiguousarray(part.get("mask", np.zeros(len(pos), np.uint8)), np.uint8)
                out += pos.tobytes() + nrm.tobytes() + uv.tobytes() + mask.tobytes() + idx.tobytes()

    with open(path + ".tmp", "wb") as f:
        f.write(out)

    os.replace(path + ".tmp", path)

    return len(out)


def levels(im):
    out = [im]

    while min(out[-1].size) > 4 and out[-1].size[0] % 8 == 0 and out[-1].size[1] % 8 == 0:
        w, h = out[-1].size
        out.append(out[-1].resize((max(4, w // 2), max(4, h // 2)), Image.BOX))

    return out


def write_etc(path, im, half=False):
    import etcpak

    im = im.convert("RGBA")
    chain = levels(im)

    if half and len(chain) > 1:
        chain = chain[1:]

    w, h = chain[0].size
    out = bytearray(b"DFE2")
    out += struct.pack("<HHBB", w, h, len(chain), 0)

    for level in chain:
        data = etcpak.compress_etc2_rgb(level.tobytes(), level.size[0], level.size[1])
        out += struct.pack("<I", len(data)) + data

    with open(path, "wb") as f:
        f.write(out)


def write_textures(directory, images, etc=True, quality=88, etc_half=False):
    os.makedirs(directory, exist_ok=True)

    for name in os.listdir(directory):
        if name[0] == "t" and name[1:].split(".")[0].isdigit() and name.endswith((".jpg", ".etc")):
            os.remove(os.path.join(directory, name))

    for k, im in enumerate(images):
        im = im.convert("RGB")
        im.save(os.path.join(directory, f"t{k}.jpg"), quality=quality)

        if etc:
            write_etc(os.path.join(directory, f"t{k}.etc"), im, etc_half)


def unplanes(b, at, n, dtype, comps):
    width = np.dtype(dtype).itemsize * comps
    raw = np.frombuffer(b, np.uint8, n * width, at).reshape(width, n).T.copy()

    return raw.view(dtype).reshape(n, comps), at + n * width


def unzig(z, bits):
    z = z.astype(np.int64)

    return (z >> 1) ^ -(z & 1)


def read_track_packed(path):
    b = open(path, "rb").read()
    version, tex_count, chunk_count = struct.unpack_from("<III", b, 4)
    assert b[:4] == b"DFTK" and version == VERSION_PACKED
    at = 16
    lods = {}

    for _ in range(chunk_count):
        cx, cy, cz, r, levels, groups = struct.unpack_from("<ffffII", b, at)
        at += 24 + 4 * levels

        for _ in range(groups):
            vc, tex = struct.unpack_from("<II", b, at)
            f = np.array(struct.unpack_from("<10f", b, at + 8), np.float64)
            at += 48
            q, at = unplanes(b, at, vc, "<u2", 3)
            at += vc * 2
            at += vc * 4
            at += vc
            q = np.cumsum(unzig(q, 16), axis=0) & 0xFFFF
            pos = f[:3] + q * f[3:6]

            for level in range(levels):
                (parts,) = struct.unpack_from("<I", b, at)
                at += 4

                for _ in range(parts):
                    (ic,) = struct.unpack_from("<I", b, at)
                    at += 4
                    d, at = unplanes(b, at, ic, "<u4", 1)
                    idx = np.cumsum(unzig(d.reshape(-1), 32)) & 0xFFFFFFFF
                    lods.setdefault(level, []).append(pos[idx.reshape(-1, 3)])

    return {k: np.concatenate(v) for k, v in lods.items()}
