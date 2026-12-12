import io
import json
import os
import struct
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "characters"))

import swat_paint as sp

NAME, ASSETS, WORK, CLASS = sys.argv[1:5]
BASELINE = sys.argv[5] if len(sys.argv) > 5 else ""
BUDGETS = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "classes.json")))
FAILS = []
NOTES = []


def check(ok, text):
    (NOTES if ok else FAILS).append(("ok   " if ok else "FAIL ") + text)


def prim(path):
    doc, blob = sp.read(path)
    p = doc["meshes"][0]["primitives"][0]

    return doc, blob, p


def tri_count(path):
    doc, blob, p = prim(path)

    return doc["accessors"][p["indices"]]["count"] // 3


def etc_header(path):
    b = open(path, "rb").read(10)

    return struct.unpack("<HH", b[4:8]) + (b[8], b[9])


def uv_overlap(uv, tris, res=1024):
    cnt = np.zeros((res, res), np.uint16)

    for t in tris:
        p = uv[t] * res
        lo = np.maximum(np.floor(p.min(0)).astype(int), 0)
        hi = np.minimum(np.ceil(p.max(0)).astype(int), res - 1)
        d = (p[1, 0] - p[0, 0]) * (p[2, 1] - p[0, 1]) - (p[2, 0] - p[0, 0]) * (p[1, 1] - p[0, 1])

        if abs(d) < 1e-9 or (hi < lo).any():
            continue

        ys, xs = np.mgrid[lo[1] : hi[1] + 1, lo[0] : hi[0] + 1] + 0.5
        b1 = ((xs - p[0, 0]) * (p[2, 1] - p[0, 1]) - (p[2, 0] - p[0, 0]) * (ys - p[0, 1])) / d
        b2 = ((p[1, 0] - p[0, 0]) * (ys - p[0, 1]) - (xs - p[0, 0]) * (p[1, 1] - p[0, 1])) / d
        inside = (b1 > 0.02) & (b2 > 0.02) & (1 - b1 - b2 > 0.02)
        cnt[lo[1] : hi[1] + 1, lo[0] : hi[0] + 1] += inside

    from PIL import ImageDraw

    im = Image.new("L", (res, res), 0)
    pen = ImageDraw.Draw(im)

    for t in tris:
        pen.polygon([tuple(q) for q in uv[t] * res], fill=255)

    used = np.asarray(im) > 0

    return float((cnt > 1).sum() / max(used.sum(), 1)), float(used.mean())


def main():
    budget = dict(BUDGETS[CLASS])
    budget["tris"] = int(os.environ.get("TRIS", budget["tris"]))
    paths = [os.path.join(ASSETS, NAME + s) for s in (".glb", ".lod1.glb", ".lod2.glb")]

    for p in paths:
        check(os.path.exists(p), f"exists {os.path.basename(p)}")

    if FAILS:
        return

    counts = [tri_count(p) for p in paths]
    limits = [budget["tris"], int(budget["tris"] * budget["lod1"] * 1.1), int(budget["tris"] * budget["lod2"] * 1.1)]

    for k, (c, lim) in enumerate(zip(counts, limits)):
        check(c <= lim, f"LOD{k} triangles {c} <= {lim}")

    doc, blob, p = prim(paths[0])
    a = p["attributes"]
    P = sp.accessor(doc, blob, a["POSITION"]).astype(np.float32)
    uv = sp.accessor(doc, blob, a["TEXCOORD_0"]).astype(np.float64)
    tris = sp.accessor(doc, blob, p["indices"]).reshape(-1, 3).astype(np.int64)
    height = float(P[:, 1].max() - P[:, 1].min())
    check(budget["height"][0] <= height <= budget["height"][1], f"rest height {height:.3f} m in {budget['height']}")
    over, used = uv_overlap(uv, tris)
    check(over < 0.03, f"UV overlap {over:.4f} of used texels (< 0.03), UV use {used:.3f}")
    check(used > 0.25, f"UV space used {used:.3f} (> 0.25)")
    edges = np.concatenate((tris[:, [0, 1]], tris[:, [1, 2]], tris[:, [2, 0]]))
    longest = float(np.linalg.norm(P[edges[:, 0]] - P[edges[:, 1]], axis=1).max())
    check(longest < 0.25 * height, f"longest edge {longest:.3f} m (< {0.25 * height:.3f})")

    if budget.get("skinned"):
        check("JOINTS_1" not in a, "at most 4 bone influences per vertex")
        W = sp.accessor(doc, blob, a["WEIGHTS_0"]).astype(np.float32)

        if doc["accessors"][a["WEIGHTS_0"]]["componentType"] != 5126:
            W = W / (255.0 if W.max() <= 255 else 65535.0)

        s = W.sum(1)
        check(np.abs(s - 1).max() < 0.02, f"weight sums in [{s.min():.3f}, {s.max():.3f}]")
        joints = [doc["nodes"][j]["name"] for j in doc["skins"][0]["joints"]]

        if BASELINE and os.path.exists(BASELINE):
            bd, bb = sp.read(BASELINE)
            ref = [bd["nodes"][j]["name"] for j in bd["skins"][0]["joints"]]
            check(joints == ref, f"skeleton matches baseline ({len(joints)} joints)")

        body = json.load(open(os.path.join(WORK, "body.json")))
        dropped = body.get("dropped_faces", 0)
        check(dropped < 0.03 * counts[0], f"faces cut for stretch {dropped} (< 3% of LOD0)")

        for w in body.get("warnings", []):
            NOTES.append("warn " + w)

    img = doc["images"][0]
    view = doc["bufferViews"][img["bufferView"]]
    data = blob[view.get("byteOffset", 0) : view.get("byteOffset", 0) + view["byteLength"]]
    size = Image.open(io.BytesIO(data)).size
    check(size == (budget["albedo"], budget["albedo"]), f"albedo {size} JPEG {len(data) // 1024} KB")
    want = {".m1.etc": (budget["etc"], 0), ".normal.etc": (budget["normal_etc"], 2), ".mask.etc": (512, 0)}

    for suffix, (res, kind) in want.items():
        path = os.path.join(ASSETS, NAME + suffix)

        if suffix == ".mask.etc" and not budget.get("skinned"):
            continue

        if not os.path.exists(path):
            check(False, f"missing {NAME}{suffix}")
            continue

        w, h, mips, flag = etc_header(path)
        check((w, h, flag) == (res, res, kind), f"{NAME}{suffix} {w}x{h} mips {mips} format {flag}")

    nm = os.path.join(ASSETS, NAME + ".normal.png")
    check(os.path.exists(nm) and Image.open(nm).size == (budget["normal"], budget["normal"]), f"normal png {budget['normal']}")
    gpu = 0

    for suffix in (".m1.etc", ".normal.etc", ".mask.etc"):
        path = os.path.join(ASSETS, NAME + suffix)

        if os.path.exists(path):
            gpu += os.path.getsize(path)

    check(gpu <= budget["gpu_kb"] * 1024, f"mobile texture memory {gpu // 1024} KB (<= {budget['gpu_kb']} KB)")


main()

for line in NOTES + FAILS:
    print("QA", line)

if FAILS:
    print("QA FAILED", len(FAILS), "check(s)")
    sys.exit(1)

print("QA passed", len(NOTES), "checks")
