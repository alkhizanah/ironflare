import ctypes
import json
import struct
import sys
from pathlib import Path

import meshoptimizer as mo
import numpy as np
from embreex import rtcore_scene as rtcs
from embreex.mesh_construction import TriangleMesh

SIZE, REF = ctypes.c_size_t, ctypes.c_void_p
mo.simplifier.lib.meshopt_simplifyWithAttributes.argtypes = [REF, REF, SIZE, REF, SIZE, SIZE, REF, SIZE, REF, SIZE, REF, SIZE, ctypes.c_float, ctypes.c_uint, REF]
mo.simplifier.lib.meshopt_simplifyWithAttributes.restype = SIZE
SRC, OUT = Path(sys.argv[1]), Path(sys.argv[2])
BUDGET = json.loads(sys.argv[3]) if len(sys.argv) > 3 else {}
BUDGET = {"head": 2300, "torso": 2450, "waist": 2300, "arm": 2300, "hand": 3000, "leg": 2000, "blade": 740} | BUDGET
MID, HIP, LIFT = 0.142, 0.022, 0.067
raw = SRC.read_bytes()
size = struct.unpack("<I", raw[12:16])[0]
doc, blob = json.loads(raw[20 : 20 + size]), raw[28 + size :]
KIND = {5121: np.uint8, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
WIDE = {"SCALAR": 1, "VEC3": 3, "VEC4": 4}


def accessor(i):
    a = doc["accessors"][i]
    v = doc["bufferViews"][a["bufferView"]]
    wide = WIDE[a["type"]]

    return np.frombuffer(blob, KIND[a["componentType"]], a["count"] * wide, v.get("byteOffset", 0) + a.get("byteOffset", 0)).reshape(-1, wide)


def unit(a):
    return a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-12)


def turn(p):
    return np.stack((p[..., 2] - MID, p[..., 1], HIP - p[..., 0]), -1).astype(np.float64)


parents, world = {}, {}

for i, node in enumerate(doc["nodes"]):
    for c in node.get("children", []):
        parents[c] = i


def matrix(i):
    if i in world:
        return world[i]

    node = doc["nodes"][i]
    x, y, z, w = node.get("rotation", (0, 0, 0, 1))
    m = np.eye(4)
    m[:3, :3] = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]) * node.get("scale", (1, 1, 1))
    m[:3, 3] = node.get("translation", (0, 0, 0))
    world[i] = (matrix(parents[i]) if i in parents else np.eye(4)) @ m

    return world[i]


joints = doc["skins"][0]["joints"]
bone_names = [doc["nodes"][j]["name"] for j in joints]
AT = {n: turn(matrix(j)[:3, 3]) for n, j in zip(bone_names, joints)}
parts = []

for node in doc["nodes"]:
    if "mesh" not in node:
        continue

    for p in doc["meshes"][node["mesh"]]["primitives"]:
        at = p["attributes"]
        J, W = accessor(at["JOINTS_0"]), accessor(at["WEIGHTS_0"]).astype(np.float64)
        total = np.zeros((len(J), len(joints)))

        for k in range(4):
            np.add.at(total, (np.arange(len(J)), J[:, k]), W[:, k])

        order = np.argsort(-total.sum(0))[:2]
        a, b = (bone_names[o] for o in order)
        t = total[:, order[1]] / np.maximum(total[:, order].sum(1), 1e-9)
        parts.append(dict(name=node["name"], P=turn(accessor(at["POSITION"])), N=unit(np.stack([accessor(at["NORMAL"])[:, k] * s for k, s in ((2, 1), (1, 1), (0, -1))], 1)), F=accessor(p["indices"]).reshape(-1, 3).astype(np.int64), mat=p["material"], bone=a, other=b if t.max() > 1e-3 else a, t=t))

FLIP = np.array((-1, 1, 1))
key = lambda P: tuple(sorted(map(tuple, np.round(P * 400).astype(int).tolist())))
seen = {}

for i, p in enumerate(parts):
    p["twice"] = False
    p["drop"] = False
    seen.setdefault((p["mat"], len(p["P"])), []).append(i)

for ids in seen.values():
    for i in ids:
        p = parts[i]

        if p["drop"] or p["twice"] or p["P"][:, 0].mean() < 0.004:
            continue

        for j in ids:
            q = parts[j]

            if j == i or q["drop"] or q["twice"] or np.abs(q["P"].mean(0) * FLIP - p["P"].mean(0)).max() > 0.002:
                continue

            low, high = (q["P"] * FLIP).min(0), (q["P"] * FLIP).max(0)

            if max(np.abs(low - p["P"].min(0)).max(), np.abs(high - p["P"].max(0)).max()) < 0.002:
                p["twice"], q["drop"] = True, True
                break

for p in parts:
    if not p["drop"] and not p["twice"] and p["bone"].endswith((".L", ".R")):
        p["twice" if p["bone"].endswith(".L") else "drop"] = True

lone = [(p["name"], p["bone"], p["mat"], len(p["P"])) for p in parts if not p["drop"] and not p["twice"] and p["bone"].endswith((".L", ".R"))]
print("parts", len(parts), "pairs", sum(p["twice"] for p in parts), "limb parts without a twin", lone[:12])
assert not any(p["twice"] and p["bone"].endswith(".R") for p in parts)
whole = [(p["P"][p["F"]]).astype(np.float32) for p in parts]
scene = rtcs.EmbreeScene()
TriangleMesh(scene, np.concatenate(whole))
rng = np.random.default_rng(3)
g = np.arange(96) + 0.5
polar, spin = np.arccos(1 - 2 * g / 96), np.pi * (1 + 5**0.5) * g
SPHERE = np.stack((np.cos(spin) * np.sin(polar), np.cos(polar), np.sin(spin) * np.sin(polar)), 1)


def openness(P, N):
    free, total = np.zeros(len(P)), np.zeros(len(P))

    for d in SPHERE:
        ok = np.flatnonzero(N @ d > 0.08)

        if not len(ok):
            continue

        hit = scene.run((P[ok] + N[ok] * 0.0007).astype(np.float32), np.repeat(d[None], len(ok), 0).astype(np.float32))
        w = N[ok] @ d
        free[ok] += w * (hit < 0)
        total[ok] += w

    return free / np.maximum(total, 1e-6)


REGION = {"Pelvis": "waist", "Thorax": "torso", "Cervical": "head", "Crown": "head", "UpperArm": "arm", "Forearm": "arm", "Hand": "hand", "Tibia": "leg", "Knee": "blade", "Spring": "blade"}
regions = {}

for i, p in enumerate(parts):
    if p["drop"]:
        continue

    regions.setdefault(REGION.get(p["bone"].split(".")[0], "hand"), []).append(i)

flat = lambda P, F: unit(np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]]))
kept = {}

for region, ids in regions.items():
    P, N, F, own, open_ = [], [], [], [], []
    base = 0

    for i in ids:
        p = parts[i]
        k = np.concatenate((np.round(p["P"] * 50000), np.round(p["N"] * 40)), 1).astype(np.int64)
        _, first, index = np.unique(k, axis=0, return_index=True, return_inverse=True)
        f = index.ravel()[p["F"]]
        f = f[(f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 0] != f[:, 2])]
        n = flat(p["P"][first], f)
        v = p["P"][first]
        o = np.max([openness((v[f] * m[None, :, None]).sum(1), n) for m in np.array([(1 / 3, 1 / 3, 1 / 3), (0.8, 0.1, 0.1), (0.1, 0.8, 0.1), (0.1, 0.1, 0.8)])], 0)
        P.append(v)
        N.append(p["N"][first])
        F.append(f + base)
        own.append(np.full(len(f), i))
        open_.append(o)
        p["first"], p["base"], p["count"] = first, base, len(first)
        base += len(first)

    P, N, F, own, open_ = np.concatenate(P), np.concatenate(N), np.concatenate(F), np.concatenate(own), np.concatenate(open_)
    twice = np.array([parts[i]["twice"] for i in own])
    dark = {"waist": 0.05, "hand": 0.1, "torso": 0.09}.get(region, 0.035)
    show = open_ > dark
    before, visible = (1 + twice).sum(), (1 + twice)[show].sum()
    F, own = F[show], own[show]
    pos = np.ascontiguousarray(P, np.float32)
    nor = np.ascontiguousarray(N, np.float32)
    target, goal = BUDGET[region], BUDGET[region] / 1.7

    best = None

    for _ in range(9):
        out = np.zeros(F.size, np.uint32)
        n = mo.simplify_with_attributes(out, np.ascontiguousarray(F.ravel(), np.uint32), pos, nor, np.array((0.35, 0.35, 0.35), np.float32), target_index_count=int(goal) * 3, target_error=1.0, options=mo.SIMPLIFY_SPARSE | mo.SIMPLIFY_PRUNE | mo.SIMPLIFY_ERROR_ABSOLUTE)
        small = out[:n].reshape(-1, 3).astype(np.int64)
        owner = np.searchsorted(np.array([parts[i]["base"] for i in ids]), small[:, 0], "right") - 1
        mine = np.array(ids)[owner]
        final = sum(2 if parts[i]["twice"] else 1 for i in mine)

        if best is None or abs(final - target) < abs(best[0] - target):
            best = final, small, mine

        if abs(final - target) < target * 0.02 or n == F.size:
            break

        goal *= (target / max(final, 1)) ** 0.6

    final, small, mine = best
    print(region, "parts", len(ids), "all", before, "visible", visible, "kept", final, "parts left", len(set(mine)))

    for i in set(mine.tolist()):
        kept[i] = small[mine == i] - parts[i]["base"]
        full = F[own == i]

        if len(kept[i]) >= 16 or len(full) < 40 or np.sort(np.ptp(parts[i]["P"], 0))[1] < 0.02:
            continue

        out = np.zeros(full.size, np.uint32)
        n = mo.simplify_with_attributes(out, np.ascontiguousarray(full.ravel(), np.uint32), pos, nor, np.zeros(3, np.float32), target_index_count=28 * 3, target_error=1.0, options=mo.SIMPLIFY_SPARSE)
        kept[i] = out[:n].reshape(-1, 3).astype(np.int64) - parts[i]["base"]
        print("  fuller", parts[i]["name"], len(kept[i]))

rows = []

for i, f in sorted(kept.items()):
    p = parts[i]
    v, n, t = p["P"][p["first"]], p["N"][p["first"]], p["t"][p["first"]]
    used, f = np.unique(f, return_inverse=True)
    f = f.reshape(-1, 3)
    rows.append(dict(name=p["name"], mat=p["mat"], bone=p["bone"], other=p["other"], twice=p["twice"], P=v[used], N=n[used], T=t[used], F=f))

np.savez(OUT, rows=np.array(rows, object), at=np.array(AT, object))
print("TOTAL", sum(len(r["F"]) * (2 if r["twice"] else 1) for r in rows), "rows", len(rows))
blade = [p for p in parts if p["name"].startswith("prosthetics") and not p["drop"]][0]["P"]
low = np.unique(np.round(blade, 3), axis=0)
print("BLADE", low[np.argsort(-low[:, 1])][:, 1:].tolist())
print({k: np.round(v, 3).tolist() for k, v in AT.items() if k.endswith(".L") or "." not in k})
