import argparse
import ctypes
import hashlib
import io
import json
import os
import struct
import subprocess
import sys
import tempfile

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from faithful import F32P, LIB, U32P, components, load, pad4, parts, ptr, tag_merge, tag_simplify
from strike import yaw_matrix

DEFAULTS = {
    "yaw": 0,
    "body": 13000,
    "phone": 0,
    "lods": [7000, 2400, 460],
    "rotor": 300,
    "rotor_phone": 0,
    "drop": [],
    "hide": [],
    "veil": {},
    "same": {},
    "care": {},
    "least": 0.02,
    "cull": False,
    "fine": [],
    "shed": 1000,
    "bomb": [],
    "bomb_tris": 1400,
    "over": {},
    "cover": [],
    "sheet": None,
    "glow": 1.0,
    "bloom": 0.5,
    "widths": {"base": 2048, "normal": 1024, "orm": 1024, "light": 256},
}


def pieces(items):
    out = []

    for it in items:
        tri = it["idx"].reshape(-1, 3)
        lab = np.zeros(len(tri), int) if it.get("fan") else components(it["pos"], it["idx"])

        for c in np.unique(lab):
            sel = tri[lab == c]
            out.append(dict(it, idx=sel.ravel().astype(np.uint32), tris=len(sel), points=it["pos"][np.unique(sel)]))

    return out


def eased(piece, limit):
    if limit > 0.35 and piece["wide"] < piece["least"]:
        return piece["idx"][:0]

    limit = min(limit, 0.35)

    used, local = np.unique(piece["idx"], return_inverse=True)
    pos = np.ascontiguousarray(piece["pos"][used], np.float32)
    nrm = piece["nrm"][used]
    uv = piece["uv"][used] if piece["uv"] is not None else np.zeros((len(used), 2))
    attrs = np.ascontiguousarray(np.concatenate((nrm, uv / np.maximum(1, np.ptp(uv, 0))), 1), np.float32)
    weights = np.array((0.1, 0.1, 0.1, 5, 5) if piece.get("slide") else (1.5, 1.5, 1.5, 16, 16), np.float32)
    idx = local.ravel().astype(np.uint32)
    out = np.zeros(len(idx), np.uint32)
    err = ctypes.c_float(0)
    n = LIB.meshopt_simplifyWithAttributes(ptr(out, U32P), ptr(idx, U32P), len(idx), ptr(pos, F32P), len(pos), 12, ptr(attrs, F32P), attrs.shape[1] * 4, ptr(weights, F32P), attrs.shape[1], None, 36, ctypes.c_float(limit), 1 << 5 if piece["plain"] else 0, ctypes.pointer(err))

    return used[out[:n]].astype(np.uint32) if n else piece["idx"]


def balanced(found, goal):
    for grow in (1, 2, 4, 8, 16) if goal < found[0]["shed"] else (1,):
        best = tried([dict(p, least=p["least"] * grow, plain=p["plain"] or goal < p["shed"], slide=goal < p["shed"]) for p in found], goal)

        if best is not None:
            return best

    return tag_simplify(tag_merge(found), goal)


def tried(found, goal):
    wide = [float(np.linalg.norm(np.ptp(p["points"], 0))) for p in found]
    most = max(wide)
    found = [dict(p, wide=w) for p, w in zip(found, wide)]
    low, high, best = 1e-6, 1.0, None

    if sum(p["tris"] for p in found) <= goal:
        return tag_merge(found)

    for _ in range(18):
        mid = (low * high) ** 0.5
        cuts = [eased(p, mid * p["care"] * (most / w) ** 0.6) for p, w in zip(found, wide)]

        if sum(map(len, cuts)) <= goal * 3:
            high, best = mid, cuts
        else:
            low = mid

    if best is None or sum(map(len, best)) < (0.75 if goal > 3000 else 0.5) * goal * 3:
        return None

    return tag_merge([dict(p, idx=c) for p, c in zip(found, best) if len(c)])


def upright(axis):
    v = np.cross((0, 1.0, 0), axis)
    k = np.array(((0, -v[2], v[1]), (v[2], 0, -v[0]), (-v[1], v[0], 0)))

    return np.eye(3) + k + k @ k / (1 + axis[1])


def outside(found):
    corners = np.concatenate([p["pos"][p["idx"].reshape(-1, 3)] for p in found])

    room = os.environ.get("DRONE_TMP") or tempfile.gettempdir()
    name = f"{room}/{hashlib.sha256(corners.tobytes()).hexdigest()[:16]}"

    if not os.path.exists(f"{name}.seen.npy"):
        np.save(f"{name}.npy", corners)
        subprocess.run(["blender", "-b", "--python-use-system-env", "-P", os.path.join(os.path.dirname(os.path.abspath(__file__)), "hidden.py"), "--", f"{name}.npy", f"{name}.seen.npy"], check=True, stdout=subprocess.DEVNULL)
        os.remove(f"{name}.npy")

    seen = np.load(f"{name}.seen.npy")
    out, at = [], 0

    for p in found:
        mine = seen[at : at + p["tris"]]
        at += p["tris"]

        if mine.any():
            tri = p["idx"].reshape(-1, 3)[mine]
            out.append(dict(p, idx=tri.ravel(), tris=len(tri), points=p["pos"][np.unique(tri)]))

    return out


def carved(items, rule):
    out = []

    for it in items:
        tri = it["idx"].reshape(-1, 3)
        above = np.flatnonzero(it["pos"][tri][:, :, 1].min(1) > rule["cut"])
        lab = components(it["pos"], tri[above].ravel())
        points = it["pos"][tri[above]].mean(1)
        rest = np.ones(len(tri), bool)

        for x, _, z in (h[:3] for h in rule["hubs"]):
            near = np.argmin(np.hypot(points[:, 0] - x, points[:, 2] - z))
            mine = above[lab == lab[near]]
            rest[mine] = False
            out.append(dict(it, idx=tri[mine].ravel(), fan=True))

        out.append(dict(it, idx=tri[rest].ravel()))

    return out


def rotors(found, cfg, turn, middle):
    fans = []
    rule = cfg["fans"]

    for hub in rule["hubs"]:
        centre = (turn @ np.array(hub[:3]) - middle) * cfg["scale"]
        axis = turn @ np.array(hub[3:] or (0, 1, 0), float)
        axis /= np.linalg.norm(axis)
        low, high = (h * cfg["scale"] for h in rule["height"])
        picks = []

        for k, p in enumerate(found):
            if k in cfg["taken"]:
                continue

            d = p["points"] - centre
            mid = (p["points"].min(0) + p["points"].max(0)) / 2 - centre
            wide = np.linalg.norm(np.cross(d, axis), axis=1).max()
            off = np.linalg.norm(np.cross(mid, axis))

            if low <= mid @ axis <= high and off < rule["near"] * cfg["scale"] and wide < rule["reach"] * cfg["scale"]:
                picks.append(k)
                cfg["taken"].add(k)

        spin = upright(axis)
        items = []

        for k in picks:
            pos = (found[k]["pos"] - centre) @ spin
            items.append(dict(found[k], pos=pos, nrm=found[k]["nrm"] @ spin, points=(found[k]["points"] - centre) @ spin))

        fans.append({"at": centre, "axis": axis, "items": items})

    return sorted(fans, key=lambda f: (round(f["at"][2], 2), f["at"][0]))


def jpeg(im, width, quality):
    if im.size[0] > width:
        im = im.resize((width, im.size[1] * width // im.size[0]), Image.LANCZOS)

    out = io.BytesIO()
    im.convert("RGB").save(out, "JPEG", quality=quality, optimize=True)

    return out.getvalue(), im


def covered(im, rect):
    x0, y0, x1, y1 = rect
    a = np.asarray(im).copy()
    ring = np.concatenate((a[y0, x0:x1], a[y1 - 1, x0:x1], a[y0:y1, x0], a[y0:y1, x1 - 1]))
    a[y0:y1, x0:x1] = np.median(ring, 0)

    return Image.fromarray(a)


def bright(v):
    return 12.92 * v if v <= 0.0031308 else 1.055 * v ** (1 / 2.4) - 0.055


def linear(v):
    return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4


def swatch(values):
    return Image.new("RGB", (4, 4), tuple(round(255 * min(1, max(0, v))) for v in values))


def lit(m, cfg):
    power = m.get("extensions", {}).get("KHR_materials_emissive_strength", {}).get("emissiveStrength", 1)

    return [min(1, v * power ** cfg["bloom"]) for v in m["emissiveFactor"]]


def sources(doc, base, cfg, painted):
    out = []
    open_image = lambda ref: Image.open(os.path.join(base, doc["images"][doc["textures"][ref["index"]]["source"]]["uri"]))

    for k, m in enumerate(doc["materials"]):
        pbr = m.get("pbrMetallicRoughness", {})
        tint = pbr.get("baseColorFactor", [1, 1, 1, 1])
        rough, metal = pbr.get("roughnessFactor", 1), pbr.get("metallicFactor", 1)
        got = {"name": m.get("name", f"m{k}"), "rough": rough, "metal": metal, "tint": tint, "normal": None, "light": None}

        if "baseColorTexture" in pbr:
            im = open_image(pbr["baseColorTexture"]).convert("RGBA")
            back = cfg["over"].get(str(k))

            if back is not None:
                r, g, b, alpha = im.getpixel((0, 0))
                im = swatch([bright(linear(c / 255) * alpha / 255 + linear(d / 255) * (1 - alpha / 255)) for c, d in zip((r, g, b), back)]).resize(im.size)

            got["base"] = im.convert("RGB")
        else:
            got["base"] = None

        veil = cfg["veil"].get(str(k))

        if veil is not None:
            glass = doc["materials"][veil]["pbrMetallicRoughness"]["baseColorFactor"]
            got["tint"] = [c * (1 - glass[3]) + g * glass[3] for c, g in zip(tint[:3], glass[:3])] + [1]

        if "metallicRoughnessTexture" in pbr:
            _, green, blue = open_image(pbr["metallicRoughnessTexture"]).convert("RGB").split()
            shade = open_image(m["occlusionTexture"]).convert("RGB").resize(green.size, Image.LANCZOS).split()[0] if "occlusionTexture" in m else Image.new("L", green.size, 255)
            got["orm"] = Image.merge("RGB", (shade, green.point(lambda v: round(v * rough)), blue.point(lambda v: round(v * metal))))
        else:
            got["orm"] = None

        if "normalTexture" in m:
            got["normal"] = open_image(m["normalTexture"]).convert("RGB")

        if any(m.get("emissiveFactor", [0, 0, 0])):
            got["light"] = open_image(m["emissiveTexture"]).convert("RGB") if "emissiveTexture" in m else swatch([bright(v) for v in lit(m, cfg)])

            if np.asarray(got["light"]).max() == 0:
                got["light"] = None

        for spot in cfg["cover"] if painted else []:
            if spot["material"] == k:
                got[spot["map"]] = covered(got[spot["map"]], spot["rect"])

        out.append(got)

    return out


def sheeted(items, mats, cfg):
    plan = cfg["sheet"]
    wide, tall = plan["size"]
    cells = {int(k): v for k, v in plan["cells"].items()}
    flat = [k for k in range(len(mats)) if k not in cells and k not in plan.get("apart", [])]
    side = plan.get("swatch", 64)

    for n, k in enumerate(flat):
        cells[k] = [n % (wide // side) * side, n // (wide // side) * side, side, side]

    sheet = {"base": Image.new("RGB", (wide, tall)), "orm": Image.new("RGB", (wide, tall), (255, 255, 0)), "normal": Image.new("RGB", (wide, tall), (128, 128, 255)), "light": Image.new("RGB", (wide, tall))}
    used = {"base", "orm"}

    for k, (x, y, w, h) in cells.items():
        m = mats[k]
        fill = {"base": m["base"] or swatch([bright(v) for v in m["tint"][:3]]), "orm": m["orm"] or swatch((1, m["rough"], m["metal"])), "normal": m["normal"], "light": m["light"]}

        for key, im in fill.items():
            if im is not None:
                sheet[key].paste(im.resize((w, h), Image.LANCZOS), (x, y))
                used.add(key)

    apart = [k for k in range(len(mats)) if k in plan.get("apart", [])]
    order = {k: n + 1 for n, k in enumerate(apart)}

    for it in items:
        k = it["material"]

        if k in order:
            it["material"] = order[k]
            continue

        x, y, w, h = cells[k]
        uv = np.full((len(it["pos"]), 2), 0.5) if k in flat or it["uv"] is None else it["uv"]
        it["uv"] = ((np.array((x, y)) + uv * (w, h)) / (wide, tall)).astype(np.float32)
        it["material"] = 0

    one = {"name": "sheet", "rough": 1, "metal": 1, "tint": [1, 1, 1, 1]} | {k: sheet[k] if k in used else None for k in sheet}

    return [one] + [mats[k] for k in apart]


def packed(mats, cfg):
    wide = cfg["widths"]

    for m in mats:
        m["mean"] = [1, m["rough"], m["metal"]]
        m["files"] = {}

        for key in ("base", "normal", "orm", "light"):
            if m[key] is not None:
                m["files"][key], small = jpeg(m[key], wide[key], 92 if key == "normal" else 90)

                if key == "orm":
                    m["mean"] = (np.asarray(small.convert("RGB"), np.float32).mean((0, 1)) / 255).tolist()

    return mats


def write(path, meshes, mats, cfg, embed):
    blob = bytearray()
    views, accessors, textures, sources, materials, out = [], [], [], [], [], []

    def add(data, target=None):
        blob.extend(b"\0" * (-len(blob) % 4))
        views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": len(data)} | ({"target": target} if target else {}))
        blob.extend(data)

        return len(views) - 1

    def push(array, kind, component, target, bounds=False):
        entry = {"bufferView": add(array.tobytes(), target), "componentType": component, "count": len(array), "type": kind}

        if bounds:
            entry |= {"min": array.min(0).tolist(), "max": array.max(0).tolist()}

        accessors.append(entry)

        return len(accessors) - 1

    def picture(data):
        sources.append({"bufferView": add(data), "mimeType": "image/jpeg"})
        textures.append({"sampler": 0, "source": len(sources) - 1})

        return {"index": len(textures) - 1}

    total = 0

    for name, m in meshes:
        tri = m["idx"].reshape(-1, 3)
        owner = m["mat"][tri[:, 0]]
        prims = []

        for k in range(len(mats)):
            sel = tri[owner == k]

            if not len(sel):
                continue

            used, local = np.unique(sel.ravel(), return_inverse=True)
            local = local.ravel().astype(np.uint32)
            LIB.meshopt_optimizeVertexCache(ptr(local, U32P), ptr(local.copy(), U32P), len(local), len(used))
            first, order = np.unique(local, return_index=True)
            seat = np.empty(len(used), np.uint32)
            seat[first[np.argsort(order)]] = np.arange(len(used))
            used = used[first[np.argsort(order)]]
            local = seat[local]

            if len(used) > 65535:
                raise SystemExit(f"{path}: too many vertices")

            prims.append({
                "attributes": {"POSITION": push(m["pos"][used].astype(np.float32), "VEC3", 5126, 34962, True), "NORMAL": push(m["nrm"][used].astype(np.float32), "VEC3", 5126, 34962), "TEXCOORD_0": push(m["uv"][used].astype(np.float32), "VEC2", 5126, 34962)},
                "indices": push(local.astype(np.uint16), "SCALAR", 5123, 34963),
                "material": k,
            })
            total += len(local) // 3

        out.append({"name": name, "primitives": prims})

    for m in mats:
        rough, metal = round(m["mean"][1], 4), round(m["mean"][2], 4)
        pbr = {"baseColorFactor": m["tint"], "roughnessFactor": rough, "metallicFactor": metal}
        fresh = {"name": m["name"][:32], "doubleSided": True, "pbrMetallicRoughness": pbr, "extras": {"sourceRoughness": rough, "sourceMetallic": metal}}

        if m["light"] is not None:
            fresh["emissiveFactor"] = [1, 1, 1]
            fresh["extras"]["glow"] = cfg["glow"]

        if embed:
            for key, slot, holder in (("base", "baseColorTexture", pbr), ("orm", "metallicRoughnessTexture", pbr), ("normal", "normalTexture", fresh), ("light", "emissiveTexture", fresh)):
                if key in m["files"]:
                    holder[slot] = picture(m["files"][key])

        materials.append(fresh)

    blob.extend(b"\0" * (-len(blob) % 4))
    root = {
        "asset": {"version": "2.0", "generator": "ironflare drones.py"}, "scene": 0, "scenes": [{"nodes": list(range(len(out)))}],
        "nodes": [{"name": m["name"], "mesh": k} for k, m in enumerate(out)], "meshes": out, "materials": materials,
        "accessors": accessors, "bufferViews": views, "buffers": [{"byteLength": len(blob)}],
    }

    if textures:
        root |= {"textures": textures, "images": sources, "samplers": [{"magFilter": 9729, "minFilter": 9987, "wrapS": 10497, "wrapT": 10497}]}

    text = pad4(json.dumps(root, separators=(",", ":")).encode(), b" ")

    with open(path, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, 28 + len(text) + len(blob)) + struct.pack("<II", len(text), 0x4E4F534A) + text + struct.pack("<II", len(blob), 0x004E4942) + bytes(blob))

    return total


def build(name, given, source, dest, painted):
    cfg = DEFAULTS | given | {"taken": set()}
    doc, blob, base = load(os.path.join(source, cfg["from"]))
    items = [i for i in parts(doc, blob) if i["material"] not in cfg["drop"] and i["name"] not in cfg["hide"]]

    if "cut" in cfg["fans"]:
        items = carved(items, cfg["fans"])

    turn = yaw_matrix(cfg["yaw"])
    every = np.concatenate([i["pos"][i["idx"]] for i in items]) @ turn.T
    low, high = every.min(0), every.max(0)
    hubs = np.array([h[:3] for h in cfg["fans"]["hubs"]]) @ turn.T
    cfg["scale"] = cfg["span"] / np.ptp(hubs[:, 0])
    middle = np.array((0, (low[1] + high[1]) / 2, (hubs[:, 2].min() + hubs[:, 2].max()) / 2))

    for it in items:
        it["pos"] = (it["pos"] @ turn.T - middle) * cfg["scale"]
        it["nrm"] = it["nrm"] @ turn.T

    mats = sources(doc, base, cfg, painted)

    for it in items:
        k = it["material"]
        it["material"] = cfg["same"].get(str(k), k)
        it["bomb"] = k in cfg["bomb"]
        it["care"] = cfg["care"].get(str(k), 1)
        it["plain"] = it["uv"] is None or not any(mats[k][m] for m in ("base", "orm", "normal"))
        it["least"] = cfg["least"]
        it["shed"] = cfg["shed"]

    if cfg["sheet"]:
        mats = sheeted(items, mats, cfg)

    mats = packed(mats, cfg)
    found = pieces(items)
    fans = rotors(found, cfg, turn, middle)
    still = [p for k, p in enumerate(found) if k not in cfg["taken"]]
    whole = sum(p["tris"] for p in still)

    if cfg["cull"]:
        still = outside(still)

    for p in still:
        heart = (p["points"].min(0) + p["points"].max(0)) / 2

        for (low, high), factor in cfg["fine"]:
            if (heart >= low).all() and (heart <= high).all():
                p["care"] *= factor

    load_out = [p for p in still if p["bomb"]]
    still = [p for p in still if not p["bomb"]]

    os.makedirs(dest, exist_ok=True)
    report = {"source": sum(p["tris"] for p in found), "body": whole, "seen": sum(p["tris"] for p in still), "fans": [[len(f["items"]), sum(p["tris"] for p in f["items"])] for f in fans]}
    trim = lambda goal, some=still: [("body", balanced(some, goal))]
    report["lod0"] = write(f"{dest}/body.glb", trim(cfg["body"]), mats, cfg, True)

    if cfg["phone"]:
        report["phone"] = write(f"{dest}/body.phone.glb", trim(cfg["phone"]), mats, cfg, False)

    for k, goal in enumerate(cfg["lods"]):
        report[f"lod{k + 1}"] = write(f"{dest}/body.lod{k + 1}.glb", trim(goal, still + load_out if k else still), mats, cfg, False)

    if load_out:
        report["bomb"] = write(f"{dest}/bomb.glb", [("bomb", balanced(load_out, cfg["bomb_tris"]))], mats, cfg, False)

    blades = lambda goal: [(f"rotor{k}", balanced(f["items"], goal)) for k, f in enumerate(fans)]
    report["rotors"] = write(f"{dest}/rotors.glb", blades(cfg["rotor"]), mats, cfg, False)

    if cfg["rotor_phone"]:
        report["rotors_phone"] = write(f"{dest}/rotors.phone.glb", blades(cfg["rotor_phone"]), mats, cfg, False)

    with open(f"{dest}/rotors.txt", "w") as f:
        for fan in fans:
            f.write(" ".join(f"{v:.5f}" for v in (*fan["at"], *fan["axis"])) + "\n")

    report["bytes"] = {f: os.path.getsize(f"{dest}/{f}") for f in sorted(os.listdir(dest))}
    print(name, json.dumps(report))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("plan")
    ap.add_argument("source")
    ap.add_argument("dest")
    ap.add_argument("names", nargs="*")
    ap.add_argument("--unpainted", action="store_true")
    args = ap.parse_args()

    with open(args.plan) as f:
        plan = json.load(f)

    for name in args.names or plan:
        build(name, plan[name], args.source, os.path.join(args.dest, name), not args.unpainted)
