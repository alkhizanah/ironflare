import argparse
import json
import os
import re
import struct
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import faithful as f

VOX = 0.03


def read(path):
    data = open(path, "rb").read()
    n = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20 : 20 + n])
    blob = data[20 + n + 8 :]

    return f.accessor(doc, blob, doc["meshes"][0]["primitives"][0]["attributes"]["POSITION"]).astype(np.float64)


def cells(pos, grow=1):
    base = np.floor(pos / VOX).astype(np.int64)
    out = set()

    for dx in range(-grow, grow + 1):
        for dy in range(-grow, grow + 1):
            for dz in range(-grow, grow + 1):
                out |= set(map(tuple, base + (dx, dy, dz)))

    return out


def member(pts, grid):
    keys = map(tuple, np.floor(pts / VOX).astype(np.int64))

    return np.array([k in grid for k in keys], bool)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("gltf")
    ap.add_argument("dest")
    ap.add_argument("--old", required=True, help="folder with the old body, fork, wheelF and wheelR glb files")
    ap.add_argument("--front", required=True)
    ap.add_argument("--rear", required=True)
    ap.add_argument("--head", required=True)
    ap.add_argument("--budget", type=int, default=30000)
    ap.add_argument("--drop", default=r"(?i)glows?([._]|$)")
    ap.add_argument("--wheel-r", required=True)
    ap.add_argument("--crop", action="store_true")
    ap.add_argument("--atlas-cap", type=int, default=2048)
    ap.add_argument("--mid", default="9376,5000")
    ap.add_argument("--lamps", default="")
    args = ap.parse_args()

    front = np.array([float(v) for v in args.front.split(",")])
    rear = np.array([float(v) for v in args.rear.split(",")])
    head = np.array([float(v) for v in args.head.split(",")])
    old = {p: read(f"{args.old}/{p}.glb") for p in ("body", "fork", "wheelF", "wheelR") if os.path.exists(f"{args.old}/{p}.glb")}
    placed = {"body": old["body"], "wheelF": old["wheelF"] + front, "wheelR": old["wheelR"] + rear}

    if "fork" in old:
        placed["fork"] = old["fork"] + head

    whole = np.concatenate(list(placed.values()))
    lo, hi = whole.min(0), whole.max(0)
    target_vox = cells(whole, 0)
    doc, blob, base = f.load(args.gltf)
    every = f.parts(doc, blob)
    lamps = [it for it in every if args.lamps and re.search(args.lamps, it["name"])]
    items = [it for it in every if not (args.drop and re.search(args.drop, it["name"])) and not any(it is l for l in lamps)]
    items, junk = f.drop_junk(items)
    glassy = {i for i, m in enumerate(doc["materials"]) if m.get("alphaMode") == "BLEND"}
    def footprint(items):
        cen = np.concatenate([i["pos"][i["idx"].reshape(-1, 3)].mean(1) for i in items])
        box = []

        for ax in (0, 2):
            h, e = np.histogram(cen[:, ax], bins=24)
            dense = np.flatnonzero(h > h.max() * 0.12)
            box.append((e[dense.min()] - (e[1] - e[0]), e[dense.max() + 1] + (e[1] - e[0])))

        out = []

        for it in items:
            tri = it["idx"].reshape(-1, 3)
            c = it["pos"][tri].mean(1)
            keep = (c[:, 0] > box[0][0]) & (c[:, 0] < box[0][1]) & (c[:, 2] > box[1][0]) & (c[:, 2] < box[1][1])

            if keep.any():
                out.append(dict(it, idx=tri[keep].ravel().astype(np.uint32)))

        return out

    if args.crop:
        items = footprint(items)

    pos = np.concatenate([i["pos"][np.unique(i["idx"])] for i in items])
    ext = pos.max(0) - pos.min(0)
    import itertools

    turns = []

    for perm in itertools.permutations(range(3)):
        for signs in itertools.product((1.0, -1.0), repeat=3):
            m = np.zeros((3, 3))

            for r, (c, sg) in enumerate(zip(perm, signs)):
                m[r, c] = sg

            if np.linalg.det(m) > 0:
                turns.append(m)

    q0 = np.array([[0.0, 0, -1], [0, 1, 0], [1, 0, 0]]) if ext[0] > ext[2] else np.eye(3)
    standard = [q0, np.diag([-1.0, 1.0, -1.0]) @ q0]
    turns = standard + [t for t in turns if not any(np.allclose(t, q) for q in standard)]
    best = None

    for n_turn, turn in enumerate(turns):
        p = pos @ turn.T
        plo, phi = p.min(0), p.max(0)
        s = (hi[2] - lo[2]) / (phi[2] - plo[2])
        t = np.array([(lo[0] + hi[0]) / 2 - s * (plo[0] + phi[0]) / 2, lo[1] - s * plo[1], (lo[2] + hi[2]) / 2 - s * (plo[2] + phi[2]) / 2])
        sample = (p[:: max(1, len(p) // 20000)]) * s + t
        a = cells(sample, 0)
        score = len(a & target_vox) / max(1, len(a | target_vox))

        bonus = 0.05 if n_turn < 2 else 0.0

        if best is None or score + bonus > best[0] + (0.05 if best[4] else 0.0):
            best = (score, turn, s, t, n_turn < 2)

    score, turn, s, t, _ = best
    upright = score

    for deg in np.arange(-15, 15.1, 1.5):
        a = np.radians(deg)
        roll = np.array([[np.cos(a), -np.sin(a), 0], [np.sin(a), np.cos(a), 0], [0, 0, 1]])
        cand = roll @ turn
        p = pos @ cand.T
        plo, phi = p.min(0), p.max(0)
        s2 = (hi[2] - lo[2]) / (phi[2] - plo[2])
        t2 = np.array([(lo[0] + hi[0]) / 2 - s2 * (plo[0] + phi[0]) / 2, lo[1] - s2 * plo[1], (lo[2] + hi[2]) / 2 - s2 * (plo[2] + phi[2]) / 2])
        a_vox = cells((p[:: max(1, len(p) // 20000)]) * s2 + t2, 0)
        sc = len(a_vox & target_vox) / max(1, len(a_vox | target_vox))

        if sc > score and sc > upright + 0.03:
            score, turn, s, t = sc, cand, s2, t2

    for it in items + lamps:
        it["pos"] = (it["pos"] @ turn.T) * s + t
        it["nrm"] = it["nrm"] @ turn.T

    if args.crop:
        kept = []

        for it in items:
            tri = it["idx"].reshape(-1, 3)
            p = it["pos"][tri]
            n = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
            up = n[:, 1] > 0.5 * np.maximum(np.linalg.norm(n, axis=1), 1e-12)
            ground = up & (p[:, :, 1].max(1) < 0.06)
            junk += int(ground.sum())

            if (~ground).any():
                kept.append(dict(it, idx=tri[~ground].ravel().astype(np.uint32)))

        items = kept

        for _ in range(3):
            low = min(i["pos"][np.unique(i["idx"]), 1].min() for i in items)
            kept = []

            for it in lamps:
                it["pos"] = it["pos"] - np.array([0, low - lo[1], 0])

            for it in items:
                it["pos"] = it["pos"] - np.array([0, low - lo[1], 0])
                tri = it["idx"].reshape(-1, 3)
                p = it["pos"][tri]
                n = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
                ground = (n[:, 1] > 0.5 * np.maximum(np.linalg.norm(n, axis=1), 1e-12)) & (p[:, :, 1].max(1) < lo[1] + 0.06)
                junk += int(ground.sum())

                if (~ground).any():
                    kept.append(dict(it, idx=tri[~ground].ravel().astype(np.uint32)))

            items = kept

    radius = [float(v) for v in args.wheel_r.split(",")]
    axles = [front, rear]

    wheel_masks = [cells(placed["wheelF"], 0), cells(placed["wheelR"], 0)]

    def cut(strict=True, fine=(True, True)):
        out = {"body": [], "fork": [], "wheelF": [], "wheelR": [], "glass": []}
        fork_mask = cells(placed["fork"], 1) if "fork" in placed else None

        for it in items:
            tri = it["idx"].reshape(-1, 3)
            cen = it["pos"][tri].mean(1)
            owner = np.zeros(len(tri), np.int64)

            if it["material"] in glassy:
                owner[:] = 4
            else:
                for code, c in ((1, front), (2, rear)):
                    d = cen - c
                    inside = (np.hypot(d[:, 1], d[:, 2]) <= radius[code - 1] * 1.08) & (np.abs(d[:, 0]) <= 0.17) & (owner == 0)
                    mode = fine[code - 1]

                    if mode == "names":
                        if re.search(r"(?i)tire|tyre|wheel|rim", it["name"]) and np.argmin([abs(it["pos"].mean(0)[2] - a[2]) for a in axles]) == code - 1:
                            owner[owner == 0] = code
                    elif mode == "islands":
                        lab = f.index_islands(len(it["pos"]), it["idx"])[tri[:, 0]]
                        rel = it["pos"] - c
                        out_v = (np.hypot(rel[:, 1], rel[:, 2]) > radius[code - 1] * 1.06) | (np.abs(rel[:, 0]) > 0.17)
                        bad = np.unique(lab[out_v[tri].any(1)])
                        owner[(owner == 0) & ~np.isin(lab, bad) & member(cen, cells(np.array([c]), 0)) | ((owner == 0) & ~np.isin(lab, bad) & inside)] = code
                    elif mode == "mask":
                        grid = wheel_masks[code - 1]
                        owner[inside & member(cen, grid)] = code
                    else:
                        owner[f.ring_select(it, inside, c, radius[code - 1], mode)] = code

                if fork_mask is not None:
                    owner[(owner == 0) & member(cen, fork_mask)] = 3

            for code, name in enumerate(("body", "wheelF", "wheelR", "fork", "glass")):
                sel = tri[owner == code]

                if len(sel):
                    out[name].append(dict(it, idx=sel.ravel().astype(np.uint32)))

        return out

    parts = cut()
    loose = not parts["wheelF"] or not parts["wheelR"]

    if loose:
        parts = cut(False)

    def roundness(group, centre, want):
        if not group:
            return 9.0

        q = np.concatenate([i["pos"][np.unique(i["idx"])] for i in group]) - centre
        ext = q.max(0) - q.min(0)
        mid = (q.max(0) + q.min(0)) / 2

        return abs(ext[1] - ext[2]) + np.hypot(mid[1], mid[2]) + abs((ext[1] + ext[2]) / 4 - want)

    best = {}

    for phase in (((True, True), (False, False), ("mask", "mask")), (("islands", "islands"), ("names", "names"))):
        if best and all(best[n][0] < 0.03 for n in ("wheelF", "wheelR")):
            break

        for fine in phase:
            trial = cut(not loose, fine)

            for k, name in enumerate(("wheelF", "wheelR")):
                sc = roundness(trial[name], axles[k], radius[k])

                if name not in best or sc < best[name][0]:
                    best[name] = (sc, fine[k])

    picked = (best["wheelF"][1], best["wheelR"][1])
    parts = cut(not loose, picked)

    for _ in range(2):
        found = []

        for name in ("wheelF", "wheelR"):
            if not parts[name]:
                raise SystemExit(f"no {name} found")

            q = np.concatenate([i["pos"][np.unique(i["idx"])] for i in parts[name]])
            found.append((q.min(0) + q.max(0)) / 2)

        s2 = np.linalg.norm(axles[0][1:] - axles[1][1:]) / np.linalg.norm(found[0][1:] - found[1][1:])
        t2 = np.mean([a - g * s2 for a, g in zip(axles, found)], 0)
        t2[0] = 0

        for it in items + lamps:
            it["pos"] = it["pos"] * s2 + t2

        parts = cut(not loose, picked)


    mats = sorted({i["material"] for k in ("body", "fork", "wheelF", "wheelR") for i in parts[k]})
    info = {"materials": {}, "files": {}, "samplers": doc.get("samplers", [{}]) or [{}], "embed": True}

    for k in mats:
        info["materials"][k], fl = f.source_material(doc, base, k)

        if fl:
            info["files"][k] = fl

    bare = dict(info, embed=False)
    mesh = {k: f.tag_merge(v) for k, v in parts.items() if v}
    src = {k: len(m["idx"]) // 3 for k, m in mesh.items()}
    total = sum(src.values())

    if total > args.budget:
        ratio = args.budget / total
        mesh = {k: f.tag_simplify(m, int(src[k] * ratio)) for k, m in mesh.items()}

    offs = {"body": np.zeros(3), "fork": head, "wheelF": front, "wheelR": rear}
    os.makedirs(args.dest, exist_ok=True)
    report = {"fit_overlap": round(score, 3), "scale": float(s), "source_tris": total, "split_source": src, "materials": len(mats), "junk_tris": junk, "loose_wheel_cut": loose, "textures": {doc["materials"][k].get("name", str(k)): os.path.basename(fl[0]) for k, fl in info["files"].items()}}
    whole = {"pos": [], "nrm": [], "uv": [], "mat": [], "idx": []}
    n0 = 0

    for k in ("body", "fork", "wheelF", "wheelR"):
        if k not in mesh:
            continue

        m = mesh[k]

        for key in ("pos", "nrm", "uv", "mat"):
            whole[key].append(m[key] if key != "pos" else m["pos"])

        whole["idx"].append(m["idx"] + n0)
        n0 += len(m["pos"])
        local = dict(m, pos=(m["pos"] - offs[k]).astype(np.float32))
        report[k] = f.write_multi(f"{args.dest}/{k}.glb", k, local, mats, info if k == "body" else bare)

    whole_m = {key: np.concatenate(v) for key, v in whole.items()}
    whole_m["idx"] = whole_m["idx"].astype(np.uint32)

    whole_now = len(whole_m["idx"]) // 3

    for lvl, frac in (("body.lod1", 0.5), ("body.lod2", 0.25)):
        report[lvl] = f.write_multi(f"{args.dest}/{lvl}.glb", lvl, f.tag_simplify(whole_m, int(whole_now * frac), 3.0), mats, bare)

    for k in ("wheelF", "wheelR"):
        if k in mesh:
            m = mesh[k]
            local = dict(m, pos=(m["pos"] - offs[k]).astype(np.float32))
            report[k + ".far"] = f.write_multi(f"{args.dest}/{k}.far.glb", k + ".far", f.tag_simplify(local, max(150, len(m["idx"]) // 3 // 3), 3.0), mats, bare)

    if "glass" in mesh:
        gm = doc["materials"][int(mesh["glass"]["mat"][0])].get("pbrMetallicRoughness", {})
        g = mesh["glass"]
        g["mat"][:] = -1
        report["glass"] = f.write_multi(f"{args.dest}/glass.glb", "glass", g, [-1], {"materials": {-1: {"name": "glass_mat", "alphaMode": "BLEND", "doubleSided": True, "pbrMetallicRoughness": {"baseColorFactor": gm.get("baseColorFactor", [1, 1, 1, 0.5]), "metallicFactor": 0, "roughnessFactor": gm.get("roughnessFactor", 0.5)}}}, "files": {}})

    for j, k in enumerate(mats):
        f.mask_texture(doc, base, k, f"{args.dest}/body.k{j + 1}.png")

        if f.normal_texture(doc, base, k, f"{args.dest}/body.n{j + 1}.png"):
            report.setdefault("normals", []).append(j + 1)

    if lamps:
        lamp_mats = sorted({i["material"] for i in lamps})
        lamp_info = {"materials": {}, "files": {}, "samplers": info["samplers"], "embed": True, "emissive": True}

        for k in lamp_mats:
            lamp_info["materials"][k], fl = f.source_material(doc, base, k)
            lamp_info["materials"][k]["alphaMode"] = "BLEND"

            if fl:
                lamp_info["files"][k] = fl

        report["lamps"] = f.write_multi(f"{args.dest}/lamps.glb", "lamps", f.tag_merge(lamps), lamp_mats, lamp_info)

    Image.fromarray(np.full((4, 4, 3), (209, 0, 255), np.uint8)).save(f"{args.dest}/body.mat.png")
    Image.fromarray(np.full((4, 4, 3), 128, np.uint8)).save(f"{args.dest}/body.nrm.png")
    report["total"] = sum(report.get(k, 0) for k in ("body", "fork", "wheelF", "wheelR", "glass"))
    print(json.dumps(report, indent=1))


main()
