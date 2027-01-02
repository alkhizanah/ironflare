import ctypes
import json
import os
import struct
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

import budget
import lodchain as L


def vec(a, kind=np.float32):
    return np.ascontiguousarray(a, kind)


def look(pos, value, idx, ask, toward=None, chart=None, wanted=None, reach=0.4):
    lib = budget.helper()
    out = np.zeros((len(ask), 3), np.float32)
    pos, value, idx, ask = vec(pos), vec(value), vec(idx, np.uint32), vec(ask)
    head = (L.ptr(pos, L.F32P), L.ptr(value, L.F32P), L.ptr(idx, L.U32P), len(idx) // 3, L.ptr(ask, L.F32P))

    if wanted is None:
        toward = vec(toward)
        lib.nearest(*head, L.ptr(toward, L.F32P), len(ask), ctypes.c_float(reach), L.ptr(out, L.F32P))
    else:
        chart, wanted = vec(chart, np.int32), vec(wanted, np.int32)
        lib.nearest_in(*head, ctypes.c_void_p(chart.ctypes.data), ctypes.c_void_p(wanted.ctypes.data), len(ask), ctypes.c_float(reach), L.ptr(out, L.F32P))

    return out


def source(doc, blob):
    table = {}

    for m in doc["meshes"]:
        for prim in m["primitives"]:
            if "TEXCOORD_0" not in prim["attributes"]:
                continue

            pos, _, uv, idx = budget.lean.part(doc, blob, prim)
            tri = idx.reshape(-1, 3).astype(np.int64)
            weld = np.unique(np.round(np.hstack([pos, uv * 4]), 4), axis=0, return_inverse=True)[1].ravel()
            chart = budget.pieces(weld[tri], weld.max() + 1)[weld[tri[:, 0]]]
            table.setdefault(prim.get("material"), []).append((pos, uv, idx, chart))

    joined = {}

    for key, rows in table.items():
        at = np.cumsum([0] + [len(r[0]) for r in rows])
        up = np.cumsum([0] + [r[3].max() + 1 for r in rows])
        joined[key] = (np.concatenate([r[0] for r in rows]), np.concatenate([r[1] for r in rows]), np.concatenate([r[2].astype(np.int64) + a for r, a in zip(rows, at)]), np.concatenate([r[3] + u for r, u in zip(rows, up)]))

    return joined


def mend(path, full):
    doc, blob = L.read(path)
    views, accessors, body, meshes = [], list(doc["accessors"]), bytearray(), []
    fixed = area_bad = area_all = 0

    for m in doc["meshes"]:
        prims = []

        for prim in m["primitives"]:
            key = prim.get("material")
            changes = None
            pos, _, uv, idx = budget.lean.part(doc, blob, prim)
            tri = idx.reshape(-1, 3).astype(np.int64)
            flat = idx.astype(np.int64)

            if uv is not None and key in full:
                fpos, fuv, fidx, chart = full[key]
                corner = pos[tri]
                face = np.cross(corner[:, 1] - corner[:, 0], corner[:, 2] - corner[:, 0])
                area = np.linalg.norm(face, axis=1)
                face /= np.maximum(area, 1e-12)[:, None]
                middle = corner.mean(1)
                ask = np.stack([middle, *((corner + middle[:, None]) / 2).transpose(1, 0, 2)], 1).reshape(-1, 3)
                coat = np.column_stack([fuv, np.ones(len(fuv))])
                area_all += area.sum()
                both = np.vstack([np.hstack([fpos, fuv * 4]), np.hstack([pos, uv * 4])])
                weld = np.unique(np.round(both, 4), axis=0, return_inverse=True)[1].ravel()
                known = np.full(weld.max() + 1, -1)
                known[weld[fidx]] = np.repeat(chart, 3)
                homes = known[weld[len(fpos):]][tri]
                mixed = (homes.min(1) >= 0) & (homes.min(1) != homes.max(1)) & (area > 1e-9)
                bad = np.flatnonzero(mixed)

                if len(bad):
                    loose = np.arange(len(fidx))
                    spread = fpos[fidx]
                    way = np.cross(spread[1::3] - spread[::3], spread[2::3] - spread[::3])
                    way = np.repeat(way / np.maximum(np.linalg.norm(way, axis=1), 1e-12)[:, None], 3, axis=0)
                    reach = float(np.ptp(fpos, 0).max()) + 1
                    size = np.sqrt(area[bad])
                    cost = np.stack([
                        np.linalg.norm(look(spread, spread, loose, middle[bad], chart=chart, wanted=homes[bad, k], reach=reach) - middle[bad], axis=1)
                        + size * (1 - (look(spread, way, loose, middle[bad], chart=chart, wanted=homes[bad, k], reach=reach) * face[bad]).sum(1))
                        for k in range(3)
                    ], 1)
                    home = homes[bad, cost.argmin(1)]
                    fresh = look(fpos, coat, fidx, corner[bad].reshape(-1, 3), chart=chart, wanted=np.repeat(home, 3), reach=reach)
                    good = (fresh[:, 2] > 0.5).reshape(-1, 3).all(1)
                    bad, fresh = bad[good], fresh[:, :2].reshape(-1, 3, 2)[good]
                    area_bad += area[bad].sum()
                    fixed += len(bad)

                    if len(bad):
                        slots = (bad[:, None] * 3 + np.arange(3)).ravel()
                        where = flat[slots]
                        value = fresh.reshape(-1, 2)
                        names = np.unique(np.column_stack([where, np.round(value * 4096).astype(np.int64)]), axis=0, return_index=True, return_inverse=True)
                        flat = flat.copy()
                        flat[slots] = len(pos) + names[2].ravel()
                        changes = (where[names[1]], value[names[1]])

            origin, value = changes or (np.zeros(0, np.int64), None)
            at = {name: budget.extend(doc, blob, i, origin, value if name == "TEXCOORD_0" else None, views, accessors, body) for name, i in prim["attributes"].items()}
            prims.append({**prim, "attributes": at})
            kept = np.ascontiguousarray(flat, np.uint32)
            mend.out.append(kept)

        meshes.append({**m, "primitives": prims})

    if fixed:
        budget.lean.save(path, {**doc, "meshes": meshes, "accessors": accessors, "bufferViews": views}, bytes(body), list(mend.out))

    return fixed, area_bad / max(area_all, 1e-12)


def one(path):
    full = source(*L.read(path))
    notes = []

    for k in range(1, 6):
        step = path.with_name(f"{path.name[:-4]}.lod{k}.glb")

        if step.exists():
            mend.out = []
            fixed, share = mend(step, full)
            notes.append(f"{fixed}({share * 100:.1f}%)")

    return f"{path.parent.name}/{path.name[:-7]} " + " ".join(notes)


def main():
    root = Path(os.environ.get("ROOT", budget.PROPS))
    jobs = [p for name in sys.argv[1:] for p in sorted(root.glob(f"{name}.hd.glb" if "/" in name else f"{name}/*.hd.glb"))]

    with ProcessPoolExecutor(int(os.environ.get("JOBS", "6"))) as pool:
        for line in pool.map(one, jobs):
            print(line, flush=True)


if __name__ == "__main__":
    main()
