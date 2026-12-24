import argparse
import io
import json
from pathlib import Path
import struct
import zlib

import numpy as np
from PIL import Image

from clean_walls import BLIND_GLASS, CLEAR_GLASS, PANEL, PRECAST, RENDER, WOOD, Model

WHITE = (126, 123, 118)
PALE = (138, 132, 121)
CREAM = (136, 130, 116)
SAGE = (118, 117, 103)
STONE = (119, 115, 103)
OCHRE = (140, 129, 111)
CEDAR = (74, 53, 40)
TILES = (28, 33, 42)
STEEL = (22, 25, 29)
CONCRETE = (106, 101, 92)
BLOCKS = (111, 112, 113)
FRAME = (110, 111, 110)
BLINDS = (62, 69, 80)
PANES = (47, 65, 87)
IRON = (24, 26, 30)
METAL = 30
DECK = (10, 12)
DECK_SHADE = 0.72
LID = (136, 133, 128)
BLOCK = 50
RIBBED = 38
KAWARA = 3
CORE = 64
RIB_SHINE = 1.7
SIDING = 9
PANE = 37
TROWELLED = 39
GLASSHOUSE = 41
SHEET_TOP, SHEET_MID, SHEET_EDGE = 102 / 512, 307 / 512, 0.5 / 512
ROOF_GLASS = (178, 188, 184)
HIGH_GLASS = (160, 172, 152)
LOW_GLASS = (98, 116, 68)
ALLOY = (158, 160, 158)
COLUMNS = 4
ROOFS = {"shop2": (-0.21, -1.95, 3.9 / 17), "barhut": (-0.02, -1.95, 3.9 / 17), "wide": (-0.25, -3.95, 7.9 / 35)}
PAINTS = {
    "wide": {RENDER: CREAM, PRECAST: TILES},
    "corner": {RENDER: WHITE},
    "apartment": {RENDER: CREAM},
    "konbini": {RENDER: CREAM},
    "tower": {PANEL: PALE},
    "parlour": {PANEL: SAGE, RENDER: SAGE},
    "shop3": {RENDER: STONE},
    "shop2": {RENDER: OCHRE, WOOD: CEDAR, PRECAST: TILES},
    "barhut": {RENDER: OCHRE, WOOD: CEDAR, PRECAST: TILES},
    "shed": {WOOD: CEDAR},
    "toolshed": {RIBBED: STEEL},
    "stonefence": {PRECAST: CONCRETE},
    "blockwall": {PRECAST: BLOCKS, BLOCK: BLOCKS},
    "lamp": {METAL: FRAME},
    "pole": {METAL: FRAME},
    "greenhouse": {METAL: ALLOY},
}
FAR_LEAF = {"bush": (0.64, 0.62, 0.6), "tree": (0.76, 0.74, 0.71)}
AUTUMN = (0.86, 0.56, 0.62)
DARK = {BLIND_GLASS: BLINDS, CLEAR_GLASS: PANES, METAL: IRON}
GLASS = {BLIND_GLASS, CLEAR_GLASS}
SIDED = {"shop2", "barhut", "shed", "wide"}
HOUSES = {"wide", "corner", "apartment", "konbini", "tower", "parlour", "shop3", "shop2", "barhut"}


def glaze(model):
    glass = model.layer == CLEAR_GLASS
    high = np.clip((model.pos[:, 1] - 0.5) / 1.8, 0, 1)[:, None]
    wall = np.array(LOW_GLASS) * (1 - high) + np.array(HIGH_GLASS) * high
    rgb = model.rgb()
    rgb[glass] = np.where(model.pos[glass, 1:2] > 2.32, np.array(ROOF_GLASS), wall[glass])
    layer = model.layer.copy()
    layer[glass] = GLASSHOUSE
    model.store(rgb, layer)


def pale(data):
    data = bytes(data)
    length = struct.unpack("<I", data[12:16])[0]
    doc, blob = json.loads(data[20 : 20 + length]), data[28 + length :]
    view = doc["bufferViews"][doc["images"][0]["bufferView"]]
    start = view["byteOffset"]
    pixels = np.asarray(Image.open(io.BytesIO(blob[start : start + view["byteLength"]])).convert("RGBA"), float).copy()
    red = pixels[..., :1]
    flower = np.clip((red - 1.06 * pixels[..., 1:2]) / 12, 0, 1) * np.clip((red - 130) / 80, 0, 1)
    pixels[..., 1:3] += flower * (red - pixels[..., 1:3]) * (0.68, 0.6)
    packed = io.BytesIO()
    Image.fromarray(np.uint8(np.clip(pixels, 0, 255))).save(packed, "PNG", optimize=True)
    picture = packed.getvalue()
    blob = blob[:start] + picture + bytes(-len(picture) % 4)
    view["byteLength"], doc["buffers"][0]["byteLength"] = len(picture), len(blob)
    text = json.dumps(doc, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    body = struct.pack("<I4s", len(text), b"JSON") + text + struct.pack("<I4s", len(blob), b"BIN\0") + blob

    return struct.pack("<4sII", b"glTF", 2, 12 + len(body)) + body


def bloom(model):
    rgb = model.rgb()
    flower = rgb[:, 2] > rgb[:, 1] * 1.02
    centre = np.array([0, 3.9, 0])
    out = (model.pos - centre) / np.array([2.2, 2.1, 2.1])
    rim = np.linalg.norm(out, axis=1)
    lift = 0.5 * np.clip((rim - 0.45) / 0.45, 0, 1) + 0.5 * np.clip((out[:, 1] + 0.5) / 1.1, 0, 1)
    wave = np.sin(model.pos @ np.array([5.1, 3.3, 4.2])) * np.sin(model.pos @ np.array([-3.7, 5.9, 4.9]))
    lift = np.clip(lift + 0.22 * wave, 0, 1)[flower, None]
    rgb[flower] = np.array([216, 152, 174]) * (1 - lift) + np.array([246, 252, 252]) * lift
    model.store(rgb, model.layer)


def deck(name, model):
    normal = model.normal / np.maximum(np.linalg.norm(model.normal.astype(float), axis=1), 1e-6)[:, None]
    rgb = model.rgb()
    top = (normal[:, 1] > 0.9) & (model.pos[:, 1] > 3.35)
    rgb[np.isin(model.layer, DECK) & top] *= DECK_SHADE

    if name not in ROOFS:
        rgb[(model.layer == CORE) & top] = LID

    model.store(rgb, model.layer)


def spread(model):
    corners = model.pos[model.tri]
    size = np.linalg.norm(np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0]), axis=1)
    total = np.zeros(len(model.pos))

    for k in range(3):
        np.add.at(total, model.tri[:, k], size)

    return total


def middle(values, weight):
    order = np.argsort(values)
    share = np.cumsum(weight[order])

    return values[order][np.searchsorted(share, share[-1] / 2)]


def repaint(model, paints):
    rgb = model.rgb()
    weight = spread(model)

    for layer, paint in paints.items():
        part = model.layer == layer

        if layer in GLASS:
            part &= rgb[:, 2] > rgb[:, 0] * 1.05

        if not part.any():
            continue

        base = np.array([middle(rgb[part, c], weight[part]) for c in range(3)])
        rgb[part] = np.minimum(rgb[part] / np.maximum(base, 1), 1.3) * np.array(paint, float)

    model.store(rgb, model.layer)


def whole(model, part):
    while True:
        hit = part[model.tri]
        split = hit.any(axis=1) & ~hit.all(axis=1)

        if not split.any():
            return part

        part = part.copy()
        part[model.tri[split]] = False


def clad(name, model):
    layer = model.layer.copy()
    boards = layer == WOOD

    if model.uv is None:
        return

    if name in HOUSES:
        layer[layer == CLEAR_GLASS] = PANE
        layer[layer == PANEL] = TROWELLED

    if name in SIDED and boards.any():
        layer[boards] = SIDING
        model.uv[boards, 0] *= 2 / 2.4
        model.uv[boards, 1] *= 1 / 2.34

    if name in ROOFS:
        ridge, first, pitch = ROOFS[name]
        normal = model.normal / np.maximum(np.linalg.norm(model.normal.astype(float), axis=1), 1e-6)[:, None]
        tiles = whole(model, (layer == PRECAST) & (normal[:, 1] > 0.2) & (normal[:, 1] < 0.97))
        layer[tiles] = KAWARA
        across = (model.pos[:, 0] - first) / pitch
        model.uv[tiles, 0] = across[tiles] / COLUMNS
        ribs = tiles & (np.abs(across - np.rint(across)) < 0.17)
        rgb = model.rgb()
        rgb[ribs] *= RIB_SHINE
        model.store(rgb, model.layer)
        model.uv[tiles, 1] = np.abs(model.pos[tiles, 2] - ridge)

        core = model.layer == CORE
        roof = whole(model, core & (normal[:, 1] > 0.3))
        rgb = model.rgb()
        rgb[core] = PANES
        rgb[roof] = TILES
        model.store(rgb, model.layer)

    model.store(model.rgb(), layer)


def chart_panes(source):
    boxes = []

    for path in sorted(source.glob("greenhouse*.glb"), key=lambda f: f.name != "greenhouse.glb"):
        model = Model(path)

        if model.uv is None:
            continue

        pane = np.rint(model.color[:, 3].astype(float) * 64 / model.top) == GLASSHOUSE
        normal = model.normal.astype(float)
        normal /= np.maximum(np.linalg.norm(normal, axis=1, keepdims=True), 1e-6)
        glass = model.tri[pane[model.tri].all(1)].astype(int)
        joined, label = islands(np.column_stack((model.pos, np.round(normal * 4) * 10)), glass)

        for k in np.unique(label[joined]):
            mine = np.zeros(len(model.uv), bool)
            mine[np.unique(glass[label[joined[:, 0]] == k])] = True
            points = model.pos[mine]
            low, high = points.min(0), points.max(0)

            if path.name == "greenhouse.glb":
                boxes.append((low, high))
            else:
                low, high = min(boxes, key=lambda box: distance(box, points, low, high))

            wide = high - low

            if high[1] > 2.5 or wide[0] > 0.5 and wide[2] > 0.5:
                along = np.where(np.abs(normal[mine, 2]) > 0.7, points[:, 0] / 3.84, points[:, 2] / 6.12)
                model.uv[mine] = np.column_stack((0.25 + 0.38 * along, SHEET_TOP * (0.94 - 0.84 * np.clip((points[:, 1] - 2.2) / 2.3, 0, 1))))
                continue

            axis = 2 if wide[2] > wide[0] else 0
            t = np.clip((points[:, axis] - low[axis]) / max(wide[axis], 1e-3), 0, 1)
            s = np.clip((high[1] - points[:, 1]) / max(wide[1], 1e-3), 0, 1)
            mark = zlib.crc32(np.round((low + high) * 2).astype(np.int32).tobytes())
            t = 1 - t if mark & 2 else t
            tier = "tall" if wide[1] > 1.3 else "upper" if (low[1] + high[1]) / 2 > 1.35 else "lower"
            v0, v1 = {"tall": (SHEET_TOP, 1), "upper": (SHEET_TOP, SHEET_MID), "lower": (SHEET_MID, 1)}[tier]
            model.uv[mine] = np.column_stack(((mark >> 3 & 1) * 0.5 + SHEET_EDGE + t * (0.5 - 2 * SHEET_EDGE), v0 + SHEET_EDGE + s * (v1 - v0 - 2 * SHEET_EDGE)))

        path.write_bytes(model.data)


def islands(points, triangles):
    unique, inverse = np.unique(np.round(points, 3), axis=0, return_inverse=True)
    joined = inverse.reshape(-1)[triangles]
    label = np.arange(len(unique))

    while True:
        low = label[joined].min(1)
        next_label = label.copy()

        for corner in range(3):
            np.minimum.at(next_label, joined[:, corner], low)

        if (next_label == label).all():
            return joined, label

        label = next_label


def distance(box, points, low, high):
    lo, hi = box

    return (np.abs(lo - np.minimum(low, lo)).sum() + np.abs(hi - np.maximum(high, hi)).sum()
            + 0.5 * np.abs(np.maximum(lo - points, points - hi)).max()
            + 0.01 * np.abs(lo + hi - low - high).sum() + 0.02 * np.abs(hi - lo).sum())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)

    for name, paints in PAINTS.items():
        paints = paints | DARK if name in HOUSES else paints

        for path in [args.source / f"{name}.glb", *sorted(args.source.glob(f"{name}.lod*.glb"))]:
            model = Model(path)
            repaint(model, paints)
            model.layer = np.rint(model.color[:, 3].astype(float) * 64 / model.top).astype(int)
            clad(name, model)

            if name in HOUSES:
                deck(name, model)

            if name == "greenhouse":
                glaze(model)

            (args.output / path.name).write_bytes(model.data)

    for path in [args.source / "cherry.glb", *sorted(args.source.glob("cherry.lod*.glb"))]:
        model = Model(path)
        bloom(model)
        (args.output / path.name).write_bytes(pale(model.data) if path.stem == "cherry" else model.data)

    path = args.source / "cherry.impostor.glb"
    (args.output / path.name).write_bytes(pale(path.read_bytes()))

    for name, tone in FAR_LEAF.items():
        model = Model(args.source / f"{name}.impostor.glb")
        model.store(model.rgb() * tone, model.layer)
        (args.output / f"{name}.impostor.glb").write_bytes(model.data)

    for path in sorted(args.source.glob("maple*.glb")):
        model = Model(path)
        model.store(model.rgb() * AUTUMN, model.layer)
        (args.output / path.name).write_bytes(model.data)

    chart_panes(args.output)


if __name__ == "__main__":
    main()
