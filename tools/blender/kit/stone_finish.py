"""Weather combat stone, stockpiles and paving across their exported LODs.

Pass an untouched props tree (after the quay waterline bake) and an output
props tree. Keep the same input for subsequent passes. Only COLOR_0.rgb
changes. The material selector in alpha and the external AO order survive.
"""
import json
from pathlib import Path
import struct
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "islandkit"))
from harbour import accessor


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def aggregate(name, x, y, z, up):
    if name == "gravel":
        # Match each small piece at its lower contact ring. A mix of darker
        # basalt chips and buff grit keeps specular faces off the dirt.
        grain = np.sin(x * 15.4 + z * 22.1) * np.cos(z * 13.6 - x * 7.5)
        value = (0.6 + 0.39 * smooth(0.0, 0.045, y)) * (0.94 + 0.24 * grain)
        return value[:, None] * [0.94, 0.97, 1.0]

    # Runnels radiate outwards from the tip. Loose fines catch on raised
    # ribs of the pile, with a broken dark apron at the bottom of each run.
    angle = np.arctan2(z, x)
    vein = np.sin(11 * angle + np.sin(3 * angle) + y * 0.7)
    rib = vein + 0.52 * np.sin(19 * angle - y * 1.7)
    foot = 1 - smooth(0.05, 0.52, y + 0.13 * rib)
    run = smooth(-0.18, 1.33, rib) * (1 - smooth(1.18, 1.59, y))
    top = smooth(0.6, 0.96, up)
    grain = np.sin(x * 15 + z * 26 + y * 7) * np.cos(z * 21 - y * 13)
    level = 1.04 + 0.15 * top - 0.24 * run - 0.19 * foot
    if name == "sand":
        return (level + 0.06 * grain)[:, None] * [1.01, 1.04, 1.09]
    flint = smooth(0.42, 0.88, grain) * (0.26 + 0.56 * foot)
    return (level + 0.10 * grain)[:, None] * [0.98, 1.0, 1.05] + flint[:, None] * [0.19, 0.23, 0.27]


def rock(name, x, y, z, up):
    field = np.sin(5 * x - 4 * z + 1.7 * y) + 0.56 * np.cos(13 * z + 3 * y)
    if name == "cairn":
        # Leave the snow cap and apron intact.
        exposed = smooth(0.06, 0.14, y) * (1 - smooth(0.98, 1.08, y))
        return 1 + exposed[:, None] * ((0.88 + 0.12 * field)[:, None] * [0.98, 1.04, 1.13] - 1)
    if name == "pond":
        wet = 1 - smooth(0.04, 0.27, y + 0.045 * field)
        moss = smooth(-0.18, 0.92, field) * wet
        return (0.8 + 0.055 * field - 0.32 * wet)[:, None] * [0.98, 1.0, 1.05] + moss[:, None] * [-0.07, 0.028, -0.11]

    foot = 1 - smooth(0, 0.56, y + 0.1 * field)
    shelf = smooth(0.23, 0.83, up)
    moss = smooth(0.02, 0.68, field) * (0.49 * shelf + 0.72 * foot)
    vein = np.sin(y * 9.1 + x * 4.8 - z * 1.3 + field * 0.4)
    level = 0.98 + 0.14 * vein - 0.25 * foot
    return level[:, None] * [0.96, 0.98, 1.01] + moss[:, None] * [-0.13, 0.02, -0.28]


def paving(name, x, y, z, up):
    # Lightly lime the worn top stones. Keep vertical quay walls and
    # already shaded sea growth as painted by islandkit.
    exposed = smooth(-0.075, -0.015, y) * smooth(0.42, 0.93, up)
    salt = 0.5 + 0.5 * np.sin(x * 2.3 + z * 1.6) * np.cos(3.7 * z - x)
    grey = np.array([0.93, 0.99, 1.085]) if name == "quay" else np.array([0.96, 1.0, 1.065])
    return 1 + exposed[:, None] * (grey * (0.94 + 0.1 * salt)[:, None] - 1)


KITS = {
    "construction": (aggregate, ("gravel", "sand", "spoil")),
    "japan": (rock, ("rock",)),
    "alpine": (rock, ("cairn",)),
    "forest": (rock, ("rock", "spire")),
    "islands": (paving, ("block", "quay")),
}


def finish(src, dest):
    for kit, (shader, names) in KITS.items():
        (dest / kit).mkdir(parents=True, exist_ok=True)
        for name in names:
            for path in sorted((src / kit).glob(name + ".*glb")):
                data = bytearray(path.read_bytes())
                size = struct.unpack_from("<I", data, 12)[0]
                doc = json.loads(data[20:20 + size])
                mesh, = doc["meshes"]
                prim, = mesh["primitives"]
                attrs = prim["attributes"]
                p, n, c = (accessor(doc, data, size + 28, attrs[a]) for a in ("POSITION", "NORMAL", "COLOR_0"))
                pos = p.astype(float) * doc["nodes"][0].get("scale", 1)
                up = n[:, 1] / np.maximum(np.linalg.norm(n.astype(float), axis=1), 1e-6)
                gain = shader("pond" if kit == "japan" else name, *pos.T, up)
                c[:, :3] = np.rint(np.clip(c[:, :3] * gain, 0, np.iinfo(c.dtype).max))
                result = dest / kit / path.name
                if result.exists() and result.read_bytes() != path.read_bytes():
                    raise ValueError(f"Refusing to overwrite modified asset {result}")
                temp = result.with_suffix(".stone-next")
                temp.write_bytes(data)
                temp.replace(result)


if __name__ == "__main__":
    finish(*map(Path, sys.argv[1:]))
