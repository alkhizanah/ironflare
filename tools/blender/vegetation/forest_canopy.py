"""Fit foliage card normals and tip shading to the visible sky around each spray.

Usage: python3 forest_canopy.py pristine-props staging-props
Requires NumPy and Pillow. The original positions, UVs and opacity masks are retained.
"""

import argparse
import io
import json
import struct
import zlib
from pathlib import Path

import numpy as np
from PIL import Image

SPECIES = {
    "forest/birch": (0.53, 0.32, 0.08),
    "forest/bush": (0.40, 0.28, 0.09),
    "forest/fern": (0.44, 0.28, 0.11),
    "forest/flower": (0.28, 0.20, 0.02),
    "forest/maple": (0.43, 0.32, 0.065),
    "forest/oak": (0.34, 0.24, 0.045),
    "forest/pine": (0.51, 0.34, 0.05),
    "forest/pines": (0.41, 0.32, 0.045),
    "forest/young": (0.48, 0.30, 0.055),
    "forest_race_road/fir": (0.44, 0.26, 0.06),
    "forest_race_road/scotch": (0.32, 0.22, 0.05),
    "forest_race_road/scrub": (0.41, 0.24, 0.025),
    "forest_race_road/stand": (0.40, 0.24, 0.048),
    "alpine/larch": (0.44, 0.28, 0.07),
    "alpine/pine": (0.39, 0.26, 0.0),
    "alpine/spruce": (0.4, 0.26, 0.0),
    "battle/palm": (0.31, 0.34, 0.11),
    "desert_race_road/mesquite": (0.42, 0.34, 0.05),
    "desert_race_road/sage_b": (0.36, 0.31, 0.03),
    "desert_race_road/straw": (0.34, 0.29, 0.054),
    "frontier/sage": (0.34, 0.3, 0.04),
    "frontier/tumbleweed": (0.26, 0.26, 0.045),
    "islands/basil": (0.37, 0.36, 0.08),
    "islands/bougain": (0.38, 0.26, 0.016),
    "islands/bush": (0.49, 0.37, 0.085),
    "islands/cypress": (0.49, 0.39, 0.06),
    "islands/geranium": (0.29, 0.29, 0.01),
    "islands/lemon": (0.47, 0.37, 0.058),
    "islands/olive": (0.43, 0.37, 0.044),
    "islands/pine": (0.47, 0.35, 0.055),
    "islands/rbush": (0.45, 0.3, 0.066),
    "islands/shrub": (0.46, 0.34, 0.074),
    "japan/bush": (0.48, 0.34, 0.069),
}


def palette_light(raw, offset, size, gain):
    """Retain every alpha value and palette index, opening up deep green foliage only."""
    pos = offset + 8
    while pos < offset + size:
        length = struct.unpack_from(">I", raw, pos)[0]
        if raw[pos + 4 : pos + 8] == b"PLTE":
            start = pos + 8
            rgb = np.frombuffer(raw, offset=start, dtype="u1", count=length).reshape(
                -1, 3
            )
            red, green, blue = rgb.astype(float).T
            leaf = np.clip((green - red + 1) / 10, 0, 1) * np.clip(
                (green - blue) / 9, 0, 1
            )
            middle = np.clip((green - 22) / 46, 0, 1) * np.clip(
                (155 - green) / 45, 0, 1
            )
            rgb[:] = np.clip(
                np.rint(rgb * (1 + gain * (leaf * middle)[:, None] * [1.18, 1, 0.66])),
                0,
                255,
            )
            struct.pack_into(
                ">I", raw, start + length, zlib.crc32(raw[pos + 4 : start + length])
            )
            return
        pos += 12 + length
    raise ValueError("Expected an indexed leaf atlas")


def unit(x):
    return x / np.maximum(np.linalg.norm(x, axis=-1, keepdims=True), 1e-8)


def visibility(p, t, uv, alpha):
    a, b, c = p[t].transpose(1, 0, 2)
    areas = 0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1)
    dirs = np.arange(24)
    y = (dirs + 0.5) / len(dirs) * 1.17 - 0.17
    r = np.sqrt(1 - y * y)
    directions = np.column_stack(
        (r * np.cos(dirs * 2.399963), y, r * np.sin(dirs * 2.399963))
    )
    span = np.ptp(p, axis=0).max()
    width = max(np.sqrt(np.median(areas)) * 1.45, span / 46)
    p = (p - p.mean(0)) / width
    samples = np.array(
        [[0.6, 0.2, 0.2], [0.2, 0.6, 0.2], [0.2, 0.2, 0.6], [1 / 3] * 3], np.float32
    )
    points = np.einsum("ki,oij->okj", samples, p[t]).reshape(-1, 3)
    st = np.einsum("ki,oij->okj", samples, uv[t]).reshape(-1, 2)
    x, z = np.floor(st * np.array(alpha.shape)[::-1]).astype(int).T
    opacity = alpha[z % alpha.shape[0], x % alpha.shape[1]] / 255.0
    weights = np.repeat(np.clip(areas / width**2, 0.025, 2.5) * 0.25, 4) * (
        0.22 + 0.78 * opacity
    )
    sky = []
    for v in directions:
        right = unit(np.cross(v, [0, 1, 0]))
        m = np.stack([right, np.cross(v, right), v], axis=1)
        a = points @ m
        b = p @ m
        off = np.maximum(np.abs(a).max(), np.abs(b).max()) + 3
        size = int(2 * off) + 4
        grid = np.zeros((size,) * 3, np.float32)
        np.add.at(grid, tuple((a + off).astype(int).T), weights)
        grid = grid[:, :, ::-1].cumsum(axis=2)[:, :, ::-1]
        for ax in (0, 1):
            grid = 0.5 * grid + 0.25 * (
                np.roll(grid, 1, axis=ax) + np.roll(grid, -1, axis=ax)
            )
        pos = b + off + [0, 0, 0.6]
        base = pos.astype(int)
        f = pos - base
        depth = np.zeros(len(p))
        for i in range(8):
            idx = np.array([i & 1, (i >> 1) & 1, i >> 2])
            depth += grid[tuple((base + idx).T)] * np.prod(
                np.where(idx, f, 1 - f), axis=1
            )
        sky.append(np.exp(-1.5 * depth))
    sky = np.array(sky).T
    exposure = sky.mean(1)
    lo, hi = np.percentile(exposure, [4, 96])
    light = np.clip((exposure - lo) / max(0.05, hi - lo), 0, 1)
    outward = sky @ directions / len(directions)
    outward[:, 1] -= 0.26 * exposure
    return light[:, None], unit(outward)


def fit(src, dst, species):
    raw = bytearray(src.read_bytes())
    k = struct.unpack_from("<I", raw, 12)[0]
    doc = json.loads(raw[20 : 20 + k])
    base = k + 28
    view = doc["bufferViews"][doc["images"][-1]["bufferView"]]
    off = base + view["byteOffset"]
    im = Image.open(io.BytesIO(raw[off : off + view["byteLength"]])).convert("RGBA")
    tex = np.array(im)

    def access(a):
        acc = doc["accessors"][a]
        v = doc["bufferViews"][acc["bufferView"]]
        dt = {5126: "<f4", 5121: "u1", 5123: "<u2", 5125: "<u4"}[acc["componentType"]]
        size = {"VEC3": 3, "VEC4": 4, "VEC2": 2, "SCALAR": 1}[acc["type"]]
        assert "byteStride" not in v
        return np.frombuffer(
            raw,
            dtype=dt,
            count=acc["count"] * size,
            offset=base + v["byteOffset"] + acc.get("byteOffset", 0),
        ).reshape(-1, size)

    prim = next(
        x
        for x in doc["meshes"][0]["primitives"]
        if x["material"] == len(doc["materials"]) - 1
    )
    material = doc["materials"][prim["material"]]
    index = material["pbrMetallicRoughness"]["baseColorTexture"]["index"]
    assert doc["textures"][index]["source"] == len(doc["images"]) - 1
    assert material["alphaMode"] == "MASK"
    a = prim["attributes"]
    p, n, uv, col = [
        access(a[s]) for s in ("POSITION", "NORMAL", "TEXCOORD_0", "COLOR_0")
    ]
    t = access(prim["indices"]).reshape(-1, 3)
    light, outward = visibility(p, t, uv, tex[:, :, 3])
    bend, contrast, warm = SPECIES[species]
    old = n.copy()
    original = col.copy()
    if species in (
        "desert_race_road/straw",
        "frontier/sage",
        "desert_race_road/sage_b",
    ):
        level = (p[:, 1:2] - p[:, 1].min()) / np.ptp(p[:, 1])
        light = 0.49 * light + 0.51 * level
    if species == "battle/palm":
        center = np.mean(p, axis=0)
        width = np.linalg.norm((p - center)[:, [0, 2]], axis=1, keepdims=True)
        light = 0.65 * light + 0.35 * width / width.max()
    side = unit(outward + [0, 0.46, 0])
    if species == "forest_race_road/stand":
        cards = np.arange(len(p))
        for _ in range(4):
            anchors = cards[t].min(1)
            for k in range(3):
                np.minimum.at(cards, t[:, k], anchors)
            cards = cards[cards]
        _, groups = np.unique(cards, return_inverse=True)
        groups = groups.ravel()
        centers = np.column_stack(
            [np.bincount(groups, weight) / np.bincount(groups) for weight in p.T]
        )
        edges = p - centers[groups]
        edges[:, 1] = 0
        side = unit(0.34 * side + 0.66 * unit(edges) + [0, 0.18, 0])
    side -= n * np.minimum((side * n).sum(1, keepdims=True), 0)
    n[:] = unit(n * (1 - bend) + side * bend)
    assert np.min((old * n).sum(1)) > 0.65
    tint = col[:, :3] / 255.0
    gain = 1 + contrast * (light - 0.60)
    if species in ("forest/pine", "forest/young"):
        gain += 0.075
    hue = np.array([1, 0.27, -0.69]) * warm * (light * 1.65 - 0.4)
    if species in ("forest/bush", "forest/fern", "forest/maple"):
        hue += np.array([0.053, -0.01, -0.04])
    if species in ("forest/pine", "forest/young", "forest/pines"):
        hue += np.array([-0.025, 0.034, -0.068])
    if species in ("frontier/sage", "desert_race_road/sage_b"):
        gain -= 0.17 * (1 - level) ** 2
        hue += np.array([-0.075, 0.008, -0.028]) * (0.94 - 0.70 * light)
    if species == "desert_race_road/straw":
        gain -= 0.24 * (1 - level) ** 2
        hue -= np.array([0.014, 0.055, 0.11]) * (1 - level)
    if species == "frontier/tumbleweed":
        radius = np.linalg.norm(p - p.mean(0), axis=1, keepdims=True)
        gain -= 0.24 * (1 - radius / radius.max())
    if species in ("alpine/pine", "alpine/spruce"):
        hue -= np.array([0.074, 0.036, 0]) * (1 - light)
    if species in ("islands/cypress", "islands/pine"):
        hue -= np.array([0.04, 0.008, 0.01]) * (1 - light)
    col[:, :3] = np.clip(np.rint(255 * tint * (gain + hue)), 0, 255)
    if species == "desert_race_road/straw":
        ground = (uv[:, 0] > 0.68) & (uv[:, 1] > 0.57)
        n[ground] = old[ground]
        col[ground] = original[ground]
    dose = {
        "islands/bush": 0.23,
        "islands/olive": 0.13,
        "islands/rbush": 0.14,
        "islands/shrub": 0.17,
        "islands/cypress": 0.15,
        "japan/bush": 0.22,
        "islands/pine": 0.09,
    }.get(species)
    if dose:
        palette_light(raw, off, view["byteLength"], dose)
    if species.startswith("forest_race_road/"):
        name = species.split("/")[1]
        rgb = tex[:, :, :3].astype(float)
        red, green, blue = rgb.transpose(2, 0, 1)
        needle = np.clip((green - red + 2) / 7, 0, 1) * np.clip(
            (green - blue + 1) / 7, 0, 1
        )
        if name == "scrub":
            needle = np.maximum(needle, np.clip((green - blue) / 20, 0, 0.45))
        gain = {"fir": 0.37, "scotch": 0.37, "scrub": 0.22, "stand": 0.34}[name]
        w = needle * (1 - np.clip((green - 64) / 88, 0, 1))
        tex[:, :, :3] = np.clip(
            np.rint(rgb * (1 + w[..., None] * gain * np.array([0.78, 1, 0.63]))), 0, 255
        )
        tex[:, :, :3] &= np.uint8(254)
        buf = io.BytesIO()
        Image.fromarray(tex).save(buf, format="PNG", compress_level=7)
        png = buf.getvalue()
        assert off + view["byteLength"] + 3 >= len(raw)
        raw = raw[base:off] + png
        view["byteLength"] = len(png)
        raw += bytes(-len(raw) % 4)
        doc["buffers"][0]["byteLength"] = len(raw)
        s = json.dumps(doc, separators=(",", ":")).encode()
        s += b" " * (-len(s) % 4)
        raw = (
            struct.pack(
                "<5I", 0x46546C67, 2, 28 + len(s) + len(raw), len(s), 0x4E4F534A
            )
            + s
            + struct.pack("<2I", len(raw), 0x004E4942)
            + raw
        )
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(raw)
    print(
        species,
        len(t),
        src.stat().st_size,
        dst.stat().st_size,
        old[:, 1].mean(),
        n[:, 1].mean(),
        flush=True,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("plants", nargs="*", help="Optional paths without .hd.glb")
    args = parser.parse_args()
    if args.source.resolve() == args.output.resolve():
        parser.error("Use a separate output folder")
    for species in args.plants or SPECIES:
        path = Path(species + ".hd.glb")
        fit(args.source / path, args.output / path, species)
