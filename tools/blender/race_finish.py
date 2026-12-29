"""Bake local weathering into the existing colour stream of circuit props.

Run python3 tools/blender/race_finish.py UNFINISHED_PROPS STAGING_PROPS after
generating all LODs. Use a clean export as input. Geometry, alpha (including
the sediment mask), embedded textures and AO vertex order remain unchanged.
"""
import json
import struct
import sys
from pathlib import Path

import numpy as np

from desert_race_road.terrace import TOP, smooth, view


def mix(a, b, k):
    return a + (np.asarray(b) - a) * k[:, None]


def sandstone(rgb, xyz, up, height):
    # Dip the bedding through the whole outcrop. Exposed shelves catch dust,
    # while vertical drips collect below the lips of hard beds.
    x, y, z = xyz.T
    bed = y + .045*x - .028*z + .12*np.sin(x*.83 + z*.61) + .06*np.sin(z*1.8 - x)
    lane = .54*np.sin(2.3*x + 1.24*z) + .32*np.sin(4.6*z - x*3.65 + .38*y)
    band = np.sin(bed*3.75 + .73*np.sin(bed*2.2)) + .28*np.cos(bed*8.2 + .34*lane)
    soft = smooth(.24, 1.08, band)
    worn = smooth(.12, .76, lane) * smooth(.45, 1., 1 - np.abs(up))
    ledge = smooth(.22, .9, up)
    seam = smooth(.72, 1.21, -band)
    stain = (.15*soft + .17*worn + .19*smooth(.12, .73, -up)) * (1 - ledge)
    shade = (1 - stain + .075*seam) * (.85 + .15*smooth(.01, .24, height))
    rgb = rgb * shade[:, None]
    rgb *= 1 + soft[:, None] * (.035, -.042, -.058)
    return mix(rgb, (1., .93, .86), (.15*ledge + .057*seam) * (1 - worn*.42))


def pear(rgb, xyz, uv):
    x, y, z = xyz.T
    u, v = uv.T
    # Each pad has its own UV oval. Blue wax on the old faces gives way to
    # a narrow yellow-green, sometimes russet margin on new growth.
    radial = ((u - .5)/.46)**2 + ((v - .5)/.49)**2
    rim = smooth(.70, 1., radial)
    crown = smooth(.38, .74, y)
    spines = rgb[:, 0] > rgb[:, 1]
    surface = rgb * (.79, 1.05, 1.22)
    surface *= (.83 + .21*(1-v) + .08*np.sin(19*x - 12*z + 4*y))[:, None]
    surface = mix(surface, (.57, .57, .25), rim*(.21 + .37*crown))
    surface = mix(surface, (.52, .255, .14), crown*rim*smooth(.68, .99, 1-v)*.73)
    surface = mix(surface, (.33, .235, .14), .78*(1-smooth(.01, .19, y)))
    surface[spines] = (.84, .71, .49)
    return surface


def dry_plant(rgb, xyz, h):
    x, y, z = xyz.T
    exposed = smooth(.38, .96, h + .13*np.sin(11*x + 14*z - 5*y))
    tip = rgb * (1.10, 1.05, .91)
    shaded = rgb * (.65, .75, .73)
    return mix(shaded, tip, .52*smooth(0., .61, h) + .48*exposed)


def woodland(name, rgb, xyz, up, h):
    x, y, z = xyz.T
    # Low, sheltered surfaces retain water. Keep the scan's original AO
    # and introduce patchy lichen on the upper faces of the large stones.
    speck = .5 + .26*np.sin(9*x + 4*z) + .24*np.sin(16*z - 5*x + 6*y)
    if name in ("forest_rocks", "forest_stones"):
        moss = smooth(.50, .92, speck) * smooth(.27, .74, up)
        rgb = mix(rgb, rgb * (.91, .94, .59), moss*.84)
        return rgb * (.74 + .26*smooth(.02, .52, h))[:, None]
    if name in ("forest_fern", "pine_hp"):
        sky = smooth(.03, .92, h + .15*(speck - .5))
        return mix(rgb*(.66, .77, .74), rgb*(1.08, 1.04, .89), sky)
    wet = 1 - smooth(.04, .53, h + .18*(speck - .5))
    moss = smooth(.44, .93, speck) * smooth(.18, .68, up)
    return mix(rgb * (1 - .27*wet[:, None]), rgb*(.70, .82, .54), moss*.60)


def finish(source, target):
    raw = bytearray(source.read_bytes())
    size = struct.unpack_from("<I", raw, 12)[0]
    doc = json.loads(raw[20:20+size])
    data = memoryview(raw)[28+size:]
    name = source.name.split(".")[0]
    painted = set()
    for mesh in doc["meshes"]:
        for prim in mesh["primitives"]:
            attrs = prim["attributes"]
            if attrs["COLOR_0"] in painted:
                continue
            painted.add(attrs["COLOR_0"])
            tint, entry = view(doc, data, attrs["COLOR_0"])
            normal, face = view(doc, data, attrs["NORMAL"])
            xyz = view(doc, data, attrs["POSITION"])[0].astype(float)
            y = xyz[:, 1]
            up = normal[:, 1].astype(float) / TOP[face["componentType"]]
            h = (y - y.min()) / max(np.ptp(y), .001)
            limit = TOP[entry["componentType"]]
            rgb = tint[:, :3].astype(float) / limit
            if name == "bend_cactus":
                result = pear(rgb, xyz, view(doc, data, attrs["TEXCOORD_0"])[0])
            elif name in ("bend_grass", "bend_brush", "dry_grass", "scrub", "othonna",
                          "dense_othonna", "quiver_tree", "succulent"):
                result = dry_plant(rgb, xyz, h)
            elif name == "pine_hp" or source.parent.name == "raceside":
                result = woodland(name, rgb, xyz, up, h)
            else:
                result = sandstone(rgb, xyz, up, h)
            assert np.isfinite(result).all()
            result = np.clip(result, 0, 1)*limit
            tint[:, :3] = np.rint(result) if limit > 1 else result

    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(raw)


if __name__ == "__main__":
    src, dst = map(Path, sys.argv[1:])
    if src.resolve() == dst.resolve():
        raise SystemExit("Stage into a separate directory")
    for kit in ("frontier_ph", "frontier_bend", "frontier_sections", "frontier_study", "raceside", "forest"):
        for path in sorted((src / kit).glob("pine_hp*.glb" if kit == "forest" else "*.glb")):
            finish(path, dst / kit / path.name)
