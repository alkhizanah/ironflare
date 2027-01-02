import json
import struct
import sys
from pathlib import Path

import numpy as np

import os

os.environ.setdefault("SLIDE", "0.5")

import budget
import lodchain as L

STABLE = {"japan/cherry": 3042, "japan/maple": 2668, "japan/olive": 594, "japan/potted": 470, "japan/tree": 2778}


def parts(doc, blob):
    return [(i, *budget.lean.part(doc, blob, prim)) for i, prim in enumerate(p for m in doc["meshes"] for p in m["primitives"])]


def groups(pos, idx):
    tri = idx.reshape(-1, 3).astype(np.int64)
    weld = np.unique(np.round(pos, 4), axis=0, return_inverse=True)[1].ravel()

    return tri, budget.pieces(weld[tri], weld.max() + 1)[weld[tri[:, 0]]]


def lost(pos, idx, cut):
    if len(idx) == 0:
        return np.zeros(0, bool)

    tri = idx.reshape(-1, 3).astype(np.int64)
    weld = np.unique(np.round(pos, 4), axis=0, return_inverse=True)[1].ravel()
    name = np.full(weld.max() + 1, -1)
    label = budget.pieces(weld[tri], weld.max() + 1)[weld[tri[:, 0]]]
    name[weld[tri]] = label[:, None]

    def size(t):
        t = t.reshape(-1, 3).astype(np.int64)
        area = np.linalg.norm(np.cross(pos[t[:, 1]] - pos[t[:, 0]], pos[t[:, 2]] - pos[t[:, 0]]), axis=1)

        return np.bincount(name[weld[t[:, 0]]], area, minlength=label.max() + 1)

    return (size(cut) < size(idx) * 0.45)[label]


def trim(path, limit):
    doc, blob = L.read(path)
    found = parts(doc, blob)
    total = sum(len(f[4]) // 3 for f in found)

    if total <= limit:
        return None

    kept = {f[0]: f[4] for f in found}
    sizes = {}

    for i, pos, nrm, uv, idx in found:
        tri, label = groups(pos, idx)
        sizes[i] = len(tri) / max(len(np.unique(label)), 1)

    wood = max(sizes, key=sizes.get)
    _, pos, nrm, uv, idx = next(f for f in found if f[0] == wood)
    room = limit - (total - len(idx) // 3)
    extent = float(np.ptp(pos, 0).max())
    error = 0.0

    if sizes[wood] > 12 and room > 0:
        low, high, best = 0.0, extent * 0.02, None

        for _ in range(14):
            mid = (low + high) / 2
            cut, got = budget.lean.reduce(pos, nrm, uv, idx, mid)

            if len(cut) // 3 <= room:
                best, error, high = cut, got, mid
            else:
                low = mid

        if best is not None:
            kept[wood] = best

    if sum(len(k) // 3 for k in kept.values()) > limit:
        ready = budget.prepare(budget.load(path)[2])[0]
        saved = [np.zeros(0, np.uint32)] * len(ready)

        for _ in range(3):
            fixed = sum(len(k) for k in saved)
            low, high = 0.0, extent * 0.03

            for _ in range(14):
                mid = (low + high) / 2

                if sum(len(budget.shrink(p, mid, False)[0]) for p in ready) + fixed <= limit * 3:
                    high = mid
                else:
                    low = mid

            tried = [budget.shrink(p, high, False) for p in ready]
            fresh = [lost(p[0], p[3], k) for p, (k, _) in zip(ready, tried)]

            if not any(f.any() for f in fresh):
                break

            saved = [np.concatenate([k, p[3].reshape(-1, 3)[f].ravel()]).astype(np.uint32) for k, p, f in zip(saved, ready, fresh)]
            ready = [(*p[:3], np.ascontiguousarray(p[3].reshape(-1, 3)[~f].ravel(), np.uint32), p[4]) for p, f in zip(ready, fresh)]

        kept = {i: np.concatenate([k, own]) for i, ((k, _), own) in enumerate(zip(tried, saved))}
        error = max(e for _, e in tried)

    count = sum(len(k) // 3 for k in kept.values())
    dropped = 0
    moved = {}

    if count > limit:
        cards = max((i for i in kept if i != wood or len(kept) == 1), key=lambda i: len(kept[i]))
        _, pos, *_ = next(f for f in found if f[0] == cards)
        tri, label = groups(pos, kept[cards])
        names, each = np.unique(label, return_counts=True)
        area = np.linalg.norm(np.cross(pos[tri[:, 1]] - pos[tri[:, 0]], pos[tri[:, 2]] - pos[tri[:, 0]]), axis=1)
        share = np.bincount(label, area)[names] / area.sum()
        small = share <= max(0.02, np.median(share) * 1.5)
        names, each = names[small], each[small]
        order = np.argsort((np.arange(len(names)) * 0.6180339887) % 1)
        gone = []

        for k in order:
            if count <= limit:
                break

            gone.append(names[k])
            count -= each[k]

        dropped = len(gone) / len(names)
        stay = ~np.isin(label, gone)
        grow = min((area.sum() / max(area[stay].sum(), 1e-9)) ** 0.5, 1.45)
        kept[cards] = tri[stay].ravel().astype(np.uint32)
        fresh = pos.copy()
        owner = np.full(len(pos), -1)
        owner[tri[stay]] = label[stay][:, None]
        used = owner >= 0
        each = np.bincount(owner[used], minlength=label.max() + 1)
        centre = np.stack([np.bincount(owner[used], pos[used, k], minlength=label.max() + 1) for k in range(3)], 1) / np.maximum(each, 1)[:, None]
        fresh[used] = centre[owner[used]] + (pos[used] - centre[owner[used]]) * grow
        low, high = pos.min(0), pos.max(0)
        moved[cards] = np.clip(fresh, low - (high - low) * 0.02, high + (high - low) * 0.02)
        moved[cards][:, 1] = np.maximum(moved[cards][:, 1], low[1])

    write(path, doc, kept, moved)

    return total, count, error, dropped


def write(path, doc, kept, moved):
    raw = bytearray(path.read_bytes())
    size = struct.unpack("<I", raw[12:16])[0]
    body = raw[20 + size + 8:]
    prims = [p for m in doc["meshes"] for p in m["primitives"]]

    for i, idx in kept.items():
        a = doc["accessors"][prims[i]["indices"]]
        view = doc["bufferViews"][a["bufferView"]]
        kind = np.dtype(L.TYPES[a["componentType"]])
        at = view.get("byteOffset", 0) + a.get("byteOffset", 0)
        data = np.asarray(idx).astype(kind).tobytes()
        body[at:at + a["count"] * kind.itemsize] = data.ljust(a["count"] * kind.itemsize, b"\0")
        a["count"] = len(idx)

    for i, points in moved.items():
        a = doc["accessors"][prims[i]["attributes"]["POSITION"]]
        view = doc["bufferViews"][a["bufferView"]]
        assert a["componentType"] == 5126
        stride = view.get("byteStride", 12)
        at = view.get("byteOffset", 0) + a.get("byteOffset", 0)
        data = points.astype(np.float32)

        for k, row in enumerate(data):
            body[at + k * stride:at + k * stride + 12] = row.tobytes()

        a["min"], a["max"] = data.min(0).tolist(), data.max(0).tolist()

    head = json.dumps(doc, separators=(",", ":")).encode()
    head += b" " * (-len(head) % 4)
    path.write_bytes(
        struct.pack("<4sII", b"glTF", 2, 12 + 8 + len(head) + 8 + len(body))
        + struct.pack("<I4s", len(head), b"JSON") + head
        + struct.pack("<I4s", len(body), b"BIN\0") + bytes(body)
    )


def main():
    table = {**budget.limits(), **STABLE}

    for name in sys.argv[1:]:
        for share, kind in ((2, "hd"), (1, "ph")):
            path = budget.PROPS / f"{name}.{kind}.glb"
            limit = int(max(table[name] * share, 600))
            done = trim(path, limit) if path.exists() else None

            if done:
                print(f"{name}.{kind} {done[0]} -> {done[1]} limit {limit} surface {done[2] * 1000:.1f} mm leaves dropped {done[3] * 100:.0f}%")


if __name__ == "__main__":
    main()
