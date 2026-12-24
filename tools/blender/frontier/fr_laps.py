"""Shade the overlap of every siding board and soften the sheet's sandstone.

Reads the shipped sheet and houses from git HEAD, so reruns start from the same
bytes. Only colours change. Vertex counts, UVs, indices and AO sidecars stay.
"""
import io
import struct
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE.parent / "islandkit"))
from harbour import accessor, components

import json

PROPS = "src/client/assets/props/frontier"
SHEET = "src/client/assets/textures/frontier.jpg"
TIMBER = (512, 832, 160, 32)
DECK = (672, 832, 96, 64)
STRATA = (0, 384, 256, 192)
ROCK = (256, 384, 256, 192)
STREET = ("headframe", "orebin", "crate", "box", "fence", "bench", "windmill", "watertower", "walk")
GREY = np.array([0.22, 0.64, 0.14])


def shipped(path):
    return subprocess.run(["git", "show", f"HEAD:{path}"], cwd=ROOT, check=True, capture_output=True).stdout


def boarded(u, v):
    if u < 256 and v < 192 or 256 <= u < 1024 and v < 192:
        return True
    return 512 <= u < 768 and 832 <= v < 896 or u >= 768 and 768 <= v < 896


def laps(data):
    length = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:20 + length])
    primitive, = doc["meshes"][0]["primitives"]
    attrs = primitive["attributes"]
    pos, normal, rgba, tex = (accessor(doc, data, length + 28, attrs[key]) for key in ("POSITION", "NORMAL", "COLOR_0", "TEXCOORD_0"))
    indices = accessor(doc, data, length + 28, primitive["indices"])
    uv = tex.astype(float) * (1024 / 65535 if tex.dtype == np.uint16 else 1024)
    count = 0

    for ids in components(indices, len(pos)):
        p = pos[ids].astype(float)
        facing = normal[ids].astype(float).mean(0)
        facing /= max(np.linalg.norm(facing), 1e-6)

        if abs(facing[1]) > .35 or not boarded(*uv[ids].mean(0)):
            continue

        size = np.ptp(p, axis=0)
        side = 0 if size[0] > size[2] else 2
        lap = .24 < size[1] < .46 and size[side] > .22
        batten = .28 < size[side] < .62 and size[1] > size[side] * 1.5

        if not (lap or batten):
            continue

        axis = 1 if lap else side
        t = (p[:, axis] - p[:, axis].min()) / size[axis]
        gain = .66 + .42 * t if batten else 1.08 - .44 * t
        rgba[ids, :3] = np.rint(np.clip(rgba[ids, :3] * gain[:, None], 0, 255))
        count += 1

    return count


def weathered(data):
    length = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:20 + length])
    primitive, = doc["meshes"][0]["primitives"]
    attrs = primitive["attributes"]
    rgba, tex = (accessor(doc, data, length + 28, attrs[key]) for key in ("COLOR_0", "TEXCOORD_0"))
    uv = tex.astype(float) * (1024 / 65535 if tex.dtype == np.uint16 else 1024)
    hue = rgba[:, :3].astype(float)
    bare = np.ptp(hue, axis=1) < hue.max(axis=1) * .42
    wood = bare & np.array([boarded(u, v) for u, v in uv])
    tone = rgba[wood, :3].astype(float) / 255
    rgba[wood, :3] = np.rint(255 * np.clip(tone ** .58 * [1.0, .97, .92], 0, 1))

    return int(wood.sum())


def chart(page, rect, change):
    x, y, w, h = rect
    page[y:y + h, x:x + w] = change(page[y:y + h, x:x + w])


def seam(lift, drop):
    def change(tile):
        h = len(tile)
        row = np.clip(np.arange(h) - 6, 0, h - 13)
        last = h - 13
        shade = 1 - drop * np.exp(-row / 1.7) + lift * np.exp(-((row - last + 2.5) / 1.5) ** 2) - drop * .8 * np.exp(-(last - row) / .7)

        return tile * shade[:, None, None]

    return change


def buff(keep, tone, gain):
    def change(tile):
        grey = (tile @ GREY)[:, :, None]
        mean = grey.mean()
        crisp = mean + (grey - mean) * gain

        return (tile * keep + grey * (1 - keep) * np.array(tone)) * crisp / np.maximum(grey, 1)

    return change


def sheet():
    page = np.asarray(Image.open(io.BytesIO(shipped(SHEET))).convert("RGB"), float).copy()
    chart(page, TIMBER, seam(.16, .52))
    chart(page, DECK, seam(.10, .34))
    chart(page, STRATA, buff(.74, (1.20, 1.0, .77), 1.12))
    chart(page, ROCK, buff(.60, (1.17, 1.0, .78), 1.05))
    Image.fromarray(np.uint8(np.clip(np.rint(page), 0, 255))).save(ROOT / SHEET, quality=90, subsampling=0, optimize=True)


if __name__ == "__main__":
    sheet()

    for path in sorted((ROOT / PROPS).glob("house_*.glb")):
        data = bytearray(shipped(f"{PROPS}/{path.name}"))
        print(path.name, laps(data))
        path.write_bytes(data)

    for name in STREET:
        for path in sorted((ROOT / PROPS).glob(f"{name}*.glb")):
            data = bytearray(shipped(f"{PROPS}/{path.name}"))
            print(path.name, weathered(data))
            path.write_bytes(data)
