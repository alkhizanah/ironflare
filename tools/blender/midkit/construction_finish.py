"""Finish a baked Construction kit in place, after its material and LOD bake.

The source and output directories can differ. Pass the ungraded GLBs as input.
All writes stay inside existing colour and material-layer fields.
"""
import argparse
import json
from pathlib import Path
import struct
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "islandkit"))
from harbour import accessor


def finish(source, output):
    data = bytearray(source.read_bytes())
    length = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:20 + length])
    name = source.name.split(".")[0]
    for mesh in doc["meshes"]:
        for primitive in mesh["primitives"]:
            attrs = primitive["attributes"]
            pos, normal, rgba = (accessor(doc, data, 28 + length, attrs[key])
                                 for key in ("POSITION", "NORMAL", "COLOR_0"))
            color = rgba[:, :3].astype(float)
            light = color @ [0.25, 0.62, 0.13]
            x, y, z = pos.T
            up = np.clip(normal[:, 1], 0, 1)
            code = rgba[:, 3].copy()
            # Spatial fields use local metres, so base and simplified meshes agree.
            wash = (0.5 + 0.5 * np.sin(1.8*x + 0.7*z + 0.4*np.sin(z))) * np.exp(-np.maximum(y, 0)*1.3)

            def pigment(mask, value, rgb, amount):
                target = value[:, None] * rgb
                color[mask] += amount * (target[mask] - color[mask])

            concrete = code == 40
            # Taper the highlight lift on pale panels exposed to the open sky.
            cement = 36 + light * 1.04 + up*6 - wash*11 - np.maximum(light-116, 0)*0.43
            pigment(concrete, cement, [1.0, 1.005, 1.01], 0.9)
            if name in ("precast", "pipes", "blocks", "vault"):
                rgba[concrete, 3] = 104  # precast mould seams and pinholes
            elif name in ("tower", "tower2", "core"):
                rgba[concrete & (np.abs(normal[:, 1]) < 0.3), 3] = 104

            ply = np.isin(code, [32, 88, 96, 135, 207])
            pigment(ply, 15 + light*1.02, [1.24, 0.96, 0.70], 0.80)
            metal = np.isin(code, [24, 215])
            pigment(metal, 21 + light*0.93, [0.84, 0.98, 1.09], 0.83)
            if name in ("frame", "framebay", "starter", "rebar", "rebarmat", "pilewall"):
                pigment(code == 215, 11 + light, [1.40, 0.82, 0.62], 0.89)

            paint = np.isin(code, [8, 120, 151])
            warm = paint & (color[:, 0] > 1.24 * color[:, 2]) & (color[:, 0] > 1.12 * color[:, 1])
            if name in ("crane", "mixer", "genset", "lights", "silo"):
                pigment(warm, 11 + light*1.06, [1.48, 1.0, 0.40], 0.9)
            colors = {"box_blue": [0.57, 1.05, 1.27], "box_green": [0.70, 1.17, 1.03],
                      "box_red": [1.51, 0.86, 0.72]}
            if name in colors:
                mask = (code == 151) & (np.ptp(color, axis=1) > 13)
                pigment(mask, 18 + light*1.03, colors[name], 0.9)
            if name in ("cabins", "hoarding", "genset", "tower", "tower2"):
                blue = paint & (color[:, 2] > 1.14 * color[:, 0])
                pigment(blue, 15 + light*0.92, [0.50, 1.06, 1.32], 0.85)

            # Pale chalk deposits on toes and on horizontal equipment ledges.
            dust = (wash * 0.13 + up * 0.035)[:, None]
            color += (np.array([170, 154, 127]) - color) * dust
            dark = light < 54
            color[dark] += (54-light[dark, None])*np.array([0.19, 0.25, 0.28])
            rgba[:, :3] = np.rint(np.clip(color, 0, 255))
    output.write_bytes(data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    for path in sorted(args.source.glob("*.glb")):
        finish(path, args.output / path.name)
