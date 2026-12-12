import json
import struct
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE.parent / "islandkit"))
from harbour import accessor, components

PROPS = "src/client/assets/props/lab"
WINGS = ("lab_big", "lab_mid", "lab_low", "lab_tall")
FOLIAGE = {"hedge": 0.7, "planter": 0.8, "flowers": 0.85}
WARM = np.array([1.03, 1.0, 0.92])


def committed(rel):
    return bytearray(subprocess.run(["git", "show", "HEAD:" + rel], cwd=ROOT, check=True, capture_output=True).stdout)


def parts(data):
    length = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:20 + length])
    p = doc["meshes"][0]["primitives"][0]
    get = lambda key: accessor(doc, data, 28 + length, p["attributes"][key])
    node = next(n for n in doc["nodes"] if "mesh" in n)

    return doc, p, length, get, node


def foliage(data, keep):
    doc, p, length, get, node = parts(data)
    rgba = get("COLOR_0")
    top = float(np.iinfo(rgba.dtype).max)
    leaf = (rgba[:, 3].astype(float) * 64 / top).round() == 1
    c = rgba[leaf, :3].astype(float) / top
    lum = (c @ np.array([0.3, 0.59, 0.11]))[:, None]
    c = (lum + (c - lum) * keep) * WARM
    rgba[leaf, :3] = np.rint(np.clip(c, 0, 1) * top).astype(rgba.dtype)


def fascia(data):
    doc, p, length, get, node = parts(data)
    pos, norm, uv = get("POSITION"), get("NORMAL"), get("TEXCOORD_0")
    pos = pos.astype(float) * node.get("scale", [1, 1, 1]) + node.get("translation", [0, 0, 0])
    index = accessor(doc, data, 28 + length, p["indices"])
    top = float(np.iinfo(uv.dtype).max)

    for group in components(index, len(pos)):
        axis = np.argmax(np.abs(norm[group].mean(axis=0)))

        if axis == 1:
            continue

        span = np.ptp(pos[group, 2 if axis == 0 else 0])
        u = uv[group, 0].astype(float) * 512 / top

        if span < 5 or np.ptp(u) < 100:
            continue

        origin = np.floor(u.min() / 128) * 128
        rel = (u - u.min()) / max(np.ptp(u), 1e-3)
        uv[group, 0] = np.rint((origin + 32 + rel * 6) * top / 512).astype(uv.dtype)


def main():
    files = sorted((ROOT / PROPS).glob("*.glb"))

    for path in files:
        name = path.name.split(".")[0]

        if name not in FOLIAGE and name not in WINGS:
            continue

        data = committed(f"{PROPS}/{path.name}")

        if name in FOLIAGE:
            foliage(data, FOLIAGE[name])
        else:
            fascia(data)

        path.write_bytes(data)
        print("REPAINT", path.name)


if __name__ == "__main__":
    main()
