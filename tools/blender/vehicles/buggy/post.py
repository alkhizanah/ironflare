import json
import os
import subprocess
import sys

import numpy as np
from PIL import Image, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "cars"))
sys.dont_write_bytecode = True

import faithful

IN, NAME = sys.argv[1], sys.argv[2]
OUT = os.path.join(ROOT, "src", "client", "assets", "cars", NAME)
os.makedirs(OUT, exist_ok=True)
GOALS = json.loads(os.environ.get("GOALS", "{}"))
raw = np.load(os.path.join(IN, "mesh.npz"))
rig = json.load(open(os.path.join(IN, "rig.json")))


def weld(a):
    key = np.concatenate([np.round(a[:, :3], 5), np.round(a[:, 3:6], 2), np.round(a[:, 6:8], 5), a[:, 8:]], 1)
    _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    v = a[first].astype(np.float32)

    return {"pos": np.ascontiguousarray(v[:, :3]), "nrm": np.ascontiguousarray(v[:, 3:6]), "uv": np.ascontiguousarray(v[:, 6:8]), "mat": v[:, 8].astype(int), "idx": inv.reshape(-1).astype(np.uint32)}


def group(name):
    rows = []

    for k in raw.files:
        n, _, m = k.split("|")

        if n == name:
            a = raw[k]
            rows.append(np.concatenate([a, np.full((len(a), 1), int(m), a.dtype)], 1))

    return np.concatenate(rows) if rows else None


def reduce(m, goal):
    out = faithful.tag_simplify(m, goal, 1.06)
    used, remap = np.unique(out["idx"], return_inverse=True)

    return {k: out[k][used] for k in ("pos", "nrm", "uv", "mat")} | {"idx": remap.astype(np.uint32)}


def filled(path, mask):
    a = np.asarray(Image.open(path).convert("RGB"), np.float32)
    w = mask[:, :, None].astype(np.float32)
    levels = [(a * w, w)]

    while levels[-1][0].shape[0] > 1:
        c, k = levels[-1]
        n = c.shape[0] // 2
        levels.append((c.reshape(n, 2, n, 2, 3).sum((1, 3)), k.reshape(n, 2, n, 2, 1).sum((1, 3))))

    c, k = levels.pop()
    out = c / np.maximum(k, 1e-6)

    while levels:
        c, k = levels.pop()
        up = out.repeat(2, 0).repeat(2, 1)
        out = np.where(k > 0, c / np.maximum(k, 1e-6), up)

    return Image.fromarray(np.uint8(np.clip(out + 0.5, 0, 255)))


def covered(tag):
    return np.asarray(Image.open(os.path.join(IN, f"{tag}.normal.png")).convert("RGB")).sum(2) > 60


COVER = {tag: covered(tag) for tag in ("body.m1", "body.m2")}


def rubber(im):
    a = np.asarray(im, np.float32)
    w = np.clip((178 - a.max(2, keepdims=True)) / 24, 0, 1)
    dark = (a * 0.62 + a.mean(2, keepdims=True) * 0.38) * 0.6

    return Image.fromarray(np.clip(a * (1 - w) + dark * w, 0, 255).astype(np.uint8))


def baked(tag, kind):
    im = filled(os.path.join(IN, f"{tag}.{kind}.png"), COVER[tag])

    return rubber(im) if tag.endswith("m2") and kind == "color" else im


def paint(tag, size):
    import io

    b = io.BytesIO()
    baked(tag, "color").resize((size, size), Image.LANCZOS).save(b, "JPEG", quality=93, subsampling=0, optimize=True)

    return b.getvalue()


import struct


def glb(path, m, images=None):
    blob = bytearray()
    views, accs, prims = [], [], []

    def view(data, target=None):
        blob.extend(b"\0" * (-len(blob) % 4))
        views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": len(data)} | ({"target": target} if target else {}))
        blob.extend(data)

        return len(views) - 1

    for j in np.unique(m["mat"]):
        t = m["idx"].reshape(-1, 3)
        t = t[m["mat"][t[:, 0]] == j].reshape(-1)
        part = faithful.compact({"pos": m["pos"], "nrm": m["nrm"], "uv": m["uv"], "idx": t.astype(np.uint32)})
        n = len(part["pos"])
        assert n < 65535
        base = len(accs)
        accs.append({"bufferView": view(part["pos"].tobytes(), 34962), "componentType": 5126, "count": n, "type": "VEC3", "min": part["pos"].min(0).tolist(), "max": part["pos"].max(0).tolist()})
        accs.append({"bufferView": view(part["nrm"].tobytes(), 34962), "componentType": 5126, "count": n, "type": "VEC3"})
        accs.append({"bufferView": view(part["uv"].tobytes(), 34962), "componentType": 5126, "count": n, "type": "VEC2"})
        accs.append({"bufferView": view(np.full((n, 4), 255, np.uint8).tobytes(), 34962), "componentType": 5121, "normalized": True, "count": n, "type": "VEC4"})
        accs.append({"bufferView": view(part["idx"].astype(np.uint16).tobytes(), 34963), "componentType": 5123, "count": len(part["idx"]), "type": "SCALAR"})
        prims.append({"attributes": {"POSITION": base, "NORMAL": base + 1, "TEXCOORD_0": base + 2, "COLOR_0": base + 3}, "indices": base + 4, "material": int(j)})

    doc = {"asset": {"version": "2.0", "generator": "ironflare buggy"}, "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"mesh": 0}], "meshes": [{"primitives": prims}], "accessors": accs}
    doc["materials"] = [{"name": n, "pbrMetallicRoughness": {"metallicFactor": 0, "roughnessFactor": 0.6}} for n in ("main", "tyre")]

    if images:
        doc["samplers"] = [{"magFilter": 9729, "minFilter": 9987}]
        doc["images"] = [{"bufferView": view(d), "mimeType": "image/jpeg"} for d in images]
        doc["textures"] = [{"sampler": 0, "source": i} for i in range(len(images))]

        for i in range(len(images)):
            doc["materials"][i]["pbrMetallicRoughness"]["baseColorTexture"] = {"index": i}

    blob.extend(b"\0" * (-len(blob) % 4))
    doc["bufferViews"] = views
    doc["buffers"] = [{"byteLength": len(blob)}]
    js = json.dumps(doc, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    tmp = path + ".new"

    with open(tmp, "wb") as f:
        f.write(struct.pack("<4sII", b"glTF", 2, 20 + len(js) + 8 + len(blob)) + struct.pack("<I4s", len(js), b"JSON") + js + struct.pack("<I4s", len(blob), b"BIN\0") + blob)

    os.replace(tmp, path)


def put(name, m, images=None):
    glb(os.path.join(OUT, name + ".glb"), m, images)

    return len(m["idx"]) // 3


def count(m):
    return len(m["idx"]) // 3


stats = {}
wheel = weld(group("wheelF"))
rear = weld(group("wheelR")) if group("wheelR") is not None else wheel
body = weld(group("body"))
rest = group("rest")
near = reduce(body, GOALS.get("body", 17000))
images = [paint("body.m1", 2048), paint("body.m2", 1024)]
stats["body"] = put("body", near, images)
stats["body.lod1"] = put("body.lod1", reduce(body, GOALS.get("mid", 9000)))
stats["body.lod2"] = put("body.lod2", reduce(weld(np.concatenate([group("body"), rest])), GOALS.get("far", 3000)))

for n, m in (("wheel", wheel), ("wheelR", rear)):
    stats[n] = put(n, reduce(m, GOALS.get("wheel", 2500)))
    stats[n + ".far"] = put(n + ".far", reduce(m, 760))

for k in sorted({f.split("|")[0] for f in raw.files} - {"body", "rest", "wheelF", "wheelR"}):
    m = weld(group(k))
    full = count(m)
    stats["rig_" + k] = put("rig_" + k, reduce(m, max(60, int(full * GOALS.get("rig", 0.62)))))
    stats["rig_" + k + ".far"] = put("rig_" + k + ".far", reduce(m, max(40, int(full * 0.24))))


LOOSE = {
    "dune": {"part_panel": (0.5, 0.29, -0.4, 0.65, 0.95, 0.56), "part_rack": (-0.6, 1.5, -0.6, 0.6, 1.8, 0.35)},
    "ridgeback": {"part_panel": (0.5, 0.74, -0.46, 0.65, 1.2, 0.53), "part_rack": (-0.62, 1.99, -0.8, 0.62, 2.5, 0.42)},
    "sandviper": {"part_panel": (0.56, 0.3, -0.56, 0.74, 0.96, 0.8), "part_rack": (0.55, 0.98, -1.1, 1.0, 1.55, 0.35)},
}


def islands(p):
    k = np.unique(np.round(p, 4), axis=0, return_inverse=True)[1].ravel()
    t = k.reshape(-1, 3)
    label = np.arange(k.max() + 1)

    while True:
        low = label[t].min(1)
        new = label.copy()

        for c in range(3):
            np.minimum.at(new, t[:, c], low)

        new = new[new]

        if (new == label).all():
            return label[t[:, 0]]

        label = new


def loose(rows, box):
    p = rows[:, :3].astype(np.float64)
    label = islands(p)
    tri = p.reshape(-1, 3, 3)
    n = label.max() + 1
    low = np.full((n, 3), 9.0)
    high = np.full((n, 3), -9.0)

    for c in range(3):
        np.minimum.at(low, label, tri[:, c])
        np.maximum.at(high, label, tri[:, c])

    inside = (low >= box[:3]).all(1) & (high <= box[3:]).all(1)
    rows = rows.reshape(-1, 3, rows.shape[1])[inside[label]].reshape(-1, rows.shape[1]).copy()
    rows[:, :3] -= (rows[:, :3].min(0) + rows[:, :3].max(0)) / 2

    return rows


for k, box in LOOSE.get(NAME, {}).items():
    m = weld(loose(group("body"), box))
    stats[k] = put(k, reduce(m, min(count(m), 420)))

stats["part_wheel"] = put("part_wheel", reduce(wheel, 760))


def save(im, name):
    p = os.path.join(OUT, name)
    im.save(p + ".new", "PNG", optimize=True)
    os.replace(p + ".new", p)


def relief(im):
    a = np.asarray(im, np.int32)
    calm = np.asarray(im.filter(ImageFilter.MedianFilter(3)), np.int32)
    a = np.where(np.abs(a - calm).max(2, keepdims=True) <= 5, calm, a)

    return Image.fromarray(np.clip((a + 1) // 3 * 3, 0, 255).astype(np.uint8))


for j, size in ((1, 2048), (2, 1024)):
    pack = baked(f"body.m{j}", "pack").resize((size // 2, size // 2), Image.BOX)
    save(pack, f"body.k{j}.png")
    save(relief(baked(f"body.m{j}", "normal").resize((size, size), Image.LANCZOS)), f"body.n{j}.png")

save(Image.new("RGB", (4, 4), (128, 128, 128)), "body.nrm.png")
save(Image.new("RGB", (4, 4), (150, 0, 255)), "body.mat.png")
json.dump(rig, open(os.path.join(IN, "rig.json"), "w"), indent=1)
print(NAME, stats)
