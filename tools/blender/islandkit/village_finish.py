"""Final Islands material pass after coastal_detail. Stage separately, then overlay.

Repack the 256 px door tile. The old doors sampled a pair of doors complete
with hinges on each 14 cm plank. Fit the new joinery in wall coordinates
so the mouldings cross the original planks at all three LODs.
"""

import argparse
import json
import struct
from pathlib import Path

import numpy as np
from coastal_detail import charts, rgb
from harbour import ATLAS_SIZE, accessor
from harbour_finish import HOUSES, PAINT, openings
from PIL import Image


def joinery():
    # A neutral enamel relief receives the house pigment at the vertices.
    # Distance to each panel edge gives a mitred moulding with a recessed
    # centre, a narrow bead and a broad sloping bevel.
    rng = np.random.default_rng(703)
    y, x = np.mgrid[:240, :120].astype(float)
    edge = np.minimum.reduce([x, 119 - x, y, 239 - y])
    height = np.clip(edge - 7, 0, 3)
    groove = np.zeros_like(x)
    for a in (17, 64):
        for top, bottom in ((18, 105), (130, 171), (182, 218)):
            d = np.minimum.reduce([x - a, a + 38 - x, y - top, bottom - y])
            height += (
                1.7 * np.exp(-(((d - 1) / 1.6) ** 2)) - np.clip(d - 2, 0, 3) + np.clip((d - 7) * 0.7, 0, 2)
            )
            groove += 72 * np.exp(-(((d - 5) / 1.7) ** 2)) + 50 * np.exp(-(((d + 1) / 1.2) ** 2))
    dy, dx = np.gradient(height)
    grain = x + 0.7 * np.sin(y / 22 + x / 10)
    paint = 202 + 5 * np.cos(grain * 1.8) + 4 * np.cos(grain / 3) + rng.normal(0, 4, x.shape)
    paint += (dx * 31 + dy * 56) - groove - 90 * np.exp(-np.abs(edge - 8) / 1.3)
    paint *= 1 - 0.26 * np.exp(-edge / 4) - 0.13 * np.exp(-(239 - y) / 13)
    # Iron strap hinges with domed fasteners.
    for row in (13, 117, 225):
        strap = (x >= 7) & (abs(y - row) < 3) & (x + abs(y - row) <= 29)
        paint[strap] = 68 - 14 * (y[strap] - row)
        for col in (11, 22):
            paint += 142 * np.exp(-((x - col) ** 2 + (y - row + 0.5) ** 2) / 1.4)
    return rgb(np.repeat(paint[:, :, None], 3, axis=2))


def rush():
    # Four triangular fields of bundled rushes turn at the diagonal joins.
    y, x = np.mgrid[:112, :112].astype(float) - 55.5
    across = np.maximum(abs(x), abs(y))
    along = np.minimum(abs(x), abs(y))
    twist = np.cos(1.32 * along + 0.85 * across)
    shade = 185 + 23 * np.sin(across * 1.36) + 14 * twist + 8 * np.cos(across * 0.5)
    shade -= 47 * np.exp(-(((across - along) / 1.4) ** 2)) + 32 * np.exp(-(55.5 - across) / 4)
    return rgb(shade[:, :, None] * [1.17, 0.96, 0.64])


def hatch():
    # Rolled end seam and a bolted inspection plate on the water cylinder.
    y, x = np.mgrid[:112, :112].astype(float) - 55.5
    r = np.hypot(x, y)
    h = np.clip(51 - r, 0, 5) * 0.5 + np.clip(29 - r, 0, 2) + np.clip(20 - r, 0, 1.5)
    for a in np.arange(8) * np.pi / 4:
        bolt = np.hypot(x - 24 * np.cos(a), y - 24 * np.sin(a))
        h += np.clip(2.5 - bolt, 0, 1.8)
    dy, dx = np.gradient(h)
    shade = 188 + 69 * dy + 38 * dx - 0.55 * y
    for radius in (20, 29, 48):
        shade -= 71 * np.exp(-(((r - radius) / 1.1) ** 2))
    return rgb(shade[:, :, None] * [0.81, 0.94, 1.0])


def tile():
    out = Image.new("RGB", (256, 256))
    for a, b, image in ((0, 0, joinery()), (136, 0, rush()), (136, 128, hatch())):
        pad = np.pad(np.asarray(image), ((8, 8), (8, 8), (0, 0)), mode="edge")
        out.paste(Image.fromarray(pad), (a, b))
    return out


def doors(name):
    # Face, depth, centre, bottom, width and height from village.house.
    if name in HOUSES:
        count, spin = HOUSES[name]
        for level in range(count):
            for i, side in ((0, -1), (2, 1)):
                yield (
                    (i + spin + level) % 4,
                    1.971,
                    0.8132 * side,
                    level * 3.3 + (0.14 if level else 0),
                    1,
                    2 if level else 2.22,
                )
    elif name == "boathouse":
        yield 0, 4.081, 0, 0, 2.5, 2.35
    elif name == "cave1":
        yield 0, 1.971, -0.55, 0, 1.14, 1.66
    elif name == "windmill":
        yield 0, 2.62, 0, 0.52, 1.04, 2.0


def finish(path, dest):
    name = path.name.split(".")[0]
    far = ".lod2." in path.name
    data = bytearray(path.read_bytes())
    size = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20 : 20 + size])
    mesh = doc["meshes"][0]["primitives"][0]
    node = doc["nodes"][0]
    attrs = {k: accessor(doc, data, size + 28, i) for k, i in mesh["attributes"].items()}
    faces = accessor(doc, data, size + 28, mesh["indices"]).reshape(-1, 3)
    c = attrs["COLOR_0"]
    if not np.all(c[:, 3] == 255) or "TEXCOORD_0" not in attrs:
        return
    uv = attrs["TEXCOORD_0"]
    old = uv.astype(float) / 65535 * ATLAS_SIZE
    x, y, z = (
        attrs["POSITION"] * np.array(node.get("scale", [1, 1, 1])) + node.get("translation", [0, 0, 0])
    ).T
    up = attrs["NORMAL"][:, 1].astype(float) / 127
    sides = ((x, z), (-z, x), (-x, -z), (z, -x))
    touched = np.zeros(len(x), bool)

    def select(mask):
        hit = mask[faces].all(1)
        ids = np.unique(faces[hit])
        if np.isin(faces[~hit], ids).any():
            raise ValueError(f"Chart straddles connected faces in {path.name}")
        return ids

    def paint(ids, u, v, tone):
        pixels = np.empty((len(ids), 2))
        pixels[:, 0], pixels[:, 1] = u, v
        uv[ids] = np.rint(pixels / ATLAS_SIZE * 65535)
        c[ids, :3] = np.rint(np.clip(tone, 0, 255))
        touched[ids] = True

    old_door = ((old >= (1024, 512)) & (old < (1280, 768))).all(1)
    # Two sides of a conduit and the boat shed's centre stile also picked
    # up the old door bitmap through the original automatic classifier.
    if name == "ac":
        paint(np.flatnonzero(old_door), 2029, 1005, (134, 144, 147))
    if name == "boathouse" and not far:
        paint(np.flatnonzero(old_door & (z > 4.085) & (abs(x) < 0.031)), 1640, 155, (181, 195, 207))

    for face, plane, centre, base, width, height in doors(name):
        along, depth = sides[face]
        if far and name != "windmill":
            plane = 4.365 if name == "boathouse" else 2.185
        u = 0.5 + (along - centre) / width
        v = 1 - (y - base) / height
        door = (abs(depth - plane) < 0.001) & (u > -0.001) & (u < 1.001) & (v < 1.001)
        ids = select(door & (v > -0.001))
        if not len(ids):
            raise ValueError(f"Missing door {face} at {base} in {path.name}")
        pigment = np.array(PAINT.get(name, (41, 94, 163)))
        shade = 1.22 - 0.19 * np.clip(1 - v[ids], 0, 1) - 0.09 * np.clip(v[ids] - 0.85, 0, 0.15) * 6
        paint(ids, 1032.5 + 119 * u[ids], 520.5 + 239 * np.maximum(v[ids], 0), pigment * shade[:, None])
        if not far:
            # Same brass on the entire pull, including its chamfers. Previously
            # the four narrow returns inherited the plaster/stone classifier.

            handle = (abs(along - centre - width * 0.5 + 0.2) < 0.042) & (abs(y - base - 1.06) < 0.065)
            handle &= (depth >= plane - 0.001) & (depth <= plane + 0.08)
            ids = select(handle)
            paint(ids, 2029, 1005, np.array([192, 143, 68]) * (1 + 0.28 * up[ids, None]))

    for face, wall, centre, sill, width, height in openings(name):
        if name == "cave1" or (name == "boathouse" and face != 2):
            continue
        along, depth = sides[face]
        # One five-slat shutter texture per board. Fit the raised louvres to
        # single strips of the same paint rather than repeating all five rows.
        u = (abs(along - centre) - width / 2 - 0.10) / (width * 0.46)
        v = 1 - (y - sill + (0 if far else 0.02)) / (height + (0 if far else 0.04))
        board = (u >= -0.001) & (u <= 1.001) & (v >= -0.001) & (v <= 1.001)
        ids = select(board & (abs(depth - wall - (0.045 if far else 0.055)) < 0.001))
        if len(ids) != 8:
            raise ValueError(f"Missing shutters in {path.name} face {face} at {sill}")
        pigment = np.array(PAINT.get(name, (40, 96, 164)))
        paint(ids, 1698.5 + 154 * v[ids], 908.5 + 85 * (1 - u[ids]), pigment * 1.24)
        if not far:
            ids = select(board & (depth > wall + 0.049) & (depth < wall + 0.073) & (u > 0.01) & (u < 0.99))
            shade = 1.02 + 0.26 * up[ids] + 0.075 * v[ids]
            paint(ids, 2029, 1005, pigment * shade[:, None])

    if name in ("chair", "taverna"):
        # The two taverna chairs face one another with their backs to the sea
        # and the street. Mirror the rush around their local seat centres.
        local = z - 0.015 if name == "chair" else abs(z) - 0.665
        if far:
            local = z - 0.011 if name == "chair" else abs(z) - 0.669
            ids = select((abs(y - 0.48) < 0.0004) & (up > 0.9))
            paint(ids, 1224 + 111 * x[ids] / 0.44, 568 + 111 * local[ids] / 0.422, (243, 225, 203))
        ids = select((y > 0.4799) & (y < 0.503) & (abs(x) < 0.181) & (abs(local) < 0.171))
        paint(
            ids,
            1224 + 111 * x[ids] / 0.36,
            568 + 111 * local[ids] / 0.34,
            np.array([243, 225, 203]) * (0.8 + 0.2 * up[ids, None]),
        )
    if name == "tank":
        ids = select((abs(abs(x) - 0.72) < 0.001) & (abs(attrs["NORMAL"][:, 0]) > 120))
        paint(ids, 1224 + 111 * z[ids] / 0.84, 704 - 111 * (y[ids] - 1.06) / 0.84, (223, 236, 237))
    if name == "windmill":
        # Windows follow the taper of the mill. Resolve each glazing plane
        # in tangent space so the arched fanlight continues the sky reflection.
        for offset, sill in ((1.5, 4.25), (-1.45, 3.1)):
            radius = 2.58 - (sill - 0.5) * 0.04
            angle = np.arcsin(offset / radius)
            horizontal = x * np.cos(angle) - z * np.sin(angle)
            depth = z * np.cos(angle) + x * np.sin(angle)
            bounds = (abs(horizontal) < 0.241) & (y > sill - 0.001) & (y < sill + 0.821)
            ids = select(
                bounds & ((abs(depth - radius - 0.045) < 0.0004) | (abs(depth - radius - 0.040) < 0.0004))
            )
            if not len(ids):
                raise ValueError(f"Missing mill glass in {path.name}")
            paint(
                ids, 1944 + 122 * horizontal[ids] / 0.48, 905 - 216 * (y[ids] - sill) / 0.82, (228, 238, 246)
            )
        # Project in each sail's own spar and chord directions. Both sides
        # of the bowed cloth share one uninterrupted line of stitching.
        blade = np.isclose(z[:, None], [3.39, 3.31, 3.378, 3.298], atol=0.0005).any(1)
        ids = select(blade)
        angle = np.arctan2(x[ids], y[ids] - 7.4)
        ray = (np.floor(angle / (np.pi / 4)) + 0.5) * (np.pi / 4)
        along = x[ids] * np.sin(ray) + (y[ids] - 7.4) * np.cos(ray)
        across = x[ids] * np.cos(ray) - (y[ids] - 7.4) * np.sin(ray)
        if np.any((across < -0.001) | (across > 1.39)):
            raise ValueError(f"Misaligned sail in {path.name}")
        shade = 1 - 0.17 * np.clip((3.378 - z[ids]) / 0.08, 0, 1)
        paint(
            ids, 1290 + 169 * across, 1035 + 69 * (4.75 - along), np.array([249, 237, 216]) * shade[:, None]
        )
    if name == "parasol":
        # Match the alternating linen and madder gores to the scalloped hem.
        r = np.hypot(x, z)
        fabric = np.isclose(y[:, None], [2.08, 2.062, 2.4, 2.382, 2.6, 2.582, 1.91], atol=0.0004).any(1)
        for f in faces[fabric[faces].all(1)]:
            mid = np.arctan2(z[f].mean(), x[f].mean())
            sector = int(np.floor(mid / (np.pi / 4)))
            angle = (sector + 0.5) * np.pi / 4
            cross = z[f] * np.cos(angle) - x[f] * np.sin(angle)
            tone = [219, 112, 76] if sector % 2 else [255, 252, 237]
            light = (0.93 + 0.07 * r[f]) * (1 - 0.16 * (up[f] < -0.1) - 0.14 * (y[f] < 2.0))
            paint(
                f, 1408 + 206 * cross, 788 + 140 * r[f] + 28 * (y[f] < 2.0), np.array(tone) * light[:, None]
            )
    if name == "taverna":
        # The terracotta carafe was sampling the blue timber edge.
        ids = select((np.hypot(x - 0.1, z + 0.06) < 0.051) & (y > 0.759))
        paint(ids, 1160 + 740 * (x[ids] - 0.1), 1200 - 570 * (y[ids] - 0.76), (234, 202, 180))
        ids = select((abs(y - 0.825) < 0.0004) & (up > 0.9) & (abs(z) < 0.23))
        paint(ids, 2029, 1005, (83, 47, 35))
    if name == "kafe":
        # Restore the two contrasting sets of inlaid backgammon points.
        ids = select((abs(y - 0.818) < 0.0004) & (up > 0.9))
        paint(ids, 1880 + 40 * x[ids], 1140 + 570 * z[ids], (211, 174, 132))
        for f in faces[(abs(y[faces] - 0.82) < 0.0004).all(1)]:
            col = round((x[f].mean() + 0.1705 - (0.02 if x[f].mean() > -0.03 else 0)) / 0.029)
            tone = (239, 209, 147) if col % 2 else (105, 44, 34)
            paint(f, 2029, 1005, tone)
        # Dark coffee against glazed ceramic on the near model.
        ids = select((abs(y - 0.853) < 0.0004) & (up > 0.9))
        paint(ids, 2029, 1005, (79, 50, 36))
    if (old_door & ~touched).any():
        raise ValueError(f"Unmapped former door texels in {path.name}")
    if touched.any():
        (dest / path.name).write_bytes(data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.input.resolve() == args.output.resolve():
        parser.error("Stage the results separately")
    dest = args.output / "props/islands"
    dest.mkdir(parents=True, exist_ok=True)
    for path in sorted((args.input / "props/islands").glob("*.glb")):
        finish(path, dest)
    charts(args.input / "textures", args.output / "textures", [(1024, 512, tile())])
