"""Bake two orthogonal canopy views and tight crossed cards from painted, Y-up kit GLBs."""
import argparse
import io
import json
import struct
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image

TOOLS = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(TOOLS / "cars"))
from faithful import accessor, write_glb

WIDTH, HEIGHT = 64, 128
AA = 3


def source(path):
    data = path.read_bytes()
    size = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:20 + size])
    blob = data[28 + size:]
    if doc["nodes"] != [{"mesh": 0}] or len(doc["meshes"][0]["primitives"]) != 1:
        raise ValueError(f"{path}: expected a single baked kit mesh")
    prim = doc["meshes"][0]["primitives"][0]
    attr = prim["attributes"]
    pos = accessor(doc, blob, attr["POSITION"])
    normals = accessor(doc, blob, attr["NORMAL"])
    colors = accessor(doc, blob, attr["COLOR_0"])[:, :3]
    indices = accessor(doc, blob, prim["indices"]).reshape(-1, 3)
    return pos, normals, colors, indices


def project(mesh, right, depth):
    pos, normals, colors, tris = mesh
    side, up, front = pos @ right, pos[:, 1], pos @ depth
    pad_x = np.ptp(side) * 0.025
    pad_y = np.ptp(up) * 0.012
    left, bottom = side.min() - pad_x, up.min() - pad_y
    w, h = np.ptp(side) + 2 * pad_x, np.ptp(up) + 2 * pad_y
    px = (side - left) / w * WIDTH * AA
    py = (1 - (up - bottom) / h) * HEIGHT * AA
    depth_buffer = np.full((HEIGHT * AA, WIDTH * AA), -np.inf)
    rgba = np.zeros((*depth_buffer.shape, 4), np.uint8)
    # Hemispherical fill preserves the kit's painted palette as the cards rotate in the world.
    fill = (0.90 + 0.10 * normals[:, 1]) * (0.86 + 0.14 * up / max(up.max(), 0.01))
    color = 255 * colors * fill[:, None]
    for ids in tris:
        x, y = px[ids], py[ids]
        x0, x1 = int(x.min()), int(x.max()) + 1
        y0, y1 = int(y.min()), int(y.max()) + 1
        area = (y[1] - y[2]) * (x[0] - x[2]) + (x[2] - x[1]) * (y[0] - y[2])
        if abs(area) < 1e-5:
            continue
        yy, xx = np.ogrid[y0:y1, x0:x1]
        dx, dy = xx + 0.5 - x[2], yy + 0.5 - y[2]
        a = ((y[1] - y[2]) * dx + (x[2] - x[1]) * dy) / area
        b = ((y[2] - y[0]) * dx + (x[0] - x[2]) * dy) / area
        c = 1 - a - b
        z = a * front[ids[0]] + b * front[ids[1]] + c * front[ids[2]]
        depths = depth_buffer[y0:y1, x0:x1]
        keep = (a >= 0) & (b >= 0) & (c >= 0) & (z > depths)
        depths[keep] = z[keep]
        pixels = rgba[y0:y1, x0:x1]
        pixels[keep, :3] = (a[keep, None] * color[ids[0]] + b[keep, None] * color[ids[1]] +
                             c[keep, None] * color[ids[2]]).clip(0, 255).astype(np.uint8)
        pixels[keep, 3] = 255
    image = Image.fromarray(rgba).resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS)
    return image, (left, bottom, w, h)


def support_trunk(image):
    # A deciduous trunk can become narrower than half a mip texel long before
    # its crown disappears. Extend coverage with its actual bark colour only
    # on narrow, connected stem rows below the crown.
    pixels = np.array(image)
    for row in pixels[HEIGHT // 3:]:
        solid = np.flatnonzero(row[:, 3] >= 160)
        if not len(solid) or solid[-1] - solid[0] >= 9:
            continue
        middle = (solid[0] + solid[-1]) // 2
        lo, hi = max(0, middle - 4), min(WIDTH, middle + 5)
        for column in range(lo, hi):
            distance = max(int(solid[0]) - column, column - int(solid[-1]), 0)
            alpha = 215 - 17 * distance
            if row[column, 3] < alpha:
                nearest = min(max(column, int(solid[0])), int(solid[-1]))
                row[column, :3] = row[nearest, :3]
                row[column, 3] = alpha
    return Image.fromarray(pixels)


def bake(path):
    mesh = source(path)
    positions, normals, uvs, indices = [], [], [], []
    atlas = Image.new("RGBA", (WIDTH * 2, HEIGHT))
    for i, (right, front) in enumerate([((1, 0, 0), (0, 0, 1)), ((0, 0, -1), (1, 0, 0))]):
        right = np.asarray(right)
        image, (left, bottom, w, h) = project(mesh, right, front)
        if path.stem in ("oak", "birch", "maple"):
            image = support_trunk(image)
        atlas.paste(image, (i * WIDTH, 0))
        mask = np.asarray(image)[:, :, 3] > 30
        rows = np.array([0, HEIGHT // 4, HEIGHT // 2, 3 * HEIGHT // 4, HEIGHT])
        bands = []
        for lo, hi in zip(rows, rows[1:]):
            occupied = np.where(mask[lo:hi].any(axis=0))[0]
            bands.append((max(0, occupied.min() - 2), min(WIDTH, occupied.max() + 3)))
        first = len(positions)
        for row_index, row in enumerate(rows):
            adjacent = bands[max(0, row_index - 1):row_index + 1]
            for col in (min(a for a, _ in adjacent), max(b for _, b in adjacent)):
                point = right * (left + w * col / WIDTH)
                point[1] = bottom + h * (1 - row / HEIGHT)
                positions.append(point)
                normals.append(front)
                uvs.append(((i * WIDTH + col) / (WIDTH * 2), row / HEIGHT))
            if row_index:
                start = first + 2 * (row_index - 1)
                indices.extend((start, start + 2, start + 1, start + 1, start + 2, start + 3))
    image_bytes = io.BytesIO()
    atlas.save(image_bytes, format="PNG", optimize=True)
    data = dict(pos=np.array(positions), nrm=np.array(normals), uv=np.array(uvs), idx=np.array(indices, np.uint32))
    material = {"alphaMode": "MASK", "alphaCutoff": 0.45, "doubleSided": True,
                "pbrMetallicRoughness": {"metallicFactor": 0, "roughnessFactor": 1}}
    out = path.with_suffix(".impostor.glb")
    write_glb(out, out.stem, data, material, image_bytes.getvalue())
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("models", nargs="+", type=Path)
    outputs = [bake(p) for p in parser.parse_args().models]
    subprocess.run([sys.executable, str(TOOLS / "etcpack.py"), *outputs], check=True)
