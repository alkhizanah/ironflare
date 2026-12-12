import argparse
import io
import json
import os
import re
import struct
import sys

import numpy as np
from PIL import Image, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from faithful import LIB, U32P, components, load, pad4, parts, ptr, tag_merge, tag_simplify

HERE = os.path.dirname(os.path.abspath(__file__))


def yaw_matrix(deg):
    a = np.radians(deg)
    c, s = np.cos(a), np.sin(a)

    return np.array(((c, 0, s), (0, 1, 0), (-s, 0, c)))


def tex_path(doc, base, ref):
    if ref is None:
        return None

    return os.path.join(base, doc["images"][doc["textures"][ref["index"]]["source"]]["uri"])


def capped(im, cap):
    if max(im.size) <= cap:
        return im

    k = cap / max(im.size)

    return im.resize((max(4, int(im.size[0] * k)), max(4, int(im.size[1] * k))), Image.LANCZOS)


def push_pull(arr, wt):
    if min(wt.shape) <= 2:
        total = max(wt.sum(), 1e-6)

        return np.broadcast_to((arr * wt[..., None]).sum((0, 1)) / total, arr.shape).copy()

    h, w = wt.shape
    hh, ww = (h + 1) // 2, (w + 1) // 2
    pa = np.zeros((hh * 2, ww * 2, 3), np.float32)
    pw = np.zeros((hh * 2, ww * 2), np.float32)
    pa[:h, :w] = arr * wt[..., None]
    pw[:h, :w] = wt
    sa = pa.reshape(hh, 2, ww, 2, 3).sum((1, 3))
    sw = pw.reshape(hh, 2, ww, 2).sum((1, 3))
    coarse = push_pull(sa / np.maximum(sw, 1e-6)[..., None], np.minimum(sw, 1))
    up = np.stack([np.asarray(Image.fromarray(coarse[..., c].astype(np.float32)).resize((ww * 2, hh * 2), Image.BILINEAR)) for c in range(3)], 2)[:h, :w]
    k = np.minimum(wt, 1)[..., None]

    return arr * k + up * (1 - k)


def paint_out(im, jobs):
    arr = np.asarray(im.convert("RGB")).astype(np.float32)
    h, w = arr.shape[:2]

    for job in jobs:
        x0, y0, x1, y1 = (int(round(v * (w if i % 2 == 0 else h))) if isinstance(v, float) and v <= 1 else int(v) for i, v in enumerate(job["rect"]))
        feather = job.get("feather", 6)
        mask = np.zeros((h, w), np.float32)
        mask[y0:y1, x0:x1] = 1

        if "lum_above" in job or "max_above" in job:
            lum = arr.max(2) if "max_above" in job else arr.mean(2)
            mask *= lum > job.get("max_above", job.get("lum_above"))
            grow = job.get("dilate", 2) * 2 + 1
            mask = np.asarray(Image.fromarray((mask * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(grow))).astype(np.float32) / 255

        if feather:
            mask = np.asarray(Image.fromarray((mask * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(feather))).astype(np.float32) / 255
            mask = np.clip(mask * 2, 0, 1)

        if "from" in job:
            dx, dy = job["from"]
            src = np.roll(arr, (-dy, -dx), (0, 1))
        else:
            hole = mask > 0.01
            src = push_pull(arr, (~hole).astype(np.float32))
            gx, gy = job.get("grain", [x1 - x0, 0])
            near = np.roll(arr, (-gy, -gx), (0, 1))
            soft = np.asarray(Image.fromarray(np.clip(near, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(3))).astype(np.float32)
            src = src + (near - soft) * job.get("grain_amount", 1.0)

        arr = arr * (1 - mask[..., None]) + src * mask[..., None]

    return Image.fromarray(np.clip(arr + 0.5, 0, 255).astype(np.uint8))


def gather_maps(doc, base, k, cfg, work):
    m = doc["materials"][k]
    name = m.get("name", f"m{k}")
    pbr = m.get("pbrMetallicRoughness", {})
    extra = cfg.get("maps", {}).get(name, {})
    src_dir = cfg.get("src_dir", base)
    pick = lambda key, ref: os.path.join(src_dir, extra[key]) if key in extra else tex_path(doc, base, ref)
    out = {
        "name": name,
        "base": pick("base", pbr.get("baseColorTexture")),
        "normal": pick("normal", m.get("normalTexture")),
        "mr": pick("mr", pbr.get("metallicRoughnessTexture")),
        "rough": os.path.join(src_dir, extra["rough"]) if "rough" in extra else None,
        "metal": os.path.join(src_dir, extra["metal"]) if "metal" in extra else None,
        "ao": pick("ao", m.get("occlusionTexture")),
        "factor": pbr.get("baseColorFactor", [1, 1, 1, 1]),
        "rf": pbr.get("roughnessFactor", 1.0),
        "mf": pbr.get("metallicFactor", 1.0),
        "alpha": m.get("alphaMode"),
        "cutoff": m.get("alphaCutoff", 0.5),
        "emissive": m.get("emissiveFactor"),
        "emissive_tex": tex_path(doc, base, m.get("emissiveTexture")),
    }

    if m.get("occlusionTexture") and "ao" not in extra and out["ao"] == out["mr"]:
        out["ao_in_mr"] = True

    for key, val in cfg.get("override", {}).get(name, {}).items():
        out[key] = val

    return out


def build_images(maps, cfg, work, tag):
    cap = cfg.get("tex_max", 2048)
    imgs = {}

    if maps["base"]:
        im = Image.open(maps["base"])
        paints = cfg.get("paint", {}).get(maps["name"])
        alpha = im.mode in ("RGBA", "LA", "P") and maps["alpha"] in ("MASK", "BLEND")

        if paints:
            fixed = paint_out(im.convert("RGB"), paints)
            im.convert("RGB").save(f"{work}/{tag}_base_before.png")
            fixed.save(f"{work}/{tag}_base_after.png")
            im = fixed.convert("RGBA") if alpha else fixed

        raw = open(maps["base"], "rb").read()

        if not paints and max(im.size) <= cap and maps["base"].lower().endswith((".png", ".jpg", ".jpeg")):
            imgs["base"] = (raw, "image/jpeg" if maps["base"].lower().endswith((".jpg", ".jpeg")) else "image/png")
        else:
            im = capped(im.convert("RGBA" if alpha else "RGB"), cap)
            b = io.BytesIO()

            if alpha:
                im.save(b, "PNG", optimize=True)
                imgs["base"] = (b.getvalue(), "image/png")
            else:
                im.save(b, "JPEG", quality=94, subsampling=0)
                imgs["base"] = (b.getvalue(), "image/jpeg")

    if maps["normal"]:
        im = capped(Image.open(maps["normal"]).convert("RGB"), cap)
        b = io.BytesIO()
        im.save(b, "PNG", optimize=True)
        imgs["normal"] = (b.getvalue(), "image/png")

    layers = {}

    for key in ("mr", "rough", "metal", "ao"):
        if maps.get(key):
            layers[key] = Image.open(maps[key]).convert("RGB")

    if layers:
        size = max((im.size for im in layers.values()), key=lambda s: s[0] * s[1])
        size = capped(Image.new("L", size), cap).size
        ch = lambda key, c: np.asarray(layers[key].resize(size, Image.LANCZOS)).astype(np.float32)[..., c] / 255
        one = np.ones((size[1], size[0]), np.float32)
        rough = ch("mr", 1) if "mr" in layers else ch("rough", 0) if "rough" in layers else one
        metal = ch("mr", 2) if "mr" in layers else ch("metal", 0) if "metal" in layers else one
        ao = ch("mr", 0) if maps.get("ao_in_mr") else ch("ao", 0) if "ao" in layers and maps["ao"] != maps["mr"] else one
        rough = rough * (maps["rf"] if maps["rf"] is not None else 1.0)
        metal = metal * (maps["mf"] if maps["mf"] is not None else 1.0)
        orm = np.stack((ao, rough, metal), -1)
        b = io.BytesIO()
        Image.fromarray(np.clip(orm * 255 + 0.5, 0, 255).astype(np.uint8)).save(b, "PNG", optimize=True)
        imgs["orm"] = (b.getvalue(), "image/png")
        imgs["has_ao"] = bool(np.ptp(ao) > 0.01)

    if maps.get("emissive_tex"):
        im = capped(Image.open(maps["emissive_tex"]).convert("RGB"), cap)
        b = io.BytesIO()
        im.save(b, "PNG", optimize=True)
        imgs["emissive"] = (b.getvalue(), "image/png")

    return imgs


def material_json(maps, imgs, add_image):
    f = maps["factor"]
    pbr = {"baseColorFactor": [float(v) for v in f], "metallicFactor": float(maps["mf"] if maps["mf"] is not None else 1.0), "roughnessFactor": float(maps["rf"] if maps["rf"] is not None else 1.0)}
    out = {"name": maps["name"], "doubleSided": True, "pbrMetallicRoughness": pbr}

    if maps["alpha"] in ("MASK", "BLEND"):
        out["alphaMode"] = maps["alpha"]

        if maps["alpha"] == "MASK":
            out["alphaCutoff"] = maps["cutoff"]
            pbr["baseColorFactor"][3] = 252 / 255

    if maps.get("emissive"):
        out["emissiveFactor"] = maps["emissive"]

    if add_image is None:
        return out

    if "base" in imgs:
        pbr["baseColorTexture"] = {"index": add_image(*imgs["base"])}

    if "normal" in imgs:
        out["normalTexture"] = {"index": add_image(*imgs["normal"])}

    if "orm" in imgs:
        t = add_image(*imgs["orm"])
        pbr["metallicRoughnessTexture"] = {"index": t}
        pbr["metallicFactor"] = 1.0
        pbr["roughnessFactor"] = 1.0

        if imgs.get("has_ao"):
            out["occlusionTexture"] = {"index": t}

    if "emissive" in imgs:
        out["emissiveTexture"] = {"index": add_image(*imgs["emissive"])}
        out.setdefault("emissiveFactor", [1, 1, 1])

    return out


def write(path, name, m, mats, maps, imgs):
    tri = m["idx"].reshape(-1, 3)
    owner = m["mat"][tri[:, 0]]
    blob = b""
    views, acc, prims = [], [], []

    def view(data, target=None):
        nonlocal blob
        v = {"buffer": 0, "byteOffset": len(blob), "byteLength": len(data)}

        if target:
            v["target"] = target

        views.append(v)
        blob = pad4(blob + data)

        return len(views) - 1

    def add(data, a, target=None):
        acc.append(dict(a, bufferView=view(data, target)))

        return len(acc) - 1

    total = 0
    used_mats = []

    for k in mats:
        sel = tri[owner == k]

        if not len(sel):
            continue

        used, remap = np.unique(sel.ravel(), return_inverse=True)

        if len(used) >= 65536:
            raise SystemExit(f"{name}: material {k} has {len(used)} vertices")

        ix = remap.astype(np.uint32)
        LIB.meshopt_optimizeVertexCache(ptr(ix, U32P), ptr(ix.copy(), U32P), len(ix), len(used))
        p, nr, uv = m["pos"][used], m["nrm"][used], m["uv"][used]
        attrs = {
            "POSITION": add(p.tobytes(), {"componentType": 5126, "count": len(used), "type": "VEC3", "min": p.min(0).tolist(), "max": p.max(0).tolist()}, 34962),
            "NORMAL": add(nr.tobytes(), {"componentType": 5126, "count": len(used), "type": "VEC3"}, 34962),
            "TEXCOORD_0": add(uv.tobytes(), {"componentType": 5126, "count": len(used), "type": "VEC2"}, 34962),
        }
        prims.append({"attributes": attrs, "indices": add(ix.astype(np.uint16).tobytes(), {"componentType": 5123, "count": len(ix), "type": "SCALAR"}, 34963), "material": len(used_mats)})
        used_mats.append(k)
        total += len(ix) // 3

    doc = {"asset": {"version": "2.0", "generator": "ironflare strike.py"}, "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"name": name, "mesh": 0}], "meshes": [{"primitives": prims}]}
    images, textures = [], []
    seen = {}

    def add_image(data, mime):
        key = hash(data)

        if key not in seen:
            images.append({"bufferView": view(data), "mimeType": mime})
            textures.append({"sampler": 0, "source": len(images) - 1})
            seen[key] = len(textures) - 1

        return seen[key]

    doc["materials"] = [material_json(maps[k], imgs.get(k, {}), add_image if imgs else None) for k in used_mats]

    if images:
        doc["images"], doc["textures"], doc["samplers"] = images, textures, [{"magFilter": 9729, "minFilter": 9987, "wrapS": 10497, "wrapT": 10497}]

    doc["accessors"], doc["bufferViews"], doc["buffers"] = acc, views, [{"byteLength": len(blob)}]
    js = pad4(json.dumps(doc, separators=(",", ":")).encode(), b" ")
    open(path, "wb").write(struct.pack("<III", 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(blob)) + struct.pack("<II", len(js), 0x4E4F534A) + js + struct.pack("<II", len(blob), 0x004E4942) + blob)

    return total, used_mats


def inside(c, box):
    return box[0] <= c[0] <= box[1] and box[2] <= c[1] <= box[3] and box[4] <= c[2] <= box[5]


def split(items, rules, report):
    groups = {}

    for it in items:
        tri = it["idx"].reshape(-1, 3)
        lab = components(it["pos"], it["idx"])
        part = np.full(len(tri), "body", object)

        for c in np.unique(lab):
            sel = lab == c
            p = it["pos"][np.unique(tri[sel])]
            mid = (p.min(0) + p.max(0)) / 2

            for rule in rules:
                if "name" in rule and not re.search(rule["name"], it["name"]):
                    continue

                if "mat" in rule and it["mat_name"] != rule["mat"]:
                    continue

                if "box" in rule and not inside(mid, rule["box"]):
                    continue

                if "max_size" in rule and np.any(p.max(0) - p.min(0) > rule["max_size"]):
                    continue

                part[sel] = rule["part"]
                break

        for name in np.unique(part):
            keep = tri[part == name].ravel().astype(np.uint32)
            groups.setdefault(name, []).append(dict(it, idx=keep))
            report.setdefault("split_tris", {}).setdefault(name, 0)
            report["split_tris"][name] += len(keep) // 3

    return groups


def components_dump(items):
    rows = []

    for it in items:
        tri = it["idx"].reshape(-1, 3)
        lab = components(it["pos"], it["idx"])

        for c in np.unique(lab):
            sel = lab == c
            p = it["pos"][np.unique(tri[sel])]
            rows.append({"node": it["name"], "mat": it["mat_name"], "tris": int(sel.sum()), "mid": ((p.min(0) + p.max(0)) / 2).round(3).tolist(), "size": (p.max(0) - p.min(0)).round(3).tolist()})

    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("name")
    ap.add_argument("--config", default=os.path.join(HERE, "strike.json"))
    ap.add_argument("--dump", action="store_true")
    args = ap.parse_args()
    cfg = json.load(open(args.config))[args.name]
    root = os.path.abspath(os.path.join(HERE, "..", ".."))
    src = os.path.join(root, cfg["gltf"])
    cfg["src_dir"] = os.path.join(root, cfg["src_dir"]) if "src_dir" in cfg else os.path.dirname(src)
    dest = os.path.join(root, "src/client/assets/cars", args.name)
    work = os.path.join(root, "zig-out/overhaul/strike/work", args.name)
    os.makedirs(work, exist_ok=True)
    doc, blob, base = load(src)
    items = parts(doc, blob)
    report = {"source_tris": sum(len(i["idx"]) // 3 for i in items)}

    for it in items:
        it["mat_name"] = doc["materials"][it["material"]].get("name", str(it["material"])) if "materials" in doc else "m0"

    drop = cfg.get("drop", [])

    if drop:
        groups = split(items, [dict(r, part="drop") for r in drop], {})
        report["dropped_tris"] = sum(len(i["idx"]) // 3 for i in groups.get("drop", []))
        items = groups.get("body", [])

    rot = yaw_matrix(cfg.get("yaw", 0))

    for it in items:
        it["pos"] = it["pos"] @ rot.T
        it["nrm"] = it["nrm"] @ rot.T

    allp = np.concatenate([i["pos"][i["idx"]] for i in items])
    lo, hi = allp.min(0), allp.max(0)
    scale = cfg["length"] / (hi[2] - lo[2]) if "length" in cfg else cfg.get("scale", 1.0)
    shift = -np.array(((lo[0] + hi[0]) / 2, lo[1], (lo[2] + hi[2]) / 2))

    for it in items:
        it["pos"] = (it["pos"] + shift) * scale

    allp = np.concatenate([i["pos"][i["idx"]] for i in items])
    report["scale"] = float(scale)
    report["size"] = (allp.max(0) - allp.min(0)).round(3).tolist()

    if args.dump:
        json.dump(components_dump(items), open(f"{work}/components.json", "w"), indent=0)
        print(json.dumps(report))

        return

    groups = split(items, cfg.get("parts", []), report)
    mats = sorted({i["material"] for i in items})
    maps = {k: gather_maps(doc, base, k, cfg, work) for k in mats}
    imgs = {k: build_images(maps[k], cfg, work, f"m{k}") for k in mats}
    budgets = cfg["budget"]
    os.makedirs(dest, exist_ok=True)
    pivots = cfg.get("pivots", {})

    whole = []

    for part, its in groups.items():
        m = tag_merge(its)
        whole.append(dict(m))

        if part in pivots:
            m["pos"] = m["pos"] - np.array(pivots[part], np.float32)

        have = len(m["idx"]) // 3
        target = budgets.get(part, have)
        lod0 = tag_simplify(m, target) if have > target else m
        n0, used = write(f"{dest}/{part}.glb", part, lod0, mats, maps, imgs)
        report[part] = {"source": have, "lod0": n0}

        for lvl, frac in (("lod1", 0.35), ("lod2", 0.12)):
            n, _ = write(f"{dest}/{part}.{lvl}.glb", f"{part}.{lvl}", tag_simplify(lod0, max(60, int(n0 * frac)), 1.15), used, maps, {})
            report[part][lvl] = n

        if part in pivots:
            open(f"{dest}/{part}.txt", "w").write("{:.5f} {:.5f} {:.5f}\n".format(*pivots[part]))

    joined = {k: np.concatenate([w[k] for w in whole]) for k in ("pos", "nrm", "uv", "mat")}
    joined["idx"] = np.concatenate([w["idx"] + sum(len(v["pos"]) for v in whole[:i]) for i, w in enumerate(whole)]).astype(np.uint32)
    write(f"{work}/whole.glb", "whole", tag_simplify(joined, sum(min(budgets.get(p, len(w["idx"]) // 3), len(w["idx"]) // 3) for p, w in zip(groups, whole))), mats, maps, imgs)
    json.dump(report, open(f"{work}/report.json", "w"), indent=1)
    print(json.dumps(report, indent=1))


if __name__ == "__main__":
    main()
