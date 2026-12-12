import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import bmesh
import bpy
import landmarks
import pf
import props
import sf
import sky

ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
OUT = os.environ.get("OUT") or os.path.join(ROOT, "src", "client", "assets", "props", "scifi")
KIT = os.environ.get("KIT") or os.path.join(ROOT, "src", "shared", "maps", "scifi_kit.zig")
CACHE = os.environ.get("CACHE") or os.path.expanduser("~/.cache/df-patches/scifi/infos.json")
ONLY = [n for n in os.environ.get("ONLY", "").split(",") if n]
SHEETS = os.environ.get("SHEETS", "")

BUILD = {"dy": 1.0, "start": 0.25, "fill": True, "floor": 0.0}
META = {
    "pad": ("building", "none", {"floor": 0.45, "start": 0.5}),
    "dropship": ("building", "none", {"dy": 0.5}),
    "hangar": ("building", "none", {"fill": False, "floor": 0.24, "start": 0.3}),
    "ops": ("building", "none", {}),
    "reactor": ("building", "none", {}),
    "tanks": ("building", "none", {}),
    "piperack": ("building", "none", {}),
    "habmod": ("building", "none", {}),
    "habhub": ("building", "none", {}),
    "walkway": ("building", "none", {"floor": 0.3, "start": 0.35, "fill": False}),
    "mast": ("building", "none", {}),
    "commshut": ("building", "none", {}),
    "crane": ("building", "none", {}),
    "container_r": ("street", "box", None),
    "container_b": ("street", "box", None),
    "container_w": ("street", "box", None),
    "crate": ("street", "box", None),
    "cellrack": ("street", "box", None),
    "pallet": ("street", "box", None),
    "gen": ("street", "box", None),
    "drum": ("street", "cylinder", None),
    "lamp": ("street", "cylinder", None),
    "beacon": ("street", "cylinder", None),
    "barrier": ("street", "box", None),
    "fence": ("street", "box", None),
    "sign": ("street", "none", None),
    "solar": ("street", "box", None),
    "hatch": ("street", "box", None),
    "console": ("street", "box", None),
    "tankette": ("street", "box", None),
    "spool": ("street", "cylinder", None),
    "antenna": ("street", "none", None),
    "boulder": ("rock", "box", None),
    "pebbles": ("rock", "none", None),
    "spire": ("rock", "cylinder", None),
    "mesa": ("rock", "none", None),
    "crystal": ("rock", "box", None),
    "fungus": ("street", "cylinder", None),
    "tether": ("road", "none", None),
    "arch": ("building", "none", {"fill": False}),
    "skydome": ("road", "none", None),
}

REG = dict(landmarks.ALL)
REG.update(props.ALL)
REG.update(sky.ALL)


def shell(bm, y0, y1, cell):
    lo, hi = pf.bounds(bm)
    nx = int(math.ceil((hi.x - lo.x) / cell)) + 2
    ny = int(math.ceil((hi.y - lo.y) / cell)) + 2
    ox = lo.x - cell
    oy = lo.y - cell
    grid = [[0] * ny for _ in range(nx)]

    def mark(px, py):
        i = int((px - ox) / cell)
        j = int((py - oy) / cell)

        if 0 <= i < nx and 0 <= j < ny:
            grid[i][j] = 1

    for f in bm.faces:
        vs = [v.co for v in f.verts]

        if max(v.z for v in vs) < y0 + 0.08 or min(v.z for v in vs) > y1:
            continue

        pts = []

        for a, b in zip(vs, vs[1:] + vs[:1]):
            for tt in (y0, y1):
                if (a.z - tt) * (b.z - tt) < 0:
                    u = (tt - a.z) / (b.z - a.z)
                    pts.append(a + (b - a) * u)

            if y0 <= a.z <= y1:
                pts.append(a.copy())

        for a in pts:
            for b in pts:
                n = max(1, int((b - a).length / (cell * 0.4)))

                for st in range(n + 1):
                    q = a + (b - a) * (st / n)
                    mark(q.x, q.y)

    used = [[0] * ny for _ in range(nx)]
    boxes = []

    for i in range(nx):
        for j in range(ny):
            if not grid[i][j] or used[i][j]:
                continue

            w = 1

            while i + w < nx and grid[i + w][j] and not used[i + w][j]:
                w += 1

            h = 1

            while j + h < ny and all(grid[i + kk][j + h] and not used[i + kk][j + h] for kk in range(w)):
                h += 1

            for a in range(w):
                for b in range(h):
                    used[i + a][j + b] = 1

            boxes.append((ox + i * cell, oy + j * cell, ox + (i + w) * cell, oy + (j + h) * cell))

    return boxes


def solids(ob, opts):
    o = dict(BUILD)
    o.update(opts)
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.faces.ensure_lookup_table()
    lo, hi = pf.bounds(bm)
    pf.CELL = 0.5
    out = []
    runs = {}
    prev = set()
    y = o["start"]

    while y < hi.z - 0.05:
        y1 = min(y + o["dy"], hi.z)
        rects = set()

        for r in (pf.footprint(bm, y, y1) if o["fill"] else shell(bm, y, y1, 0.5)):
            rects.add(tuple(round(v, 3) for v in r))

        for r in prev - rects:
            out.append(runs.pop(r))

        for r in rects:
            if r in runs:
                runs[r][5] = y1
            else:
                runs[r] = [r[0], -r[3], r[2], -r[1], y if (y > o["start"] or o["floor"]) else -0.5, y1]

        prev = rects
        y = y1

    out += runs.values()

    if o["floor"]:
        out.append([lo.x, -hi.y, hi.x, -lo.y, -0.5, o["floor"]])

    bm.free()

    return [[round(v, 3) for v in s] for s in out]


def zf(v):
    return "%.3f" % v


def emit(infos):
    names = [n for n in REG if n in infos]
    out = ["const api = @import(\"api.zig\");", "", "pub const K = enum {"]
    out += ["    %s," % n for n in names]
    out += ["};", "", "pub const kit = api.Kit(K);", "", "pub const table = [_]api.Info{"]

    for n in names:
        i = infos[n]
        out.append("    .{ .file = \"scifi/%s.glb\", .scale = 1.00, .collide = .%s, .group = .%s, .foliage = false, .min = .{ %s }, .max = .{ %s } }," % (n, i["collide"], i["group"], ", ".join(zf(v) for v in i["min"]), ", ".join(zf(v) for v in i["max"])))

    out += ["};", "", "pub const solids = [_][]const [6]f32{"]

    for n in names:
        s = infos[n].get("solids", [])
        out.append("    &.{ %s }," % ", ".join(".{ %s }" % ", ".join(zf(v) for v in b) for b in s))

    out += ["};", ""]

    with open(KIT, "w") as f:
        f.write("\n".join(out))

    full = sum(infos[n]["tris"][0] for n in names)
    print("TRIS scifi", full, "KINDS", len(names), flush=True)


def main():
    os.makedirs(os.path.dirname(CACHE), exist_ok=True)
    infos = json.load(open(CACHE)) if os.path.exists(CACHE) else {}

    for name, fn in REG.items():
        if ONLY and name not in ONLY:
            continue

        bpy.ops.wm.read_factory_settings(use_empty=True)
        ob = fn()
        group, collide, opts = META[name]
        counts = sf.write(ob, OUT, name)
        lo, hi = sf.bounds(ob)
        info = {"group": group, "collide": collide, "tris": counts, "min": [lo[0], lo[2], -hi[1]], "max": [hi[0], hi[2], -lo[1]]}

        if opts is not None:
            info["solids"] = solids(ob, opts)

        infos[name] = info
        print("BUILT", name, counts, [round(hi[i] - lo[i], 2) for i in range(3)], len(info.get("solids", [])), flush=True)

        if SHEETS:
            sf.k.preview([ob], os.path.join(SHEETS, name + ".png"), views=("front", "three_quarter", "right", "back"), res=420)

        with open(CACHE, "w") as f:
            json.dump(infos, f)

    emit(infos)


main()
