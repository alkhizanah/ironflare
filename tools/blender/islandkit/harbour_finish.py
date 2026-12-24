"""Finish the pre-painted harbour kit. Use --input on a first-pass assets
snapshot and --output on a separate staging assets directory. Only changed
GLBs, version-2 AO sidecars and the matching harbour atlas are emitted.
"""

import argparse
import json
import struct
from pathlib import Path

import numpy as np

from harbour import ATLAS_SIZE, PARTS, accessor, atlas

# Mirror the architecture in village.houses and arch.fill. Axes in glTF
# are y-up, with the first face looking down positive z.
HOUSES = {
    "cube1": (1, 0), "cube1b": (1, 1), "cube1c": (1, 2), "cube1p": (1, 1),
    "cube2": (2, 0), "cube2b": (2, 1), "cube2c": (2, 2), "cube3": (3, 3),
    "dome1": (1, 0), "dome2": (2, 0),
}
PAINT = {
    "cube1b": (66, 130, 96), "cube2b": (66, 130, 96), "cube3": (46, 136, 145),
    "cube1c": (176, 85, 55), "cube2c": (177, 127, 59),
}
HOMES = HOUSES.keys() | {"boathouse", "arch", "cave1"}
FLOWERS = {"cube1p", "bougain", "geranium"}
MASONRY = {"windmill", "stair", "block", "parapet", "swall", "quay"}


def openings(name):
    """Face index, wall depth, centre, sill, width and height."""
    if name in HOUSES:
        floors, spin = HOUSES[name]
        for floor in range(floors):
            for i, fraction in enumerate((0.76, 0.50, 0.23)):
                yield (i + spin + floor) % 4, 2.14, (fraction - 0.5) * 4.28, 1.08 + floor * 3.3, 0.74, 1.05
    elif name == "boathouse":
        for face in (1, 3):
            for centre in (-1.728, 1.728):
                yield face, 2.12, centre, 1.65, 0.6, 0.7
        yield 2, 4.32, 0.0, 1.7, 0.75, 0.9
    elif name == "cave1":
        yield 0, 2.14, 1.28, 1.05, 0.60, 0.62
        yield 1, 2.14, -0.94, 1.10, 0.55, 0.65
    elif name == "arch":
        for face in (1, 3):
            yield face, 2.14, 0.0, 1.20, 0.62, 0.80


def texel(x, y):
    return np.rint(([1542.5, 518.5] + np.column_stack((x, y)) * (499 / 512)) / ATLAS_SIZE * 65535)


def house(name, far, pos, normal, faces, rgb, uv, ao):
    x, y, z = pos.T
    sides = ((x, z), (-z, x), (-x, -z), (z, -x))
    # Give adjoining panels of the same limewash a consistent pigment.
    # Several wide polygons stop exactly at the height of the openings.
    # An occluded sample on a jamb used to shade the entire adjoining wall
    # up to this T-junction. Keep the contact on the inset face instead.
    for face, (_, depth) in enumerate(sides):
        wall = (2.12 if face % 2 else 4.32) if name == "boathouse" else 2.14
        plane = (np.abs(depth - wall) < .001)[faces].all(1)
        idx = np.unique(faces[plane])
        idx = idx[rgb[idx].min(1) > 195]
        rgb[idx] = 243 - 8 * np.exp(-y[idx, None] * 3)
        ao[idx] = (ao[idx] & 15) | np.where(y[idx] < .2, 13 << 4, 14 << 4).astype(np.uint8)
    # The undersides of sills, balcony brackets and roof coping stay cool.
    rgb[normal[:, 1] < -.65] *= [.78, .82, .87]
    for face, wall, centre, sill, width, height in openings(name):
        along, depth = sides[face]
        dx, dy = along - centre, y - sill
        flat = (np.abs(depth - wall - (.045 if far else -.169)) < .001)
        opening = flat & (abs(dx) <= width / 2 + .001) & (dy >= -.001) & (dy <= height + .001)
        inset = 0 if far else .07
        glass = opening & (abs(dx) <= width / 2 - inset + .001)
        glass &= (dy >= inset - .001) & (dy <= height - inset + .001)
        pane = glass[faces].all(1)
        if not far:
            # The projecting mullion is also inside these bounds.
            pane &= np.ptp(dx[faces], axis=1) > .10
        if pane.sum() != (2 if far else 6):
            raise ValueError(f"{name} face {face} sill {sill} has {pane.sum()} pane triangles")
        idx = np.unique(faces[pane])
        if np.isin(faces[~pane], idx).any():
            raise ValueError(f"Shared pane vertices in {name}")
        u = dx[idx] / (width - 2 * inset) + .5
        v = 1 - (dy[idx] - inset) / (height - 2 * inset)
        uv[idx] = texel(348 + 127 * u, 174 + 223 * v)
        rgb[idx] = (195 if far else 248) - 7 * (face % 3)
        # Preserve the recess without a diagonal across the original pair
        # of highlight triangles. The chart already includes sash shadow.
        ao[idx] = (ao[idx] & 15) | ((14 if far else 12) << 4)
        if not far:
            # The old color classifier sampled a scaled-down shutter image
            # on each jamb and even on the 7 cm mullion. Use a painted sash.
            frame = np.unique(faces[opening[faces].all(1) & ~pane])
            uv[frame] = texel(499, 499)
            color = np.array(PAINT.get(name, (38, 78, 112)))
            rgb[frame] = color * (1.14 - .37 * dy[frame, None] / height)
            reveal = (abs(dx) <= width / 2 + .001) & (dy >= -.001) & (dy <= height + .001)
            reveal &= (depth >= wall - .171) & (depth <= wall + .001)
            returns = reveal[faces].all(1) & (np.ptp(depth[faces], axis=1) > .16)
            jamb = np.unique(faces[returns])
            rgb[jamb] *= 1 - 1.35 * np.clip(wall - depth[jamb, None], 0, .17)
        if name in PAINT:
            # Non-blue paint used to fall through to the plaster chart.
            for sign in (-1, 1):
                u = (dx * sign - width / 2 - .10) / (width * .46)
                v = 1 - (dy if far else dy + .02) / (height if far else height + .04)
                board = (np.abs(depth - wall - (.045 if far else .055)) < .001)
                board &= (u >= -.001) & (u <= 1.001) & (v >= -.001) & (v <= 1.001)
                board = np.unique(faces[board[faces].all(1)])
                if len(board) != 4:
                    raise ValueError(f"{name} missing shutter")
                uv[board] = texel(160 + 159 * v[board], 400 + 87 * (1 - u[board]))
                rgb[board] = np.array(PAINT[name]) * 1.17
                if not far:
                    slat = (u > 0) & (u < 1) & (v > 0) & (v < 1) & (depth > wall + .049) & (depth < wall + .073)
                    slat = np.unique(faces[slat[faces].all(1)])
                    uv[slat] = texel(499, 499)
                    rgb[slat] = np.array(PAINT[name]) * (1.05 + .24 * normal[slat, 1, None])


def finish(path, output):
    name = path.name.split(".")[0]
    data = bytearray(path.read_bytes())
    length = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:20 + length])
    mesh = doc["meshes"][0]["primitives"][0]

    def read(i):
        return accessor(doc, data, 28 + length, i)

    attrs = {k: read(i) for k, i in mesh["attributes"].items()}
    faces = read(mesh["indices"]).reshape(-1, 3)
    node = doc["nodes"][0]
    if attrs["TEXCOORD_0"].dtype == np.float32:
        return  # Photo foliage and its impostors bind separate images.
    pos = attrs["POSITION"] * np.array(node["scale"]) + node.get("translation", [0, 0, 0])
    normal = attrs["NORMAL"].astype(float) / 127
    color = attrs["COLOR_0"][:, :3]
    rgb = color.astype(float)
    uv = attrs["TEXCOORD_0"]
    chart = (uv / 65535 * ATLAS_SIZE - [1542.5, 518.5]) * (512 / 499)
    if name in PARTS:
        # Check every original atlas user, including those left untouched.
        for lo, hi in (((340, 166), (484, 406)), ((152, 392), (328, 496))):
            overlap = (chart[faces].min(1) < hi) & (chart[faces].max(1) > lo)
            if overlap.all(1).any():
                raise ValueError(f"Occupied trim chart in {path}")
    x, y, z = pos.T
    up = normal[:, 1]
    if name in HOMES:
        sidecar = path.with_suffix(".ao")
        ao = np.fromfile(sidecar, np.uint8)
        if len(ao) != len(pos) + 1 or ao[0] != 2:
            raise ValueError(f"Invalid version or length for {sidecar}")
        house(name, ".lod2." in path.name, pos, normal, faces, rgb, uv, ao[1:])
        ao.tofile(output / sidecar.name)
    if name in FLOWERS:
        petal = ((chart >= (160, 218)) & (chart <= (320, 378))).all(1)
        variation = .95 + .16 * up + .08 * np.sin(8 * x + 4 * y - 2 * z)
        rgb[petal] *= variation[petal, None] * [1.24, .81, 1.06]
    if name == "light":
        # Preserve the lamp's separate metal and paint layer codes.
        band = ((abs(y - 2.55) < .001) | (abs(y - 3) < .001)) & (rgb[:, 2] > rgb[:, 0])
        rgb[band] *= [.56, .81, 1.11]
        rgb[(y >= 5.49) & (rgb[:, 2] > rgb[:, 0])] *= [.73, .92, 1.08]
        lamp = (y > 4.62) & (y < 5.43) & (rgb[:, 0] > 115)
        rgb[lamp] = np.where(y[lamp, None] > 5, [132, 118, 91], [225, 180, 95])
        rgb[(y < .65) & (up < .5)] *= [.76, .80, .84]
        rgb[(y > 3.99) & (y < 4.31) & (up < -.15)] *= [.70, .74, .79]
    if name in MASONRY:
        # Shaded mortar returns, damp sea wall and a darker line at the
        # foot of each flight. No extra darkening on the walking surfaces.
        rgb[up < -.4] *= [.75, .79, .83]
        base = np.clip(-y / 1.5, 0, 1) if name == "quay" else np.clip(1 - y / .65, 0, 1)
        rgb *= 1 - (base * (up < .45))[:, None] * [.21, .17, .13]
        if name == "windmill":
            rgb[(y > 6.70) & (y < 6.86)] *= [.75, .80, .85]
        if name == "stair":
            rgb[(abs(up) < .15) & (abs(x) < 1.5)] *= [.82, .85, .88]
    if name in {"pot", "jar"}:
        rgb *= (1 - .24 * np.clip(1 - y / .33, 0, 1) - .09 * np.maximum(-up, 0))[:, None]
    color[:] = np.rint(np.clip(rgb, 0, 255))
    if data != path.read_bytes():
        (output / path.name).write_bytes(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.input.resolve() == args.output.resolve():
        parser.error("Stage the painted meshes separately from their inputs.")
    dest = args.output / "props/islands"
    dest.mkdir(parents=True, exist_ok=True)
    for path in sorted((args.input / "props/islands").glob("*.glb")):
        if path.name.split(".")[0] in set(PARTS) | {"light"}:
            finish(path, dest)
    atlas(args.output / "textures", ground=False)


if __name__ == "__main__":
    main()
