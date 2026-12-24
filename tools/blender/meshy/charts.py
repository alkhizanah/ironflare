import heapq

import bmesh
import bpy
import numpy as np


def grow(faces, seeds, cones, limit):
    owner = np.full(len(faces["area"]), -1)
    heap = []

    for k, s in enumerate(seeds):
        heapq.heappush(heap, (0.0, int(s), k))

    while heap:
        cost, f, k = heapq.heappop(heap)

        if owner[f] >= 0:
            continue

        owner[f] = k

        for g, length in faces["near"][f]:
            if owner[g] >= 0:
                continue

            facing = float(faces["normal"][g] @ cones[k])

            if facing < limit:
                continue

            step = np.linalg.norm(faces["centre"][g] - faces["centre"][f])
            heapq.heappush(heap, (cost + step * (0.15 + 4 * (1 - facing) ** 1.5), g, k))

    return owner


def split(ob, count):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.faces.ensure_lookup_table()
    faces = {
        "area": np.array([f.calc_area() for f in bm.faces]),
        "normal": np.array([f.normal[:] for f in bm.faces]),
        "centre": np.array([f.calc_center_median()[:] for f in bm.faces]),
        "near": [[(g.index, e.calc_length()) for e in f.edges for g in e.link_faces if g is not f] for f in bm.faces],
    }
    far = np.full(len(bm.faces), 9.0)
    seeds = [int(faces["area"].argmax())]

    while len(seeds) < count:
        s = seeds[-1]
        d = np.linalg.norm(faces["centre"] - faces["centre"][s], axis=1) + 0.35 * (1 - faces["normal"] @ faces["normal"][s])
        far = np.minimum(far, d)
        seeds.append(int((far * np.sqrt(faces["area"])).argmax()))

    cones = faces["normal"][seeds].copy()

    for _ in range(10):
        owner = grow(faces, seeds, cones, 0.0)

        for k in range(len(seeds)):
            mine = np.flatnonzero(owner == k)
            n = (faces["normal"][mine] * faces["area"][mine, None]).sum(0)
            cones[k] = n / max(np.linalg.norm(n), 1e-9)
            c = (faces["centre"][mine] * faces["area"][mine, None]).sum(0) / faces["area"][mine].sum()
            seeds[k] = int(mine[(np.linalg.norm(faces["centre"][mine] - c, axis=1) + 0.2 * (1 - faces["normal"][mine] @ cones[k])).argmin()])

    owner = grow(faces, seeds, cones, 0.0)

    while (owner < 0).any():
        left = np.flatnonzero(owner < 0)
        s = int(left[faces["area"][left].argmax()])
        k = owner.max() + 1
        stack = [s]
        owner[s] = k

        while stack:
            f = stack.pop()

            for g, _ in faces["near"][f]:
                if owner[g] < 0 and faces["normal"][g] @ faces["normal"][s] > 0.1:
                    owner[g] = k
                    stack.append(g)

    changed = True

    while changed:
        changed = False
        ids, sizes = np.unique(owner, return_counts=True)

        for k in ids[np.argsort(sizes)]:
            mine = np.flatnonzero(owner == k)

            if len(mine) >= 12:
                break

            touch = {}

            for f in mine:
                for g, length in faces["near"][f]:
                    if owner[g] != k:
                        touch[owner[g]] = touch.get(owner[g], 0) + length

            if touch:
                owner[mine] = max(touch, key=touch.get)
                changed = True
                break

    for e in bm.edges:
        e.seam = len(e.link_faces) != 2 or owner[e.link_faces[0].index] != owner[e.link_faces[1].index]

    bm.to_mesh(ob.data)
    bm.free()

    return len(np.unique(owner))


def used(ob):
    uv = np.empty(len(ob.data.loops) * 2)
    ob.data.uv_layers.active.data.foreach_get("uv", uv)
    t = uv.reshape(-1, 3, 2)
    a = t[:, 1] - t[:, 0]
    b = t[:, 2] - t[:, 0]
    area = (a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]) / 2

    return float(np.abs(area).sum()), int((area < -1e-9).sum())


def lay(ob, method, margin):
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.unwrap(method=method, fill_holes=False, margin=margin, iterations=60)
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.average_islands_scale()
    bpy.ops.uv.pack_islands(margin=margin, rotate=True, shape_method="CONCAVE")
    bpy.ops.object.mode_set(mode="OBJECT")

    return used(ob)


def unwrap(ob, count, margin):
    best = None

    for wanted in (count, int(count * 1.25), int(count * 1.5)):
        n = split(ob, wanted)

        for method in ("MINIMUM_STRETCH", "ANGLE_BASED"):
            area, flipped = lay(ob, method, margin)
            print("CHARTS", n, method, round(area, 3), "flipped", flipped)
            score = area - 0.002 * flipped

            if best is None or score > best[0]:
                uv = np.empty(len(ob.data.loops) * 2)
                ob.data.uv_layers.active.data.foreach_get("uv", uv)
                best = (score, uv)

        if best[0] > 0.5:
            break

    ob.data.uv_layers.active.data.foreach_set("uv", best[1])
    print("CHARTS picked", round(best[0], 3))
