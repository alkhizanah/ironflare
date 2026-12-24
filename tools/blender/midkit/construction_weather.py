"""Apply the original grade in place, or finish pregraded prop exports with --detail.

Detail operates on the existing RGB stream after construction_cargo (aba9fb26). Material
selectors, UVs, positions, normals and indices stay exactly as exported.
"""
import argparse
import json
from pathlib import Path
import struct
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "islandkit"))
from harbour import accessor

TARGETS = {
    "pilewall": {215: (102, 72, 58)},
    "core": {104: (136, 134, 129)},
    "spoil": {143: (108, 97, 84)},
    "tplate": {215: (114, 117, 118)},
}


def grade(path, groups):
    data = bytearray(path.read_bytes())
    length = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:20 + length])

    for mesh in doc["meshes"]:
        for primitive in mesh["primitives"]:
            rgba = accessor(doc, data, 28 + length, primitive["attributes"]["COLOR_0"])

            for code, target in groups.items():
                mask = rgba[:, 3] == code

                if not mask.any():
                    continue

                color = rgba[mask, :3].astype(float)
                mean = color.mean(0)

                rgba[mask, :3] = np.rint(np.clip(color * (np.array(target) / np.maximum(mean, 1)), 0, 255))

    path.write_bytes(data)


STRUCTURES = {"tower", "tower2", "core", "crane", "silo", "frame", "framebay", "pilewall", "cabins"}
MATERIALS = {"pipes", "blocks", "precast", "vault", "pallet", "timber", "spool", "formwork", "rebar",
             "rebarmat", "starter", "scaffold", "scafstack", "hoarding", "drums", "sandbags", "wrap", "bag"}
EQUIPMENT = {"lamp", "lights", "genset", "mixer", "skip", "fence", "barrier", "pedbar", "cone", "ibc"}


def weather(name, p, normal, rgba):
    x, y, z = p.T
    ny = normal[:, 1]
    up = np.maximum(ny, 0)
    down = np.maximum(-ny, 0)
    # Wear follows the existing chamfers. Use a smooth response on rounded
    # sections, where a hard normal threshold would introduce banding.
    chamfer = np.clip((1 - np.abs(normal).max(axis=1)) * 3.5, 0, 1)
    color = rgba[:, :3].astype(float)
    code = rgba[:, 3]
    red, green, blue = color.T.copy()
    paint = code == 120
    safety = paint & (red > 1.27 * blue) & (green > 1.23 * blue) & (red > 118)
    concrete = np.isin(code, [40, 104])
    steel = np.isin(code, [24, 151, 215])
    wood = np.isin(code, [32, 88, 96, 135, 207])
    # Coordinates are in local metres and shared by every LOD.
    runoff = .5 + .28 * np.cos(2.64*x + 1.97*z) + .22 * np.sin(6.8*x - 4.1*z)
    toe = np.clip(1 - np.maximum(0, y) / .38, 0, 1) * (.52 + .48 * runoff)
    if name in ("crane", "silo"):
        # Footings were exported with the machinery's paint selector.
        concrete |= (y <= (.901 if name == "crane" else .161)) & (np.abs(x) > 0.8) & (np.abs(z) > .8)
        steel |= paint & ~safety & (red < 114) & ~concrete
    elif name in ("frame", "framebay", "rebarmat", "starter", "rebar", "scafstack"):
        steel |= paint & ~safety
    steel &= ~concrete
    enamel = paint & ~steel & ~concrete

    # Broad formwork shadow, a pale exposed aggregate lip and a cooler soffit.
    if concrete.any():
        brightness = color @ [.25, .62, .13]
        cement = brightness[:, None] * [1.04, 1.018, .975]
        cement *= (1.035 + .065 * up + .14 * chamfer - .08 * runoff - .13 * toe)[:, None]
        cement *= 1 - down[:, None] * [.16, .105, .105]
        if name in ("tower", "tower2"):
            # Match the 300 mm slabs, 100 mm lower band and 120 mm column
            # shoes in construction_tall.py. Keep the wide floor field quiet.
            floor = (y - .30 + .001) % 3.6
            band = (floor >= 3.29) & (floor <= 3.41) & (np.abs(ny) < .3)
            lip = (floor < .015) & (np.abs(ny) < .3)
            cement[band] *= [.76, .80, .84]
            cement[lip] *= 1.11
            # Lime residue separates sheltered slab undersides from wet edges.
            under = (down > .9) & (y > 2)
            cement[under] *= [.96, 1.05, .96]
        color[concrete] = cement[concrete]

    # Zinc catches on exposed folded edges. Oxide collects in protected
    # lower flanges and on the wet bases of the sheet piling.
    if steel.any():
        oxidized = steel & ((red > 1.12 * blue) | (name == "pilewall"))
        zinc = steel & ~oxidized
        color[zinc] *= [.91, 1.04, 1.105]
        color[oxidized] *= [1.18, .98, .86]
        color[steel] *= (1 + .16 * up + .17 * chamfer - .11 * down - .12 * toe)[steel, None]
        if name == "pilewall":
            # Distinguish recessed gray sheet sections from rusted tie beams.
            color[code == 151] *= [.74, .96, 1.12]
            color[code == 215] *= [1.11, 1.04, .98]

    if enamel.any():
        # Faded edges and shaded faces retain the original equipment livery.
        color[enamel] *= (1 + .09 * up - .12 * down + .075 * chamfer)[enamel, None]
        color[safety] *= [1.10, 1.075, .81]
        if name == "silo":
            # Residue below the two collars and the upper rim follows the
            # existing lathe rings instead of painting arbitrary stripes.
            rings = np.minimum.reduce([np.abs(y - h) for h in (7.30, 10.30, 13.35)])
            tank = enamel & (np.hypot(x, z) > 1.52) & ~safety & (red > 135)
            color[tank] *= (1.07 - np.exp(-rings / .12) * (.08 + .13 * runoff))[tank, None]
        if name in ("tower", "tower2", "crane", "scaffold", "formwork", "genset", "mixer"):
            color[safety] *= [1.035, 1.06, .86]
        if name in ("crane", "cabins"):
            color[code == 80] *= [1.03, 1.26, 1.41]

    if wood.any():
        # Lighter sawn ends, honey-coloured treated ply and a darker underside.
        color[wood] *= [1.12, 1.045, .92]
        color[wood] *= (1 + .12 * up - .13 * down - .09 * toe)[wood, None]
        color[code == 96] *= [1.06, 1.10, 1.12]
    if name in ("sandbags", "bag", "wrap"):
        color *= (1 + .10 * up - .14 * down - .13 * toe)[:, None]

    # Fine dirt belongs to the material tile. Keep broad variation sparse and
    # quantise the baked tint to avoid spending packed bytes on invisible noise.
    contact = np.isin(code, [8, 120, 183, 207]) & ~concrete
    dust = .16 * toe[contact, None]
    color[contact] += ([134, 116, 91] - color[contact]) * dust
    rgba[:, :3] = np.clip(np.rint(color / 3) * 3, 0, 255)


def detail(source, output):
    data = bytearray(source.read_bytes())
    length = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:20 + length])
    for mesh in doc["meshes"]:
        for primitive in mesh["primitives"]:
            attrs = primitive["attributes"]
            fields = [accessor(doc, data, 28 + length, attrs[k]) for k in ("POSITION", "NORMAL", "COLOR_0")]
            weather(source.name.split(".")[0], *fields)
    output.write_bytes(data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("props", type=Path)
    parser.add_argument("--detail", type=Path, metavar="OUTPUT", help="Finish an already graded kit")
    args = parser.parse_args()
    if args.detail:
        args.detail.mkdir(parents=True, exist_ok=True)
        for path in sorted(args.props.glob("*.glb")):
            if path.name.split(".")[0] in STRUCTURES | MATERIALS | EQUIPMENT:
                detail(path, args.detail / path.name)
    else:
        for name, groups in TARGETS.items():
            for path in sorted(args.props.glob(name + ".glb")) + sorted(args.props.glob(name + ".lod*.glb")):
                grade(path, groups)
                print("graded", path.name)
