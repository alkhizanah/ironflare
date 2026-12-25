import argparse
import hashlib
import io
import json
import os
import re
import struct
import sys

sys.path[:0] = [p for p in (os.environ.get("PYLIB"), os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "cars")) if p]

import numpy as np
from PIL import Image, ImageChops, ImageFilter

import drones
from faithful import F32P, LIB, U32P, WIDTH, accessor, components, index_islands, load, local, pad4, ptr, tag_merge

Image.MAX_IMAGE_PIXELS = None
WIDTH["MAT4"] = 16

DEFAULTS = {
    "yaw": None,
    "length": None,
    "flight": None,
    "body": None,
    "lods": [12000, 3600],
    "phone": 11000,
    "phone_lods": [3600, 1300],
    "gear_tris": None,
    "phone_gear": 2400,
    "sheet": [4096, 2048],
    "drop": [],
    "drop_mats": [],
    "gear": [],
    "gear_mats": [],
    "gear_boxes": [],
    "cut": [],
    "keep": [],
    "glass": [],
    "panes": [],
    "cap": {},
    "solid": [],
    "tint": None,
    "care": {},
    "cover": {},
    "turn": [],
    "cull": True,
    "relief": False,
}
GEAR = re.compile(r"gear|wheel|tyre|tire|landing|strut|chassis|undercarriage|oleo", re.I)
GLASS = re.compile(r"glass|canopy|windshield|windscreen|cockpit_?glass", re.I)
PERSON = re.compile(r"pi[lr]ot(?!_?(?:seat|horizon|fuel|panel|tube))|human|person|helmet|capacete|body_man|character|\bhead(?:_\d+)?\b|cmj|figurehair|abdomen_|[lr](?:shldr|forearm|hand)_\d", re.I)


def posed(doc, blob, seconds):
    for anim in doc.get("animations", []) if seconds is not None else []:
        for ch in anim["channels"]:
            node, path = ch["target"].get("node"), ch["target"]["path"]

            if node is None or path == "weights":
                continue

            s = anim["samplers"][ch["sampler"]]
            times = accessor(doc, blob, s["input"]).ravel()
            values = accessor(doc, blob, s["output"]).astype(np.float64)

            if s.get("interpolation") == "CUBICSPLINE":
                values = values.reshape(len(times), 3, -1)[:, 1]

            at = np.clip(seconds if seconds >= 0 else times[-1], times[0], times[-1])
            k = int(np.clip(np.searchsorted(times, at) - 1, 0, max(0, len(times) - 2)))
            nxt = min(k + 1, len(times) - 1)
            f = 0 if s.get("interpolation") == "STEP" or nxt == k else (at - times[k]) / (times[nxt] - times[k])
            a, b = values[k], values[nxt]

            if path == "rotation":
                b = -b if a @ b < 0 else b
                v = a * (1 - f) + b * f
                v /= np.linalg.norm(v)
            else:
                v = a * (1 - f) + b * f

            n = doc["nodes"][node]

            if "matrix" in n:
                m = local(n)
                scale = np.linalg.norm(m[:3, :3], axis=0)
                n.pop("matrix")
                n["translation"], n["scale"] = m[:3, 3].tolist(), scale.tolist()

            n[path] = v.tolist()


def gathered(doc, blob):
    worlds, names, out = {}, {}, []

    def walk(i, parent, trail):
        node = doc["nodes"][i]
        worlds[i] = parent @ local(node)
        names[i] = trail + "/" + node.get("name", "")

        for c in node.get("children", []):
            walk(c, worlds[i], names[i])

    for r in doc["scenes"][doc.get("scene", 0)]["nodes"]:
        walk(r, np.eye(4), "")

    for i, world in worlds.items():
        node = doc["nodes"][i]

        if "mesh" not in node:
            continue

        for p in doc["meshes"][node["mesh"]]["primitives"]:
            if p.get("mode", 4) != 4:
                continue

            a = p["attributes"]
            pos = accessor(doc, blob, a["POSITION"]).astype(np.float64)
            idx = accessor(doc, blob, p["indices"]).ravel().astype(np.uint32) if "indices" in p else np.arange(len(pos), dtype=np.uint32)
            nrm = accessor(doc, blob, a["NORMAL"]).astype(np.float64) if "NORMAL" in a else flat_normals(pos, idx)
            uv = accessor(doc, blob, a["TEXCOORD_0"]).astype(np.float64) if "TEXCOORD_0" in a else None

            if "skin" in node and "JOINTS_0" in a:
                skin = doc["skins"][node["skin"]]
                binds = accessor(doc, blob, skin["inverseBindMatrices"]).reshape(-1, 4, 4).transpose(0, 2, 1)
                bones = np.stack([worlds[j] @ b for j, b in zip(skin["joints"], binds)])
                blend = np.einsum("vk,vkij->vij", accessor(doc, blob, a["WEIGHTS_0"]).astype(np.float64), bones[accessor(doc, blob, a["JOINTS_0"]).astype(int)])
            else:
                blend = np.broadcast_to(world, (len(pos), 4, 4))

            pos = np.einsum("vij,vj->vi", blend[:, :3, :3], pos) + blend[:, :3, 3]
            nrm = np.einsum("vji,vj->vi", np.linalg.pinv(blend[:, :3, :3]), nrm)
            nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-9)

            if np.linalg.det(blend[0, :3, :3]) < 0:
                idx = idx.reshape(-1, 3)[:, ::-1].ravel().copy()

            out.append({"node": i, "name": names[i], "material": p.get("material", 0), "pos": pos, "nrm": nrm, "uv": uv, "idx": idx})

    return out


def flat_normals(pos, idx):
    tri = idx.reshape(-1, 3)
    face = np.cross(pos[tri[:, 1]] - pos[tri[:, 0]], pos[tri[:, 2]] - pos[tri[:, 0]])
    out = np.zeros_like(pos)

    for k in range(3):
        np.add.at(out, tri[:, k], face)

    return out / np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-9)


def named(words, text):
    return any(re.search(w, text, re.I) for w in words)


def surface(items, count=60000):
    tris = np.concatenate([i["pos"][i["idx"].reshape(-1, 3)] for i in items])
    area = np.linalg.norm(np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0]), axis=1)
    rng = np.random.default_rng(1)
    pick = tris[rng.choice(len(tris), count, p=area / area.sum())]
    w = rng.dirichlet((1, 1, 1), count)

    return np.einsum("nk,nkj->nj", w, pick)


def heading(points):
    low, high = np.percentile(points, 0.05, 0), np.percentile(points, 99.95, 0)
    mid, size = (low + high) / 2, (high - low).max()
    cell = lambda p: set(map(tuple, np.round((p - mid) / size * 48).astype(int)))
    whole = cell(points)
    match = {}

    for axis in (0, 2):
        flip = points.copy()
        flip[:, axis] = 2 * mid[axis] - flip[:, axis]
        match[axis] = len(whole & cell(flip)) / len(whole)

    if max(match.values()) < 0.9:
        some = points[:: max(1, len(points) // 12000)]

        def even(deg, grid):
            spun = some @ yawed(deg).T
            lo, hi = np.percentile(spun, 0.05, 0), np.percentile(spun, 99.95, 0)
            core = (lo + hi) / 2
            key = lambda q: np.unique(np.round((q - core) / size * grid).astype(np.int64) @ np.array([1, 1000, 1000000]))
            flip = spun.copy()
            flip[:, 0] = 2 * core[0] - flip[:, 0]
            one = key(spun)

            return len(np.intersect1d(one, key(flip))) / len(one)

        best = max(range(0, 180, 3), key=lambda d: even(d, 24))
        best = max(np.arange(best - 3, best + 3.1, 0.5), key=lambda d: even(d, 40))
        score = even(best, 40)

        if score > even(0, 40) + 0.08 and score > even(90, 40) + 0.08:
            spun = points @ yawed(best).T
            top = spun[spun[:, 1] > low[1] + (high[1] - low[1]) * 0.86]
            back = top[:, 2].mean() - (spun[:, 2].min() + spun[:, 2].max()) / 2

            return float(best) if back < 0 else float(best) + 180, {"mirror x": round(score, 2), "mirror z": 0.0}

    side = max(match, key=match.get)
    along = 2 - side
    fins = points[points[:, 1] > low[1] + (high[1] - low[1]) * 0.86]
    tail = np.sign(fins[:, along].mean() - mid[along]) if len(fins) else -1
    yaw = {(2, -1): 0, (2, 1): 180, (0, -1): -90, (0, 1): 90}[(along, int(tail or -1))]

    return yaw, {"mirror x": round(match[0], 2), "mirror z": round(match[2], 2)}


def yawed(deg):
    c, s = np.cos(np.radians(deg)), np.sin(np.radians(deg))

    return np.array(((c, 0, s), (0, 1, 0), (-s, 0, c)))


def split(items):
    out = []

    for it in items:
        tri = it["idx"].reshape(-1, 3)
        lab = components(it["pos"], it["idx"])

        for c in np.unique(lab):
            sel = tri[lab == c]
            points = it["pos"][np.unique(sel)]
            out.append(dict(it, idx=sel.ravel().astype(np.uint32), tris=len(sel), points=points, low=points.min(0), high=points.max(0)))

    return out


def boxed(piece, boxes):
    mid = (piece["low"] + piece["high"]) / 2

    return any((mid >= np.array(lo)).all() and (mid <= np.array(hi)).all() for lo, hi in boxes)


def cutout(pieces, boxes):
    rest, taken = [], []

    for p in pieces:
        side = np.abs(p["pos"]) * [1, 0, 0] + p["pos"] * [0, 1, 1]
        held = np.zeros(len(p["idx"]) // 3, bool)

        for lo, hi in boxes:
            held |= ((side >= lo) & (side <= hi)).all(1)[p["idx"].reshape(-1, 3)].all(1)

        for flag, out in ((~held, rest), (held, taken)):
            if not flag.any():
                continue

            used, idx = np.unique(p["idx"].reshape(-1, 3)[flag], return_inverse=True)
            q = p | {k: p[k][used] for k in ("pos", "nrm", "uv")} | {"idx": idx.ravel().astype(p["idx"].dtype), "tris": int(flag.sum())}
            out.append(q | {"low": q["pos"].min(0), "high": q["pos"].max(0)})

    return rest, taken


def unmarked(im, rects):
    a = np.asarray(im).copy()
    h, w = a.shape[:2]

    for x0, y0, x1, y1, step in rects:
        x0, x1, y0, y1 = int(x0 * w), int(x1 * w), int(y0 * h), int(y1 * h)
        part = a[y0:y1, x0:x1].astype(np.int16)
        plain = np.median(part.reshape(-1, 3), axis=0)
        mark = Image.fromarray((np.abs(part - plain).max(2) > step if step > 0 else part[..., 0] - part[..., 2] > -step).astype(np.uint8) * 255)
        hole = np.asarray(mark.filter(ImageFilter.MaxFilter(max(5, w // 250 * 2 + 1)))) > 0
        fill = part.astype(np.float32)
        known = ~hole

        if not known.any():
            continue

        for _ in range(max(part.shape)):
            if known.all():
                break

            total, count = np.zeros_like(fill), np.zeros(known.shape, np.float32)

            for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
                ys, yt = (slice(max(dy, 0), None if dy >= 0 else dy), slice(max(-dy, 0), None if dy <= 0 else -dy))
                xs, xt = (slice(max(dx, 0), None if dx >= 0 else dx), slice(max(-dx, 0), None if dx <= 0 else -dx))
                total[yt, xt] += fill[ys, xs] * known[ys, xs, None]
                count[yt, xt] += known[ys, xs]

            new = ~known & (count > 0)
            fill[new] = total[new] / count[new, None]
            known = known | new

        soft = np.asarray(Image.fromarray(np.clip(fill, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(max(1, w // 700))))
        a[y0:y1, x0:x1] = np.where(hole[..., None], soft, a[y0:y1, x0:x1])

    return Image.fromarray(a)


def wheel(piece, length):
    span = piece["high"] - piece["low"]
    r = span[1] / 2

    if piece["tris"] < 24 or not 0.008 * length < r < 0.05 * length or not 0.86 < span[2] / span[1] < 1.16 or span[0] > 1.7 * span[1]:
        return False

    away = np.abs(piece["points"][:, 1:] - (piece["low"] + piece["high"])[1:] / 2) / r

    return bool((np.hypot(away[:, 0], away[:, 1]) < 1.17).all()) and bool((np.hypot(away[:, 0], away[:, 1]) > 0.85).mean() > 0.15)


def landing(found, mats, cfg, length):
    chosen = np.zeros(len(found), bool)
    fixed = np.array([named(cfg["keep"], p["name"]) or boxed(p, cfg.get("keep_boxes", [])) for p in found])
    size = np.array([(p["high"] - p["low"]).max() for p in found])
    low, high = np.array([p["low"] for p in found]), np.array([p["high"] for p in found])
    height = high[:, 1].max() - low[:, 1].min()
    words = lambda p: p["name"] + " " + mats[p["material"]]["name"]

    for k, p in enumerate(found):
        chosen[k] = named(cfg["gear"], p["name"]) or p["material"] in cfg["gear_mats"] or boxed(p, cfg["gear_boxes"])

    if not cfg.get("auto", True):
        return chosen & ~fixed

    chosen |= np.array([bool(GEAR.search(words(p))) and size[k] < 0.3 * length for k, p in enumerate(found)])
    floor = low[:, 1].min()
    rolls = np.array([wheel(p, length) for p in found])
    huge = [p["low"][1] for p, s in zip(found, size) if s > 0.25 * length]
    rolls &= low[:, 1] < floor + 0.16 * height
    rolls &= low[:, 1] < (min(huge) if huge else floor) + 0.02 * length

    if not chosen.any() and not rolls.any():
        return chosen

    chosen |= rolls
    chosen |= (low[:, 1] < floor + 0.03 * height) & (size < 0.16 * length) & (high[:, 1] < floor + 0.4 * height) & rolls.any()

    cell = length / 80
    big = [p for p, s in zip(found, size) if s > 0.25 * length]
    belly = {}

    for p in big:
        tri = p["pos"][p["idx"].reshape(-1, 3)]

        for w in ((1, 1, 1), (4, 1, 1), (1, 4, 1), (1, 1, 4)):
            at = np.einsum("k,nkj->nj", np.array(w) / sum(w), tri)

            for (x, z), y in zip(np.floor(at[:, (0, 2)] / cell).astype(int), at[:, 1]):
                belly[(x, z)] = min(belly.get((x, z), 1e9), y)

    def beneath(p):
        level = [belly.get((x, z)) for x, z in np.floor(p["points"][:, (0, 2)] / cell).astype(int)]
        known = [(y, l) for y, l in zip(p["points"][:, 1], level) if l is not None]

        return bool(known) and np.mean([y < l + 0.02 for y, l in known]) > 0.55

    line = min((p["low"][1] for p in big), default=floor)
    line = floor + 0.6 * (line - floor)
    under = np.array([(l[1] < line and s < 0.22 * length) or (s < 0.09 * length and beneath(p)) for p, s, l in zip(found, size, low)])
    slack = 0.02

    while True:
        mine = np.flatnonzero(chosen)
        fresh = [k for k in np.flatnonzero(under & ~chosen & ~fixed) if len(mine) and ((low[k] <= high[mine] + slack) & (high[k] >= low[mine] - slack)).all(1).any()]

        if not fresh:
            break

        chosen[fresh] = True

    return chosen & ~fixed


def curve(v):
    return np.where(v <= 0.0031308, v * 12.92, 1.055 * np.maximum(v, 1e-9) ** (1 / 2.4) - 0.055)


def uncurve(v):
    return np.where(v <= 0.04045, v / 12.92, ((v + 0.055) / 1.055) ** 2.4)


def tinted(im, factor):
    if all(abs(f - 1) < 0.004 for f in factor[:3]):
        return im

    ramp = uncurve(np.arange(256) / 255)
    luts = [np.clip(curve(ramp * f) * 255 + 0.5, 0, 255).astype(np.uint8).tolist() for f in factor[:3]]

    return im.point(luts[0] + luts[1] + luts[2])


def materials(doc, base, cfg):
    out = []
    where = lambda ref: os.path.join(base, doc["images"][doc["textures"][ref["index"]]["source"]]["uri"])

    for k, m in enumerate(doc.get("materials", [{}])):
        pbr = dict(m.get("pbrMetallicRoughness", {}))
        ext = m.get("extensions", {})
        old = ext.get("KHR_materials_pbrSpecularGlossiness")
        rough, metal = pbr.get("roughnessFactor", 1), pbr.get("metallicFactor", 1)

        if old:
            pbr = {"baseColorFactor": old.get("diffuseFactor", [1, 1, 1, 1])} | ({"baseColorTexture": old["diffuseTexture"]} if "diffuseTexture" in old else {})
            rough, metal = max(0.25, 1 - old.get("glossinessFactor", 1) * 0.7), 0

        tint = pbr.get("baseColorFactor", [1, 1, 1, 1])
        name = m.get("name", f"m{k}")
        got = {"name": name, "tint": tint, "rough": rough, "metal": metal, "alpha": m.get("alphaMode", "OPAQUE"), "base": None, "orm": None, "normal": None, "path": None}

        if "baseColorTexture" in pbr:
            got["path"] = where(pbr["baseColorTexture"])
            im = Image.open(got["path"])
            got["clear"] = im.mode in ("RGBA", "LA", "P") and np.asarray(im.convert("RGBA"))[..., 3].mean() < 250
            im = im.convert("RGB")

            if str(k) in cfg["cap"]:
                im = im.resize((cfg["cap"][str(k)],) * 2, Image.LANCZOS)

            marks = cfg["cover"].get(os.path.basename(got["path"]).split("_baseColor")[0], [])
            got["base"] = tinted(unmarked(im, marks) if marks else im, tint)
        else:
            got["clear"] = False

        if "metallicRoughnessTexture" in pbr and cfg.get("shine"):
            _, green, blue = Image.open(where(pbr["metallicRoughnessTexture"])).convert("RGB").split()
            shade = Image.new("L", green.size, 255)

            if "occlusionTexture" in m:
                shade = Image.open(where(m["occlusionTexture"])).convert("RGB").split()[0].resize(green.size, Image.LANCZOS)

            got["orm"] = Image.merge("RGB", (shade, green.point(lambda v: round(v * rough)), blue.point(lambda v: round(v * metal))))

        if "emissiveTexture" in m and got["base"] is not None and cfg.get("glow", True):
            shine = tinted(Image.open(where(m["emissiveTexture"])).convert("RGB"), m.get("emissiveFactor", [0, 0, 0]))
            got["base"] = ImageChops.lighter(got["base"], shine.resize(got["base"].size, Image.LANCZOS))

        if "normalTexture" in m:
            bumps = Image.open(where(m["normalTexture"])).convert("RGB")

            if str(k) in cfg["cap"]:
                bumps = bumps.resize((cfg["cap"][str(k)],) * 2, Image.LANCZOS)

            r, g, b = bumps.split()
            got["normal"] = Image.merge("RGB", (r, g.point(lambda v: 255 - v), b))

        seen = got["alpha"] == "BLEND" or "KHR_materials_transmission" in ext or GLASS.search(name)
        plain = got["path"] is None or not got["clear"] or bool(GLASS.search(name))
        got["glass"] = (bool(seen) and plain and k not in cfg["solid"]) or k in cfg["glass"]
        got["decal"] = got["clear"] and not got["glass"] and got["alpha"] != "OPAQUE" and k not in cfg["solid"]
        out.append(got)

    return out


def seated(uv, idx):
    lab = index_islands(len(uv), idx)
    order = np.argsort(lab, kind="stable")
    starts = np.flatnonzero(np.r_[True, lab[order][1:] != lab[order][:-1]])
    lowest = np.minimum.reduceat(uv[order], starts, axis=0)
    shift = np.empty_like(uv)
    shift[order] = np.repeat(np.floor(lowest + 1e-4), np.diff(np.r_[starts, len(order)]), axis=0)

    return uv - shift


def shelves(sizes, wide, tall):
    spots, x, y, row = {}, 0, 0, 0

    for k, (w, h) in sorted(sizes.items(), key=lambda s: (-s[1][1], -s[1][0])):
        if w > wide:
            return None

        if x + w > wide:
            x, y, row = 0, y + row, 0

        if y + h > tall:
            return None

        spots[k] = (x, y, w, h)
        x += w
        row = max(row, h)

    return spots


def cropped(im, box, size):
    w, h = im.size
    x0, y0, x1, y1 = box
    xs = (np.arange(size[0], dtype=np.float32) + 0.5) / size[0] * (x1 - x0) + x0
    ys = (np.arange(size[1], dtype=np.float32) + 0.5) / size[1] * (y1 - y0) + y0
    ratio = max((x1 - x0) * w / size[0], (y1 - y0) * h / size[1])

    if ratio > 1.05:
        w, h = max(4, round(w / ratio)), max(4, round(h / ratio))
        im = im.resize((w, h), Image.LANCZOS)

    a = np.asarray(im)
    fx, fy = xs * w - 0.5, ys * h - 0.5
    ix, iy = np.floor(fx).astype(int), np.floor(fy).astype(int)
    tx, ty = (fx - ix)[None, :, None], (fy - iy)[:, None, None]
    out = np.empty((size[1], size[0], 3), np.uint8)

    for at in range(0, size[1], 128):
        rows = slice(at, at + 128)
        pick = lambda dy, dx: a[(iy[rows] + dy) % h][:, (ix + dx) % w].astype(np.float32)
        some = (pick(0, 0) * (1 - tx) + pick(0, 1) * tx) * (1 - ty[rows]) + (pick(1, 0) * (1 - tx) + pick(1, 1) * tx) * ty[rows]
        out[rows] = np.clip(some + 0.5, 0, 255)

    return Image.fromarray(out)


def shared(found, mats):
    first = {}

    for p in found:
        m = mats[p["material"]]
        p["material"] = first.setdefault((m["path"] or tuple(np.round(m["tint"], 3)), tuple(np.round(m["tint"], 3)), m["normal"] is None), p["material"])


def whole(found, mats, cfg):
    kinds = {p["material"] for p in found}

    if len(kinds) != 1 or cfg.get("repack"):
        return None

    m = mats[next(iter(kinds))]

    if m["base"] is None:
        return None

    cfg["sheet"] = list(m["base"].size)
    blank = lambda c: Image.new("RGB", (16, 16), c)

    return {"base": m["base"], "normal": m["normal"] or blank((128, 127, 255)), "orm": m["orm"] or blank((255, 160, 0))}, "as made", {"all": (0, 0, *m["base"].size)}


def sheeted(found, mats, cfg):
    same = whole(found, mats, cfg)

    if same:
        return same

    wide, tall = cfg["sheet"]
    pad = 4
    by = {}

    for p in found:
        if p["uv"] is not None and any(mats[p["material"]][m] is not None for m in ("base", "orm", "normal")):
            by.setdefault(p["material"], []).append(p)

    boxes, wants = {}, {}

    for k, group in by.items():
        lo, hi, flat, real = np.full(2, 1e9), np.full(2, -1e9), 0, 0

        for p in group:
            used, idx = np.unique(p["idx"], return_inverse=True)
            uv = seated(p["uv"][used], idx.ravel().astype(np.uint32))
            fresh = np.zeros_like(p["uv"])
            fresh[used] = uv
            p["seat"] = fresh
            lo, hi = np.minimum(lo, uv.min(0)), np.maximum(hi, uv.max(0))
            tri = p["idx"].reshape(-1, 3)
            a, b = fresh[tri[:, 1]] - fresh[tri[:, 0]], fresh[tri[:, 2]] - fresh[tri[:, 0]]
            flat += np.abs(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]).sum() / 2
            real += np.linalg.norm(np.cross(p["pos"][tri[:, 1]] - p["pos"][tri[:, 0]], p["pos"][tri[:, 2]] - p["pos"][tri[:, 0]]), axis=1).sum() / 2

        im = next(mats[k][m] for m in ("base", "normal", "orm") if mats[k][m] is not None)
        boxes[k] = (*lo, *np.maximum(hi, lo + 1e-3))
        native = np.sqrt(max(flat, 1e-9) * im.size[0] * im.size[1] / max(real, 1e-9))
        wants[k] = (im.size, native * cfg["care"].get(str(k), 1), native)

    plain = {p["material"] for p in found} - set(by)
    best, low, high = None, 1.0, 4000.0

    for _ in range(26):
        density = (low * high) ** 0.5
        sizes = {("flat", k): (16, 16) for k in plain}

        for k, ((iw, ih), held, native) in wants.items():
            x0, y0, x1, y1 = boxes[k]
            scale = min(1, density * cfg["care"].get(str(k), 1) / native)
            fit = lambda v: int(np.ceil((max(8, v) + pad * 2) / 4) * 4)
            sizes[k] = (fit((x1 - x0) * iw * scale), fit((y1 - y0) * ih * scale))

        spots = shelves(sizes, wide, tall)

        if spots is None:
            high = density
        else:
            low, best = density, spots

    sheet = {"base": Image.new("RGB", (wide, tall), (90, 92, 95)), "normal": Image.new("RGB", (wide, tall), (128, 127, 255)), "orm": Image.new("RGB", (wide, tall), (255, 160, 0))}

    for key, (x, y, w, h) in best.items():
        if isinstance(key, tuple):
            m = mats[key[1]]
            hue = tuple(int(v) for v in np.clip(curve(np.array(m["tint"][:3], float)) * 255 + 0.5, 0, 255))

            if m["base"] is not None:
                hue = tuple(int(v) for v in np.asarray(m["base"]).reshape(-1, 3).mean(0))

            sheet["base"].paste(hue, (x, y, x + w, y + h))
            sheet["orm"].paste((255, round(m["rough"] * 255), round(m["metal"] * 255)), (x, y, x + w, y + h))
            continue

        x0, y0, x1, y1 = boxes[key]
        gx, gy = pad * (x1 - x0) / (w - pad * 2), pad * (y1 - y0) / (h - pad * 2)
        m = mats[key]
        hue = tuple(int(v) for v in np.clip(curve(np.array(m["tint"][:3], float)) * 255 + 0.5, 0, 255))
        blank = {"base": hue, "orm": (255, round(m["rough"] * 255), round(m["metal"] * 255)), "normal": (128, 127, 255)}

        for which in sheet:
            if m[which] is None:
                sheet[which].paste(blank[which], (x, y, x + w, y + h))
            else:
                sheet[which].paste(cropped(m[which], (x0 - gx, y0 - gy, x1 + gx, y1 + gy), (w, h)), (x, y))

    for p in found:
        k = p["material"]

        if k in by:
            x, y, w, h = best[k]
            x0, y0, x1, y1 = boxes[k]
            t = (p["seat"] - (x0, y0)) / (x1 - x0, y1 - y0)
            p["uv"] = (np.array((x + pad, y + pad)) + t * (w - pad * 2, h - pad * 2)) / (wide, tall)
        else:
            x, y, w, h = best[("flat", k)]
            p["uv"] = np.tile(((x + w / 2) / wide, (y + h / 2) / tall), (len(p["pos"]), 1))

    return sheet, round(low, 1), {str(k): v for k, v in best.items()}


def jpeg(im, size, quality=90):
    out = io.BytesIO()
    im.resize(size, Image.LANCZOS).save(out, "JPEG", quality=quality, optimize=True)

    return out.getvalue()


def write(path, name, groups, mats, pictures):
    blob, views, accessors, prims = bytearray(), [], [], []

    def add(data, target=None):
        blob.extend(b"\0" * (-len(blob) % 4))
        views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": len(data)} | ({"target": target} if target else {}))
        blob.extend(data)

        return len(views) - 1

    def push(array, kind, component, target, bounds=False):
        accessors.append({"bufferView": add(array.tobytes(), target), "componentType": component, "count": len(array), "type": kind} | ({"min": array.min(0).tolist(), "max": array.max(0).tolist()} if bounds else {}))

        return len(accessors) - 1

    total = 0

    for material, m in groups:
        tri = m["idx"].reshape(-1, 3)
        total += len(tri)

        while len(tri):
            _, first = np.unique(tri.ravel(), return_index=True)
            fresh = np.zeros(tri.size, bool)
            fresh[first] = True
            count = np.cumsum(fresh)[2::3]
            cut = int(np.searchsorted(count, 65000, "right"))
            some, tri = tri[:cut], tri[cut:]
            used, idx = np.unique(some.ravel(), return_inverse=True)
            idx = idx.ravel().astype(np.uint32)
            LIB.meshopt_optimizeVertexCache(ptr(idx, U32P), ptr(idx.copy(), U32P), len(idx), len(used))
            _, first = np.unique(idx, return_index=True)
            order = idx[np.sort(first)]
            seat = np.empty(len(used), np.uint32)
            seat[order] = np.arange(len(used))
            used, idx = used[order], seat[idx]
            prims.append({"attributes": {"POSITION": push(m["pos"][used].astype(np.float32), "VEC3", 5126, 34962, True), "NORMAL": push(m["nrm"][used].astype(np.float32), "VEC3", 5126, 34962), "TEXCOORD_0": push(m["uv"][used].astype(np.float32), "VEC2", 5126, 34962)}, "indices": push(idx.astype(np.uint16), "SCALAR", 5123, 34963), "material": material})

    images = [{"bufferView": add(p), "mimeType": "image/jpeg"} for p in pictures]
    blob.extend(b"\0" * (-len(blob) % 4))
    root = {"asset": {"version": "2.0", "generator": "ironflare jets.py"}, "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"name": name, "mesh": 0}], "meshes": [{"name": name, "primitives": prims}], "materials": mats, "accessors": accessors, "bufferViews": views, "buffers": [{"byteLength": len(blob)}]}

    if images:
        root |= {"images": images, "textures": [{"sampler": 0, "source": k} for k in range(len(images))], "samplers": [{"magFilter": 9729, "minFilter": 9987, "wrapS": 10497, "wrapT": 10497}]}

    text = pad4(json.dumps(root, separators=(",", ":")).encode(), b" ")

    with open(path, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, 28 + len(text) + len(blob)) + struct.pack("<II", len(text), 0x4E4F534A) + text + struct.pack("<II", len(blob), 0x004E4942) + bytes(blob))

    return total


def trimmed(found, goal, cfg):
    if sum(p["tris"] for p in found) <= goal:
        return tag_merge(found)

    ready = [dict(p, care=1, plain=False, least=0.05, shed=1000) for p in found]

    return drones.balanced(ready, goal)


def build(name, given, source, dest, work):
    cfg = DEFAULTS | given
    doc, blob, base = load(os.path.join(source, "scene.gltf"))
    report = {"name": name, "nodes": len(doc["nodes"]), "animations": len(doc.get("animations", []))}
    mats = materials(doc, base, cfg)

    if report["animations"]:
        ends = [accessor(doc, blob, s["input"]).max() for a in doc["animations"] for s in a["samplers"]]
        report["animation seconds"] = round(float(max(ends)), 2)

    stands, plain = json.loads(json.dumps(doc)), json.dumps(doc)

    if report["animations"] and (cfg["flight"] is None or cfg.get("stand") is None):
        depth = []

        for t in np.linspace(0, report["animation seconds"], 51):
            trial = json.loads(plain)
            posed(trial, blob, t)
            wanted = [i for i in gathered(trial, blob) if not named(cfg["drop"], i["name"])]
            depth.append((min(i["pos"][:, 1].min() for i in wanted), t))

        lows = np.array([d[0] for d in depth])
        span = np.ptp(lows)

        if span > 0.02 * np.ptp(np.concatenate([i["pos"][:, 1] for i in wanted])):
            cfg["flight"] = float(depth[int(np.argmax(lows > lows.max() - span * 0.05))][1]) if cfg["flight"] is None else cfg["flight"]
            cfg["stand"] = float(depth[int(np.argmax(lows < lows.min() + span * 0.05))][1]) if cfg.get("stand") is None else cfg["stand"]

    report |= {"flight": cfg["flight"], "stand": cfg.get("stand")}
    posed(stands, blob, cfg.get("stand"))
    posed(doc, blob, cfg["flight"])

    def ready(d):
        kept = []

        for it in gathered(d, blob):
            m = mats[it["material"]]

            if named(cfg["drop"], it["name"]) or it["material"] in cfg["drop_mats"] or m["name"] in cfg["drop_mats"] or m["decal"]:
                continue

            if PERSON.search("/".join(it["name"].split("/")[-3:])) and not named(cfg["keep"], it["name"]):
                report.setdefault("people left out", []).append(it["name"][-60:])
                continue

            kept.append(it)

        return kept

    ground, items = ready(stands), ready(doc)
    points = surface(ground)
    yaw, why = (cfg["yaw"], {}) if cfg["yaw"] is not None else heading(points)
    turn = yawed(yaw)
    every = np.concatenate([i["pos"][i["idx"]] for i in ground]) @ turn.T
    low, high = every.min(0), every.max(0)
    scale = cfg["length"] / (high[2] - low[2]) if cfg["length"] else 1
    middle = np.array(((low[0] + high[0]) / 2, low[1], (low[2] + high[2]) / 2))
    report |= {"yaw": yaw, "heading": why, "scale": round(float(scale), 5), "size": np.round((high - low) * scale, 2).tolist()}

    for it in ground + items:
        it["pos"] = (it["pos"] @ turn.T - middle) * scale
        it["nrm"] = it["nrm"] @ turn.T

    length = (high[2] - low[2]) * scale
    parked, flying = split(ground), split(items)
    legs = landing(parked, mats, cfg, length)

    if len(parked) != len(flying):
        raise SystemExit("the two poses do not split into the same pieces")

    still = [p for p, leg in zip(flying, legs) if not leg]
    gear = [p for p, leg in zip(parked, legs) if leg]
    clear = lambda p: mats[p["material"]]["glass"] or named(cfg["panes"], p["name"])

    if cfg["cut"]:
        still, taken = cutout(still, cfg["cut"])
        gear += taken

    glass = [p for p in still if clear(p)]
    solid = [p for p in still if not clear(p)]
    report |= {"source": sum(p["tris"] for p in parked), "gear source": sum(p["tris"] for p in gear), "glass": sum(p["tris"] for p in glass), "gear is": sorted({p["name"].split("/")[-2 if p["name"].count("/") > 1 else -1] for p in gear}), "body source": sum(p["tris"] for p in still)}

    everything = solid + gear
    shared(everything, mats)
    seen = solid

    if cfg["cull"]:
        os.environ["DRONE_TMP"] = work
        found = drones.outside([dict(p, spot=k) for k, p in enumerate(solid)])
        report["body seen"] = sum(p["tris"] for p in found + glass)
        seen = found

    low_y = min(p["low"][1] for p in still)

    if low_y > 3.2:
        report["warning"] = "body sits high above the ground, check the gear split"

    os.makedirs(dest, exist_ok=True)
    os.makedirs(work, exist_ok=True)
    sheet, density, cells = sheeted(everything, mats, cfg)

    for p in seen:
        if "spot" in p:
            p["uv"] = solid[p["spot"]]["uv"]

    report |= {"texels per metre": density, "gear pieces": len(gear)}

    for p in glass:
        p["uv"] = np.zeros((len(p["pos"]), 2))

    spot = next(iter(cells.values()))
    dark = np.array(((4 + 0.5) / cfg["sheet"][0], (cfg["sheet"][1] - 4) / cfg["sheet"][1]))

    if glass:
        sheet["base"].paste((26, 30, 34), (0, cfg["sheet"][1] - 8, 8, cfg["sheet"][1]))

    shut = [dict(p, uv=np.tile(dark, (len(p["pos"]), 1))) for p in glass]

    paint = {"name": "body", "doubleSided": True, "pbrMetallicRoughness": {"baseColorTexture": {"index": 0}, "metallicFactor": 0, "roughnessFactor": 0.6}}
    panes = sorted({(p["material"]) for p in glass}, key=lambda k: -sum(p["tris"] for p in glass if p["material"] == k))
    hue = mats[panes[0]]["tint"] if panes else [0.4, 0.4, 0.4, 0.4]
    cfg["tint"] = cfg["tint"] or [*(float(min(v, 0.5)) for v in hue[:3]), float(np.clip(hue[3], 0.22, 0.6))]
    pane = {"name": "glass", "doubleSided": True, "alphaMode": "BLEND", "pbrMetallicRoughness": {"baseColorFactor": cfg["tint"], "metallicFactor": 0, "roughnessFactor": 0.05}}
    bare = {"name": "body", "doubleSided": True, "pbrMetallicRoughness": {"metallicFactor": 0, "roughnessFactor": 0.6}}
    share = sum(p["tris"] for p in glass)

    def body(path, goal, parts, pictures, paint=paint):
        room = max(300, goal // 12) if goal else share
        clear = trimmed(glass, min(share, room), cfg) if glass else None
        spent = len(clear["idx"]) // 3 if glass else 0
        groups = [(0, trimmed(parts, goal - spent if goal else 10**9, cfg))] + ([(1, clear)] if glass else [])

        return write(path, "body", groups, [paint, pane] if glass else [paint], pictures)

    fine = tuple(cfg["sheet"])
    full = [jpeg(sheet["base"], fine, 94)]
    shown = paint

    if cfg["relief"] and any(mats[p["material"]]["normal"] is not None for p in everything):
        full.append(jpeg(sheet["normal"], fine, 92))
        shown = dict(paint, normalTexture={"index": 1})

    report["body"] = body(f"{dest}/body.glb", cfg["body"], solid, full, shown)

    for k, goal in enumerate(cfg["lods"], 1):
        report[f"lod{k}"] = write(f"{dest}/body.lod{k}.glb", "body", [(0, trimmed(seen + shut, goal, cfg))], [bare], [])

    report["phone"] = body(f"{dest}/body.phone.glb", cfg["phone"], seen, [jpeg(sheet["base"], (1024, 1024))])

    for k, goal in enumerate(cfg["phone_lods"], 1):
        report[f"phone lod{k}"] = write(f"{dest}/body.phone.lod{k}.glb", "body", [(0, trimmed(seen + shut, goal, cfg))], [bare], [])

    if gear:
        report["gear"] = write(f"{dest}/gear.glb", "gear", [(0, trimmed(gear, cfg["gear_tris"] or 10**9, cfg))], [bare], [])
        report["phone gear"] = write(f"{dest}/gear.phone.glb", "gear", [(0, trimmed(gear, cfg["phone_gear"], cfg))], [bare], [])

    sheet["base"].save(f"{work}/{name}.base.png")

    pose = np.eye(4)
    pose[:3, :3] = turn * scale
    pose[:3, 3] = -middle * scale
    report |= {"pose": pose.tolist(), "kb": {f: os.path.getsize(f"{dest}/{f}") // 1024 for f in sorted(os.listdir(dest))}, "materials": [f"{k} {m['name']}{' glass' if m['glass'] else ''}{' decal left out' if m['decal'] else ''}" for k, m in enumerate(mats)]}

    with open(f"{work}/{name}.json", "w") as f:
        json.dump(report, f, indent=1)

    print(json.dumps({k: v for k, v in report.items() if k not in ("pose", "materials")}, indent=1))


def main():
    args = argparse.ArgumentParser()
    args.add_argument("--config", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "jets.json"))
    args.add_argument("--name", required=True)
    args.add_argument("--source", required=True)
    args.add_argument("--dest", required=True)
    args.add_argument("--work", required=True)
    a = args.parse_args()
    os.makedirs(a.work, exist_ok=True)

    build(a.name, json.load(open(a.config))[a.name], a.source, a.dest, a.work)


if __name__ == "__main__":
    main()
