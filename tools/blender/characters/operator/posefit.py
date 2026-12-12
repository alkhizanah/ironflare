import itertools
import json
import math
import os
import sys

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

argv = sys.argv[sys.argv.index("--") + 1 :]
GLB, REF, CFG_PATH = argv[0], argv[1], argv[2]
CFG = json.load(open(CFG_PATH))
sys.argv = [sys.argv[0], "--", GLB, "/tmp", CFG_PATH]

import silhouette as sil


def matte(name):
    img = bpy.data.images.load(os.path.join(REF, f"{name}_matte.png"))
    a = np.array(img.pixels[:], np.float32).reshape(img.size[1], img.size[0], 4)[::-1, :, 0]

    return a > 0.5


def render(name):
    path = f"/tmp/claude-1000/posefit_{os.getpid()}.png"
    bpy.context.scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(path)
    a = np.array(img.pixels[:], np.float32).reshape(img.size[1], img.size[0], 4)[::-1, :, 0]
    bpy.data.images.remove(img)
    a = a.reshape(sil.H, sil.SS, sil.W, sil.SS).mean((1, 3))

    return a > 0.5


def iou(a, b, shift=30):
    best = 0.0

    for dx in range(-shift, shift + 1, 2):
        s = np.roll(b, dx, 1)
        best = max(best, (a & s).sum() / max((a | s).sum(), 1))

    return best


def main():
    os.makedirs("/tmp/claude-1000", exist_ok=True)
    arm, meshes = sil.load()
    refs = {v: matte(v) for v in sil.VIEWS}
    grid = CFG["search"]
    keys = list(grid)
    results = []

    for combo in itertools.product(*[grid[k] for k in keys]):
        p = dict(zip(keys, combo))
        down, swing, bend, spread = p["down"], p["swing"], p["bend"], p["spread"]
        sil.CFG["pose"] = {"DEF-upper_arm.L": [swing, 0, -down], "DEF-upper_arm.R": [swing, 0, down], "DEF-forearm.L": [bend, 0, 0], "DEF-forearm.R": [bend, 0, 0], "DEF-thigh.L": [0, 0, -spread], "DEF-thigh.R": [0, 0, spread]}
        bpy.ops.object.select_all(action="DESELECT")
        sil.pose(arm)
        lo, hi = sil.bounds(meshes)
        cam, mpp = sil.scene(hi.z) if "cam" not in bpy.data.objects else (bpy.data.objects["cam"], hi.z / sil.CFG["ref_height_px"])
        cam.data.ortho_scale = mpp * sil.H
        score = {}

        for v, az in sil.VIEWS.items():
            sil.place(cam, az, mpp)
            score[v] = round(float(iou(refs[v], render(v))), 4)

        results.append((sum(score.values()) / len(score), p, score))
        print("FIT", round(results[-1][0], 4), p, score, flush=True)

    results.sort(key=lambda r: -r[0])
    json.dump(results[:10], open(os.path.join(os.path.dirname(CFG_PATH), "posefit.json"), "w"), indent=1)
    print("BEST", results[0])


main()
