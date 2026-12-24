"""Tag the shipped Frontier kit with world-space detail layers.

Reads each model as committed (git HEAD) so reruns start from the same bytes,
finds the atlas chart under every vertex's UV, and writes the matching matLib
layer into COLOR_0 alpha. Stone blocks and boards also get a per-piece value
spread so repeated charts stop reading as one stamped tile.
"""
import json
import struct
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "islandkit"))
from harbour import accessor, components
from finish import RECT

PROPS = ROOT / "src/client/assets/props/frontier"
OWN_ATLAS = ("ledge_", "boulder_", "shrub_", "drygrass")

WOODGRAIN, UPGRAIN, STONE, ADOBE, FABRIC, PAINTMETAL, STRATA, SHINGLE, GLASS = 11, 12, 14, 18, 7, 15, 20, 22, 9
LAYER = {
    "wood": WOODGRAIN, "teal": WOODGRAIN, "cream": WOODGRAIN, "red": WOODGRAIN,
    "pigmented_wood": WOODGRAIN, "shutter": WOODGRAIN, "endgrain": WOODGRAIN, "shake": SHINGLE,
    "masonry": STONE, "ashlar": STONE, "strata": STRATA, "rock": STRATA, "ore": STONE,
    "adobe": ADOBE, "canvas": FABRIC, "tin": PAINTMETAL, "iron": PAINTMETAL, "pane": GLASS,
}
SPREAD = {"masonry": .09, "ashlar": .09, "shake": .07, "pigmented_wood": .05, "wood": .06,
          "teal": .05, "red": .05, "cream": .04}


def code(layer):
    raw = layer * 2 if layer < 32 else (layer - 32) * 2 + 1
    return round(raw * 255 / 64)


def chart_of(px, py):
    best, area = None, 1e9
    for name, (x, y, w, h) in RECT.items():
        if x <= px < x + w and y <= py < y + h and w * h < area:
            best, area = name, w * h
    return best


def restamp(name, data):
    length = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:20 + length])
    offset = 28 + length
    rng = np.random.default_rng(sum(name.encode()))
    for mesh in doc["meshes"]:
        for primitive in mesh["primitives"]:
            attrs = primitive["attributes"]
            if "COLOR_0" not in attrs or "TEXCOORD_0" not in attrs:
                continue
            rgba = accessor(doc, data, offset, attrs["COLOR_0"])
            uv = accessor(doc, data, offset, attrs["TEXCOORD_0"])
            indices = accessor(doc, data, offset, primitive["indices"])
            pos = accessor(doc, data, offset, attrs["POSITION"])
            normal = accessor(doc, data, offset, attrs["NORMAL"])
            full = 255 if rgba.dtype == np.uint8 else 65535
            scale = 1024 / (65535 if uv.dtype == np.uint16 else 1)
            for group in components(indices, len(uv)):
                centre = uv[group].astype(float).mean(0) * scale
                chart = chart_of(*centre)
                layer = LAYER.get(chart)
                if layer is None:
                    continue
                if layer == WOODGRAIN:
                    # The shader projects flat faces on xz and walls on (horizontal, y);
                    # turn the grain when the board runs along the second of those axes.
                    extent = np.ptp(pos[group].astype(float), axis=0)
                    facing = np.abs(normal[group].astype(float).mean(0))
                    if facing[1] > .6:
                        along_second = extent[2] > extent[0]
                    else:
                        along_second = extent[1] > (extent[2] if facing[0] > facing[2] else extent[0])
                    if along_second:
                        layer = UPGRAIN
                if chart in ("pigmented_wood", "teal", "wood") and rgba.shape[1] == 4:
                    rgb = rgba[group, :3].astype(float)
                    green = rgb[:, 1] > rgb[:, 0] * 1.02
                    if chart == "teal" or green.mean() > .5:
                        grey = rgb @ np.array([.3, .59, .11])
                        olive = grey[:, None] * np.array([1.08, 1.06, .80]) * 1.1
                        rgba[group, :3] = np.clip(np.rint(rgb * .1 + olive * .9), 0, full)
                if chart in SPREAD and rgba.shape[1] == 4:
                    spread = 1 + rng.uniform(-1, 1) * SPREAD[chart]
                    rgba[group, :3] = np.clip(np.rint(rgba[group, :3] * spread), 0, full)
                rgba[group, 3] = round(code(layer) * full / 255)
    return data


def main():
    count = 0
    for path in sorted(PROPS.glob("*.glb")):
        if path.name.startswith(OWN_ATLAS):
            continue
        rel = path.relative_to(ROOT).as_posix()
        try:
            original = subprocess.run(["git", "show", f"HEAD:{rel}"], cwd=ROOT, check=True, capture_output=True).stdout
        except subprocess.CalledProcessError:
            continue
        path.write_bytes(bytes(restamp(path.name, bytearray(original))))
        count += 1
    print("restamped", count)


if __name__ == "__main__":
    main()
