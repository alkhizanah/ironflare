"""Bake periodic mineral, foliose lichen and wind-scoured powder albedos from scratch."""

import json
import os
from pathlib import Path

import numpy as np
from PIL import Image

D = Path(os.environ["TMPDIR"]) / "outcrop_mif"
D.mkdir(exist_ok=True)
rng = np.random.default_rng(627)


def noise(n, x, y):
    a = rng.standard_normal((n, n), dtype=np.float32)
    u, v = x * n, y * n
    p = np.floor(u).astype(np.int32)
    q = np.floor(v).astype(np.int32)
    u -= p
    v -= q
    u = u * u * (3 - 2 * u)
    v = v * v * (3 - 2 * v)
    return (
        (1 - u) * ((1 - v) * a[q % n, p % n] + v * a[(q + 1) % n, p % n])
        + u * ((1 - v) * a[q % n, (p + 1) % n] + v * a[(q + 1) % n, (p + 1) % n])
    ).astype(np.float32)


def save(name, rgb):
    Image.fromarray(np.clip(rgb, 0, 255).astype("uint8")).save(
        D / (name + ".jpg"), quality=89, subsampling=1, optimize=True
    )


def saturate(a):
    return np.clip(a, 0, 1)


def granite():
    y, x = np.mgrid[:1024, :1024].astype("f") / 1024
    grit = rng.standard_normal(x.shape, dtype=np.float32)
    warp = lambda: sum(
        noise(n, x, y) * amp
        for n, amp in ((5, 0.019), (13, 0.008), (41, 0.003), (137, 0.0014), (438, 0.00075))
    )
    p = x + warp()
    q = y + warp()
    grains = noise(468, p, q)
    crystals = noise(220, p, q)
    clump = noise(89, p, q)
    sill = noise(16, p - q, p) + noise(49, p - q, p) * 0.43
    foliated = noise(8, p + q, q) + 0.7 * noise(23, p + q, q) + 0.32 * noise(59, p + q, q)
    quartz = saturate((crystals + clump * 0.42 + grains * 0.7 + foliated * 0.31 - 0.75) * 2.3)
    mica = saturate(
        (noise(180, p, q) + grains * 0.51 - quartz + 0.38 * clump + 0.17 * sill - 0.4) * 2.7
    )
    feldspar = saturate(
        (noise(92, p, q) + 0.55 * noise(26, p, q) + grains * 0.4 + crystals * 0.34 - 0.66) * 2.15
    )
    seam = noise(6, p + q, q) + 0.25 * noise(19, p + q, q) + 0.04 * noise(64, p, q)
    vein = np.exp(-np.abs(seam - 0.51) * 10) * saturate(0.72 + foliated)
    fissure = np.exp(-np.abs(seam + 0.75) * 24) * saturate(0.9 - sill)
    height = (
        grains * 0.44
        + crystals * 0.53
        + clump * 0.66
        + noise(32, p, q)
        + noise(13, p, q) * 1.45
        + quartz * 0.32
        - fissure
    )
    relief = (
        np.roll(height, 1, 0)
        - np.roll(height, -1, 0)
        + np.roll(height, 1, 1)
        - np.roll(height, -1, 1)
    ) * 12
    lum = (
        117
        + 9 * foliated
        + 11 * sill
        + 8 * clump
        + 15 * grains
        + 19 * grit
        + 54 * quartz
        - 56 * mica
        + relief
        + 36 * vein
        - 55 * fissure
    )
    rgb = (
        lum[..., None]
        + np.array([-3, -2, 1], dtype="f")
        + feldspar[..., None] * np.array([33, 14, -6], dtype="f")
    )
    for color, threshold in [([166, 171, 130], 2.26), ([206, 147, 62], 2.45)]:
        root = noise(52, p, q) + noise(18, x, y) * 0.39 + 0.52 * noise(165, p, q) + grains * 0.33
        coverage = saturate((root - threshold) * 4)[..., None]
        rgb = (
            rgb * (1 - coverage)
            + (np.array(color, dtype="f") + (grit * 18 + relief * 0.65)[..., None]) * coverage
        )
    return rgb


def snow():
    y, x = np.mgrid[:512, :512].astype("f") / 512
    line = noise(12, x, 4 * y + x + noise(7, x, y) * 0.021)
    grain = rng.standard_normal(x.shape, dtype=np.float32)
    rgb = 13 * noise(5, x, y) + 6 * line + noise(112, x, y) * 11 + grain * 15
    save("Snow", rgb[..., None] + np.array([249, 251, 255], dtype="f"))


def pack(points, size):
    # The longest edge is the base of each island. Scale is shared across
    # exposures; a perimeter of fresh samples keeps the mips clean.
    layout = []
    for tri in points:
        edges = np.roll(tri, -1, axis=0) - tri
        i = np.argmax(np.linalg.norm(edges, axis=1))
        width = np.linalg.norm(edges[i])
        dx = edges[i] / width
        across = tri[i - 1] - tri[i]
        height = np.linalg.norm(np.cross(dx, across))
        projection = dx.dot(across)
        layout.append(np.roll([[0, 0], [width, 0], [projection, height]], i, axis=0))
    for density in range(340, 120, -5):
        tiles = {}
        x = y = h = 0
        for i in sorted(range(len(layout)), key=lambda i: -layout[i][:, 1].max()):
            uv = layout[i] * density
            w, d = np.ceil(uv.max(axis=0)).astype(int) + 13
            if x + w > size:
                x = 0
                y += h
                h = 0
            if y + d > size:
                break
            h = max(h, d)
            tiles[i] = (x, y, w, d, uv + 6)
            x += w
        else:
            print("Granite texels/m", density)
            return tiles
    raise ValueError("Out of atlas space")


def bake(rgb):
    size = 2048
    pts, faces = json.loads((D / "layout.json").read_text())
    pts = np.array(pts)
    faces = np.array(faces)
    tri = pts[faces]
    atlas = np.full((size, size, 3), 78, "uint8")
    tiles = pack(tri, size)
    # Continuous triplanar blend avoids the stretched, mirrored seams often
    # found at the sharp turn from a vertical face to its broken shoulder.
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    n /= np.linalg.norm(n, axis=1)[:, None]
    avg = np.zeros_like(pts)
    for idx in range(3):
        np.add.at(avg, faces[:, idx], n)
    avg /= np.maximum(1.0e-8, np.linalg.norm(avg, axis=1))[:, None]
    uvs = []
    for i, t in enumerate(tri):
        col, row, w, h, uv = tiles[i]
        uvs.append(((uv + [col + 0.5, row + 0.5]) / size).tolist())
        y, x = np.mgrid[:h, :w]
        a, b, c = uv
        # Barycentric coordinates extend through the padding.
        u, v = np.linalg.solve(
            np.stack([b - a, c - a], axis=1), np.array([x - a[0], y - a[1]]).reshape(2, -1)
        )
        bary = np.stack([1 - u - v, u, v], 1)
        X, Y, Z = (bary @ t).T
        weights = np.abs(0.56 * (bary @ avg[faces[i]]) + 0.44 * n[i]) ** 4
        weights *= np.abs(n[i]) + 0.045
        weights /= weights.sum(axis=1, keepdims=True) + 1e-9

        def grain(s, t):
            return rgb[
                np.floor(t * 688 + 163).astype(int) % 1024,
                np.floor(s * 688 + 157).astype(int) % 1024,
            ]

        mineral = (
            grain(Y, Z) * weights[:, 0:1]
            + grain(X, Z) * weights[:, 1:2]
            + grain(X, Y) * weights[:, 2:3]
        )
        # Short-range cover under the projecting edge. A warmer broad
        # feldspar face catches the light on the broken rib east of the cleft.
        gain = 0.733 + 0.025 * np.sin(4 * Y + X * 3 + Z * 2)
        if i < 135:
            gain += 0.016 * saturate((X - 0.38) * 4)
            gain -= (
                0.192
                * np.exp(-((X + 0.522) ** 2 * 17 + (Y + 0.47) ** 2 * 9))
                * saturate((1.51 - Z) * 2)
            )
        elif i < 191:
            gain -= 0.131 * saturate((X + 0.805) * 2.9)
        elif i < 231:
            gain -= 0.051
        else:
            gain -= 0.024
        gain *= 0.78 + 0.22 * saturate(Z * 4)
        color = (mineral - 121) * 0.865 + 121 * gain[:, None] + [2, 1, -2]
        if i < 135:
            color += np.array([3, 1, -6]) * saturate((X - 0.43) * 4)[:, None]
        elif i < 191:
            color -= np.array([2, 3, 4])
        color += np.array([0, -1, 1]) * np.sin(X * 0.91 + Y + Z)[:, None]
        # Windblown powder caught at the foot and in the broken shelf lip.
        g = (mineral[:, 0] - 120) / 56
        trace = 0.013 + 0.022 * np.sin(X * 9 + Y * 11) + 0.017 * np.cos(Y * 14 - X * 15) + 0.006 * g
        powder = saturate((trace - Z) * 165)
        if 191 <= i < 231:
            rim = 0.476 + 0.062 * (X - 0.87) + 0.037 * np.sin(14 * X + 0.44) + 0.014 * g
            powder = np.maximum(powder, saturate((Z - rim) * 112))
        if i >= 231:
            powder = np.maximum(
                powder, saturate((Z - 0.328 + 0.013 * g + 0.024 * np.sin(X * 22)) * 105)
            )
        coating = (191 + 10 * g)[:, None] + [1, 6, 16]
        color = color * (1 - powder[:, None]) + coating * powder[:, None]
        atlas[row : row + h, col : col + w] = np.clip(color.reshape(h, w, 3), 0, 255)
    save("Granite", atlas[::-1])
    (D / "uv.json").write_text(json.dumps(uvs))


bake(granite())
snow()
