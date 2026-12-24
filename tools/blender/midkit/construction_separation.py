"""Give every Construction prop its real materials: colour, layer and texture scale.

Runs after construction_weather.py --detail. Writes only the existing colour and
UV streams, so geometry and file sizes stay as exported. Pass an untouched copy of the kit as the source,
because the pass is not repeatable.
"""
import argparse
import json
from pathlib import Path
import struct
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "islandkit"))
from harbour import accessor

LUMA = np.array([0.25, 0.62, 0.13])
ZINC = {"fence", "scaffold", "scafstack", "ibc"}
PRIMER = {"frame", "framebay"}
TOWER = {"lamp": (0.28, 1.4), "lights": (0.17, 0.7)}
FORMED = 40
METAL, CONCRETE, WOODGRAIN, CORRUGATED, RUSTPLATE, CINDER, EARTH, OSB = 24, 104, 88, 151, 215, 199, 44, 207
BRICK = [138, 95, 77]
CARGO = {"box_red": (216, 60, 28), "box_green": (54, 142, 80), "box_blue": (34, 114, 178)}


def kinds(color):
    r, g, b = color[:, 0], color[:, 1], color[:, 2]
    dull = np.ptp(color, axis=1) < 0.2 * np.maximum(color.max(axis=1), 1)
    warm = ~dull & (r > b)
    red = warm & (g <= 0.69 * r)

    return {"plain": dull, "red": red, "brown": warm & ~red & (b >= 0.5 * r), "warm": warm}


def pieces(position, faces):
    ids = np.unique(np.round(position, 3), axis=0, return_inverse=True)[1].ravel()
    corners = ids[faces]
    label = np.arange(ids.max() + 1)

    while True:
        low = label[corners].min(axis=1)
        step = label.copy()

        for k in range(3):
            np.minimum.at(step, corners[:, k], low)

        step = step[step]

        if (step == label).all():
            return label[ids]

        label = step


def project(uv, position, faces, pick, scale, turn=False):
    corners = position[faces]
    axis = np.abs(np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0])).argmax(axis=1)

    for k, (across, up) in enumerate(((2, 1), (0, 2), (0, 1))):
        ids = np.unique(faces[pick & (axis == k)])
        a, b = (up, across) if turn and k == 1 else (across, up)
        uv[ids, 0] = position[ids, a] * scale
        uv[ids, 1] = -position[ids, b] * scale


def boxes(position, label):
    parts, index = np.unique(label, return_inverse=True)
    low = np.full((len(parts), 3), np.inf)
    high = -low
    np.minimum.at(low, index, position)
    np.maximum.at(high, index, position)

    return low[index], (high - low)[index]


def masonry(position, label, color, code):
    low, size = boxes(position, label)
    light = color @ LUMA
    near = lambda value, target: np.abs(value - target) < 0.002
    thick = lambda width: near(size[:, 0], width) | near(size[:, 2], width)
    course = np.abs((low[:, 1] - 0.014) % 0.3 - 0.15) > 0.148
    block = thick(0.2) & near(size[:, 1], 0.28) & course
    joint = thick(0.156) & (near(size[:, 1], 0.29) | near(size[:, 1], 0.3))
    stain = (size[:, 1] < 0.002) & (np.abs((low[:, 1] - 0.311) % 3.6 - 1.8) > 1.79) & (code == 120)

    color[block] *= (138 * (light[block] / 175) ** 0.8 / np.maximum(light[block], 1))[:, None]
    color[joint] *= 0.8
    color[stain] = (70 + np.minimum(light[stain], 210) * 0.33)[:, None] * np.array([1.12, 0.98, 0.78])
    code[stain] = FORMED


def assign(name, position, uv, faces, color, code):
    kind = kinds(color)
    enamel = code == 120

    def layer(mask, value, scale=1.0):
        code[mask] = value
        uv[mask] *= scale

    if name in {"fence", "scaffold", "scafstack", "ibc"}:
        layer(enamel & kind["plain"], METAL)

    if name == "drums":
        code[code == METAL] = 120

    if name == "skip":
        code[code == METAL] = CONCRETE

    if name in {"rebar", "rebarmat", "starter"}:
        layer(enamel & kind["warm"], RUSTPLATE)

    if name in {"precast", "pipes"}:
        layer(enamel & kind["warm"], WOODGRAIN, 0.45)

    whole = lambda mask: mask[faces].all(axis=1)

    if name == "cabins":
        corners = position[faces]
        area = np.linalg.norm(np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0]), axis=1) / 2
        wall = whole(code == RUSTPLATE) & (area > 0.15)
        sheet = np.unique(faces[wall])
        color[sheet] = (66 + (color[sheet] @ LUMA) * 0.92)[:, None] * np.array([1.03, 1.0, 0.92])
        code[code == RUSTPLATE] = 120
        code[sheet] = CORRUGATED
        project(uv, position, faces, wall, 0.62)

    if name in {"frame", "framebay"}:
        corners = position[faces]
        area = np.linalg.norm(np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0]), axis=1) / 2
        flat = np.ptp(corners[:, :, 1], axis=1) < 0.02
        deck = whole(code == METAL) & flat & (area > 0.1)
        ids = np.unique(faces[deck])
        color[ids] = (48 + (color[ids] @ LUMA) * 0.95)[:, None] * np.array([0.99, 1.0, 1.02])
        code[ids] = CORRUGATED
        project(uv, position, faces, deck, 0.7)

    if name in {"tower", "tower2"}:
        label = pieces(position, faces)
        plank = np.zeros(len(position), bool)

        for part in np.unique(label[enamel & kind["warm"]]):
            mine = label == part
            thin, wide, long = np.sort(np.ptp(position[mine], axis=0))
            plank |= mine & (thin < 0.12) & (0.15 < wide) & (wide < 0.4) & (long > 4)

        plank &= enamel
        light = color[plank] @ LUMA
        color[plank] = (48 + light * 0.62)[:, None] * np.array([1.13, 0.97, 0.76])
        layer(plank, WOODGRAIN, 0.45)

    if name == "crane":
        base = enamel & kind["plain"] & (position[:, 1] < 1.2)
        layer(base, CONCRETE, 0.5)
        color[base] = (18 + (color[base] @ LUMA) * 0.9)[:, None] * np.array([1.0, 0.995, 0.975])

    if name == "core":
        code[code == CONCRETE] = FORMED

    if name == "pilewall":
        corners = position[faces]
        area = np.linalg.norm(np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0]), axis=1) / 2
        flat = np.zeros(len(position), bool)
        flat[faces[area > 8]] = True
        code[(code == CORRUGATED) & ~flat] = RUSTPLATE

    if name in {"blocks", "pipes", "precast"}:
        layer(code == CONCRETE, CONCRETE, 1.5)

    if name in {"pipes", "precast"}:
        label = pieces(position, faces)

        for part in np.unique(label[code == CONCRETE]):
            cast = 0.82 + 0.1 * ((part * 0.618) % 1)
            color[(label == part) & (code == CONCRETE)] *= cast

    if name == "pallet":
        pack = code == 32
        block = whole(pack)
        light = color[pack] @ LUMA
        color[pack] = light[:, None] / max(light.mean(), 1) * np.array(BRICK)
        code[pack] = CINDER
        project(uv, position, faces, block, 2.2)

    if name == "wrap":
        lid = kind["warm"] & (color[:, 0] > 1.35 * color[:, 2]) & (color @ LUMA > 90)
        layer(lid, WOODGRAIN, 0.4)

    if name == "sandbags":
        label = pieces(position, faces)

        for part in np.unique(label):
            shade = 0.9 + 0.2 * ((part * 0.618) % 1)
            color[label == part] *= np.array([1.0, 0.99, 0.97]) * shade

        uv *= 1.8

    if name == "spoil":
        heap = code == 143
        layer(heap, EARTH, 3.6)
        color[heap] = np.minimum(color[heap] * 1.55, 225)


def separate(name, position, normal, uv, faces, rgba):
    color = rgba[:, :3].astype(float)
    code = rgba[:, 3]
    light = color @ LUMA
    spread = np.ptp(color, axis=1) / np.maximum(color.max(axis=1), 1)

    def tint(mask, value, rgb, amount):
        target = value[:, None] * np.array(rgb)
        color[mask] += amount * (target[mask] - color[mask])

    if name in CARGO:
        paint = np.array(CARGO[name])
        tint(code == 255, light, paint / (paint @ LUMA), 0.85)
        rgba[:, :3] = np.clip(np.rint(color), 0, 255)

        return

    tint(np.isin(code, [40, 104]), light * 1.02, [0.995, 1.002, 1.0], 0.88)
    enamel = code == 120
    plain = enamel & (spread < 0.2)

    if name in ZINC:
        tint(plain, 92 + light * 0.84, [0.985, 1.0, 1.03], 0.95)

    if name == "genset":
        x, y, z = position.T
        louvre = (np.abs(x) > 1.145) & (np.abs(z) < 0.32)
        panel = (x > 0.49) & (x < 0.97) & (y > 0.95) & (y < 1.27) & (z > 0.475)
        body = (y > 0.235) & (y < 1.52) & ~louvre & ~panel

        tint(plain & body & (light > 62), 66 + light * 0.5, [1.3, 0.99, 0.36], 0.92)

    if name in TOWER:
        low, high = TOWER[name]
        y = position[:, 1]
        shell = enamel & (color[:, 0] > 1.35 * color[:, 2]) & (y > low - 0.02) & (y < high + 0.02)
        corners = position[faces]
        cross = np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0])
        area = np.linalg.norm(cross, axis=1) / 2
        sheet = np.zeros(len(position), bool)
        sheet[faces[area > 0.2]] = True
        sheet &= shell
        trim = shell & ~sheet
        foot = sheet & (y < low + 0.02)

        tint(sheet, 48 + light * 0.72, [1.27, 0.98, 0.4], 0.85)
        tint(trim, 30 + light * 0.62, [1.2, 0.99, 0.55], 0.85)
        tint(foot, light * 0.72, [1.12, 0.98, 0.76], 0.6)

        panels = [] if uv is None else zip(faces[area > 0.2], np.abs(cross[area > 0.2]))

        if uv is not None:
            uv[trim] *= 2.2

        for face, facing in panels:
            if not sheet[face].all():
                continue

            across, up = {0: (2, 1), 1: (0, 2), 2: (0, 1)}[int(facing.argmax())]
            half = np.abs(position[:, across][sheet]).max()
            bays = 2 if across == 0 else 1
            uv[face, 0] = 0.012 + (position[face, across] / half + 1) * 0.5 * bays
            uv[face, 1] = 0.9 - position[face, up] * 1.05

    if name in PRIMER:
        rust = enamel & (color[:, 0] > 1.2 * color[:, 2]) & (color[:, 1] < 0.69 * color[:, 0])
        tint(rust, 8 + light * 0.96, [1.5, 0.85, 0.68], 0.85)

    if name == "puddle":
        rim = light > 112
        color[rim] = [116, 117, 115]
        color[~rim] = light[~rim, None] * np.array([0.86, 0.87, 0.88])

    if name == "pilewall":
        tint(code == 151, 10 + light * 1.05, [1.24, 0.96, 0.76], 0.8)

    if name == "spoil":
        tint(code == 143, light * 0.97, [1.17, 0.98, 0.77], 0.9)

    if uv is not None:
        assign(name, position, uv, faces, color, code)

    red, green, blue = color.T
    floor, lift = (58, 1.28) if name in {"tower", "tower2"} else (84, 0.95)
    signal = (code == 120) & (blue < 0.6 * red) & (green > 0.6 * red) & (green < 0.88 * red) & (color @ LUMA > floor)

    if name in {"tower", "tower2"}:
        label = pieces(position, faces)

        for part in np.unique(label[signal]):
            mine = label == part

            if np.sort(np.ptp(position[mine], axis=0))[1] < 0.04:
                signal &= ~mine
                tint(mine, color @ LUMA, [1.4, 0.86, 0.6], 0.8)

        deck = (code == FORMED) & (normal[:, 1] > 0.9) & (position[:, 1] > 10)
        color[deck] = np.minimum(color[deck], 58 + color[deck] * 0.42)
        soffit = (code == FORMED) & (normal[:, 1] < -0.5) & (position[:, 1] > 1.5)
        tint(soffit, color @ LUMA * 1.12, [0.93, 1.13, 0.42], 0.85)

    tint(signal, color @ LUMA * lift, [1.4, 1.02, 0.1], 0.9)

    if name in {"tower", "tower2"}:
        masonry(position, label, color, code)

    if name == "hoarding":
        ply = code == OSB
        band = (code == 120) & (blue > 1.15 * red)
        tint(ply, 186 - 0.5 * np.maximum(186 - color @ LUMA * 1.2, -20), [1.25, 0.985, 0.6], 0.85)
        tint(band, color @ LUMA * 1.05, [0.56, 1.05, 1.5], 0.9)

    if name == "core":
        lining = (code == FORMED) & (normal[:, 2] > 0.5)
        tint(lining, color @ LUMA, [1.0, 1.07, 0.68], 0.9)

    rgba[:, :3] = np.clip(np.rint(color / 3) * 3, 0, 255)


def run(source, output):
    data = bytearray(source.read_bytes())
    length = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:20 + length])

    for mesh in doc["meshes"]:
        for primitive in mesh["primitives"]:
            attrs = primitive["attributes"]
            position, normal, rgba = (accessor(doc, data, 28 + length, attrs[k]) for k in ("POSITION", "NORMAL", "COLOR_0"))
            uv = accessor(doc, data, 28 + length, attrs["TEXCOORD_0"]) if "TEXCOORD_0" in attrs else None
            faces = accessor(doc, data, 28 + length, primitive["indices"]).reshape(-1, 3)

            separate(source.name.split(".")[0], position, normal, uv, faces, rgba)

    output.write_bytes(data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()

    for path in sorted(args.source.glob("*.glb")):
        run(path, args.output / path.name)
