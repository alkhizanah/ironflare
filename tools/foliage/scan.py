"""Build textured scanned props (desert flora, rocks) with LODs and impostors from Sketchfab glTF sources."""
import os
import re
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))

import ctypes

from foliage import BARK_MAX, PROPS, compact, dilate, fit, impostor, leaf_groups_shade, meshopt, simplify, write_etc
from gltf import Source, png_bytes, write_glb

LIB = Path(os.path.expanduser("~/Downloads/foliage"))

SCANS = {
    "scan/joshua_a": {"uid": "0da4ba781b37449087dfd34162eb4184", "height": 6.0, "tris": 7000, "drop": "sepal|flower|bloom", "impostor": 200},
    "scan/joshua_b": {"uid": "12a199cf93654b2294f636eefc6dd7d8", "height": 7.0, "tris": 7000, "impostor": 200},
    "scan/saguaro_a": {"uid": "8808e3bb642748e999f214d7002aec0e", "height": 5.0, "tris": 4000, "impostor": 200},
    "scan/saguaro_b": {"uid": "671a886b17e14085a78d57e6caec1c92", "height": 6.2, "tris": 4000, "impostor": 200},
    "scan/saguaro_c": {"uid": "98c0ece0c70b40e09c9c69446047cab5", "height": 7.4, "tris": 5000, "drop": "petal|sepal|stigma|stamen|flower|spines", "impostor": 200},
    "scan/sagebrush": {"uid": "ae45c39f0550467394f4629ce39c45f7", "height": 1.3, "tris": 2000, "impostor": 160, "leafy": True, "px": 512},
    "scan/rock_e": {"uid": "462ba9c87ce1445191899a6b74f4203c", "height": 2.6, "tris": 3000, "rock": True, "px": 512},
    "scan/rock_a": {"uid": "6195afc03d5f4c539273aa24873ef808", "height": 1.2, "tris": 2500, "rock": True, "px": 512},
    "scan/rock_b": {"uid": "8ffb23ed14824fc29f53dde52398e22b", "height": 1.4, "tris": 2500, "rock": True, "px": 512},
    "scan/rock_c": {"uid": "b7722c2409d847e38bfc35d6b4384f8f", "height": 1.1, "tris": 2500, "rock": True, "px": 512},
    "scan/rock_d": {"uid": "ed7bfef316d74dc9aaddcad37bcf33a3", "height": 1.5, "tris": 2500, "rock": True, "px": 512},
    "scan/cliff_b": {"uid": "b2c2ed2d5dee4362ace6ec38338da284", "height": 12.0, "tris": 10000, "rock": True},
    "scan/pillar": {"uid": "ecb7cf38d77b4ae6b8a650d809ceb6d3", "height": 18.0, "tris": 8000, "rock": True},
    "scan/grey_a": {"uid": "3b8de09bc6344f46a493d86e4e4d9678", "height": 1.6, "tris": 3000, "rock": True, "px": 512},
    "scan/grey_b": {"uid": "3189bb396f8b4847afd3cb821dc4b919", "height": 1.3, "tris": 3000, "rock": True, "px": 512},
    "scan/grey_c": {"uid": "70b586d54a1e46ab9398f25369a39df3", "height": 3.2, "tris": 5000, "rock": True},
    "scan/grey_d": {"uid": "64559527f6824ce08c81c8bb7c0f785d", "height": 9.0, "tris": 8000, "rock": True},
}


def reduce(p, ratio, error):
    if len(p["idx"]) < 80:
        return compact(p)
    out = shrink(p, ratio, error)
    return out if len(out["idx"]) else compact(p)


def shrink(p, ratio, error):
    target = max(3, int(len(p["idx"]) * ratio))
    out = simplify(p, ratio, error)
    if len(out["idx"]) <= target * 1.3:
        return out
    key = np.round(p["pos"] / 1e-3).astype(np.int64)
    _, first, inverse = np.unique(key, axis=0, return_index=True, return_inverse=True)
    welded = dict(p, idx=first[inverse.ravel()][p["idx"]])
    out = simplify(welded, ratio, error)
    if len(out["idx"]) <= target * 1.3:
        return out
    lib = meshopt()
    lib.meshopt_simplifySloppy.restype = ctypes.c_size_t
    lib.meshopt_simplifySloppy.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_size_t, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_float, ctypes.c_void_p]
    idx = np.ascontiguousarray(welded["idx"].ravel().astype(np.uint32))
    pos = np.ascontiguousarray(p["pos"].astype(np.float32))
    dest = np.zeros_like(idx)
    err = ctypes.c_float(0)
    n = lib.meshopt_simplifySloppy(dest.ctypes.data, idx.ctypes.data, len(idx), pos.ctypes.data, len(pos), 12, None, target * 3, 1.0, ctypes.byref(err))
    return compact(dict(p, idx=dest[:n].reshape(-1, 3).astype(np.int64)))


def texture(src, material, key):
    pbr = material.get("pbrMetallicRoughness", {})
    slot = pbr.get("baseColorTexture") if key == "base" else material.get("normalTexture")
    if slot is None:
        return None
    img = src.doc["images"][src.doc["textures"][slot["index"]]["source"]]
    return Path(src.dir) / img["uri"]


def gather(src, spec):
    root = src.doc["scenes"][0]["nodes"][0]
    name = src.doc["nodes"][root].get("name", "")
    drop = re.compile(spec["drop"], re.I) if spec.get("drop") else None
    groups = {}
    for p in src.parts(name):
        mname = p["material"].get("name", "")
        if drop and drop.search(mname):
            continue
        groups.setdefault(mname, []).append(p)
    out = []
    for mname, parts in groups.items():
        merged = {k: np.concatenate([p[k] for p in parts]) for k in ("pos", "nrm", "uv", "col")}
        base, idx = 0, []
        for p in parts:
            idx.append(p["idx"] + base)
            base += len(p["pos"])
        merged["idx"] = np.concatenate(idx)
        merged["material"] = parts[0]["material"]
        merged["col"] = np.ones((len(merged["pos"]), 4))
        out.append(merged)
    return out


def build(name, spec):
    src = Source(str(LIB / spec["uid"] / "scene.gltf"))
    prims = gather(src, spec)
    allpos = np.concatenate([m["pos"] for m in prims])
    low = allpos[:, 1].min()
    foot = allpos[allpos[:, 1] < low + 0.05 * np.ptp(allpos[:, 1])]
    base = np.array([foot[:, 0].mean(), low, foot[:, 2].mean()])
    if spec.get("rock"):
        centre = (allpos.min(0) + allpos.max(0)) / 2
        base = np.array([centre[0], low, centre[2]])
    k = spec["height"] / np.ptp(allpos[:, 1])
    for m in prims:
        m["pos"] = (m["pos"] - base) * k
    if spec.get("rock"):
        for m in prims:
            m["pos"][:, 1] -= 0.12 * spec["height"]

    total = sum(len(m["idx"]) for m in prims)
    ratio = min(1.0, spec["tris"] / total)
    materials, images, textures, lod0 = [], [], [], []
    for m in prims:
        mat = m["material"]
        alpha = mat.get("alphaMode") in ("MASK", "BLEND") or spec.get("leafy", False)
        path = texture(src, mat, "base")
        img = Image.open(path).convert("RGBA" if alpha else "RGB") if path else Image.new("RGB", (8, 8), (128, 120, 100))
        img = fit(img, spec.get("px", 1024 if alpha else BARK_MAX * 2))
        if alpha:
            img = dilate(img)
        entry = {"name": mat.get("name", "m"), "pbrMetallicRoughness": {"baseColorTexture": {"index": len(images)}, "metallicFactor": 0, "roughnessFactor": 1}}
        if alpha:
            entry |= {"alphaMode": "MASK", "alphaCutoff": 0.45, "doubleSided": True}
        images.append(png_bytes(img))
        npath = texture(src, mat, "normal")
        if npath is not None:
            entry["normalTexture"] = {"index": len(images)}
            images.append(png_bytes(fit(Image.open(npath).convert("RGB"), spec.get("px", BARK_MAX * 2))))
        idx = len(materials)
        materials.append(entry)
        textures.append((img, alpha))
        part = reduce(m, ratio, 0.01) if ratio < 0.98 else compact(m)
        lod0.append(part | {"material": idx})

    stem = str(PROPS / name)
    os.makedirs(os.path.dirname(stem), exist_ok=True)
    for old in PROPS.glob(f"{name}.*"):
        if old.name.split(".")[-1] in ("glb", "ao", "lods", "etc", "occ"):
            old.unlink()
    write_glb(f"{stem}.glb", lod0, materials, images)
    for j, (img, alpha) in enumerate(textures):
        write_etc(f"{stem}.m{j + 1}.etc", img, alpha)

    bare = [{kk: v for kk, v in mt.items() if kk not in ("pbrMetallicRoughness", "normalTexture")} | {"pbrMetallicRoughness": {"metallicFactor": 0, "roughnessFactor": 1}} for mt in materials]
    lods = []
    for level, r in ((1, 0.3), (2, 0.1)):
        parts = [reduce(m, r, 0.08 * level) | {"material": m["material"]} for m in lod0]
        write_glb(f"{stem}.lod{level}.glb", parts, bare, [])
        lods.append(sum(len(p["idx"]) for p in parts))

    tokens = ["0.02000", "0.07000"]
    if spec.get("leafy"):
        tokens = ["foliage"] + tokens
    if spec.get("impostor"):
        allp = np.concatenate([m["pos"] for m in lod0])
        radius = np.linalg.norm(allp[:, [0, 2]], axis=1).max()
        raster = []
        for m, (img, alpha) in zip(lod0, textures):
            tex = np.asarray(img.convert("RGBA"), np.float32) / 255
            shade = leaf_groups_shade(m, allp[:, 1].mean(), radius) if alpha else np.full(len(m["pos"]), 0.8)
            raster.append(dict(m, tex=tex, shade=shade))
        impostor(raster, stem, 1.0)
        tokens += ["impostor", str(spec["impostor"])]
    open(f"{stem}.lods", "w").write(" ".join(tokens) + "\n")

    allp = np.concatenate([m["pos"] for m in lod0])
    lo, hi = allp.min(0), allp.max(0)
    size = sum(p.stat().st_size for p in PROPS.glob(f"{name}.*"))
    print(f"BUILT {name} tris {sum(len(m['idx']) for m in lod0)} lod1 {lods[0]} lod2 {lods[1]} mats {len(materials)} bytes {size} "
          f"min {lo[0]:.3f} {lo[1]:.3f} {lo[2]:.3f} max {hi[0]:.3f} {hi[1]:.3f} {hi[2]:.3f}")


def credits():
    used = {}
    for name, spec in SCANS.items():
        used.setdefault((name.split("/")[0], spec["uid"]), []).append(name.split("/")[1])
    by_folder = {}
    for (folder, uid), names in used.items():
        lic = (LIB / uid / "license.txt").read_text().strip().splitlines()
        by_folder.setdefault(folder, []).append("\n".join(f"* {line}" for line in lic) + f"\n* changes:\trescaled, trimmed with meshoptimizer, LODs, impostors and ETC2 textures added\n* used for:\t{', '.join(names)}\n")
    for folder, blocks in by_folder.items():
        (PROPS / folder / "SCAN_CREDITS.txt").write_text("Props made from these Sketchfab models (tools/foliage/scan.py):\n\n" + "\n".join(blocks))


if __name__ == "__main__":
    sys.stdout.reconfigure(line_buffering=True)
    wanted = sys.argv[1:]
    for name, spec in SCANS.items():
        if not wanted or any(name == w or name.startswith(w + "/") for w in wanted):
            try:
                build(name, spec)
            except Exception as error:
                print(f"FAILED {name} {error!r}")
    credits()
