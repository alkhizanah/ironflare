import ctypes
import json
import os
import struct
import sys
from multiprocessing import Pool

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np

import grit
import landmark
import meshkit
import pieces
import towers

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.environ.get("OUT", os.path.normpath(os.path.join(HERE, "../../../../src/client/assets/props/neon")))
WORK = os.path.expanduser(os.environ.get("WORK", "~/ssd/tmp/neon/kit"))
AO = ctypes.CDLL(f"{WORK}/libao.so").ao
F = ctypes.POINTER(ctypes.c_float)
UP = {"sky": -1e9, "wall": -1e9, "sign": -1e9, "skyline": 0.0, "landmark": -1e9, "bigsign": -1e9, "pod": -1e9, "tower": 0.0}


def shade(p, n, t, group, big):
    return shade2(p, n, p, t, group, big)


def shade2(p, n, body, t, group, big):
    q, m, v = (np.ascontiguousarray(a, np.float32) for a in (p, n, body))
    i = np.ascontiguousarray(t, np.int32)
    out = np.zeros(len(q), np.float32)
    ptr = lambda a: a.ctypes.data_as(ctypes.c_void_p)
    AO.argtypes = [ctypes.c_void_p] * 2 + [ctypes.c_int] + [ctypes.c_void_p] * 2 + [ctypes.c_int, ctypes.c_float, ctypes.c_float, ctypes.c_int, ctypes.c_void_p]
    AO(ptr(q), ptr(m), len(q), ptr(v), ptr(i), len(i), ctypes.c_float(big), ctypes.c_float(UP.get(group, 0.0)), 40, ptr(out))

    return out


def glb(path, p, n, uv, c, layer, t):
    key = np.concatenate([p.round(4), n.round(3), uv.round(5), c.round(4), layer[:, None]], 1)
    _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    t = inv.ravel()[t]
    t = t[(t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 0] != t[:, 2])]
    p, n, uv, c, layer = (a[first] for a in (p, n, uv, c, layer))
    t = t[np.linalg.norm(np.cross(p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]]), axis=1) > 2e-8]
    used, inv = np.unique(t, return_inverse=True)
    t = inv.reshape(-1, 3)
    p, n, uv, c, layer = (a[used] for a in (p, n, uv, c, layer))
    col = np.concatenate([np.clip(c * 255 + 0.5, 0, 255), layer[:, None]], 1).astype(np.uint8)
    wide = len(p) > 65535
    parts = [(p.astype(np.float32), 5126, "VEC3", 34962, False), (n.astype(np.float32), 5126, "VEC3", 34962, False), (uv.astype(np.float32), 5126, "VEC2", 34962, False), (col, 5121, "VEC4", 34962, True), (t.ravel().astype(np.uint32 if wide else np.uint16), 5125 if wide else 5123, "SCALAR", 34963, False)]
    blob, views, accs = bytearray(), [], []

    for a, kind, shape, target, norm in parts:
        while len(blob) % 4:
            blob.append(0)

        raw = a.tobytes()
        views.append(dict(buffer=0, byteOffset=len(blob), byteLength=len(raw), target=target))
        blob += raw
        e = dict(bufferView=len(views) - 1, componentType=kind, count=len(a), type=shape)
        e |= dict(normalized=True) if norm else {}
        e |= dict(min=a.min(0).tolist(), max=a.max(0).tolist()) if len(accs) == 0 else {}
        accs.append(e)

    while len(blob) % 4:
        blob.append(0)

    doc = dict(asset=dict(version="2.0"), scene=0, scenes=[dict(nodes=[0])], nodes=[dict(mesh=0)], meshes=[dict(primitives=[dict(attributes=dict(POSITION=0, NORMAL=1, TEXCOORD_0=2, COLOR_0=3), indices=4)])], accessors=accs, bufferViews=views, buffers=[dict(byteLength=len(blob))])
    head = json.dumps(doc, separators=(",", ":")).encode()
    head += b" " * (-len(head) % 4)
    open(path, "wb").write(struct.pack("<III", 0x46546C67, 2, 28 + len(head) + len(blob)) + struct.pack("<II", len(head), 0x4E4F534A) + head + struct.pack("<II", len(blob), 0x004E4942) + bytes(blob))

    return len(t)


def make(name):
    spec = pieces.PIECES[name]
    row = dict(name=name, group=spec["group"], note=spec["note"], bytes=0)

    for suffix, q in ((".hd", 3), ("", 2), (".far", 0)):
        path = f"{OUT}/{name}{suffix}.glb"

        if suffix == ".far" and not spec["far"]:
            if os.path.exists(path):
                os.remove(path)

            continue

        m = meshkit.Mesh(q)
        spec["make"](m)
        p, n, uv, c, layer, t = m.arrays()

        if q:
            size = np.ptp(p, 0).max()
            big = min(1.6, max(0.35, size * 0.22))
            vis = shade(p, n, t, spec["group"], big)
            mid = np.zeros_like(p)
            hit = np.zeros(len(p))
            np.add.at(mid, t.ravel(), np.repeat(p[t].mean(1), 3, 0))
            np.add.at(hit, t.ravel(), 1)
            mid = mid / np.maximum(hit, 1)[:, None] - p
            far = np.maximum(np.linalg.norm(mid, axis=1), 1e-6)

            for step in (0.12, 0.25, 0.45):
                low = vis < 0.25

                if low.any():
                    again = shade2(p[low] + mid[low] * np.minimum(0.6, step / far[low])[:, None], n[low], p, t, spec["group"], big)
                    vis[low] = np.maximum(vis[low], again * 0.8)

            glow = (layer == 25) | (layer == 22) | (layer == 23) | (layer == 27) | (layer == 20) | (layer == 28) | (layer == 24) | (layer == 30)
            k = 0.30 + 0.70 * np.clip(vis * 1.12, 0, 1) ** 1.15
            c = c * np.where(glow, 0.85 + 0.15 * k, k)[:, None]
        else:
            c = c * 0.9

        row["hd" if q == 3 else "far" if q == 0 else "phone"] = glb(path, p, n, uv, c, layer, t)
        row["bytes"] += os.path.getsize(path)

        if q == 2:
            row |= dict(lo=p.min(0).round(2).tolist(), hi=p.max(0).round(2).tolist(), solids=m.solids, lights=m.lights)

    return row


if __name__ == "__main__":
    want = [n for n in pieces.PIECES if not sys.argv[1:] or any(n.startswith(a) for a in sys.argv[1:])]
    path = f"{WORK}/kit.json"
    old = {r["name"]: r for r in json.load(open(path))} if os.path.exists(path) else {}

    with Pool(2) as pool:
        for row in pool.imap(make, want):
            old[row["name"]] = row
            print(f"{row['name']:26} hd {row['hd']:5} phone {row['phone']:5} far {row.get('far', 0):4}  {row['bytes'] // 1024} KB", flush=True)

    json.dump([old[n] for n in pieces.PIECES if n in old], open(path, "w"), indent=0)
