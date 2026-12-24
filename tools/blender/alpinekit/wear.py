"""Winter wear for the Alpine props: scanned materials, settled snow, worn edges.

Runs on the output of detail.py. Every face moves to the same material on the
2048 px atlas of scan.py. Walls take their boards from an even mapping, narrow
ones from the full plank rows. Rocks also get smooth normals. Positions, triangles,
vertex order, bounds and the AO and LOD sidecars stay valid.

    wear.py <detail.py output> <output props> <output textures> --maps <scans>
"""
import argparse
import subprocess
import sys
from io import BytesIO
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import detail
import scan
from detail import LUMA, RECT, hashed

STAMP = "alpinekit wear"
NO_ROOF = {"exploder", "logs", "outcrop", "slab"}
ROOF_SNOW = (158, 196, 216, 236), (155, 205, 225, 238), (150, 222, 243, 243)
OLD_ATLAS = "HEAD:src/client/assets/textures/alpine.jpg"
WOOD = {"board0", "board1", "board2", "board3", "board6", "board7", "log", "panel", "slat0", "slat1", "panelgrey", "cut", "end", "bark"}
STONE = {"rock", "block", "masonry"}
STEEL = {"beam0", "beam1", "plate", "tin"}
LONG = {"board0", "board1", "board2", "board3", "board6", "board7", "slat0", "slat1", "beam0", "beam1"}
BARE = {"firepit", "skis", "boards", "drum", "rope", "chair", "skirack"}
CRAGS = {"boulders", "outcrop", "slab", "scree", "cairn", "falls"}
HUNG = {"rope", "chair", "falls"}
BROWN = np.array([104, 80, 62.])
GREY = np.array([140, 134, 126.])
DARK = np.array([92, 73, 58.])
PALE = np.array([216, 202, 182.])
SPAN, COUNT = 7.4, 32


def swatch(mesh, ids):
    u, v = np.median(mesh.tex[ids], axis=0)

    for name, (x, y, w, h) in RECT.items():
        if x <= u < x + w and y <= v < y + h:
            return name

    raise ValueError(f"{mesh.name}: vertices outside the atlas")


def local(mesh, ids, name):
    x, y, w, h = RECT[name]
    gap = detail.GUTTER[name]
    side = 2 if gap < 4 else gap
    u, v = mesh.tex[ids].T

    return np.clip((u - x - side) / (w - 2 * side), 0, 1), np.clip((v - y - gap) / (h - 2 * gap), 0, 1)


def place(mesh, ids, name, u, v, rows=1):
    x, y, w, h = scan.RECT[name]
    gap = scan.GUTTER[name]
    side = 2 if gap < 4 else gap
    h *= rows
    mesh.uv[ids, 0] = np.rint((x + side + np.clip(u, 0, 1) * (w - 2 * side)) * 65535 / 1024)
    mesh.uv[ids, 1] = np.rint((y + gap + np.clip(v, 0, 1) * (h - 2 * gap)) * 65535 / 1024)


def covered(points, triangles, spot):
    a, b, c = (points[triangles[:, k]] for k in range(3))
    p = np.array([spot[0], spot[2]])
    flat = lambda q: q[:, [0, 2]] - p
    pa, pb, pc = flat(a), flat(b), flat(c)
    cross = lambda s, t: s[:, 0] * t[:, 1] - s[:, 1] * t[:, 0]
    wa, wb, wc = cross(pb, pc), cross(pc, pa), cross(pa, pb)
    total = wa + wb + wc
    inside = (np.abs(total) > 1e-9) & (np.minimum.reduce((wa * np.sign(total), wb * np.sign(total), wc * np.sign(total))) >= -1e-9)
    safe = np.where(np.abs(total) > 1e-9, total, 1)
    height = (wa * a[:, 1] + wb * b[:, 1] + wc * c[:, 1]) / safe

    return bool((inside & (height > spot[1] + .03)).any())


def faces(mesh, index):
    triangles = index.reshape(-1, 3).astype(int)
    p = mesh.points
    cross = np.cross(p[triangles[:, 1]] - p[triangles[:, 0]], p[triangles[:, 2]] - p[triangles[:, 0]])
    owner = np.empty(len(p), int)

    for i, ids in enumerate(mesh.groups):
        owner[ids] = i

    total = np.zeros((len(mesh.groups), 3))
    area = np.zeros(len(mesh.groups))
    np.add.at(total, owner[triangles[:, 0]], cross / 2)
    np.add.at(area, owner[triangles[:, 0]], np.linalg.norm(cross, axis=1) / 2)

    return triangles, total / np.maximum(np.linalg.norm(total, axis=1), 1e-12)[:, None], area


def grain(mesh, ids, name):
    pts = mesh.points[ids] - mesh.points[ids].mean(0)
    u, v = local(mesh, ids, name)
    turn = lambda t: np.linalg.lstsq(pts, t - t.mean(), rcond=1e-4)[0]
    across, along = turn(u), turn(v)

    return pts @ detail.unit(across), pts @ detail.unit(along)


def thickened(mesh, ids, name):
    x, y, w, h = RECT[name]
    pts = mesh.points[ids] - mesh.points[ids].mean(0)
    axes = np.linalg.svd(pts, full_matrices=False)[2]
    long, short = pts @ axes[0], pts @ axes[1]
    wide = np.ptp(short)

    if np.ptp(long) < 2.5 * wide or wide < 1e-4:
        return

    u, v = mesh.tex[ids].T
    want = min(wide * np.ptp(u) / max(np.ptp(long), 1e-6), h - 6)

    if np.ptp(v) > .5 * want or want < .6:
        return

    gap = 4 if name in ("board0", "board1", "board2", "board3", "board6", "board7") else 3
    middle = np.clip(v.mean(), y + gap + want / 2, y + h - gap - want / 2)
    mesh.uv[ids, 1] = np.rint((middle + (short - short.min()) / wide * want - want / 2) * 65535 / 1024)


def hearts(mesh, normal, area):
    ends = [(i, ids, mesh.points[ids].mean(0)) for i, ids in enumerate(mesh.groups) if swatch(mesh, ids) == "end"]
    caps = [(i, ids, at) for i, ids, at in ends if len(ids) >= 5 and area[i] > .03]
    lit = set()

    for i, ids, at in ends:
        for j, cap, middle in caps:
            gap = at - middle
            depth = abs(gap @ normal[j])

            if i == j or not 1e-4 < depth < .03 or np.linalg.norm(gap - (gap @ normal[j]) * normal[j]) > .09:
                continue

            rim = abs(normal[i] @ normal[j]) < .5
            heart = normal[i] @ normal[j] > .9 and area[i] < .4 * area[j]

            if not rim and not heart:
                continue

            flat = np.c_[mesh.points[cap] - middle, np.ones(len(cap))]
            fit = np.linalg.lstsq(flat, mesh.tex[cap], rcond=None)[0]
            uv = np.c_[mesh.points[ids] - middle, np.ones(len(ids))] @ fit
            mesh.uv[ids] = np.rint(np.clip(uv, (386, 2), (510, 110)) * 65535 / 1024)
            tone = mesh.col[cap, :3].astype(float).mean(0)
            mesh.col[ids, :3] = np.clip(np.rint(tone * (1.3 if rim else 1.)), 0, 255)
            lit.add(i)
            break

    return lit


def stones(mesh, picks):
    spots = {}
    parent = {i: i for i in picks}

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]

        return i

    for i in picks:
        for v in mesh.groups[i]:
            spots.setdefault(tuple(np.round(mesh.points[v] * 500).astype(int)), []).append((i, v))

    for spot in spots.values():
        for i, _ in spot[1:]:
            parent[root(i)] = root(spot[0][0])

    bodies = {}

    for i in picks:
        bodies.setdefault(root(i), []).append(i)

    return spots, list(bodies.values())


def smoothed(mesh, spots, normal, area, limit):
    bent = {}

    for spot in spots.values():
        for i, v in spot:
            near = {j for j, _ in spot if normal[j] @ normal[i] > limit}
            bent[v] = detail.unit(sum(normal[j] * area[j] for j in near))

    for v, n in bent.items():
        mesh.norm[v] = np.clip(np.rint(127 * n), -127, 127)

    return bent


def crag(mesh, normal, area):
    names = [swatch(mesh, ids) for ids in mesh.groups]
    rock = [i for i, name in enumerate(names) if name in ("rock", "block")]
    snow = [i for i, name in enumerate(names) if name == "snow"]
    spots, bodies = stones(mesh, rock)
    bent = smoothed(mesh, spots, normal, area, .45)
    value = mesh.col[:, :3].astype(float) @ LUMA
    mean = {v: np.mean([value[k] for _, k in spot]) for spot in spots.values() for _, v in spot}

    for v, n in bent.items():
        level = (.75 * mean[v] + .25 * value[v]) ** .7 * 200 ** .3
        level *= np.interp(n[1], [-1, -.35, .1, .5, 1], [.52, .66, .95, 1.18, 1.3])
        mesh.col[v, :3] = np.clip(np.rint(level * np.array([1., 1.005, 1.015])), 40, 255)

    for body in bodies:
        middle = np.concatenate([mesh.points[mesh.groups[i]] for i in body]).mean(0)
        seed = hashed(*middle, 1)
        sides = {}

        for i in body:
            n = normal[i]
            turn = 4 if abs(n[1]) > .86 else int(((np.arctan2(n[0], n[2]) / (2 * np.pi) + seed) % 1) * 4)
            sides.setdefault(turn, []).append(i)

        for turn, side in sides.items():
            angle = 2 * np.pi * ((turn + .5) / 4 - seed)
            out = np.array([np.sin(angle), 0, np.cos(angle)])
            level = np.array([1., 0, 0]) if turn == 4 else np.cross([0, 1., 0], out)
            fall = np.array([0, 0, 1.]) if turn == 4 else np.array([0, -1., 0])
            ids = np.concatenate([mesh.groups[i] for i in side])
            u, v = mesh.points[ids] @ level, mesh.points[ids] @ fall
            scale = np.clip(min(.98 / max(np.ptp(u), 1e-6), .98 / 2.74 / max(np.ptp(v), 1e-6)), 1 / 4.6, 1 / 3.)
            slack = max(0, 1 - np.ptp(u) * scale), max(0, 1 - np.ptp(v) * scale * 2.74)

            for i in side:
                own = mesh.points[mesh.groups[i]]
                a = (own @ level - u.min()) * scale + slack[0] * hashed(seed, turn, 3)
                b = (own @ fall - v.min()) * scale * 2.74 + slack[1] * hashed(seed, turn, 5)
                place(mesh, mesh.groups[i], "rock", detail.held(a, 1.), detail.held(b, 1.))

    if not snow:
        return

    spots, bodies = stones(mesh, snow)
    smoothed(mesh, spots, normal, area, .1)
    anchor = np.array(sorted(bent)) if bent else np.zeros(0, int)

    for body in bodies:
        tops = {v for i in body if normal[i][1] > .3 for v in mesh.groups[i]}
        high = {tuple(np.round(mesh.points[v] * 500).astype(int)) for v in tops}
        side = [i for i in body if normal[i][1] <= .3]
        low = [v for i in side for v in mesh.groups[i] if tuple(np.round(mesh.points[v] * 500).astype(int)) not in high]

        if not side or not high or len(low) < 3 or not len(anchor) or mesh.points[low][:, 1].min() < .06:
            continue

        rest = np.c_[mesh.points[low][:, [0, 2]], np.ones(len(low))]
        plane = np.linalg.lstsq(rest, mesh.points[low][:, 1], rcond=1e-3)[0]
        flat = lambda q: np.c_[q[:, [0, 2]], np.ones(len(q))] @ plane
        above = lambda q: q[:, 1] - flat(q)
        rims = np.array([v for i in side for v in mesh.groups[i] if v not in low])
        line = min(above(mesh.points[low]).max() * 1.1 + .005, np.median(above(mesh.points[rims])) * .62 if len(rims) else 1)

        for i in side:
            ids = mesh.groups[i]
            pts = mesh.points[ids]
            tangent = detail.unit(np.cross([0, 1., 0], normal[i]))
            u = pts @ tangent / 3.4 + hashed(*np.round(normal[i], 1), 5)
            place(mesh, ids, "lip", detail.held(u, 1.), np.clip(.5 - (above(pts) - line) / .36, 0, 1))
            near = anchor[np.argmin(((mesh.points[anchor][None] - pts[:, None]) ** 2).sum(-1), axis=1)]
            blend = np.clip(.5 + (above(pts) - line) / .12, 0, 1)[:, None]
            mesh.col[ids, :3] = np.rint(np.array([250, 251, 254.]) * blend + mesh.col[near, :3] * (1 - blend))


def tinted(color, tone, now):
    return color * (tone / now)


def planked(mesh, ids, across, along, tone, now, seed):
    wide, long = np.ptp(across), np.ptp(along)
    color = mesh.col[ids, :3].astype(float)
    grey = tone is GREY

    if wide <= (.6 if mesh.far else 1.36) and not (grey and wide > .7):
        rows = 2 if grey else int(np.clip(round(wide / .21), 2, 4))
        first = 6 if grey else int(seed * 997) % (5 - rows)
        kept = tone / BROWN if not grey else np.ones(3)
        place(mesh, ids, f"board{first}", detail.window(along, max(5., long), hashed(seed, 3)), (across - across.min()) / wide, rows)

        return color * kept

    start = round(seed * COUNT) / COUNT
    share = min(1., max(1, round(wide / (SPAN * (1.3 if mesh.far else 1)) * COUNT)) / COUNT)
    u = (across - across.min()) / wide * share + min(start, 1 - share)
    place(mesh, ids, "panel", u, detail.window(along, 3.4, hashed(seed, 5)))

    return tinted(color, tone, now["panel"])


def weather_roofs(mesh, normal, area):
    snow = [i for i, ids in enumerate(mesh.groups) if swatch(mesh, ids) == "snow"]

    if not snow or mesh.name in NO_ROOF:
        return 0

    _, bodies = stones(mesh, snow)
    count = 0

    for body in bodies:
        if sum(area[i] for i in body if normal[i][1] > .5) < 1.5:
            continue

        pts = np.concatenate([mesh.points[mesh.groups[i]] for i in body])
        low, tall = pts[:, 1].min(), max(np.ptp(pts[:, 1]), .3)

        for i in body:
            ids = mesh.groups[i]
            rise = np.clip((mesh.points[ids][:, 1] - low) / tall, 0, 1)
            tone = np.stack([np.interp(rise, [0, .2, .5, 1], line) for line in ROOF_SNOW], 1)
            drift = np.array([hashed(*np.round(p, 2), 7) for p in mesh.points[ids]]) - .5
            tone *= 1 + drift[:, None] * np.array([.12, .09, .04])

            if normal[i][1] < .45:
                tone *= [.82, .88, .96]

            mesh.col[ids, :3] = np.clip(np.rint(tone), 0, 255)
            count += 1

    return count


def dress(mesh, now):
    length = int.from_bytes(mesh.data[12:16], "little")
    prim, = mesh.doc["meshes"][0]["primitives"]
    index = detail.old.accessor(mesh.doc, mesh.data, 28 + length, prim["indices"])
    triangles, normal, area = faces(mesh, index)
    counts = {"snow": 0, "base": 0, "edge": 0}
    lit = hearts(mesh, normal, area)
    lodged = {i for i, ids in enumerate(mesh.groups) if mesh.name in CRAGS and swatch(mesh, ids) in ("rock", "block", "snow")}

    for ids in mesh.groups:
        if swatch(mesh, ids) == "snow":
            place(mesh, ids, "snow", *local(mesh, ids, "snow"))

    if lodged:
        crag(mesh, normal, area)

    for i, ids in enumerate(mesh.groups):
        name = swatch(mesh, ids)
        pts = mesh.points[ids]
        n = normal[i]

        if name == "snow" and i in lodged:
            continue

        color = mesh.col[ids, :3].astype(float)
        seed = hashed(*pts.mean(0), 1)
        steep = .80 if name in STONE else .86

        if name in WOOD | STONE | STEEL and mesh.name not in BARE and i not in lodged and n[1] > steep and area[i] > .003 and pts[:, 1].max() > .05:
            spots = [pts.mean(0), *(pts * .8 + pts.mean(0) * .2)][:9]

            if np.mean([covered(mesh.points, triangles, s) for s in spots]) < .34:
                turn = [0, 2] if np.ptp(pts[:, 0]) >= np.ptp(pts[:, 2]) else [2, 0]
                shift = hashed(*pts.mean(0), 9)
                u, v = pts[:, turn[0]] / 3.4 + shift, pts[:, turn[1]] / 1.7 + shift
                place(mesh, ids, "snow", detail.held(u, 1.), detail.held(v, 1.))
                value = color @ LUMA
                shade = np.clip(value / max(value.max(), 1), .84, 1)[:, None]
                mesh.col[ids, :3] = np.rint(np.array([250, 251, 254.]) * shade)
                counts["snow"] += 1
                continue

        _, _, size = detail.oriented(pts, n)
        sheeted = name == "plate" and mesh.name == "top" and area[i] > 3 and size.min() > 1.2

        inward = mesh.name in ("base", "top") and abs(n[1]) < .3 and pts.mean(0) @ n < 0 and area[i] > 3
        screen = name == "glass" and mesh.name == "base" and inward

        if screen or sheeted:
            tall = pts[:, 1] if abs(n[1]) < .8 else pts[:, 0]
            level = np.cross(n, [0, 1, 0]) if abs(n[1]) < .8 else np.array([0, 0, 1.])
            value = color @ LUMA
            mesh.col[ids, :3] = np.rint(255 * np.clip(value / max(value.max(), 1), .92 if inward else .82, 1))[:, None]
            color = planked(mesh, ids, pts @ detail.unit(level), -tall, PALE if inward else DARK, now, seed)
        elif name in ("panel", "panelgrey"):
            across, along = grain(mesh, ids, name)
            color = planked(mesh, ids, across, along, BROWN if name == "panel" else GREY, now, seed)
        elif name == "log" and size.min() > .75:
            along, across = grain(mesh, ids, name)
            color = planked(mesh, ids, across, along, BROWN, now, seed)
        elif name in LONG:
            thickened(mesh, ids, name)

        if name in WOOD | STEEL and size.min() < .032 and size.max() > .12 and i not in lit:
            color = color * 1.14
            counts["edge"] += 1

        if inward and name in ("panel", "panelgrey", "block", "log"):
            color = color * 1.5

        if mesh.name == "base" and name == "plate" and area[i] > 60:
            color = color * 1.5

        if name in WOOD - {"end", "cut", "bark", "board6", "board7", "panelgrey"}:
            color = color * ([.90, .96, 1.03] if n[1] < -.3 else [1.02, 1., .97])

        if name in WOOD | STONE | STEEL and mesh.name not in HUNG and pts[:, 1].min() < .5 and np.ptp(pts[:, 1]) < 1.4:
            rise = np.clip(pts[:, 1] / .5, 0, 1)
            color = color * (.60 + .40 * rise * rise * (3 - 2 * rise))[:, None]
            counts["base"] += 1

        mesh.col[ids, :3] = np.clip(np.rint(color), 0, 255)

    counts["roof"] = weather_roofs(mesh, normal, area)

    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("textures", type=Path)
    parser.add_argument("--maps", type=Path, required=True)
    parser.add_argument("--keep-atlas", action="store_true")
    args = parser.parse_args()

    if args.source.resolve() == args.output.resolve():
        parser.error("Choose a separate output directory")

    args.output.mkdir(parents=True, exist_ok=True)
    args.textures.mkdir(parents=True, exist_ok=True)
    memo = args.textures / "alpine_means.npy"

    if args.keep_atlas and memo.exists():
        now = np.load(memo, allow_pickle=True).item()
    else:
        before = subprocess.run(["git", "-C", str(HERE), "show", OLD_ATLAS], capture_output=True, check=True).stdout
        sheet, now = scan.compose(args.maps, Image.open(BytesIO(before)).convert("RGB"))
        sheet.save(args.textures / "alpine.png")
        sheet.save(args.textures / "alpine.jpg", quality=86, optimize=True)
        detail.old.write_etc(args.textures / "alpine.etc", sheet)
        np.save(memo, now)

    for path in sorted(args.source.glob("*.glb")):
        if path.name.split(".")[0] in detail.SCANNED_TREES:
            continue

        mesh = detail.Mesh(path)
        mesh.far = ".lod" in path.name

        if mesh.doc["asset"].get("generator") != detail.STAMP:
            raise SystemExit(f"{path}: expected the output of detail.py")

        counts = dress(mesh, now)
        detail.STAMP, kept = STAMP, detail.STAMP
        detail.stamp(mesh, args.output / path.name)
        detail.STAMP = kept
        print(path.name, *(f"{k} {v}" for k, v in counts.items()), flush=True)


if __name__ == "__main__":
    main()
