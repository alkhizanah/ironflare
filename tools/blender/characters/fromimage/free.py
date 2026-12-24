import sys

import numpy as np
import trimesh
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import breadth_first_order, connected_components, maximum_flow


WIDE = 0.1
CORE = 0.06


def segment(P, a, b):
    t = np.clip(((P - a) @ (b - a)) / max((b - a) @ (b - a), 1e-9), 0, 1)

    return np.linalg.norm(P - a - t[:, None] * (b - a), axis=1)


def loops(I):
    e = np.concatenate((I[:, :2], I[:, 1:], I[:, [2, 0]]))
    key = {(a, b) for a, b in e.tolist()}
    edge = {b: a for a, b in key if (b, a) not in key}
    out = []

    while edge:
        start, at = next(iter(edge.items()))
        loop = [start]
        del edge[start]

        while at != start and at in edge:
            loop.append(at)
            at = edge.pop(at)

        if at == start and len(loop) > 2:
            out.append(loop)

    return out


def close(P, I):
    points, faces = [P], [I]
    n = len(P)

    for loop in loops(I):
        points.append(P[loop].mean(0, keepdims=True))
        k = len(loop)
        faces.append(np.array([(loop[i], loop[(i + 1) % k], n) for i in range(k)]))
        n += 1

    return np.concatenate(points), np.concatenate(faces)


def main():
    shape, fitted = sys.argv[1:3]
    s = dict(np.load(shape))
    f = np.load(fitted)
    ends = {str(n): e for n, e in zip(f["bones"], f["ends"])}
    P, I = s["P"], s["I"]
    B = np.stack((P[:, 0], -P[:, 2], P[:, 1]), 1).astype(np.float64)
    ref = f["P"]
    k = np.ptp(ref[:, 2]) / np.ptp(B[:, 2])
    B = B * k
    B += (ref.min(0) + ref.max(0) - B.min(0) - B.max(0)) / 2
    drop = np.zeros(len(I), bool)
    label = np.zeros(len(P), np.int8)

    for tag, sign in ((".L", 1), (".R", -1)):
        shoulder, elbow = ends["DEF-upper_arm" + tag]
        wrist = ends["DEF-forearm" + tag][1]
        tip = wrist + (wrist - elbow) / np.linalg.norm(wrist - elbow) * 0.14
        hip, knee = ends["DEF-thigh" + tag]
        ankle = ends["DEF-shin" + tag][1]
        low = np.flatnonzero((B[:, 2] < shoulder[2] - 0.19) & (B[:, 0] * sign > -0.02))
        local = np.full(len(P), -1)
        local[low] = np.arange(len(low))
        arm = np.minimum(segment(B[low], elbow, wrist) - CORE, segment(B[low], wrist, tip) - 0.045)
        body = np.minimum(np.minimum(segment(B[low], hip, knee) - 0.09, segment(B[low], knee, ankle) - 0.09), np.abs(B[low, 0]) - 0.13)
        body = np.minimum(body, np.where(B[low, 2] < elbow[2] - 0.02, WIDE - np.minimum(segment(B[low], elbow, wrist), segment(B[low], wrist, tip)), 1))
        E = np.unique(np.sort(np.concatenate((I[:, :2], I[:, 1:], I[:, [2, 0]])), 1), axis=0)
        E = local[E]
        E = E[(E >= 0).all(1)]
        n = len(low)
        _, piece = connected_components(coo_matrix((np.ones(len(E)), (E[:, 0], E[:, 1])), (n, n)), directed=False)

        if piece[segment(B[low], wrist, wrist).argmin()] != piece[np.linalg.norm(B[low] - (0, B[low, 1].min(), 1.0), axis=1).argmin()]:
            print(tag, "already free")
            continue

        cost = np.maximum((np.linalg.norm(B[low][E[:, 0]] - B[low][E[:, 1]], axis=1) * 1e5).astype(np.int32), 1)
        n = len(low)
        a = np.flatnonzero((arm < 0) & (arm < body))
        b = np.flatnonzero((body < 0) & (body < arm))
        big = np.int32(10**8)
        r = np.r_[E[:, 0], E[:, 1], np.full(len(a), n), b]
        c = np.r_[E[:, 1], E[:, 0], a, np.full(len(b), n + 1)]
        g = coo_matrix((np.r_[cost, cost, np.full(len(a) + len(b), big)].astype(np.int32), (r, c)), (n + 2, n + 2)).tocsr()
        flow = maximum_flow(g, n, n + 1)
        left = g - flow.flow
        left.data = np.maximum(left.data, 0)
        left.eliminate_zeros()
        side = np.zeros(n + 2, bool)
        side[breadth_first_order(left, n, return_predecessors=False)] = True
        mine = np.zeros(len(P), bool)
        mine[low] = side[:n]
        known = local[I] >= 0
        mixed = known.all(1) & (mine[I].sum(1) % 3 != 0)
        drop |= mixed
        label[mine] = sign
        print(tag, "arm bottom", round(float(B[mine, 2].min()), 2), "top", round(float(B[mine, 2].max()), 2), "side", np.round([np.abs(B[mine, 0]).min(), np.abs(B[mine, 0]).max()], 2), "joined over", round(flow.flow_value / 1e5, 3), "m, faces cut", int(mixed.sum()))

    I = I[~drop]
    before = len(loops(I))
    P2, I2 = close(P.astype(np.float64), I)
    m = trimesh.Trimesh(P2, I2, process=False)
    used = np.unique(I2)
    _, part = connected_components(coo_matrix((np.ones(len(I2) * 2), (np.r_[I2[:, 0], I2[:, 1]], np.r_[I2[:, 1], I2[:, 2]])), (len(P2), len(P2))), directed=False)
    sizes = np.bincount(part[I2[:, 0]])
    keep = sizes[part[I2[:, 0]]] > 3000
    m = trimesh.Trimesh(P2, I2[keep], process=False)
    m.remove_unreferenced_vertices()
    print("holes closed", before, "pieces kept", int((sizes > 3000).sum()), "faces", len(m.faces))
    m.export(sys.argv[3])


main()
