import json
import os
import struct
import sys

import numpy as np

TYPES = {5126: np.float32, 5123: np.uint16, 5121: np.uint8, 5125: np.uint32}
WIDTH = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "src", "client", "assets", "props", "japan")
BUILDINGS = ["apartment", "barhut", "corner", "konbini", "parlour", "shop2", "shop3", "tower", "wide"]


def read(path):
    data = open(path, "rb").read()
    size = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:20 + size])
    at = 20 + size
    blen = struct.unpack_from("<I", data, at)[0]

    return doc, data[at + 8:at + 8 + blen]


def accessor(doc, blob, i):
    a = doc["accessors"][i]
    view = doc["bufferViews"][a["bufferView"]]
    kind = TYPES[a["componentType"]]
    width = WIDTH[a["type"]]
    start = view.get("byteOffset", 0) + a.get("byteOffset", 0)
    arr = np.frombuffer(blob, dtype=kind, count=a["count"] * width, offset=start).reshape(a["count"], width)

    if a.get("normalized") or a["componentType"] in (5121, 5123) and a["type"] == "VEC4" or a["type"] == "VEC3" and a["componentType"] != 5126:
        return arr.astype(np.float32) / np.iinfo(kind).max

    return arr.astype(np.float32) if kind == np.float32 else arr


def mesh(path):
    doc, blob = read(path)
    prim = doc["meshes"][0]["primitives"][0]
    at = prim["attributes"]
    pos = accessor(doc, blob, at["POSITION"])
    nor = accessor(doc, blob, at["NORMAL"])
    col = accessor(doc, blob, at["COLOR_0"]) if "COLOR_0" in at else np.ones((len(pos), 4), np.float32)
    uv = accessor(doc, blob, at["TEXCOORD_0"]) if "TEXCOORD_0" in at else np.zeros((len(pos), 2), np.float32)
    tri = accessor(doc, blob, prim["indices"]).ravel().astype(np.int64).reshape(-1, 3)

    if col.shape[1] == 3:
        col = np.concatenate([col, np.ones((len(col), 1), np.float32)], 1)

    return doc, prim, pos, nor, col, uv, tri


def closest(p, a, b, c):
    ab = b - a
    ac = c - a
    ap = p - a
    d1 = (ab * ap).sum(-1)
    d2 = (ac * ap).sum(-1)
    bp = p - b
    d3 = (ab * bp).sum(-1)
    d4 = (ac * bp).sum(-1)
    cp = p - c
    d5 = (ab * cp).sum(-1)
    d6 = (ac * cp).sum(-1)
    va = d3 * d6 - d5 * d4
    vb = d5 * d2 - d1 * d6
    vc = d1 * d4 - d3 * d2
    den = np.maximum(va + vb + vc, 1e-12)
    v = np.clip(vb / den, 0, 1)
    w = np.clip(vc / den, 0, 1)
    s = np.maximum(v + w, 1)
    q = a + ab * (v / s)[..., None] + ac * (w / s)[..., None]

    return np.linalg.norm(p - q, axis=-1)


def bary(p, a, b, c):
    v0 = b - a
    v1 = c - a
    v2 = p - a
    d00 = (v0 * v0).sum(-1)
    d01 = (v0 * v1).sum(-1)
    d11 = (v1 * v1).sum(-1)
    d20 = (v2 * v0).sum(-1)
    d21 = (v2 * v1).sum(-1)
    den = np.where(np.abs(d00 * d11 - d01 * d01) < 1e-14, 1e-14, d00 * d11 - d01 * d01)
    v = (d11 * d20 - d01 * d21) / den
    w = (d00 * d21 - d01 * d20) / den

    return np.stack([1 - v - w, v, w], -1)


def pad(b, fill=b"\0"):
    return b + fill * ((4 - len(b) % 4) % 4)


def write(path, doc, prim, p, nn, uv, c):
    c16 = np.round(np.clip(c, 0, 1) * 65535).astype(np.uint16)
    key = np.concatenate([p.view(np.uint32), nn.view(np.uint32), uv.view(np.uint32), c16.astype(np.uint32)], 1)
    _, first, remap = np.unique(key, axis=0, return_index=True, return_inverse=True)
    p, nn, uv, c16 = p[first], nn[first], uv[first], c16[first]
    count = len(p)
    big = count > 65535
    order = remap.ravel().astype(np.uint32 if big else np.uint16)
    chunks = [p.tobytes(), nn.tobytes(), uv.tobytes(), c16.tobytes(), order.tobytes()]
    views = []
    out = b""

    for ch in chunks:
        views.append({"buffer": 0, "byteOffset": len(out), "byteLength": len(ch), "target": 34962})
        out += pad(ch)

    views[4]["target"] = 34963
    doc["bufferViews"] = views
    doc["accessors"] = [
        {"bufferView": 0, "componentType": 5126, "count": count, "type": "VEC3", "min": p.min(0).tolist(), "max": p.max(0).tolist()},
        {"bufferView": 1, "componentType": 5126, "count": count, "type": "VEC3"},
        {"bufferView": 2, "componentType": 5126, "count": count, "type": "VEC2"},
        {"bufferView": 3, "componentType": 5123, "normalized": True, "count": count, "type": "VEC4"},
        {"bufferView": 4, "componentType": 5125 if big else 5123, "count": len(order), "type": "SCALAR"},
    ]
    prim["attributes"] = {"POSITION": 0, "NORMAL": 1, "TEXCOORD_0": 2, "COLOR_0": 3}
    prim["indices"] = 4
    doc["buffers"] = [{"byteLength": len(out)}]
    text = pad(json.dumps(doc, separators=(",", ":")).encode(), b" ")
    body = struct.pack("<II", len(text), 0x4E4F534A) + text + struct.pack("<II", len(out), 0x004E4942) + out
    open(path, "wb").write(struct.pack("<III", 0x46546C67, 2, 12 + len(body)) + body)


def transfer(src, dst):
    _, _, sp, _, sc, suv, st = mesh(src)
    doc, prim, dp, dn, _, _, dt = mesh(dst)
    a, b, c = sp[st[:, 0]], sp[st[:, 1]], sp[st[:, 2]]
    sn = np.cross(b - a, c - a)
    sn /= np.maximum(np.linalg.norm(sn, axis=1, keepdims=True), 1e-12)
    corners = dp[dt]
    cen = corners.mean(1)
    fn = np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0])
    fn /= np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-12)
    pick = np.zeros(len(dt), np.int64)

    for i in range(0, len(dt), 64):
        q = cen[i:i + 64, None, :]
        dist = closest(q, a[None], b[None], c[None])
        agree = (fn[i:i + 64, None, :] * sn[None]).sum(-1)
        score = dist + np.where(agree > 0.7, 0.0, 0.5 + (1 - agree))
        pick[i:i + 64] = np.argmin(score, 1)

    ta, tb, tc = a[pick], b[pick], c[pick]
    w = bary(corners, ta[:, None], tb[:, None], tc[:, None])
    suvt = suv[st[pick]]
    sct = sc[st[pick]]
    uv = (w[..., None] * suvt[:, None, :, :]).sum(2)
    rgb = (np.clip(w, 0, 1) / np.maximum(np.clip(w, 0, 1).sum(-1, keepdims=True), 1e-6))[..., None] * sct[:, None, :, :3]
    rgb = rgb.sum(2)
    alpha = np.repeat(sct[:, 0, 3:4], 3, 1)[..., None]
    col = np.concatenate([rgb, alpha], -1)
    n = len(dt) * 3
    write(dst, doc, prim, corners.reshape(n, 3).astype(np.float32), dn[dt].reshape(n, 3).astype(np.float32), uv.reshape(n, 2).astype(np.float32), col.reshape(n, 4))

    return len(dt)


def main():
    names = sys.argv[1:] or BUILDINGS

    for name in names:
        src = os.path.join(ROOT, name + ".glb")

        for suffix in (".lod.glb", ".lod1.glb", ".lod2.glb"):
            dst = os.path.join(ROOT, name + suffix)

            if os.path.exists(src) and os.path.exists(dst):
                print("LODLAYERS", name + suffix, transfer(src, dst))


if __name__ == "__main__":
    main()
