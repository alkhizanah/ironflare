import json

import numpy as np

import msimp


def original(folder):
    data = json.loads((folder / "scene.gltf").read_text())
    blob = (folder / "scene.bin").read_bytes()

    def read(index):
        a = data["accessors"][index]
        v = data["bufferViews"][a["bufferView"]]
        width = {"SCALAR": 1, "VEC2": 2, "VEC3": 3}[a["type"]]
        dtype = np.dtype({5123: "<u2", 5125: "<u4", 5126: "<f4"}[a["componentType"]])
        return np.ndarray((a["count"], width), dtype, buffer=blob,
                          offset=v.get("byteOffset", 0) + a.get("byteOffset", 0),
                          strides=(v.get("byteStride", dtype.itemsize * width), dtype.itemsize))

    def visit(index, parent):
        node = data["nodes"][index]
        world = parent @ np.array(node.get("matrix", np.eye(4))).reshape(4, 4).T
        if "mesh" in node:
            mesh = data["meshes"][node["mesh"]]
            prim, = mesh["primitives"]
            if data["materials"][prim["material"]]["name"] == "Material.001":
                attr = prim["attributes"]
                basis = np.array([[0, 0, -1], [0, 1, 0], [1, 0, 0]]) @ world[:3, :3]
                origin = np.array([-world[2, 3], world[1, 3] + 1.401, world[0, 3] - 2.363])
                pos = ((read(attr["POSITION"]) @ basis.T + origin) * (7.5 / 9.578)).astype("f")
                normal = read(attr["NORMAL"]) @ np.linalg.inv(basis)
                normal = (normal / np.linalg.norm(normal, axis=1, keepdims=True)).astype("f")
                uv = read(attr["TEXCOORD_0"])
                faces = read(prim["indices"]).reshape(-1, 3).astype(np.uint32)
                if np.linalg.det(basis) < 0:
                    faces = faces[:, ::-1].copy()
                yield node["mesh"], (pos, normal, uv, faces)
        for child in node.get("children", []):
            yield from visit(child, world)

    return dict(visit(0, np.eye(4)))


def reduce(part, target, lock=None, weight=(0.08, 0.15), prune=False, permissive=True):
    pos, normal, uv, faces = part
    if target >= len(faces):
        return faces
    attrs = np.ascontiguousarray(np.hstack([normal * weight[0], uv * weight[1]]), dtype="f")
    points = np.ascontiguousarray(np.round(pos, 5), dtype="f")
    options = msimp.ERROR_ABSOLUTE
    if permissive:
        options |= msimp.PERMISSIVE
    if prune:
        options |= msimp.PRUNE
    reduced, _ = msimp.simplify(points, attrs, np.ones(5, dtype="f"), faces.ravel(),
                                3 * target, 1.5, lock, options)
    return reduced.reshape(-1, 3)


def preserve_charts(part, faces):
    pos, normal, uv, original = part
    result = np.column_stack((pos, normal, uv))[faces]
    p = result[:, :, :3]
    t = result[:, :, 6:]
    size = np.linalg.norm(p - np.roll(p, 1, axis=1), axis=2)
    span = np.linalg.norm(t - np.roll(t, 1, axis=1), axis=2)
    broken = np.any(span > size * 0.19, axis=1)
    if not np.any(broken):
        return result

    def surface(triangles):
        a, b, c = triangles.transpose(1, 0, 2)
        n = np.cross(b - a, c - a)
        return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)

    old = pos[original]
    new = p[broken]
    distance = np.linalg.norm(new.mean(1)[:, None] - old.mean(1), axis=2)
    best = np.argmin(distance - 0.07 * (surface(new) @ surface(old).T), axis=1)
    a, b, c = old[best].transpose(1, 0, 2)
    basis = np.stack((b - a, c - a), axis=1)
    bary = (new - a[:, None]) @ np.linalg.pinv(basis)
    weights = np.maximum(0, np.concatenate([1 - bary.sum(2, keepdims=True), bary], axis=2))
    t[broken] = (weights / weights.sum(2, keepdims=True)) @ uv[original[best]]
    return result


def geometry(folder, lod):
    parts = original(folder)
    wheel = parts[17]
    pos = wheel[0]
    center = (pos.min(0) + pos.max(0)) / 2
    radius = np.linalg.norm(pos[:, 1:] - center[1:], axis=1)
    rim = radius > 0.288
    lock = (rim & ((pos[:, 0] > 1.77) | (pos[:, 0] < 1.20))).astype("u1")
    if lod == 1:
        lock |= ((pos[:, 0] > 1.70) & (radius < 0.12)).astype("u1")
    road = reduce(wheel, (606, 272, 64)[lod], lock, weight=(0.12, 1.2), permissive=lod == 2)
    upper = reduce(wheel, (100, 30, 0)[lod], prune=lod == 2)
    track = parts[19]
    link = tuple(a[:180] for a in track[:3]) + (track[3][:112],)
    assert all(np.array_equal(f, link[3] + 180 * i) for i, f in enumerate(track[3].reshape(65, 112, 3)))
    edge = link[0][:, 0]
    corners = ((edge < edge.min() + 1e-4) | (edge > edge.max() - 1e-4)).astype("u1")
    tread = reduce(link, (106, 40, 12)[lod], corners, weight=(1, 1) if lod == 2 else (0.12, 0.08))
    hidden = reduce(link, (24, 4, 0)[lod], weight=(0.12, 0.08), prune=lod == 2)
    panels = (tread, hidden)
    maps = [preserve_charts(link, f)[:, :, 6:] for f in panels]
    run = [int((6 if lod == 1 else 5) <= i <= 30) for i in range(65)]
    belt = np.vstack([panels[k] + 180 * i for i, k in enumerate(run)])
    belt_uv = np.vstack([maps[k] for k in run])
    body = {
        0: (940, 340), 15: (260, 150), 16: (72, 72), 18: (1220, 0), 20: (50, 16),
        21: (428, 186), 22: (60, 22), 23: (160, 46), 24: (48, 18), 25: (20, 20),
        26: (108, 16), 27: (94, 18), 28: (180, 50),
    }
    result = []
    for index, part in parts.items():
        pos, normal, uv, faces = part
        if index in (19, 39):
            assert np.array_equal(faces if index == 19 else faces[:, ::-1], track[3])
            block = np.column_stack((pos, normal, uv))[belt]
            block[:, :, 6:] = belt_uv
            result.append(block if index == 19 else block[:, ::-1])
            continue
        elif index not in body:
            mirrored = pos[:, 0].mean() < 0
            assert np.array_equal(faces[:, ::-1] if mirrored else faces, wheel[3])
            faces = upper if index in (32, 33, 34, 43, 44, 45) else road
            if mirrored:
                faces = faces[:, ::-1]
        elif index == 18 and lod == 2:
            a, b, c = pos[faces].transpose(1, 0, 2)
            facing = np.cross(b - a, c - a)[:, 0] * a[:, 0]
            faces = faces[facing > 1e-6]
        elif lod:
            faces = reduce(part, body[index][lod - 1], weight=(0.12, 1.4), prune=True)
        if len(faces):
            result.append(preserve_charts(part, faces))
    corners = np.vstack(result)
    a, b, c = corners[:, :, :3].transpose(1, 0, 2)
    area = np.cross(b - a, c - a)
    length = np.linalg.norm(area, axis=1)
    keep = length > 1e-9
    corners = corners[keep]
    face_normal = area[keep] / length[keep, None]
    n = corners[:, :, 3:6]
    replace = np.sum(n * face_normal[:, None, :], axis=2) < 0.05
    n[replace] = face_normal[np.where(replace)[0]]
    vertices, first, index = np.unique(corners.reshape(-1, 8), axis=0, return_index=True, return_inverse=True)
    order = np.argsort(first)
    remap = np.empty(len(order), np.uint32)
    remap[order] = np.arange(len(order))
    return vertices[order], remap[index].reshape(-1, 3)


def rebuild(obj, folder, lod):
    vertices, faces = geometry(folder, lod)
    points = vertices[:, [0, 2, 1]].copy()
    normal = vertices[:, [3, 5, 4]].copy()
    points[:, 1] *= -1
    normal[:, 1] *= -1
    uv = vertices[:, 6:8].copy()
    uv[:, 1] = 1 - uv[:, 1]
    return msimp.rebuild(obj, points, normal, np.zeros(len(vertices), np.int32), [uv], ["UVMap"], faces)
