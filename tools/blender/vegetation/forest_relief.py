"""Bake hand-shaped relief grids into the desktop Forest atlases.

Run with a pristine props/forest source directory and a separate staging directory.
Optional --samples writes one high-resolution surface patch from each bake.
"""

import argparse
import io
import json
import struct
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

PANELS = {
    "bench": [
        (0, 21, 133, 217, "board_v"),
        (199, 69, 228, 253, "board_v"),
        (0, 218, 194, 254, "board_h"),
        (137, 0, 243, 66, "beam_h"),
    ],
    "bridge": [
        (0, 0, 256, 123, "deck_h"),
        (0, 124, 250, 170, "beam_h"),
        (0, 171, 240, 192, "board_h"),
        (151, 218, 253, 255, "deck_v"),
    ],
    "dock": [
        (1, 1, 141, 147, "deck_v"),
        (1, 149, 145, 250, "deck_h"),
        (150, 0, 234, 117, "beam_v"),
        (151, 121, 200, 252, "board_v"),
    ],
    "fallen": [(0, 84, 256, 255, "bark_h"), (151, 21, 216, 82, "bark_v"), (54, 0, 98, 44, "cut")],
    "firepit": [
        (0, 30, 53, 89, "stone"),
        (55, 0, 230, 48, "stone"),
        (56, 48, 135, 82, "stone"),
        (205, 47, 253, 93, "stone"),
        (146, 91, 254, 197, "stone"),
        (145, 199, 246, 255, "char_h"),
    ],
    "lantern": [
        (1, 191, 255, 255, "beam_h"),
        (1, 108, 24, 190, "beam_v"),
        (1, 35, 20, 105, "board_v"),
        (21, 49, 79, 106, "stone"),
        (20, 6, 86, 44, "fold"),
    ],
    "lookout": [
        (0, 0, 256, 43, "shingle"),
        (0, 44, 255, 144, "beam_h"),
        (0, 145, 256, 173, "stone"),
        (0, 177, 157, 224, "deck_h"),
        (1, 225, 77, 255, "board_h"),
    ],
    "outhouse": [
        (0, 0, 96, 128, "board_v"),
        (97, 0, 208, 90, "board_v"),
        (97, 93, 143, 180, "board_v"),
        (150, 94, 255, 122, "stone"),
        (0, 179, 117, 209, "stone"),
        (0, 210, 157, 231, "deck_v"),
    ],
    "rack": [
        (0, 54, 204, 155, "beam_v"),
        (0, 156, 254, 254, "board_h"),
        (1, 6, 119, 33, "board_h"),
        (159, 30, 246, 52, "board_h"),
    ],
    "stump": [
        (0, 0, 72, 254, "bark_v"),
        (74, 52, 125, 161, "bark_v"),
        (132, 56, 170, 111, "bark_v"),
        (74, 162, 170, 255, "cut"),
        (170, 160, 228, 220, "bark_h"),
    ],
}


PANELS.update(
    {
        "barrel": [
            (13, 79, 71, 250, "board_h"),
            (0, 52, 174, 64, "iron"),
            (130, 199, 177, 249, "board_h"),
            (6, 63, 170, 74, "board_v"),
        ],
        "dead": [
            (1, 1, 102, 255, "bark_v"),
            (104, 1, 204, 255, "bark_v"),
            (206, 1, 255, 125, "beam_v"),
            (206, 129, 255, 224, "bark_v"),
        ],
        "hiproof": [
            (86, 0, 230, 79, "board_v"),
            (86, 80, 230, 157, "board_v"),
            (0, 0, 85, 119, "sheet"),
            (2, 120, 36, 196, "beam_v"),
            (0, 199, 152, 237, "stone"),
        ],
        "kiosk": [
            (0, 0, 256, 69, "beam_h"),
            (0, 70, 255, 112, "board_h"),
            (0, 113, 255, 140, "deck_v"),
            (141, 141, 255, 250, "board_h"),
        ],
        "lights": [
            (0, 40, 110, 143, "beam_v"),
            (0, 145, 102, 254, "beam_h"),
            (108, 201, 206, 252, "board_h"),
            (116, 0, 210, 30, "canvas"),
        ],
        "logcabin": [
            (0, 44, 256, 136, "beam_h"),
            (0, 0, 256, 44, "shingle"),
            (0, 136, 256, 164, "stone"),
            (0, 165, 256, 185, "deck_h"),
            (0, 187, 114, 255, "stone"),
            (205, 214, 255, 255, "board_v"),
        ],
        "ranger": [
            (0, 0, 81, 95, "board_h"),
            (82, 90, 190, 157, "board_h"),
            (0, 159, 107, 228, "board_h"),
            (83, 0, 153, 87, "sheet"),
            (109, 158, 181, 192, "beam_h"),
            (111, 193, 226, 214, "stone"),
        ],
        "sign": [
            (0, 176, 206, 251, "beam_h"),
            (8, 1, 97, 29, "board_h"),
            (11, 30, 36, 138, "board_v"),
            (14, 152, 166, 175, "board_h"),
            (169, 107, 193, 176, "board_v"),
            (212, 143, 232, 251, "board_v"),
        ],
        "tripod": [
            (0, 151, 254, 254, "beam_h"),
            (0, 86, 223, 145, "iron"),
            (0, 51, 108, 82, "bark_h"),
            (224, 29, 251, 144, "cord"),
        ],
        "well": [
            (0, 0, 182, 85, "shingle"),
            (0, 86, 182, 169, "beam_h"),
            (183, 0, 255, 140, "stone"),
            (0, 174, 72, 198, "cord"),
        ],
        "aframe": [
            (34, 0, 128, 145, "board_v"),
            (129, 1, 202, 35, "board_h"),
            (129, 36, 202, 116, "board_v"),
            (0, 0, 34, 200, "sheet"),
            (35, 181, 188, 229, "stone"),
            (129, 141, 244, 180, "board_v"),
        ],
        "boulder": [(0, 0, 256, 256, "stone")],
        "cordwood": [
            (0, 26, 69, 110, "bark_v"),
            (71, 56, 135, 206, "bark_v"),
            (0, 133, 63, 216, "bark_v"),
            (0, 219, 148, 254, "beam_h"),
            (149, 108, 188, 255, "beam_v"),
            (191, 87, 255, 254, "endgrain"),
        ],
        "dome": [(0, 0, 172, 161, "canvas"), (0, 161, 254, 177, "cord"), (0, 179, 255, 213, "canvas")],
        "fence": [(0, 0, 256, 127, "beam_v"), (0, 128, 127, 255, "cut")],
        "firewood": [
            (0, 22, 76, 221, "bark_v"),
            (83, 145, 174, 219, "bark_h"),
            (179, 119, 254, 220, "bark_v"),
            (0, 221, 255, 255, "beam_h"),
            (116, 42, 203, 89, "endgrain"),
        ],
        "leanto": [
            (0, 75, 255, 146, "beam_h"),
            (0, 0, 256, 74, "shingle"),
            (0, 147, 255, 178, "stone"),
            (1, 179, 255, 208, "board_h"),
            (76, 211, 158, 255, "canvas"),
        ],
        "porch": [
            (0, 0, 71, 147, "shingle"),
            (73, 0, 108, 66, "board_v"),
            (0, 148, 135, 212, "board_v"),
            (73, 90, 210, 135, "stone"),
            (140, 0, 229, 48, "board_v"),
            (137, 135, 209, 166, "beam_h"),
        ],
        "rock": [(0, 0, 256, 256, "stone")],
        "roots": [(0, 44, 97, 160, "bark_v"), (98, 11, 210, 159, "bark_h")],
        "spire": [(0, 0, 256, 256, "stone")],
        "table": [
            (0, 54, 142, 253, "board_h"),
            (1, 2, 113, 51, "deck_v"),
            (144, 113, 241, 253, "board_v"),
            (147, 4, 203, 61, "beam_v"),
        ],
        "tent": [(0, 116, 209, 255, "canvas"), (0, 28, 144, 112, "canvas"), (8, 8, 141, 25, "cord")],
        "walltent": [
            (0, 19, 160, 120, "canvas"),
            (0, 188, 134, 256, "canvas"),
            (137, 121, 205, 256, "canvas"),
            (208, 44, 253, 256, "canvas"),
        ],
        "washhouse": [
            (69, 0, 159, 71, "board_v"),
            (69, 72, 176, 131, "board_v"),
            (0, 134, 108, 196, "board_v"),
            (110, 134, 200, 170, "board_h"),
            (0, 0, 67, 72, "sheet"),
            (110, 172, 220, 217, "stone"),
        ],
        "woodshed": [
            (0, 100, 228, 205, "board_v"),
            (0, 0, 256, 63, "shingle"),
            (0, 65, 254, 99, "stone"),
            (0, 208, 256, 238, "beam_h"),
            (0, 239, 133, 255, "endgrain"),
        ],
    }
)


def woven(x, y, w, h):
    a = x + 0.49 * np.sin(y * 0.069)
    b = y + 0.53 * np.sin(x * 0.047)
    yarn = 0.081 * (np.sin(a * 1.78) + np.sin(b * 1.49)) * np.cos(a * 0.98 - b * 0.71)
    seam = np.minimum(x, w - x)
    stress = np.sin(0.068 * (x - 0.14 * y) + 0.79 * np.sin(y * 0.019)) * 0.88 * np.exp(-seam / (w * 0.13))
    diagonal = np.sin(0.068 * y + 0.049 * x + 0.71 * np.sin(x * 0.031)) * np.exp(
        -np.abs((x - w * 0.4) * 0.44 + y - h * 0.48) * 0.023
    )
    return yarn + stress + 0.51 * diagonal


def blur(a, radius):
    return np.asarray(
        Image.fromarray(np.clip(a, 0, 255).astype("u1")).filter(ImageFilter.GaussianBlur(radius)), np.float32
    )


def grain(u, v, rng, style):
    h, w = len(v), len(u)
    depth = np.zeros((h, w), np.float32)
    yy, xx = v[:, None], u[None, :]
    phase = rng.uniform(-3.14, 3.14)
    stride = 55 if style == "beam" else 76
    path = yy + 0.81 * np.sin(xx * 0.037 + phase + yy * 0.013) + 0.28 * np.sin(xx * 0.095 + yy * 0.021)
    for k in range(max(1, h // stride)):
        x, y = rng.uniform(0.13, 0.87) * w, rng.uniform(0.07, 0.93) * h
        radius = rng.uniform(5.1, 10.2)
        dx, dy = (xx - x) * 0.52, yy - y
        r = np.sqrt(dx * dx + dy * dy)
        shoulder = np.exp(-r / (radius * 1.56))
        path += np.sign(dy) * shoulder * radius * 0.61
        depth += (0.33 * np.cos(2.18 * r) - 0.58 * np.exp(-(((r - radius) / 1.8) ** 2))) * shoulder
        depth -= 0.98 * np.exp(-r * r / (radius * 0.59) ** 2)
    rings = path * 2.06 + 0.72 * np.sin(0.25 * path) + 0.14 * np.sin(0.037 * xx + 0.13 * yy)
    depth += 0.19 * np.cos(rings) + 0.074 * np.cos(2 * rings) + 0.165 * np.cos(0.48 * path + phase)
    for k in range(max(2, h // 10)):
        base = rng.uniform(2, h - 2) if h > 4 else h / 2
        length = rng.uniform(0.047, 0.37) * w
        x = rng.uniform(0, w)
        lo = max(0, int(base - 9))
        hi = min(h, int(base + 10))
        if hi <= lo:
            continue
        curve = (
            base
            + 0.52 * np.sin(xx * 0.083 + k)
            + 1.2 * np.sin(xx * 0.021 + phase * k)
            + np.clip((xx - x) / max(length, 1), -1, 1) * rng.uniform(-1.9, 1.9)
        )
        taper = np.maximum(0, 1 - abs(xx - x) / length)
        dist = yy[lo:hi] - curve
        width = 0.26 + rng.uniform(0.37, 1.11) * taper
        depth[lo:hi] += taper * (
            0.52 * np.exp(-(((dist - 1.3) / 1.04) ** 2))
            - rng.uniform(1.6, 3.1) * np.exp(-((dist / width) ** 2))
        )
    return depth * (1.16 if style == "beam" else 0.84 if style == "board" else 0.95)


def scales(x, y, stone):
    s = 22 if stone else 11.8
    u = x / (s if stone else 15.8) + 0.081 * np.sin(y * 0.19) + 0.038 * np.sin(x * 0.33 + y * 0.52)
    v = y / (s if stone else 39.2) + 0.051 * np.cos(x * 0.16 - y * 0.07) + 0.014 * np.sin(y * 0.63 + x * 0.45)
    a = np.full(u.shape, 12, dtype=np.float32)
    b = a.copy()
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            i = np.floor(u) + dx
            j = np.floor(v) + dy
            tx = i + 0.5 + 0.318 * np.sin(i * 27 + j * 73)
            ty = j + 0.5 + 0.359 * np.cos(i * 17 - j * 29)
            d = (u - tx) ** 2 + (v - ty) ** 2
            b = np.minimum(b, np.maximum(a, d))
            a = np.minimum(a, d)
    edge = np.sqrt(b) - np.sqrt(a)
    return 0.67 - 2.11 * np.exp(-edge * 8.3) + 0.34 * np.exp(-(((edge - 0.185) / 0.095) ** 2)) - 0.38 * a


def sculpt(luma, kind, rng):
    h, w = luma.shape
    y, x = np.ogrid[:h, :w]
    x = x.astype("f4")
    y = y.astype("f4")
    level = blur(luma, 2)
    broad = blur(luma, 8)
    detail = luma - level
    style = kind.split("_")[0]
    if style in ("board", "beam", "deck", "char"):
        shape = (
            grain(x.ravel(), y.ravel(), rng, style)
            if kind.endswith("_h")
            else grain(y.ravel(), x.ravel(), rng, style).T
        )
        shape += np.clip((level - broad) * 0.046, -1.95, 0.7) + np.clip(detail * 0.018, -0.72, 0.68)
    elif style == "canvas":
        shape = woven(x, y, w, h) + np.clip((level - broad) * 0.048, -1.22, 0.74)
    elif style == "sheet":
        ribs = np.abs(np.sin(6 * np.pi * x / w + 0.02 * np.sin(0.023 * y)))
        shape = 0.97 * np.exp(-ribs * 11) + np.clip((level - broad) * 0.032, -0.79, 0.84)
    elif style == "cord":
        shape = 0.42 * np.cos(0.43 * x - 0.34 * y) + np.clip((level - broad) * 0.037, -0.78, 0.54)
    elif style == "iron":
        d = np.minimum(y, h - 1 - y)
        shape = -1.28 * np.exp(-0.56 * d) + np.clip((luma - broad) * 0.027, -0.78, 0.54)
        shape -= 0.58 * np.exp(-(((x * 0.31 + y * 0.24) % 9 - 0.8) ** 2) / 0.36) * np.exp(-d * 0.103)
    elif style == "endgrain":
        shape = np.clip((luma - broad) * 0.035, -1.8, 0.92) + 0.14 * np.sin(0.92 * x + 0.82 * y)
    elif style == "cut":
        dx = x - w * 0.5
        dy = y - h * 0.5
        a = np.arctan2(dy, dx)
        r = np.sqrt(dx**2 + dy**2) * (1 + 0.019 * np.sin(a * 3) + 0.015 * np.sin(a * 7 + 0.021 * dx))
        shape = (
            0.29 * np.cos(1.39 * r + 0.59 * np.cos(0.25 * r))
            + 0.14 * np.cos(2.78 * r)
            + np.clip((luma - broad) * 0.038, -2.4, 0.53)
        )
        for angle in rng.uniform(-np.pi, np.pi, 7):
            d = abs(np.sin(a - angle) * r + 0.41 * np.cos(r * 0.38))
            shape -= (
                np.exp(-((d / 0.78) ** 2))
                * np.clip((r / min(w, h) - 0.24) * 7, 0, 1)
                * 1.85
                * (np.cos(a - angle) > 0)
            )
    elif style == "fold":
        shape = (
            0.48 * np.cos(x * 0.23)
            + 0.24 * np.cos(x * 0.13 + y * 0.09)
            + np.clip((level - broad) * 0.043, -1.3, 0.82)
        )
    elif style == "shingle":
        shape = (
            0.24 * np.cos(x * 1.4 + 0.27 * np.sin(y * 0.24))
            + 0.66 * np.sin(y * np.pi * 8 / h)
            + np.clip((luma - broad) * 0.029, -1.8, 0.91)
        )
    else:
        if kind.endswith("_h"):
            x, y = y, x
        shape = scales(x, y, style == "stone") * (0.86 if style == "stone" else 0.94)
        shape += np.clip((level - broad) * 0.061, -2.1, 1.35) + np.clip(detail * 0.021, -0.77, 0.63)
    feather = np.minimum(
        np.minimum(np.arange(h), np.arange(h)[::-1])[:, None],
        np.minimum(np.arange(w), np.arange(w)[::-1])[None, :],
    )
    return (shape * np.clip(feather * 0.35, 0, 1)).astype("f4")


def high_mesh(z):
    h, w = z.shape
    xyz = np.empty((h, w, 3), "f4")
    xyz[..., 0] = np.arange(w)
    xyz[..., 1] = -np.arange(h)[:, None]
    xyz[..., 2] = z
    v = xyz.reshape(-1, 3)
    i = np.arange(h * w, dtype="i4").reshape(h, w)[:-1, :-1].ravel()
    faces = np.empty((len(i) * 2, 3), "i4")
    faces[::2] = np.c_[i, i + w, i + 1]
    faces[1::2] = np.c_[i + 1, i + w, i + w + 1]
    return v, faces


def bake(z):
    v, f = high_mesh(z)
    n = np.zeros_like(v)
    for start in range(0, len(f), 150000):
        ids = f[start : start + 150000]
        a, b, c = v[ids].transpose(1, 0, 2)
        normals = np.cross(b - a, c - a)
        for k in range(3):
            np.add.at(n, ids[:, k], normals)
    n = n.reshape((*z.shape, 3))
    n /= np.maximum(np.linalg.norm(n, axis=2, keepdims=True), 1e-5)
    height = v[:, 2].reshape(z.shape)
    occ = np.zeros_like(z)
    pad = np.pad(height, 10, mode="edge")
    h, w = z.shape
    for x, y in [(1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, -1), (1, -1), (-1, 1)]:
        horizon = np.zeros_like(z)
        for r in [1, 2, 4, 7, 10]:
            hi = 10 + y * r
            lo = 10 + x * r
            slope = (pad[hi : hi + h, lo : lo + w] - height) / (r * np.hypot(x, y))
            horizon = np.maximum(horizon, slope)
        occ += horizon / np.sqrt(1 + horizon * horizon)
    return n, occ * 0.125, len(f)


def write_mesh(path, z):
    pts, tri = high_mesh(z)
    with path.open("wb") as f:
        f.write(
            f"ply\nformat binary_little_endian 1.0\nelement vertex {len(pts)}\nproperty float x\nproperty float y\nproperty float z\nelement face {len(tri)}\nproperty list uchar int vertex_indices\nend_header\n".encode()
        )
        f.write(pts.tobytes())
        t = np.empty((len(tri), 13), np.uint8)
        t[:, 0] = 3
        t[:, 1:] = tri.view(np.uint8).reshape(-1, 12)
        f.write(t.tobytes())


def jpeg(data, quality):
    buf = io.BytesIO()
    Image.fromarray(np.clip(data + 0.5, 0, 255).astype("u1")).save(
        buf, "JPEG", quality=quality, optimize=True, progressive=True
    )
    return buf.getvalue()


def shape_edges(name, doc, blob):
    if name not in ("fallen", "stump", "firepit"):
        return
    primitive = doc["meshes"][0]["primitives"][0]
    ac = doc["accessors"][primitive["attributes"]["POSITION"]]
    view = doc["bufferViews"][ac["bufferView"]]
    assert ac["componentType"] == 5126
    pos = np.ndarray(
        (ac["count"], 3), dtype="<f4", buffer=blob, offset=view["byteOffset"] + ac.get("byteOffset", 0)
    )
    x, y, z = pos.astype(float).T
    if name == "stump":
        a = np.arctan2(z, x)
        r = np.hypot(x, z)
        over = np.clip((r - 0.31) * 6, 0, 1)
        lift = 0.011 * over * (np.sin(13 * a) + 0.49 * np.sin(23 * a))
        bevel = 0.016 * over * (0.71 * np.sin(8 * a + 4 * y) + 0.52 * np.sin(15 * a - 5 * y))
        offset = np.c_[bevel * np.cos(a), lift, bevel * np.sin(a)]
    if name == "fallen":
        a = np.arctan2(y - 0.47, z)
        radial = np.clip((np.hypot(y - 0.47, z) - 0.22) * 5, 0, 1)
        scale = radial * (0.013 * np.sin(7 * a + 3 * x) + 0.008 * np.cos(13 * a - 5 * x))
        offset = np.c_[0.008 * np.sin(5 * a) * radial, scale * np.sin(a), scale * np.cos(a)]
    if name == "firepit":
        r = np.hypot(x, z)
        factor = np.clip((r - 0.45) * 6, 0, 1)
        wear = 0.013 * factor * np.sin(22 * x + 14 * z) * np.sin(12 * z - 7 * y)
        offset = np.c_[wear, -0.013 * factor * np.cos(21 * z - 13 * x), -0.64 * wear]
    distance = np.minimum(pos - pos.min(0), pos.max(0) - pos)
    offset *= np.clip(distance / 0.049, 0, 1)
    ix = doc["accessors"][primitive["indices"]]
    iv = doc["bufferViews"][ix["bufferView"]]
    index = np.frombuffer(
        blob,
        dtype={5123: "<u2", 5125: "<u4"}[ix["componentType"]],
        count=ix["count"],
        offset=iv["byteOffset"] + ix.get("byteOffset", 0),
    ).reshape(-1, 3)
    labels = np.unique(pos, axis=0, return_inverse=True)[1].ravel()

    def normals(points):
        a, b, c = points[index].astype(float).transpose(1, 0, 2)
        cross = np.cross(b - a, c - a)
        return cross / np.maximum(np.linalg.norm(cross, axis=1, keepdims=True), 1e-14)

    before = normals(pos)
    for _ in range(20):
        trial = (pos + offset).astype("f4")
        bad = ((before * normals(trial)).sum(1) < 0.925) & (np.linalg.norm(before, axis=1) > 0.9)
        if not bad.any():
            pos[:] = trial
            return
        offset[np.isin(labels, labels[index[bad]].ravel())] = 0
    raise ValueError(f"Could not preserve face orientation in {name}")


def model(path, out, samples):
    data = path.read_bytes()
    size = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20 : 20 + size])
    b = bytearray(data[28 + size :])
    views = [doc["bufferViews"][i["bufferView"]] for i in doc["images"]]
    mats = []
    for view in views:
        start = view["byteOffset"]
        end = start + view["byteLength"]
        mats.append(np.asarray(Image.open(io.BytesIO(b[start:end])).convert("RGB"), np.float32).copy())
    name = path.name.split(".")[0]
    paint = mats[0]
    n = len(paint)
    seed = sum((i + 1) * ord(c) for i, c in enumerate(name))
    rng = np.random.default_rng(seed)
    total = 0
    for j, (x, y, x1, y1, style) in enumerate(PANELS[name]):
        x, y, x1, y1 = [q * n // 256 for q in (x, y, x1, y1)]
        tile = paint[y:y1, x:x1]
        luma = tile @ np.array([0.23, 0.66, 0.11], np.float32)
        z = sculpt(luma, style, rng)
        normals, occ, count = bake(z)
        total += count
        if samples is not None and j == 0:
            a, c = z.shape
            zpatch = z[max(0, a // 2 - 128) : a // 2 + 128, max(0, c // 2 - 128) : c // 2 + 128]
            write_mesh(samples / (name + ".ply"), zpatch)
            Image.fromarray((127.5 + normals * 127.5).clip(0, 255).astype("u1")).save(
                samples / (name + "-norm.png")
            )
        amount = 0.74 if len(mats) > 1 else 1.0
        edges = np.clip(0.115 * normals[:, :, 1] - 0.12 * normals[:, :, 0], -0.15, 0.15)
        mask = np.clip((luma - 16) / 35, 0, 1)
        micro = np.clip(0.071 * z - 0.35 * occ + edges + 0.059, -0.44, 0.24) * amount
        if style in ("stone", "bark_v", "cut"):
            if name == "fallen":
                micro += np.clip(0.055 * z - 0.09 * occ, -0.12, 0.092)
            else:
                micro = np.clip(0.84 * micro, -0.32, 0.18)
        if style in ("canvas", "sheet", "cord", "endgrain"):
            micro *= 0.58
        if name in ("lantern", "outhouse", "bench"):
            micro *= 1.22
        tile *= 1 + (mask * micro)[..., None]
        if len(mats) > 1:
            old = mats[1][y:y1, x:x1]
            merged = old / 127.5 - 1
            merged[:, :, 0] += 0.54 * normals[:, :, 0]
            merged[:, :, 1] -= 0.54 * normals[:, :, 1]
            merged /= np.maximum(np.linalg.norm(merged, axis=2, keepdims=True), 0.001)
            old[:] = 127.5 + merged * 127.5
    assert all(im["mimeType"] == "image/jpeg" for im in doc["images"])
    assert [i["bufferView"] for i in doc["images"]] == list(
        range(len(doc["bufferViews"]) - len(views), len(doc["bufferViews"]))
    )
    shape_edges(name, doc, b)
    blob = b[: views[0]["byteOffset"]]
    for im, view in zip(mats, views):
        target = view["byteLength"] * 1.018
        lo, hi = 50, 98
        while lo < hi:
            q = (lo + hi + 1) // 2
            if len(jpeg(im, q)) > target:
                hi = q - 1
            else:
                lo = q
        image = jpeg(im, lo)
        blob += bytes(-len(blob) % 4)
        view["byteOffset"], view["byteLength"] = len(blob), len(image)
        blob.extend(image)
    blob += bytes(-len(blob) % 4)
    doc["buffers"][0]["byteLength"] = len(blob)
    text = json.dumps(doc, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    raw = (
        struct.pack("<5I", 0x46546C67, 2, 28 + len(text) + len(blob), len(text), 0x4E4F534A)
        + text
        + struct.pack("<II", len(blob), 0x004E4942)
        + blob
    )
    out.write_bytes(raw)
    print(name, total, len(data), len(raw), len(raw) - len(data), flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("source", type=Path)
    ap.add_argument("output", type=Path)
    ap.add_argument("--samples", type=Path)
    ap.add_argument("names", nargs="*")
    args = ap.parse_args()
    if args.source.resolve() == args.output.resolve():
        ap.error("Use a separate staging folder.")
    args.output.mkdir(exist_ok=True, parents=True)
    if args.samples:
        args.samples.mkdir(exist_ok=True, parents=True)
    for n in args.names or PANELS:
        name = n + ".hd.glb"
        model(args.source / name, args.output / name, args.samples)


if __name__ == "__main__":
    main()
