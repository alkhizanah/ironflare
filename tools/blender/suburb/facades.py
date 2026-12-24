"""Finish a Suburb kit after weather.py, building_lods.py and the AO bake.

Run once on the uncorrected GLBs and their matching version-2 .ao sidecars.
Write to a separate directory. Vertex order, UVs and the AO grime nibble stay
intact. Use the same palette for a building's entire LOD chain.
"""

import argparse
import json
from pathlib import Path
import struct
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "islandkit"))
from harbour import accessor

# Nominal plaster, panel or concrete colour in the kit's display RGB space.
WALLS = {
    "shop2": (225, 212, 191),
    "shop3": (198, 213, 203),
    "wide": (218, 210, 193),
    "corner": (224, 223, 217),
    "konbini": (215, 221, 216),
    "parlour": (197, 201, 206),
    "tower": (200, 205, 212),
    "apartment": (226, 216, 198),
    "barhut": (206, 192, 171),
}


def finish(name, rgb, layer, xyz, normal, ao, uv):
    height = xyz[:, 1]
    lum = rgb @ [0.30, 0.59, 0.11]
    strength = np.ones(len(rgb))

    if name in WALLS:
        wall = np.isin(layer, (2, 4, 26))
        # Long wall triangles interpolate corner dirt across the whole storey.
        # Let the existing fine plaster and contact bake carry most of it.
        variation = np.clip(np.rint((lum[wall] - 200) / 16) * 3, -15, 9)
        rgb[wall] = WALLS[name] + variation[:, None]
        strength[wall] = np.where(np.abs(normal[wall, 1]) < .6, .34, .67)
        # shop3's large wall panels were assigned the overlapping roof tile.
        if name == "shop3":
            layer[layer == 4] = 2

        # The recessed shell from building_lods.interior is visible wherever
        # distant LODs omit wall panels. Its original median included windows
        # and signs, leaving dark green rectangles behind the upper storeys.
        shell = layer == 64
        if shell.any():
            falloff = height[shell] / height[shell].max()
            rgb[shell] = WALLS[name] * (.68 + .30 * falloff[:, None])

        # Clear glass, slatted upper glazing and the darker shop display.
        shop = (layer == 16) & (rgb[:, 2] > rgb[:, 0])
        rgb[shop] = (89, 108, 124)
        rgb[layer == 18] = (103, 123, 143)
        rgb[layer == 20] = (77, 106, 136)
        glass = shop | (layer == 18) | (layer == 20)
        # The kit maps each window from the head (v=0) to the sill (v=1).
        # Keep the upper sky tint continuous across a run of adjacent panes.
        if uv is not None:
            sky = .5 - np.clip(uv[glass, 1:2], 0, 1)
            rgb[glass] += sky * (23, 32, 39)
        strength[glass] = .42
        strength[np.isin(layer, (8, 12, 30, 34, 38))] = .72
    elif name == "greenhouse":
        # Some dark panes fell below the brightness cutoff in roles.classify
        # and acquired the chipped steel layer. Keep the frame and plants.
        pane = (layer == 20) | ((layer == 30) & (rgb[:, 2] > rgb[:, 0] * 1.055))
        layer[pane] = 20
        sky = np.clip((height[pane] - .5) / 3.8, 0, 1)
        light = np.rint((lum[pane] - 130) / 14) * 3
        rgb[pane] = (111, 144, 142) + sky[:, None] * (65, 49, 64) + light[:, None]
        strength[pane] = .32
    elif name == "awning":
        cloth = layer == 14
        red = cloth & (rgb[:, 0] > rgb[:, 1] * 1.2)
        rgb[red] = (205, 86, 84) * np.clip(rgb[red, :1] / 182, .63, 1.12)
        strength[cloth] = .68

    # Avoid stacking deep vertex occlusion over both baked colour and sun
    # shadows. Retain stronger grounding along the foot of each building.
    strength[height < .18] = np.maximum(strength[height < .18], .65)
    visibility = 15 - np.rint((15 - (ao >> 4)) * strength).astype(np.uint8)
    ao[:] = (visibility << 4) | (ao & 15)


def bake(source, output):
    data = bytearray(source.read_bytes())
    size = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20 : 20 + size])
    [mesh] = doc["meshes"]
    [primitive] = mesh["primitives"]

    def stream(key):
        return accessor(doc, data, 28 + size, primitive["attributes"][key])

    color = stream("COLOR_0")
    maximum = np.iinfo(color.dtype).max
    rgb = color[:, :3].astype(float) * (255 / maximum)
    initial_rgb = rgb.copy()
    layer = np.rint(color[:, 3].astype(float) * 64 / maximum).astype(int)
    original = layer.copy()
    sidecar = source.with_suffix(".ao")
    ao = np.fromfile(sidecar, np.uint8)
    if len(ao) != len(color) + 1 or ao[0] != 2:
        raise ValueError(f"{sidecar} needs a matching version-2 AO bake")
    uv = stream("TEXCOORD_0") if "TEXCOORD_0" in primitive["attributes"] else None
    finish(source.name.split(".")[0], rgb, layer, stream("POSITION"), stream("NORMAL"), ao[1:], uv)
    indices = accessor(doc, data, 28 + size, primitive["indices"]).reshape(-1, 3)
    mixed = np.ptp(layer[indices], axis=1) != 0
    if np.any(mixed & (np.ptp(original[indices], axis=1) == 0)):
        raise ValueError(f"{source} has a partial material reassignment")
    changed = layer != original
    color[changed, 3] = np.rint(layer[changed] * (maximum / 64))
    painted = np.any(rgb != initial_rgb, axis=1)
    color[painted, :3] = np.rint(np.clip(rgb[painted], 0, 255)) * (maximum // 255)
    (output / source.name).write_bytes(data)
    ao.tofile(output / sidecar.name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.source.resolve() == args.output.resolve():
        parser.error("the original kit and output directories must differ")
    args.output.mkdir(parents=True, exist_ok=True)
    for name in (*WALLS, "greenhouse", "awning"):
        for source in sorted(args.source.glob(name + ".*glb")):
            bake(source, args.output)


if __name__ == "__main__":
    main()
