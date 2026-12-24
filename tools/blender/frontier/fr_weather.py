"""Weather the Frontier town kit with scanned timber, paint and sandstone.

Run once on the asset root left by fr_joinery.py (repository commit b3ae933c):

    python3 fr_weather.py <clean asset root> <staging root>

Both roots hold props/frontier and textures/frontier.jpg. Only COLOR_0,
TEXCOORD_0 and the butte normals change in most models, so their AO sidecars
stay valid. The boulders and gravel are rebuilt inside their old bounds and
triangle counts, so bake their AO again with DF_PROPAO.
"""
import argparse
import json
from pathlib import Path
import struct

import numpy as np

from finish import RECT, components, etc_mips
from fr_patina import read
from fr_weather_sheet import DECK, sheet
from fr_weather_stone import BLOCKS, boulder_mesh, butte, corner_normals, dusted, pebbles

PLAIN = {"cactus", "saguaro", "pear", "sage", "drift", "tumbleweed", "spoil"}
LUMA = np.array([.24, .63, .13])


def texels(tex):
    return 1024 if tex.dtype == np.float32 else 1024 / 65535


def inside(uv, rect):
    x, y, w, h = rect

    return (uv[:, 0] > x) & (uv[:, 0] < x + w) & (uv[:, 1] > y) & (uv[:, 1] < y + h)


def rechart(name, points, triangles, uv):
    ore = inside(uv, RECT["ore"])
    strip = inside(uv, (512, 832, 160, 64))
    deck = inside(uv, (672, 832, 96, 64))
    uv[ore, 1] = 390.5 + (uv[ore, 1] - 390.5) * 83 / 179
    uv[strip, 0] = 518.5 + (uv[strip, 0] - 518.5) * 243 / 147

    for ids in components(triangles, len(uv)):
        if not deck[ids[0]]:
            continue

        along = np.clip((uv[ids, 0] - 678.5) / 83, 0, 1)
        across = np.clip((uv[ids, 1] - 838.5) / 51, 0, 1)
        centre = points[ids].mean(0)
        pick = int(abs(np.floor(centre @ [23.7, 11.3, 17.9])))
        lanes = 2 if name == "walk" else 1
        lane = pick % (5 - lanes)

        if pick // 7 % 2:
            along = 1 - along

        uv[ids, 0] = DECK[0] + 6.5 + along * (DECK[2] - 13)
        uv[ids, 1] = DECK[1] + 6.5 + lane * 21 + across * (21 * lanes - 1)


def encode(uv, scale):
    grid = np.rint(uv * 8) / 8 / scale

    return np.float32(grid) if scale == 1024 else np.rint(grid).astype(np.uint16)


def foliage(points, triangles, uv, colour):
    leaf = inside(uv, RECT["neutral"])
    left, top, _, _ = RECT["pear"]

    for order, ids in enumerate(components(triangles, len(points))):
        if not leaf[ids[0]]:
            continue

        flat = points[ids] - points[ids].mean(0)
        _, _, axes = np.linalg.svd(flat, full_matrices=False)
        plane = flat @ axes[:2].T
        plane = plane / np.abs(plane).max() * 13
        uv[ids] = plane + [left + 92 + order * 37 % 60, top + 40 + order * 53 % 46]
        level = colour[ids] @ LUMA
        colour[ids] = level[:, None] / level.mean() * (np.array([196, 206, 172]) * (.86 + .24 * (order * .618 % 1)))


def surfaces(uv):
    timber = inside(uv, RECT["wood"]) | inside(uv, RECT["pigmented_wood"]) | inside(uv, RECT["shutter"])
    timber |= inside(uv, RECT["teal"]) | inside(uv, RECT["cream"]) | inside(uv, RECT["red"])
    timber |= inside(uv, (512, 832, 256, 64)) | inside(uv, DECK)
    mineral = inside(uv, RECT["masonry"]) | inside(uv, RECT["ashlar"]) | inside(uv, RECT["adobe"])

    return timber, mineral


def weather(name, points, normals, triangles, uv, colour):
    timber, mineral = surfaces(uv)
    raw = inside(uv, RECT["wood"]) | inside(uv, (512, 832, 256, 32)) | inside(uv, DECK)
    rng = np.random.default_rng(sum(name.encode()))

    for ids in components(triangles, len(points)):
        value, warmth = rng.normal(0, 1, 2)
        if raw[ids[0]]:
            colour[ids] *= (1 + .055 * np.clip(value, -2, 2)) * (1 + np.array([1, 0, -1]) * .018 * np.clip(warmth, -2, 2))
        elif timber[ids[0]] or mineral[ids[0]]:
            colour[ids] *= 1 + .028 * np.clip(value, -2, 2)

    sun = np.clip((normals[:, 1] - .55) / .4, 0, 1) * np.clip(points[:, 1] / .8, 0, 1) * raw
    level = (colour @ LUMA)[:, None]
    colour += (level * [1.13, 1.08, .99] - colour) * (.30 * sun)[:, None]
    colour *= (1 + .07 * sun)[:, None]
    height = points[:, 1] + .11 * np.sin(points[:, 0] * 2.3 + points[:, 2] * 1.7)
    foot = np.clip(1 - height / .62, 0, 1) ** 1.4 * (timber | mineral)
    up = np.clip(normals[:, 1], 0, 1)
    colour[:] = dusted(colour, foot * (.30 + .16 * up))


def pack(path, position, normal, uv, colour, alpha, scale):
    data = path.read_bytes()
    length = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:20 + length])
    rgba = np.column_stack((colour, alpha)).astype(np.uint8)
    tex = encode(uv, scale)
    table = np.column_stack((np.round(position, 4), np.round(normal, 3), rgba, tex))
    _, first, index = np.unique(table, axis=0, return_index=True, return_inverse=True)
    order = np.argsort(first)
    rank = np.empty(len(order), int)
    rank[order] = np.arange(len(order))
    keep = first[order]
    index = rank[index.ravel()].astype(np.uint16)
    blocks = {
        "POSITION": np.float32(position[keep]), "NORMAL": np.float32(normal[keep]),
        "COLOR_0": rgba[keep], "TEXCOORD_0": tex[keep], "indices": index,
    }
    primitive = doc["meshes"][0]["primitives"][0]
    slots = {**{primitive["attributes"][k]: k for k in list(blocks)[:4]}, primitive["indices"]: "indices"}
    blob, views = b"", []

    for slot, accessor in enumerate(doc["accessors"]):
        block = blocks[slots[slot]]
        raw = block.tobytes()
        views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": len(raw), "target": 34963 if slots[slot] == "indices" else 34962})
        blob += raw + b"\0" * (-len(raw) % 4)
        accessor.update(bufferView=slot, count=len(block))
        accessor.pop("byteOffset", None)

        if slots[slot] == "POSITION":
            accessor["min"], accessor["max"] = block.min(0).tolist(), block.max(0).tolist()

    doc["bufferViews"] = views
    doc["buffers"] = [{"byteLength": len(blob)}]
    head = json.dumps(doc, separators=(",", ":")).encode()
    head += b" " * (-len(head) % 4)

    return (struct.pack("<III", 0x46546C67, 2, 28 + len(head) + len(blob)) + struct.pack("<II", len(head), 0x4E4F534A)
            + head + struct.pack("<II", len(blob), 0x004E4942) + blob)


def rebuild(path, name, attributes, triangles, uv):
    points, colour = attributes["POSITION"], attributes["COLOR_0"][:, :3].astype(float)
    stone = inside(uv, RECT["rock"])

    if name == "gravel":
        rest = triangles[inside(uv, RECT["neutral"])[triangles].all(1)].ravel()
        tone = np.array([244., 250, 255])
        p, n, t, c = pebbles(tone)
        budget = len(triangles)
        old = points[stone]
        low, high = old.min(0), old.max(0)
        p = (p - p.min(0)) / np.ptp(p, axis=0) * (high - low) + low
        p = np.concatenate((p, points[rest]))
        n = np.concatenate((n, attributes["NORMAL"][rest]))
        t = np.concatenate((t, uv[rest]))
        c = np.concatenate((c, colour[rest]))
        assert len(p) // 3 <= budget, (len(p) // 3, budget)
    else:
        tone = np.median(colour[stone], axis=0) * [1.04, 1.10, 1.14]
        bounds = np.stack((points.min(0), points.max(0))).astype(float)
        p, n, t, c = boulder_mesh(name, bounds, len(triangles), tone)

    print(name, len(triangles), "->", len(p) // 3)

    return pack(path, p, n, t, c, np.full(len(p), 255), texels(attributes["TEXCOORD_0"]))


def finish(path, output):
    name = path.name.split(".")[0]
    data, attributes, triangles = read(path)
    points, normals, rgba, tex = (attributes[k] for k in ("POSITION", "NORMAL", "COLOR_0", "TEXCOORD_0"))
    scale = texels(tex)
    uv = tex.astype(float) * scale

    if name in BLOCKS or name == "gravel":
        output.write_bytes(rebuild(path, name, attributes, triangles, uv))
        return

    colour = rgba[:, :3].astype(float)
    rechart(name, points, triangles, uv)

    if name.startswith("mesa_") or name == "pillar":
        smooth, _ = corner_normals(points.astype(float), triangles, 44)
        flat = triangles.ravel()
        counts = np.bincount(flat, minlength=len(points))
        single = counts[flat] == 1
        normals[flat[single]] = smooth.reshape(-1, 3)[single]
        if name != "pillar":
            done = butte(name, points.astype(float), triangles, uv)
            print(path.name, "recharted", done, "of", len(triangles))
    elif name not in PLAIN:
        weather(name, points, normals, triangles, uv, colour)

    elif name == "sage":
        foliage(points.astype(float), triangles, uv, colour)

    rgba[:, :3] = np.clip(np.rint(colour / 4) * 4, 0, 255)
    tex[:] = encode(uv, scale)
    output.write_bytes(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()

    if args.source.resolve() == args.output.resolve():
        parser.error("Choose a separate staging directory.")

    _, walk, _ = read(args.source / "props/frontier/walk.glb")
    if inside(walk["TEXCOORD_0"].astype(float) * texels(walk["TEXCOORD_0"]), DECK).any():
        parser.error("The source is already weathered. Use the clean export.")

    models = args.output / "props/frontier"
    textures = args.output / "textures"
    models.mkdir(parents=True, exist_ok=True)
    textures.mkdir(parents=True, exist_ok=True)
    sheet(args.source / "textures/frontier.jpg", etc_mips, textures)

    for path in sorted((args.source / "props/frontier").glob("*.glb")):
        finish(path, models / path.name)


if __name__ == "__main__":
    main()
