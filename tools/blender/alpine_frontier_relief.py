"""Rebuild the HD relief pass from the Alpine and Frontier props export.

Run python3 tools/blender/alpine_frontier_relief.py INPUT_PROPS OUTPUT_PROPS
with optional catalog numbers after the paths to rebuild specific props.
Pass --check to compare the result to OUTPUT_PROPS without writing files.

Use the export after mesh and color work, before normal detailing. The atlas
coordinates and vertex groups below depend on that revision. Each input has
a SHA-256 prefix so a layout change or a second pass fails explicitly.
The verified export used NumPy 2.5.5 and Pillow 13.0.0.
"""

import argparse
import hashlib
import io
import json
import math
from math import cos, pi, sin
from pathlib import Path
import struct

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

SOURCES = {
    "003": ("alpine/barn.hd.glb", "eb5a234ffdf206ad4946"),
    "004": ("alpine/base.hd.glb", "8186fd922e4fc29035d1"),
    "008": ("alpine/cabin.hd.glb", "8475a7ef5ff908362d59"),
    "011": ("alpine/chalet.hd.glb", "21aa503a7d6889dae923"),
    "020": ("alpine/logcabin.hd.glb", "a359766d4ce8ca0715e6"),
    "145": ("frontier/barrel.hd.glb", "63ae1597b9e883c88564"),
    "146": ("frontier/bench.hd.glb", "0e743d223fe6e47c79f5"),
    "147": ("frontier/box.hd.glb", "a3917f571fa2c404ff73"),
    "149": ("frontier/chest.hd.glb", "3de6b4362f4ed615d86b"),
    "150": ("frontier/crate.hd.glb", "13939fcb16eefdee71c7"),
    "152": ("frontier/drift.hd.glb", "b8576ad9d161109bec14"),
    "153": ("frontier/fence.hd.glb", "570828349ff44a4b9b24"),
    "155": ("frontier/headframe.hd.glb", "eb6419e9143523e0d479"),
    "156": ("frontier/house_0.hd.glb", "3ebc6db4eeaa1d757a24"),
    "157": ("frontier/house_1.hd.glb", "77571d5dd31073ca7682"),
    "158": ("frontier/house_10.hd.glb", "6701107f445fd22cfdba"),
    "159": ("frontier/house_11.hd.glb", "6167e63a002b0a42294f"),
    "160": ("frontier/house_3.hd.glb", "fa870e37bf4b4d00931c"),
    "161": ("frontier/house_4.hd.glb", "729686b3641ad4b65eee"),
    "162": ("frontier/house_6.hd.glb", "bc838d3cd74b9e321673"),
    "163": ("frontier/house_7.hd.glb", "da90493096a22c6e4ce3"),
    "164": ("frontier/house_8.hd.glb", "a0a21207015625c68161"),
    "165": ("frontier/lantern.hd.glb", "4f9386b86bb8fcde3b75"),
    "169": ("frontier/orebin.hd.glb", "f62e1d7a834bd80b770f"),
    "172": ("frontier/pole.hd.glb", "657d2c4295e50fc05c2c"),
    "182": ("frontier/walk.hd.glb", "76298c439ea53b3bacd6"),
    "186": ("frontier_bend/bend_cliff.hd.glb", "0aa7d959d4ffa35b0a58"),
    "189": ("frontier_ph/shelf.hd.glb", "0fa8eb6142d44f6cfc36"),
    "191": ("frontier_ph/slab.hd.glb", "668a1bc90ebcae1f6d27"),
    "193": ("frontier_ph/talus.hd.glb", "741f1b2fa6a6142866c0"),
    "195": ("frontier_sections/debris.hd.glb", "3638fd5eac405e639468"),
    "196": ("frontier_study/boulder_01.hd.glb", "2d59e2f91f755e84c3ae"),
    "197": ("frontier_study/fallen_block.hd.glb", "d186383aa3dbf9cab460"),
    "199": ("frontier_study/strata.hd.glb", "5c2aab120c856be65606"),
}

TIMBER_KIT = {"003", "004", "008", "011", "020", "156", "158", "160", "162", "182"}


def decode(data):
    length = struct.unpack_from("<I", data, 12)[0]
    return json.loads(data[20 : 20 + length]), data[28 + length :]


def texture(j, b, index):
    return Image.open(io.BytesIO(buf(j["images"][index]["bufferView"], j, b)))


def imagebuf(arr, q):
    out = io.BytesIO()
    Image.fromarray(np.clip(arr, 0, 255).astype("u1")).save(out, format="JPEG", quality=q, optimize=True)
    return out.getvalue()


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1.0e-12)


def buf(k, j, b):
    v = j["bufferViews"][k]
    return b[v.get("byteOffset", 0) :][: v["byteLength"]]


def get(k, j, b):
    a = j["accessors"][k]
    return (
        np.frombuffer(
            buf(a["bufferView"], j, b),
            {5121: "u1", 5123: "<u2", 5125: "<u4", 5126: "<f4"}[a["componentType"]],
        )
        .reshape(a["count"], -1)
        .copy()
    )


def put(j, out, idx, val):
    ac = j["accessors"][idx]
    out[ac["bufferView"]] = val.tobytes()
    ac["count"] = len(val)
    if "min" in ac:
        ac["min"] = val.min(0).tolist()
        ac["max"] = val.max(0).tolist()


def encode(j, out):
    data = bytearray()
    for v, d in zip(j["bufferViews"], out):
        data += b"\0" * (-len(data) % 4)
        v["byteOffset"] = len(data)
        v["byteLength"] = len(d)
        data += d
    j["buffers"][0]["byteLength"] = len(data)
    data += b"\0" * (-len(data) % 4)
    js = json.dumps(j, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    final = (
        struct.pack("<4sIII4s", b"glTF", 2, len(js) + len(data) + 28, len(js), b"JSON")
        + js
        + struct.pack("<I4s", len(data), b"BIN\0")
        + data
    )
    return final


def shade(n, j, b, out):
    tex = texture(j, b, 0)
    ni = j["materials"][0]["normalTexture"]["index"]
    node = j["textures"][ni]["source"]
    normal = texture(j, b, node)
    g = np.random.default_rng(int(n) + 12009)
    triangles = 0

    def patch(rect, kind, spacing=0, origin=0):
        nonlocal triangles
        left, t, r, d = rect
        w = r - left
        h = d - t
        lum = tex.crop(rect).convert("L")
        raw = np.asarray(lum, dtype="f4")
        smooth = np.asarray(lum.filter(ImageFilter.GaussianBlur(4)), dtype="f4")

        def up(a):
            return np.asarray(
                Image.fromarray(a).resize((w * 2 + 1, h * 2 + 1), Image.Resampling.BILINEAR)
            )

        u, v = np.ogrid[0 : h * 2 + 1, 0 : w * 2 + 1]
        y = u.astype("f4") * 0.5
        x = v.astype("f4") * 0.5

        def smoothstep(val):
            a = np.clip(val, 0, 1)
            return a * a * (3 - 2 * a)

        def mesh_bake(z, strength=1):
            """Average both triangle slopes at 2x and add the perturbation in stored UV space."""
            nonlocal triangles
            triangles += 2 * (z.shape[0] - 1) * (z.shape[1] - 1)
            tl = z[:-1, :-1]
            tr = z[:-1, 1:]
            br = z[1:, 1:]
            bl = z[1:, :-1]

            def reduce(s):
                return (s[::2, ::2] + s[1::2, ::2] + s[::2, 1::2] + s[1::2, 1::2]) * 0.25

            sx = reduce((tr - tl) + (br - bl))
            sy = reduce((bl - tl) + (br - tr))
            normal0 = np.array(normal.crop(rect), dtype="f4") / 127.5 - 1
            normal0[:, :, 0] -= sx * strength
            normal0[:, :, 1] -= sy * strength
            normal0 = unit(normal0)
            normals = Image.fromarray(np.clip((normal0 + 1) * 127.5, 0, 255).astype("u1"))
            normal.paste(normals, (left, t))
            center = reduce(0.25 * (tl + tr + bl + br))
            horizon = np.zeros((h, w), dtype="f4")
            near, far = (0.089, 0.052) if n in TIMBER_KIT else (0.058, 0.038)
            for dist in [2, 5, 11]:
                for dy, dx in [(-dist, 0), (dist, 0), (0, dist), (0, -dist)]:
                    horizon += np.clip(
                        (np.roll(center, (dy, dx), axis=(0, 1)) - center) / dist, 0, 0.75
                    ) * (near if dist < 10 else far)
            lift = np.clip(-0.125 * sx - 0.129 * sy, -0.093, 0.095)
            light = np.clip(1 + lift - np.minimum(0.315, horizon), 0.648, 1.14)
            rgb = np.asarray(tex.crop(rect), dtype="f4") * light[:, :, None]
            tex.paste(Image.fromarray(np.clip(rgb, 0, 255).astype("u1")), (left, t))

        if kind == "masonry":
            deep = np.clip((smooth - raw - 4) / 23, 0, 1)

            def cavity(dist):
                return np.maximum(
                    0, np.minimum(np.roll(raw, dist, axis=1), np.roll(raw, -dist, axis=1)) - raw
                )

            groove = np.clip((cavity(6) - 3) / 30, 0, 1)
            mortar = np.maximum(deep * 0.71, groove)
            edge = (
                np.asarray(
                    Image.fromarray((mortar * 255).astype("u1"))
                    .filter(ImageFilter.MaxFilter(5))
                    .filter(ImageFilter.GaussianBlur(1.15)),
                    dtype="f4",
                )
                / 255
            )
            bevel = 1 - up(edge)
            joint = up(mortar)
            face = up((smooth - smooth.mean()) / 58)
            z = bevel * 1.04 - joint * 0.82 + face * 0.61
            k = (
                np.sin(x * 0.28 + y * 0.063)
                + np.cos(x * 0.117 - y * 0.22)
                + np.sin(x * 0.057 + y * 0.143)
            )
            z += 0.21 * bevel * abs(k)
            if spacing:
                off = (y + float(origin)) % spacing
                z -= np.clip(1 - np.minimum(off, spacing - off) / 3, 0, 1) * 0.8
            mesh_bake(z, 0.91)
        elif kind in ["logs", "lap", "shingle"]:
            off = (y + float(origin)) % spacing
            q = off / spacing
            edge = np.minimum(off, spacing - off)
            if kind == "logs":
                z = spacing * 0.118 * np.sqrt(np.clip(1 - (q * 2 - 1) ** 2, 0.01, 1))
                z -= 1.42 * np.exp(-edge * 0.55)
            else:
                z = (q * 2.97 - 0.38) * smoothstep(off / 4.88) - 1.51 * np.exp(-edge * 0.61)
            if kind == "shingle":
                split = up(np.clip((smooth - raw - 8) / 46, 0, 1))
                z = z - 1.43 * split - 0.52 * smoothstep((split - 0.12) * 3)
            else:
                z = z + up(np.clip((raw - smooth) / 47, -1, 1)) * 0.31
            fibers = 0
            for i in range(max(5, int(h / spacing) * 3)):
                cx = g.uniform(0, w)
                cy = g.uniform(4, h - 4)
                rx = g.uniform(8, 37)
                ry = g.uniform(2.5, 7.4)
                xx = (x - cx) / rx
                yy = (y - cy + 0.9 * np.sin(0.122 * x)) / ry
                rr = np.sqrt(xx * xx + yy * yy)
                fibers = fibers + 0.59 * np.exp(-rr * rr) * np.sin(13 * rr) - 0.64 * np.exp(-rr * rr * 4)
            z = z + fibers
            mesh_bake(z, 0.68 if kind == "logs" else 0.87)
        elif kind == "ends":
            center_x, center_y = spacing
            xx = (x % center_x) - center_x * 0.5
            yy = (y % center_y) - center_y * 0.5
            rad = np.hypot(xx, yy)
            angle = np.arctan2(yy, xx)
            rings = rad + 0.63 * np.sin(angle * 3) + 0.89 * np.sin(0.28 * xx + 0.039 * yy)
            z = 0.32 * np.sin(rings * 1.36) + 0.21 * np.sin(rings * 0.66) + 0.12 * np.sin(rings * 2.24)
            z -= up(np.clip((smooth - raw - 16) / 51, 0, 1)) * 1.69
            mesh_bake(z * smoothstep((center_x * 0.47 - rad) / 3), 0.85)
        elif kind in ["vertical", "walk"]:
            slit = np.clip((smooth - raw - 3) / (13 if n == "004" else 27), 0, 1)
            z = -up(slit) * 0.83
            col = x if kind == "vertical" else y
            along = y if kind == "vertical" else x
            if n in TIMBER_KIT:
                for i in range(13 if kind == "walk" else 36):
                    axis = g.uniform(8, h - 8 if kind == "walk" else w - 8)
                    center = g.uniform(11, w - 11 if kind == "walk" else h - 11)
                    p = (along - center) / g.uniform(13, 71)
                    q = (
                        col - axis + 0.89 * np.sin(0.055 * along) + 0.31 * np.sin(0.14 * along)
                    ) / g.uniform(1.11, 2.61)
                    f = np.maximum(0, 1 - p * p)
                    z -= np.maximum(0, 1 - abs(q)) * f * 1.67
                    z += np.maximum(0, 1 - abs(q + 1.2) * 1.5) * f * 0.42
                for axis in range(35, w - 12, 71):
                    for y0 in [18, h - 25]:
                        if kind == "vertical":
                            rad = np.hypot(x - axis, y - y0)
                            z += 0.83 * smoothstep((3.4 - rad) / 1.33) - 0.42 * np.exp(-((rad - 4) ** 2))
                            if n == "004":
                                z += (
                                    0.93 * smoothstep((6.2 - rad) / 1.21)
                                    - 0.97 * np.exp(-((rad - 6.76) ** 2))
                                    + 0.3 * np.cos(rad * 0.92) * smoothstep((5.5 - rad) / 1.27)
                                )
                                z -= (
                                    0.74
                                    * smoothstep((3.2 - rad) / 0.9)
                                    * np.exp(-((y - y0 - 0.31 * (x - axis)) ** 2) * 2.3)
                                )
                mesh_bake(z, 0.86)
            else:
                for i in range(max(12, int(w * h / 5500))):
                    px = g.uniform(9, w - 8)
                    py = g.uniform(9, h - 8)
                    c = col - (px if kind == "vertical" else py)
                    d0 = along - (py if kind == "vertical" else px)
                    width = g.uniform(1.3, 2.86)
                    length = g.uniform(9, 76)
                    if kind == "vertical":
                        sub = np.s_[
                            max(0, int((py - length) * 2)) : int((py + length) * 2 + 1),
                            max(0, int((px - 10) * 2)) : int((px + 10) * 2 + 1),
                        ]
                        a, b = c[:, sub[1]], d0[sub[0], :]
                    else:
                        sub = np.s_[
                            max(0, int((py - 10) * 2)) : int((py + 10) * 2 + 1),
                            max(0, int((px - length) * 2)) : int((px + length) * 2 + 1),
                        ]
                        a, b = c[sub[0], :], d0[:, sub[1]]
                    if i % 6:
                        q = (a + 1.03 * np.sin(0.071 * b) + 0.38 * np.sin(0.18 * b)) / width
                        f = np.maximum(0, 1 - (b / length) ** 2)
                        z[sub] += f * (
                            -np.maximum(0, 1 - abs(q)) * 1.7
                            + np.maximum(0, 1 - abs(q + 1.23) * 1.4) * 0.54
                        )
                    else:
                        rho = np.hypot(a * 0.18, b * (2 / length))
                        z[sub] += (0.67 * np.sin(rho * 13) - 0.92 * np.exp(-rho * rho * 4)) * np.exp(
                            -rho * rho
                        )
                mesh_bake(z, 0.88)
        elif kind == "strap":
            z = up(np.clip((raw - smooth) / 31, -1, 1)) * 0.76
            for i in range(w * h // 1200):
                cx = g.uniform(1, w - 1)
                cy = g.uniform(1, h - 1)
                rr = np.hypot((x - cx), 1.6 * (y - cy) + 0.65 * (x - cx))
                z -= np.maximum(0, 1 - rr / g.uniform(2.6, 7)) ** 2 * 1.08
            mesh_bake(z, 0.79)
        elif kind == "cloth":
            seams = (x + origin) % spacing
            seam = np.minimum(seams, spacing - seams)
            distance = np.minimum(y, h - y)
            z = 1.68 * np.sin(seams * pi / spacing) - 1.07 * np.exp(-seam * 0.56)
            z = z - 0.6 * np.exp(-((seam - 3.9) ** 2) * 0.45) * np.maximum(0, np.cos(y * 1.31))
            z += np.exp(-distance / 32) * np.sin(x * 0.32 + distance * 0.078) * 1.12
            z -= 0.74 * np.exp(-abs(distance - 8) * 0.7)
            mesh_bake(z, 0.88)
        elif kind == "pebbles":
            z = up(np.clip((raw - smooth) / 54, -1, 1)) * 0.49
            for i in range(int(w * h * spacing)):
                px = g.uniform(0, w)
                py = g.uniform(0, h)
                R = g.uniform(1.65, 4.2) if i % 6 else g.uniform(4.9, 10.5)
                a = g.uniform(0, pi)
                ca, sa = math.cos(a), math.sin(a)
                block = np.s_[
                    max(0, int((py - R * 1.6) * 2)) : int((py + R * 1.6) * 2 + 1),
                    max(0, int((px - R * 1.6) * 2)) : int((px + R * 1.6) * 2 + 1),
                ]
                dx = (x[:, block[1]] - px) / R
                dy = (y[block[0], :] - py) / R
                u0 = dx * ca + dy * sa
                v0 = (dy * ca - dx * sa) * g.uniform(1.07, 2.26)
                dist = np.maximum(np.maximum(abs(u0 + 0.17 * v0), abs(v0)), 0.77 * (abs(u0) + abs(v0)))
                chip = np.minimum(0.73 + 0.31 * u0 - 0.12 * v0, np.maximum(0, 1 - dist) * 2.22)
                z[block] += g.uniform(0.46, 0.88) * R * chip - 0.38 * np.maximum(
                    0, 1 - abs(dist - 1.07) * 4
                )
            mesh_bake(z, 0.89)
        elif kind == "rail":
            z = up(np.clip((raw - smooth) / 26, -1, 1)) * 0.71
            for i in range(18):
                k = g.uniform(0, h)
                u1 = g.uniform(12, w - 13)
                v1 = g.uniform(28, 144)
                q = (y - k + 0.59 * np.sin(x * 0.081) + 1.2 * np.cos(x * 0.029)) / g.uniform(0.9, 2.6)
                f = np.maximum(0, 1 - ((x - u1) / v1) ** 2)
                z += f * (-np.maximum(0, 1 - abs(q)) * 1.64 + np.maximum(0, 1 - abs(q - 1.1)) * 0.59)
            metal = np.zeros_like(z)
            for center in [34, 340, 646]:
                y0 = 159 + g.uniform(-2, 2)
                rad = np.hypot(x - center, y - y0)
                z += 1.96 * smoothstep((6.6 - rad) / 2.02) - 0.8 * np.exp(-((rad - 6.7) ** 2))
                z += np.maximum(0, 1 - rad * 0.17) * 1.12
                metal += smoothstep((7.2 - rad) / 1.35)
            img = np.asarray(tex.crop(rect), dtype="f4")
            tex.paste(
                Image.fromarray(
                    np.clip(img * (1 - 0.69 * metal[::2, ::2][:-1, :-1, None]), 0, 255).astype("u1")
                ),
                (left, t),
            )
            mesh_bake(z, 0.96)
        elif kind == "roof":
            q = (x + origin) % spacing
            r0 = np.minimum(q, spacing - q)
            if n == "161":
                z = -1.26 * np.cos(2 * pi * q / spacing) + up(np.clip((raw - smooth) / 46, -1, 1)) * 0.28
            else:
                z = (
                    2.31 * smoothstep((4.83 - r0) / 3.5)
                    - 0.58 * np.exp(-abs(r0 - 5.09))
                    + 0.42 * up(np.clip((raw - smooth) / 29, -1, 1))
                )
            z -= np.clip((up(smooth - raw) - 10) / 43, 0, 1) * 0.92
            mesh_bake(z, 0.93)
        elif kind == "sandstone":

            def band(lo, hi):
                a = np.array(lum.filter(ImageFilter.GaussianBlur(lo)), dtype="f4")
                c = np.array(lum.filter(ImageFilter.GaussianBlur(hi)), dtype="f4")
                return up((a - c) / 31)

            fault = band(2, 12)
            ledge = band(6, 24)
            pores = up(np.clip((smooth - raw - 15) / 44, 0, 1))
            plane = up(np.clip((smooth - raw + 4) / 29, 0, 1))
            z = 1.26 * ledge + fault * 0.72 + np.clip(fault * 2, -1, 1) * 0.56
            z -= 1.22 * pores + plane * 0.44
            if n in ["191", "196", "197"]:
                a = x * 2 * pi / w
                c = y * 2 * pi / h
                k = {"191": 13, "196": 7, "197": 10}[n]
                undulate = (
                    1.3 * np.sin(2 * a + np.cos(3 * c))
                    + 0.55 * np.sin(7 * a - 2 * c)
                    + 0.22 * np.sin(a * 16 + c * 3)
                )
                bed = k * c + undulate + 0.32 * fault
                cleavage = np.abs(np.sin(0.5 * bed))
                flank = np.maximum(0, 1 - 3.03 * cleavage)
                z -= np.clip(0.46 + 0.46 * np.cos(4 * a + 3 * c) + 0.52 * np.sin(9 * a - 2 * c), 0, 1) * (
                    1.16 * flank + 2.21 * flank**3
                )
                z += np.clip(np.sin(bed + 0.44), -0.43, 0.32) * 1.4
                p = np.sin(3 * a + 0.62 * np.sin(c * 4) - 0.3 * fault + np.sin(c * 2))
                z -= np.maximum(0, 1 - abs(p) * 13) * np.clip(np.sin(3 * c + np.cos(a)), 0, 1) * 1.49
                z *= smoothstep(np.minimum(np.minimum(x, w - x), np.minimum(y, h - y)) / 14)
            else:
                z += 0.43 * np.clip((ledge - 0.2) * 4, 0, 1)
                if n == "189":
                    z += 0.81 * np.clip(ledge * 2.4, -0.7, 0.7)
                elif n == "199":
                    z -= 0.84 * np.clip((-fault - 0.24) * 3, 0, 1)
                else:
                    z += 0.36 * np.clip((fault - 0.26) * 3, 0, 1)
                z *= smoothstep(np.minimum(y, h - y) / 13)
            mesh_bake(z, spacing)

    if n in ("003", "008", "020"):
        step = {"003": 96, "008": 88, "020": 96}[n]
        patch((0, 0, 2048, step * (7 if n == "008" else 8)), "logs", step, 0)
        if n == "003":
            patch((899, 1305, 1376, 1547), "ends", (119.25, 121))
        if n == "008":
            patch((812, 1100, 1252, 1319), "ends", (110, 109.5))
            patch((0, 624, 1091, 1091), "masonry")
        if n == "020":
            patch((899, 1052, 1410, 1309), "ends", (127.75, 128.5))
    elif n == "004":
        patch((0, 752, 1681, 1200), "vertical")
    elif n == "011":
        patch((0, 0, 2048, 687), "masonry")
    elif n == "156":
        patch((0, 0, 2048, 1188), "masonry")
    elif n == "158":
        patch((0, 7, 1464, 696), "vertical")
        patch((0, 709, 1953, 1226), "shingle", 86.44, 0)
    elif n == "162":
        patch((0, 0, 1661, 496), "lap", 41.66, 0)
        patch((0, 508, 1900, 924), "shingle", 52.04, 1)
    elif n == "160":
        patch((0, 621, 1846, 1161), "lap", 45.15, 1)
    elif n == "182":
        patch((0, 4, 1024, 630), "walk")
    if n == "145":
        patch((0, 184, 207, 998), "walk")
        patch((210, 386, 727, 892), "strap")
        patch((2, 999, 925, 1024), "strap")
        patch((985, 247, 1024, 974), "strap")
        patch((213, 0, 448, 240), "ends", (235, 240))
    if n == "146":
        patch((0, 0, 500, 409), "vertical")
        patch((700, 409, 946, 1024), "vertical")
        patch((0, 650, 598, 1019), "walk")
        patch((509, 272, 693, 618), "strap")
    if n == "147":
        patch((0, 0, 1011, 577), "vertical")
        patch((308, 580, 637, 792), "vertical")
        patch((92, 597, 296, 790), "strap")
        patch((662, 603, 947, 778), "walk")
    if n == "149":
        patch((0, 0, 490, 404), "vertical")
        patch((0, 625, 489, 963), "vertical")
        patch((507, 313, 818, 603), "walk")
        patch((505, 620, 872, 952), "walk")
    if n == "150":
        patch((0, 0, 318, 315), "vertical")
        patch((325, 171, 580, 622), "vertical")
        patch((618, 116, 687, 1016), "vertical")
        patch((318, 644, 596, 1010), "walk")
        patch((0, 326, 225, 477), "strap")
    if n == "152":
        patch((0, 0, 780, 1024), "pebbles", 0.0022)
    if n == "153":
        a = j["meshes"][0]["primitives"][0]["attributes"]
        xyz = get(a["POSITION"], j, b)
        dst = get(a["TEXCOORD_0"], j, b) * 1024
        posts = dst[:, 0] > 640
        source = [tex.copy(), normal.copy()]
        for i, (center, box) in enumerate(
            [(0.69, (49, 55, 433, 132)), (0.936, (49, 151, 433, 227)), (1.185, (49, 432, 435, 513))]
        ):
            mask = (~posts) & (abs(xyz[:, 1] - center) < 0.072)
            top = 304 + i * 238
            assert mask.sum() == 26
            dst[mask, 0] = 8 + (dst[mask, 0] - 22.528) * 664 / 378.88
            dst[mask, 1] = top + 11 + (dst[mask, 1] - 187.392) * 211 / 92.16
            for old, new in zip(source, [tex, normal]):
                new.paste(old.crop(box).resize((680, 234), Image.Resampling.LANCZOS), (0, top))
            patch((0, top, 680, top + 234), "rail")
        patch((17, 186, 410, 285), "walk")
        patch((703, 480, 785, 952), "vertical")
        put(j, out, a["TEXCOORD_0"], dst / 1024)

    if n == "155":
        patch((0, 659, 1932, 1186), "walk")
        patch((0, 0, 660, 589), "vertical")
        patch((678, 0, 1240, 432), "masonry")
    if n == "157":
        patch((0, 577, 1604, 1062), "lap", 40.38, 0)
        patch((0, 1063, 1156, 1315), "cloth", 82.56, 0)
    if n == "159":
        patch((0, 0, 1043, 795), "lap", 58.12, 10)
        patch((1058, 0, 1903, 559), "roof", 96.28, 11)
    if n == "161":
        patch((0, 0, 2043, 545), "masonry")
        patch((749, 989, 1710, 1231), "roof", 23.825, -7)
    if n == "163":
        patch((0, 0, 1619, 579), "lap", 41.49, 0)
        patch((0, 589, 1644, 985), "shingle", 57.13, 0)
    if n == "164":
        patch((360, 0, 1508, 616), "lap", 27.36, 0)
        patch((365, 632, 1136, 1193), "roof", 60.4, 2)
        patch((0, 0, 346, 633), "masonry")
    if n == "165":
        patch((0, 168, 603, 305), "masonry")
        patch((0, 317, 121, 997), "masonry")
        patch((136, 324, 363, 494), "strap")
        patch((618, 186, 958, 355), "strap")
    if n == "169":
        patch((661, 0, 1599, 913), "lap", 116.0, 1)
        patch((0, 0, 642, 538), "masonry")
        patch((0, 548, 513, 910), "pebbles", 0.005)
        patch((0, 1008, 1086, 1398), "walk")
    if n == "172":
        patch((0, 155, 316, 1010), "vertical")
        patch((333, 178, 870, 416), "walk")
        patch((331, 666, 721, 1014), "walk")
    if n in ["186", "189", "199"]:
        for top in range(0, 2048, 512):
            patch((0, top, 2048, top + 512), "sandstone", {"186": 0.84, "189": 0.94, "199": 0.91}[n])
    if n in ["191", "196", "197"]:
        patch((0, 0, *tex.size), "sandstone", {"191": 0.77, "196": 0.91, "197": 0.84}[n])
    if n == "193":
        patch((0, 279, 674, 1024), "pebbles", 0.0036)
        patch((0, 0, 1024, 277), "masonry")
        patch((688, 294, 1024, 1024), "masonry")
    if n == "195":
        patch((0, 0, 1024, 1024), "pebbles", 0.0022)
    for img, v, quality in [
        (0, tex, 86 if n in TIMBER_KIT else 80 if n >= "186" else 85),
        (node, normal, 74 if n >= "186" else 84),
    ]:
        out[j["images"][img]["bufferView"]] = imagebuf(np.asarray(v), quality)
    return triangles


def carve_chalet(j, b, out):
    im = texture(j, b, 1).convert("RGBA")
    w, h = im.size
    work = np.asarray(im).copy()
    for index, center in enumerate([54, 162, 270, 378, 486]):
        for dx in range(-20, 21):
            for dy in range(-20, 21):
                if work[128 + dy, center + dx, 3] < 145:
                    work[128 + dy, center + dx] = work[128 + dy + 40, center + dx]
    mask = Image.new("L", (w * 4, h * 4))
    d = ImageDraw.Draw(mask)
    for i, c in enumerate([54, 162, 270, 378, 486]):
        if i % 2 == 1:
            pts = [
                (0, -35),
                (-15, -11),
                (-8, -11),
                (-22, 6),
                (-12, 6),
                (-26, 22),
                (-4, 22),
                (-4, 33),
                (4, 33),
                (4, 22),
                (26, 22),
                (12, 6),
                (22, 6),
                (8, -11),
                (15, -11),
            ]
            d.polygon([((c + x) * 4, (128 + y) * 4) for x, y in pts], 255)
        else:
            d.ellipse(((c - 4) * 4, 124 * 4, (c + 4) * 4, 132 * 4), 255)
            for k in range(6):
                a = k * pi / 3
                pts = []
                for t in np.linspace(0, pi * 2, 30):
                    u = 18 + 11 * cos(t)
                    v = 5.5 * sin(t)
                    pts.append(((c + sin(a) * u + cos(a) * v) * 4, (128 - cos(a) * u + sin(a) * v) * 4))
                d.polygon(pts, 255)
    aa = mask.resize(im.size, Image.Resampling.LANCZOS)
    thick = np.asarray(aa.filter(ImageFilter.MaxFilter(7)), dtype="f4") / 255
    inner = np.asarray(aa, dtype="f4") / 255
    relief = 0.65 + np.roll(thick, 2, axis=0) * 0.36 - np.roll(thick, -2, axis=0) * 0.27
    val = np.where(thick > 0.1, relief, 1.0)
    work[:, :, :3] = np.clip(work[:, :, :3] * val[:, :, None], 0, 255)
    work[:, :, 3] = np.minimum(work[:, :, 3], 255 * (1 - inner)).astype("u1")
    src = io.BytesIO()
    Image.fromarray(work).save(src, "PNG", compress_level=8)
    out[j["images"][1]["bufferView"]] = src.getvalue()
    a = j["meshes"][0]["primitives"][1]["attributes"]
    p = get(a["POSITION"], j, b)
    uv = get(a["TEXCOORD_0"], j, b)
    fronts = np.r_[
        [-5.1685 + 0.503 * i for i in range(5)],
        [-2.3935 + 0.503 * i for i in range(5)],
        [0.3815 + 0.503 * i for i in range(5)],
        [3.1565 + 0.503 * i for i in range(5)],
    ]
    dist = abs(p[:, 0:1] - fronts[None, :])
    slot = np.argmin(dist, axis=1)
    k = (p[:, 2] > 6.24) & (dist.min(1) < 0.246)
    source = np.floor(uv[:, 0] * 544 / 108)
    target = np.array([0, 1, 2, 3, 4, 1, 0, 3, 2, 1] * 2)
    uv[k, 0] += (target[slot[k]] - source[k]) * 108 / 544
    put(j, out, a["TEXCOORD_0"], uv)


def timber_silhouette(n, j, b, out):
    if n == "011":
        carve_chalet(j, b, out)
    if n not in ("003", "004", "008", "011", "020", "182"):
        return
    m = j["meshes"][0]["primitives"][-1]
    a = m["attributes"]
    p = get(a["POSITION"], j, b)
    base = p.copy()
    x, y, z = base.T
    lo = p.min(0)
    hi = p.max(0)
    if n == "182":
        mask = (y > 0.17) & (y < 0.278) & (np.abs(z) > 0.39)
        p[mask, 2] += (0.005 * np.sin(19 * x) - 0.0045 * np.cos(x * 37))[mask]
    else:
        along = z if n in ("003", "020") else x
        low = np.clip((hi[1] - y) / (hi[1] - lo[1]), 0, 1)
        curve = (
            0.018 * np.sin(along * 6.41)
            + 0.021 * np.cos(along * 3.31 + 0.51)
            + 0.013 * np.sin(along * 9.7 + 0.88)
        )
        p[:, 1] += curve * (low * 0.87 + 0.13)
        if n == "008":
            radius = np.hypot(x - 4.1, z + 1.38)
            p[:, 1] -= 0.209 * np.exp(-0.97 * radius * radius) * (y < 7.19)
            p[:, 1] += 0.03 * np.sin(1.5 * x + z * 0.6) * (y < 7.19)
    for i in range(3):
        p[:, i] = np.clip(p[:, i], lo[i], hi[i])
        p[np.argmax(base[:, i]), i] = hi[i]
        p[np.argmin(base[:, i]), i] = lo[i]
    for ax in [1, 2]:
        for edge in [lo[ax], hi[ax]]:
            if np.any(base[:, ax] == edge):
                p[base[:, ax] == edge, ax] = edge
    if n != "182":
        idx = get(m["indices"], j, b).reshape(-1, 3)

        def accumulate(v):
            q = v[idx]
            nn = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])
            result = np.zeros_like(v)
            for k in range(3):
                np.add.at(result, idx[:, k], nn)
            return unit(result)

        nn = get(a["NORMAL"], j, b)
        shift = accumulate(p) - accumulate(base)
        delta = np.linalg.norm(shift, axis=1)
        nn[delta < 0.6] = unit(nn[delta < 0.6] + shift[delta < 0.6])
        put(j, out, a["NORMAL"], nn.astype("f4"))
    put(j, out, a["POSITION"], p)


def frontier_silhouette(n, j, b, out):
    if n not in ["145", "152", "157", "186", "189", "191", "196", "197", "199"]:
        return
    m = j["meshes"][0]["primitives"][0]
    a = m["attributes"]
    base = get(a["POSITION"], j, b)
    pos = base.copy()
    x, y, z = base.T
    lo = base.min(0)
    hi = base.max(0)
    span = hi - lo
    if n == "157":
        f = np.clip((z - 3.99) / 1.66, 0, 1)
        awn = (z > 3.985) & (z < 5.673) & (y > 2.39) & (y < 3.334)
        sag = np.sin(pi * f) * (0.047 + 0.012 * np.cos(x * 10.2))
        pos[awn, 1] -= sag[awn]
    elif n == "145":
        rim = y > 0.795
        pos[rim, 1] -= 0.0048 * np.square(np.sin(np.arctan2(x[rim], z[rim]) * 4 + 0.71))
    elif n == "152":
        slope = np.clip((y + 0.03) / 0.41, 0, 1)
        pos[:, 1] += 0.047 * slope * np.sin(0.94 * x + 1.21 * z) * np.cos(3.94 * z - 0.43 * x)
    else:
        u, v, w = ((base - lo) / span).T
        seed = int(n) * 0.717
        toe = np.clip((y + 0.007) / (span[1] * 0.19), 0, 1)
        phase = u * 11.41 + v * 1.12 + w * 5.1 + seed
        angle = v * (24.1 if n in ["186", "189", "199"] else 14.2) + 0.71 * np.sin(phase)
        lamina = np.clip(2.88 * np.cos(angle), -1, 1)
        cave = -np.exp(-((u - 0.37) ** 2 * 47 + (v - 0.38) ** 2 * 68 + (w - 0.77) ** 2 * 8))
        shelf = np.cos(phase) * 0.42 + lamina * 0.49 + 0.28 * np.sin(phase * 2.1) + cave
        if n in ["186", "189", "199"]:
            toe *= 0.48
        pos[:, 2] += 0.027 * span[2] * toe * shelf
        pos[:, 1] += (
            0.014
            * span[1]
            * toe
            * (np.sin(phase) + 0.47 * np.cos(phase * 1.86) + 0.62 * np.cos(w * 9 + seed))
        )
        pos[:, 0] += 0.011 * span[0] * toe * np.sin(v * 8 + w * 6 + seed) * np.cos(u * 3.04)
    for i in range(3):
        pos[:, i] = np.clip(pos[:, i], lo[i], hi[i])
        for edge in [lo[i], hi[i]]:
            pos[base[:, i] == edge, i] = edge
    if n == "145":
        pos[rim, 1] -= 0.0048 * np.square(np.sin(np.arctan2(x[rim], z[rim]) * 4 + 0.71))
        pos[(x == base[rim][0, 0]) & rim, 1] = hi[1]
    idx = get(m["indices"], j, b).reshape(-1, 3)

    def faces(p):
        tri = p[idx]
        return np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])

    def normals(f):
        s = np.zeros_like(base)
        for k in range(3):
            np.add.at(s, idx[:, k], f)
        return unit(s)

    old = faces(base)
    for i in range(96):
        new = faces(pos)
        bad = (np.sum(unit(new) * unit(old), axis=1) < 0.72) & (np.linalg.norm(old, axis=1) > 1e-10)
        if not bad.any():
            break
        indices = np.unique(idx[bad])
        same = np.isin(base.view("V12").reshape(-1), base[indices].view("V12").reshape(-1))
        pos[same] = base[same]
    assert not bad.any(), (n, bad.sum())
    nn = get(a["NORMAL"], j, b)
    shift = normals(new) - normals(old)
    k = np.linalg.norm(shift, axis=1) < 0.43
    nn[k] = unit(nn[k] + shift[k])
    put(j, out, a["NORMAL"], nn.astype("f4"))
    put(j, out, a["POSITION"], pos.astype("f4"))


def bake(n, data):
    j, b = decode(data)
    out = [buf(i, j, b) for i in range(len(j["bufferViews"]))]
    count = shade(n, j, b, out)
    timber_silhouette(n, j, b, out)
    frontier_silhouette(n, j, b, out)
    return count, encode(j, out)


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("ids", nargs="*", metavar="ID")
    parser.add_argument("--check", action="store_true", help="compare bytes to an existing export")
    args = parser.parse_args()
    if args.source.resolve() == args.output.resolve():
        parser.error("Choose a separate output directory to preserve the source export.")
    selected = [n.zfill(3) for n in args.ids] or SOURCES
    for n in selected:
        if n not in SOURCES:
            parser.error(f"No relief recipe for catalog number {n}")
        path, expected = SOURCES[n]
        data = (args.source / path).read_bytes()
        if not hashlib.sha256(data).hexdigest().startswith(expected):
            parser.error(f"{path} requires the pre-relief source with SHA-256 prefix {expected}.")
        triangles, output = bake(n, data)
        target = args.output / path
        if args.check:
            if target.read_bytes() != output:
                parser.error(f"{path} differs from the rebuilt GLB")
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(output)
        print(f"{n} {triangles:,} offline triangles {len(output) - len(data):+} bytes {path}", flush=True)


if __name__ == "__main__":
    main()
