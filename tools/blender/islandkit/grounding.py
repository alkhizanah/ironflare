"""Vertex shade at vine roots, pot and wall feet and barrel hoops, an even quay
paving tone, and closed noses under the stair treads.

python3 tools/blender/islandkit/grounding.py INPUT_FOLDER OUTPUT_FOLDER
"""

import json
import struct
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import harbour

BARK = (512, 1024, 768, 1280)
LANE = (1792, 1024, 2048, 1280)
PAVE = (0, 0, 512, 512)
VINES = {"bougain", "cube1p", "cube2c"}
PAVED = {"block", "quay"}
POTS = {"pot", "jar"}
HOUSES = {"cube1", "cube1b", "cube1c", "cube1p", "cube2", "cube2b", "cube2c", "cube3", "dome1", "dome2"}
TREAD = 4.4 / 12
NOSE = 0.045


def within(chart, box):
    return (chart[:, 0] >= box[0]) & (chart[:, 0] <= box[2]) & (chart[:, 1] >= box[1]) & (chart[:, 1] <= box[3])


def ground(path, output):
    name = path.name.split(".")[0]
    data = bytearray(path.read_bytes())
    length = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:20 + length])
    node = doc["nodes"][0]
    mesh = doc["meshes"][0]["primitives"][0]
    read = {k: harbour.accessor(doc, data, 28 + length, i) for k, i in mesh["attributes"].items()}
    y = read["POSITION"][:, 1] * node["scale"][1] + node.get("translation", [0, 0, 0])[1]
    chart = read["TEXCOORD_0"] / 65535 * harbour.ATLAS_SIZE
    up = read["NORMAL"][:, 1] / 127
    color = read["COLOR_0"]
    rgb = color[:, :3].astype(float)

    if name in VINES:
        bark = within(chart, BARK)
        root = np.clip(1 - y / 0.44, 0, 1) * bark
        rgb *= 1 - root[:, None] * [0.46, 0.42, 0.36]

    if name == "barrel":
        stave = within(chart, LANE) & (np.abs(up) < 0.7)
        near = np.max([np.exp(-(((y - row) / 0.05) ** 2)) for row in (0.24, 0.68)], 0)
        foot = np.clip(1 - y / 0.1, 0, 1)
        rgb *= 1 - (stave * np.maximum(0.20 * near, 0.30 * foot))[:, None] * [0.94, 1.0, 1.06]

    if name in PAVED:
        slab = within(chart, PAVE) & (up > 0.9)
        rgb[slab] = 232

    if name in POTS:
        rgb *= 1 - (0.34 * np.clip(1 - y / 0.42, 0, 1))[:, None] * [0.92, 1.0, 1.06]

    if name in HOUSES:
        faces = harbour.accessor(doc, data, 28 + length, mesh["indices"]).reshape(-1, 3)
        top = np.zeros(len(y))
        np.maximum.at(top, faces.ravel(), np.repeat(y[faces].max(1), 3))
        foot = (y < 0.05) & (np.abs(up) < 0.5) & (top < 0.42) & ~within(chart, BARK)
        rgb *= 1 - 0.26 * foot[:, None] * [1.04, 1.0, 0.94]

    if name == "stair":
        close_noses(path, output, doc, data, length, read, rgb)

    color[:, :3] = np.rint(np.clip(rgb, 0, 255))
    (output / path.name).write_bytes(data)


def close_noses(path, output, doc, data, length, read, rgb):
    """Every tread hides a quad behind the next riser. Bring it under the nose."""
    node = doc["nodes"][0]
    scale, shift = np.array(node["scale"]), np.array(node.get("translation", [0, 0, 0]))
    index = harbour.accessor(doc, data, 28 + length, doc["meshes"][0]["primitives"][0]["indices"]).reshape(-1, 3)
    place = read["POSITION"][:, :3] * scale + shift
    back = (read["NORMAL"][index][:, :, 2] > 120).all(1) & (np.ptp(place[index][:, :, 0], 1) > 2)
    corners = np.unique(index[back])
    spots = place[corners]
    steps = np.rint(spots[:, 2] / TREAD)
    low = spots[:, 1] < (steps - 0.25) * (3.3 / 12)
    spots[low, 0] = np.sign(spots[low, 0]) * 1.3
    spots[:, 2] = (steps - 1) * TREAD - NOSE * ~low
    read["POSITION"][corners, :3] = np.rint((spots - shift) / scale)
    read["NORMAL"][corners, :3] = [0, -83, -96]
    index[back] = index[back][:, ::-1]
    rgb[corners] = [150, 146, 140]

    sidecar = bytearray(path.with_suffix(".ao").read_bytes())
    for corner in corners:
        sidecar[1 + corner] = 0xB2
    (output / path.with_suffix(".ao").name).write_bytes(sidecar)


def main():
    source, output = (Path(arg) for arg in sys.argv[1:3])

    for path in sorted(source.glob("*.glb")):
        if path.name.split(".")[0] in VINES | PAVED | POTS | HOUSES | {"barrel", "stair"}:
            ground(path, output)


if __name__ == "__main__":
    main()
