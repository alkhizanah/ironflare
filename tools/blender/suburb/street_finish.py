"""Apply the street facade pass to a finished Suburb kit after facades.py.

Provide the original props/japan directory and a separate output directory.
Update vertex pigments, sash UVs and greenhouse glazing. Reuse the original
geometry and version-2 ambient occlusion sidecars.
"""

import argparse
import json
from pathlib import Path
import struct
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "islandkit"))
from harbour import accessor

BUILDINGS = {"corner", "konbini", "shop2", "shop3", "wide", "barhut", "parlour", "tower", "apartment"}
TIMBER = {"bench", "crate", "ramen", "firewood", "shed", "compost"}
METAL = {"ac", "bikerack", "meter", "guardrail", "vending", "postbox", "toolshed", "shutter"}
STONE = {"blockwall", "stonefence"}
TREES = {"cherry", "tree", "maple", "bush"}
PLANTS = {"olive", "planter", "potted", "bed"}
PROPS = TIMBER | METAL | STONE | TREES | PLANTS | {"awning", "greenhouse"}


def building(name, p, n, layer, rgb, uv, triangles):
    x, y, z = p.T
    top = np.maximum(n[:, 1], 0)
    underside = np.maximum(-n[:, 1], 0)
    wall = (layer == 2) | (layer == 26)
    # The foundation sticks out 5 cm past the main wall. Locate the outside
    # planes after the asset exporter's centering transform.
    foot = p[y < .14]
    dx = np.minimum(x - foot[:, 0].min(), foot[:, 0].max() - x) - .05
    dz = np.minimum(z - foot[:, 2].min(), foot[:, 2].max() - z) - .05
    depth = np.minimum(dx, dz)
    reveal = (dx < .26) & (np.abs(n[:, 2]) > .7) | (dz < .26) & (np.abs(n[:, 0]) > .7)
    # A jamb spans the wall depth. Reject front faces whose end points
    # merely touch the side elevation at an outside corner.
    span = np.ptp(depth[triangles], axis=1)
    jamb = (span > .09) & (span < .29) & reveal[triangles].all(1)
    reveal[:] = False
    reveal[triangles[jamb]] = True
    reveal &= wall & (y > .2) & (depth > -.015)
    rgb[reveal] *= (.74 - .22 * np.clip(depth[reveal, None] / .2, 0, 1))
    # Keep the vertical walls quiet. Work on the projecting storey bands,
    # their recessed undersides and the low contact seam at the plinth.
    rgb[wall] *= (1. + .065 * top - .27 * underside)[wall, None]
    plinth = wall & (y < .20)
    rgb[plinth] *= (.69 + .19 * np.clip(y[plinth, None] / .18, 0, 1))
    if name in {"corner", "shop3"}:
        for bottom in (3.12, 5.92):
            band = wall & (depth < -.025) & (y >= bottom - .03) & (y < bottom + .21)
            lip = np.clip((y[band] - bottom) / .18, 0, 1)
            rgb[band] *= (.75 + .23 * lip[:, None])
    if name == "corner":
        # This AC unit is part of corner.glb. Separate the housing from its
        # darker fan and louvers. The rear edge meets the wall at z = 1.61.
        unit = wall & (x < -.99) & (x > -1.85) & (y > 3.44) & (y < 4.06) & (z > 1.60)
        rgb[unit] = (200, 201, 195) * (
            .96 + .13 * top - .19 * underside - .18 * np.clip((1.81-z) / .20, 0, 1)
        )[unit, None]
    if name in {"tower", "apartment"}:
        # The slab is common to all balconies, directly below each 2.8 m
        # landing. Sky-facing concrete lips stay separate from their soffits.
        slab = (layer == 10) & (y > 2.5)
        rgb[slab] *= (.98 + .17 * top - .23 * underside)[slab, None]
        soffit = wall & (underside > .8)
        rgb[soffit] *= (.93, .98, 1.05)
    if name in {"shop2", "wide", "barhut"}:
        tile = np.isin(layer, [34, 38])
        rgb[tile] *= (.93, .99, 1.07)
        rgb[tile] *= (1 + .09 * top - .13 * underside)[tile, None]
        rgb[layer == 8] *= (1.14, 1.08, 1.01)
    # The display's lower infill was classified as exterior plaster. Select
    # the panels by their original sill and transom heights in jp.glassfront.
    lo = y[triangles].min(1)
    hi = y[triangles].max(1)
    panels = ((lo > .20) & (lo < .27) & (hi > 1.26) & (hi < 1.52)
              & wall[triangles].all(1))
    panel = np.unique(triangles[panels])
    rgb[panel] = (151, 147, 139) * (.78 + .15 * y[panel, None])
    metal = np.isin(layer, [10, 12, 30])
    rgb[metal] *= (.91 + .32 * top - .19 * underside)[metal, None]
    # Kick plates, recessed mullions and projecting upper sills use different
    # finishes even though they originally shared a single flat pigment.
    mullion = (layer == 30) & (y < 2.55) & (depth > .04)
    rgb[mullion] *= .52
    sill = (layer == 12) & (y > 3.25) & (depth < -.01)
    rgb[sill] *= (.96 + .26 * top - .2 * underside)[sill, None]
    glass = (layer == 18) | (layer == 20) | ((layer == 16) & (rgb[:, 2] > rgb[:, 0]))
    # The head and sill are separate 0..1 panels. Avoid two stacked sky
    # gradients. Add restrained orientation and bay variation in their place.
    across = np.where(np.abs(n[:, 0]) > .6, z, x)
    warmth = np.cos(across * 1.2 + np.floor(y / 3.05) * 2.2)
    value = np.where(layer == 18, 1., .10) - .25 * np.clip(uv[:, 1], 0, 1)
    rgb[glass] = ((95, 102, 106) + value[glass, None] * (25, 22, 20)
                  + warmth[glass, None] * (8, 4, -1))
    display = glass & (layer == 16)
    rgb[display] *= (.83, .91, .97)
    # The shared material reserves the rest of slice 9 for the plaster
    # surround. Keep the blind inside its padded strip at every LOD.
    blind = layer == 18
    uv[blind, 1] = (4 + 64 * np.clip(uv[blind, 1], 0, 1)) / 256


def crown(name, p, rgb, layer):
    leaf = layer == 1
    if not leaf.any():
        return
    x, y, z = p[leaf].T
    tint = rgb[leaf].mean(1)
    lo, hi = np.percentile(tint, [4, 96])
    # Modulate whole branches in object space. Preserve the existing normal
    # and leaf detail response rather than adding high-frequency speckles.
    scale = 1. if name in TREES and name != "bush" else 3.
    mass = np.sin((2.6*x + 1.4*y)*scale) * np.cos((2.4*z - .9*y)*scale)
    height = (y - y.min()) / max(.01, np.ptp(y))
    tone = np.clip(.49 * (tint-lo) / max(1., hi-lo) + .32 * height + .22 * mass + .08, 0, 1)
    base, sun = {
        "cherry": ((149, 80, 99), (242, 197, 202)),
        "tree": ((47, 70, 46), (152, 174, 101)),
        "maple": ((95, 33, 25), (217, 96, 56)),
        "bush": ((42, 64, 38), (140, 167, 91)),
    }.get(name, ((48, 72, 43), (162, 185, 87)))
    rgb[leaf] = base + tone[:, None] * np.subtract(sun, base)
    if name in PLANTS:
        planter = layer != 1
        rgb[planter] *= (.83 + .18 * np.clip(p[planter, 1:2] / .43, 0, 1))


def bake(path, out):
    data = bytearray(path.read_bytes())
    size = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:20 + size])
    mesh, = doc["meshes"]
    primitive, = mesh["primitives"]

    def stream(key):
        return accessor(doc, data, 28 + size, primitive["attributes"][key])

    color = stream("COLOR_0")
    maximum = np.iinfo(color.dtype).max
    rgb = color[:, :3].astype(float) * (255 / maximum)
    layer = np.rint(color[:, 3].astype(float) * (64 / maximum)).astype(int)
    p, n = stream("POSITION"), stream("NORMAL")
    triangles = accessor(doc, data, 28 + size, primitive["indices"]).reshape(-1, 3)
    name = path.name.split(".")[0]
    if name == "greenhouse":
        # The greenhouse shares glass slice 10 with the high street but has
        # physical glazing bars. Fit its continuous metre projection inside
        # one quiet pane so the sash and blind never tile across the roof.
        pane = layer == 20
        if not pane.any():
            return
        # The roof and walls have real bars but no transparent draw. Let the
        # sloped panes carry the blue skylight. Lower panes pick up the beds.
        x, h, z = p[pane].T
        sky = np.clip((h - 1.3) / 2.95, 0, 1)
        bed = np.clip((1.9 - h) / 1.4, 0, 1)
        pigment = rgb[pane] * (1.02 + .36 * sky - .21 * bed)[:, None]
        pigment += sky[:, None] * (7, 8, 17) + bed[:, None] * (1, 12, -6)
        pigment *= (1 + .055 * np.cos(2.7 * z - .43 * x))[:, None]
        color[pane, :3] = np.rint(np.clip(pigment, 0, 255) / 4).clip(0, 63) * (4 * (maximum // 255))
        if "TEXCOORD_0" not in primitive["attributes"]:
            # LOD3 has no UV channel. Use the untextured pigment sentinel
            # instead of sampling the dark frame at (0, 0) for every pane.
            if np.any(pane[triangles].any(1) != pane[triangles].all(1)):
                raise ValueError(f"{path} splits a pane across material IDs")
            color[pane, 3] = maximum
        else:
            uv = stream("TEXCOORD_0")
            along = np.where(np.abs(n[pane, 2]) > .7, x / 3.84, z / 6.12)
            uv[pane] = np.rint(np.column_stack((.25 + .38 * along, .92 - .202 * h)) * 1024) / 1024
        (out / path.name).write_bytes(data)
        return
    if name in BUILDINGS:
        if "TEXCOORD_0" in primitive["attributes"]:
            building(name, p, n, layer, rgb, stream("TEXCOORD_0"), triangles)
        else:
            color[layer == 18, 3] = maximum
    elif name in TREES | PLANTS:
        crown(name, p, rgb, layer)
    else:
        x, y, z = p.T
        top = np.maximum(n[:, 1], 0)
        under = np.maximum(-n[:, 1], 0)
        if name == "awning":
            rgb *= (1 + .03 * top - .31 * under + .045 * np.sin(12*x + 7*z))[:, None]
        elif name in TIMBER:
            timber = layer == 8
            rgb[timber] *= (1.15, 1.10, 1.03)
            rgb[timber] *= (1 + .056 * np.cos(np.round(8*y)*2.6) + .09 * top - .19 * under)[timber, None]
        elif name in METAL:
            rgb *= (1.01 + .14 * top - .24 * under)[:, None]
            if name != "ac":
                rgb *= (1 - .15 * np.clip(1-y/.21, 0, 1))[:, None]
        elif name in STONE:
            damp = np.clip(1 - y / (.4 + .09*np.sin(3*x + z)), 0, 1)
            rgb *= (1.06 + .05 * top - .15 * under)[:, None]
            rgb *= 1 - damp[:, None] * (.14, .07, .12)
    # Use a seven-code RGB step to limit variation below the detail grain.
    # This keeps material edits affordable after the kit's Zstandard pack.
    color[:, :3] = np.rint(np.clip(rgb, 0, 252) / 7) * (7 * (maximum // 255))
    (out / path.name).write_bytes(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.source.resolve() == args.output.resolve() or not args.source.is_dir():
        parser.error("Pass an existing source and a separate output directory")
    args.output.mkdir(parents=True, exist_ok=True)
    for path in sorted(args.source.glob("*.glb")):
        if path.name.split(".")[0] in BUILDINGS | PROPS and ".impostor." not in path.name:
            bake(path, args.output)


if __name__ == "__main__":
    main()
