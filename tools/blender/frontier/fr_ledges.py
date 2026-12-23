"""Pull the rings of the Frontier Town mesas into overhanging ledges.

    python3 fr_ledges.py <folder with the fr_unwrap.py output> [output folder]

Triangles and file sizes stay. The rock sheet is laid once per SPANS part of the
way round, mirrored at each end, so the beds run on across several faces. Run it on the
fr_unwrap.py output and give the result to fr_paint.py.
"""
import json
import struct
import sys
from pathlib import Path

import numpy as np

from fr_atlas import GUTTER, RECT, SIZE
from fr_paint import MESAS, pieces, triangles, view

SPANS = {"mesa_0": 4, "mesa_1": 8, "mesa_2": 8}
CREASE = np.cos(np.radians(38))


def read(path):
    data = bytearray(path.read_bytes())
    doc = json.loads(data[20:20 + struct.unpack_from("<I", data, 12)[0]])
    part = doc["meshes"][0]["primitives"][0]
    names = part["attributes"]
    kind = {5126: "<f4", 5122: "<i2", 5120: "i1"}[doc["accessors"][names["NORMAL"]]["componentType"]]

    return data, view(data, doc, names["POSITION"], 3, "<f4"), view(data, doc, names["NORMAL"], 3, kind), view(data, doc, names["COLOR_0"], 4, "u1"), view(data, doc, names["TEXCOORD_0"], 2, "<u2"), triangles(data, doc, part)


def columns(spots, faces):
    owner = pieces(faces, spots)
    body = np.flatnonzero(owner == np.bincount(owner).argmax())
    foot = body[spots[body, 1] < spots[body, 1].min() + .3]
    links = {k: set() for k in body}

    for a, b, c in faces:
        if a in links:
            links[a] |= {b, c}
            links[b] |= {a, c}
            links[c] |= {a, b}

    middle = spots[body].mean(0)
    angle = np.arctan2(spots[:, 2] - middle[2], spots[:, 0] - middle[0])
    lines = [[start] for start in sorted(foot, key=lambda k: angle[k])]
    taken = set(foot)
    live = list(range(len(lines)))

    while live:
        offers = []

        for index in live:
            here, start = lines[index][-1], lines[index][0]

            for k in links[here]:
                turn = abs((angle[k] - angle[here] + np.pi) % (2 * np.pi) - np.pi)

                if spots[k, 1] > spots[here, 1] + .12 and k not in taken and turn < .45:
                    offers.append((turn + .02 * (spots[k, 1] - spots[here, 1]), index, k))

        moved = set()

        for _, index, k in sorted(offers):
            if index not in moved and k not in taken:
                lines[index].append(k)
                taken.add(k)
                moved.add(index)

        live = [index for index in live if index in moved]

    return middle, lines


def ledged(spots, faces, seed):
    middle, lines = columns(spots, faces)
    dice = np.random.default_rng(seed)
    count = int(np.median([len(line) for line in lines]))
    lines = [line[:count] for line in lines if len(line) >= count]
    rows = np.array(lines)
    level = np.median(spots[rows, 1], 0)
    reach = np.median(np.hypot(spots[rows, 0] - middle[0], spots[rows, 2] - middle[2]), 0)
    push = np.zeros(count)
    pairs = [k for k in range(2, count - 1) if level[k + 1] - level[k] < 1.3 and level[k] > 4 and reach[k + 1] > reach[k] + .08]
    kept = [k for at, k in enumerate(pairs) if k - 1 not in pairs[:at]]

    for k in kept:
        push[k] = -1
        push[k + 1] = 1.05

    middle_turn = np.arctan2(spots[rows[:, 0], 2] - middle[2], spots[rows[:, 0], 0] - middle[0])
    moved = spots.copy()
    shade = np.ones(len(spots))
    low, high = spots.min(0), spots.max(0)

    for k in range(count):
        if not push[k]:
            continue

        wave = sum(dice.uniform(.2, .5) * np.sin(middle_turn * step + dice.uniform(0, 6.3)) for step in (1, 2, 3, 5))
        amounts = np.clip(.72 + .5 * wave + dice.normal(0, .13, len(rows)), .12, 1.35)

        for spot, amount in zip(rows[:, k], amounts):
            out = spots[spot] - middle
            out[1] = 0
            out /= max(np.linalg.norm(out), 1e-6)
            moved[spot] += out * push[k] * amount * (.4 if push[k] < 0 else .16)
            moved[spot, 1] += dice.normal(0, .12) + (.1 if push[k] < 0 else -.3)
            shade[spot] = 1 - .3 * min(amount, 1) if push[k] < 0 else 1.06

    return np.clip(moved, low, high), shade, kept, level


def around(spots, faces, spans):
    middle, lines = columns(spots, faces)
    owner = pieces(faces, spots)
    body = owner == np.bincount(owner).argmax()
    turn = np.full(len(spots), np.nan)

    for place, line in enumerate(lines):
        turn[line] = place / len(lines)

    angle = np.arctan2(spots[:, 2] - middle[2], spots[:, 0] - middle[0])
    known = np.flatnonzero(~np.isnan(turn))

    for spot in np.flatnonzero(body & np.isnan(turn)):
        off = np.abs((angle[known] - angle[spot] + np.pi) % (2 * np.pi) - np.pi)
        turn[spot] = turn[known[np.argmin(off + .03 * np.abs(spots[known, 1] - spots[spot, 1]))]]

    wave = turn * spans % 2

    return np.where(wave > 1, 2 - wave, wave)


def shaded(points, faces, spots):
    corners = points[faces]
    flat = np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0])
    unit = flat / np.maximum(np.linalg.norm(flat, axis=1, keepdims=True), 1e-9)
    touching = {}

    for index, face in enumerate(faces):
        for corner in face:
            touching.setdefault(spots[corner], []).append(index)

    out = np.zeros_like(points)

    for index, face in enumerate(faces):
        for corner in face:
            near = np.array(touching[spots[corner]])
            total = flat[near[unit[near] @ unit[index] > CREASE]].sum(0)
            out[corner] += total / max(np.linalg.norm(total), 1e-9)

    return out / np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-9)


def main():
    source = Path(sys.argv[1])
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else source

    for seed, name in enumerate(MESAS):
        base = None

        for path in sorted(source.glob(f"{name}.*glb"), key=lambda p: len(p.name)):
            data, points, normals, rgba, chart, faces = read(path)
            spots, owner = np.unique(np.round(points.astype(float), 2), axis=0, return_inverse=True)
            owner = owner.ravel()

            if base is None:
                moved, shade, kept, level = ledged(spots, owner[faces], seed)
                base = spots, moved - spots, shade, around(spots, owner[faces], SPANS[name])
                print(name, "ledges at", level[kept].round(1))

            away = np.linalg.norm(base[0][None] - spots[:, None], axis=2)
            near = away.argmin(1)
            step = base[1][near] * np.exp(-away.min(1) * 2)[:, None]
            points[:] = np.clip(points + step[owner], points.min(0), points.max(0))
            fresh = shaded(points.astype(float), faces, owner)
            normals[:] = fresh if normals.dtype.kind == "f" else np.rint(fresh * np.iinfo(normals.dtype).max)
            rgba[:, :3] = np.rint(np.clip(rgba[:, :3] * base[2][near][owner][:, None], 0, 255))
            left, top, wide, high = RECT["strata"]
            middle = chart[faces].astype(float).mean(1) / 65535 * SIZE
            share = base[3][near][owner]
            walls = faces[(middle[:, 0] >= left) & (middle[:, 0] < left + wide) & (middle[:, 1] >= top) & (middle[:, 1] < top + high)]
            ids = np.unique(walls[~np.isnan(share[walls]).any(1)])
            chart[ids, 0] = np.rint((left + GUTTER + 2 + share[ids] * (wide - 2 * GUTTER - 4)) / SIZE * 65535)
            corners = points[walls].astype(float)
            flat = np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0])
            caps = np.unique(walls[flat[:, 1] > .72 * np.linalg.norm(flat, axis=1)])
            left, top, wide, high = RECT["rock"]
            low, high_ = points[:, ::2].min(0), points[:, ::2].max(0)
            spread = (points[caps][:, ::2] - low) / (high_ - low)
            chart[caps] = np.rint((np.array([left, top]) + GUTTER + 2 + spread * (np.array([wide, high]) - 2 * GUTTER - 4)) / SIZE * 65535)
            (out / path.name).write_bytes(data)


if __name__ == "__main__":
    main()
