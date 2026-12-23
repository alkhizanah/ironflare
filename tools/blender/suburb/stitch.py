import argparse
from concurrent.futures import ProcessPoolExecutor
import ctypes
from pathlib import Path
import shutil
import subprocess
import tempfile
import struct
import json

import numpy as np

from clean_walls import Model, pieces

WALL = (2, 4, 8, 10, 32)
REACH = 0.024
STEP = 0.07
SLOT = 0.24
SETBACK = 0.3
LIBRARY = None
LOOSE = {"shop3": ((-2.0, 2.1, 1.25), (1.62, 2.62, 2.25))}


def frames(model):
    corners = model.pos[model.tri].astype(np.float64)
    cross = np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0])
    size = np.linalg.norm(cross, axis=1)

    return corners, cross / np.maximum(size, 1e-14)[:, None], size / 2


def fan(count):
    k = np.arange(count) + 0.5
    lift = 1 - 2 * k / count
    turn = np.pi * (1 + 5**0.5) * k
    flat = np.sqrt(1 - lift * lift)

    return np.stack([flat * np.cos(turn), lift, flat * np.sin(turn)], axis=1)


RAYS = """
#include <math.h>
void rays(int n, const float *o, const float *d, int m, const float *t, unsigned char *hit) {
    for (int i = 0; i < n; i++) {
        const float *p = o + 3 * i, *w = d + 3 * i;
        hit[i] = 0;
        for (int k = 0; k < m; k++) {
            const float *q = t + 12 * k, *e = q + 3, *f = q + 6, *c = q + 9;
            float det = w[0] * c[0] + w[1] * c[1] + w[2] * c[2];
            if (det <= 1e-9f) continue;
            float s0 = q[0] - p[0], s1 = q[1] - p[1], s2 = q[2] - p[2];
            float far = s0 * c[0] + s1 * c[1] + s2 * c[2];
            if (far <= 1e-4f * det) continue;
            float x = s2 * w[1] - s1 * w[2], y = s0 * w[2] - s2 * w[0], z = s1 * w[0] - s0 * w[1];
            float u = -(x * f[0] + y * f[1] + z * f[2]);
            if (u < 0 || u > det) continue;
            float v = x * e[0] + y * e[1] + z * e[2];
            if (v < 0 || u + v > det) continue;
            hit[i] = 1;
            break;
        }
    }
}
"""


def compiled():
    folder = Path(tempfile.mkdtemp())
    (folder / "rays.c").write_text(RAYS)
    subprocess.run(["cc", "-O3", "-march=native", "-shared", "-fPIC", str(folder / "rays.c"), "-o", str(folder / "rays.so")], check=True)
    library = ctypes.CDLL(str(folder / "rays.so"))
    shutil.rmtree(folder)

    return library


def blocked(origin, way, corners, normal):
    global LIBRARY

    if LIBRARY is None:
        LIBRARY = compiled()

    e, f = corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0]
    soup = np.ascontiguousarray(np.concatenate([corners[:, 0], e, f, np.cross(e, f)], axis=1), np.float32)
    o, d = np.ascontiguousarray(origin, np.float32), np.ascontiguousarray(way, np.float32)
    out = np.zeros(len(o), np.uint8)
    at = lambda a: a.ctypes.data_as(ctypes.c_void_p)
    LIBRARY.rays(len(o), at(o), at(d), len(soup), at(soup), at(out))

    return out.astype(bool)


def hidden(corners, normal, area):
    rest = np.flatnonzero(area > 1e-9)
    spots = np.array([[1, 1, 1], [6, 1, 1], [1, 6, 1], [1, 1, 6], [30, 1, 1], [1, 30, 1], [1, 1, 30], [8, 8, 1], [1, 8, 8], [8, 1, 8]], float)
    spots /= spots.sum(1)[:, None]

    for points, rays in ((1, 8), (1, 32), (4, 48), (10, 96), (10, 400)):
        seen = np.zeros(len(rest), bool)
        ways = fan(rays * 2)

        for spot in spots[:points]:
            at = np.einsum("k,ikj->ij", spot, corners[rest]) + normal[rest] * 0.0005
            pick, ray = np.nonzero((normal[rest] @ ways.T > 0.03) & ~seen[:, None])
            low = (ways[ray, 1] < 0) & (at[pick, 1] < 0.1)
            pick, ray = pick[~low], ray[~low]

            if len(pick):
                free = ~blocked(at[pick], ways[ray], corners, normal)
                seen[pick[free]] = True

        rest = rest[~seen]

    return rest


def edges_of(corners, normal, area, layer, axis, sign):
    ids = np.flatnonzero((normal[:, axis] * sign > -0.3) & (area > 1e-6) & np.isin(layer, WALL))
    flat = corners[ids][:, :, [2 - axis, 1]]
    turned = (flat[:, 1, 0] - flat[:, 0, 0]) * (flat[:, 2, 1] - flat[:, 0, 1]) - (flat[:, 1, 1] - flat[:, 0, 1]) * (flat[:, 2, 0] - flat[:, 0, 0])
    order = np.where((turned < 0)[:, None], [2, 1, 0], [0, 1, 2])

    return ids, np.take_along_axis(flat, order[:, :, None], 1), order


def within(points, a, b, c):
    reach = np.full((len(points), len(a)), np.inf)

    for p, q in ((a, b), (b, c), (c, a)):
        run = q - p
        size = np.maximum(np.linalg.norm(run, axis=1), 1e-12)
        offset = points[:, None] - p[None]
        reach = np.minimum(reach, (run[None, :, 0] * offset[:, :, 1] - run[None, :, 1] * offset[:, :, 0]) / size)

    return reach.max(1) if len(a) else np.full(len(points), -np.inf)


def slits(model, corners, normal, area):
    layer = model.layer[model.tri[:, 0]]
    found = {}

    for axis, sign in ((0, 1), (0, -1), (2, 1), (2, -1)):
        ids, flat, order = edges_of(corners, normal, area, layer, axis, sign)

        if not len(ids):
            continue

        cover = np.flatnonzero((normal[:, axis] * sign > 0.03) & (area > 1e-7))
        shade = corners[cover][:, :, [2 - axis, 1]]
        turned = (shade[:, 1, 0] - shade[:, 0, 0]) * (shade[:, 2, 1] - shade[:, 0, 1]) - (shade[:, 1, 1] - shade[:, 0, 1]) * (shade[:, 2, 0] - shade[:, 0, 0])
        shade = np.take_along_axis(shade, np.where((turned < 0)[:, None], [2, 1, 0], [0, 1, 2])[:, :, None], 1)
        shade_low, shade_high = shade.min(1), shade.max(1)
        cover_depth = corners[cover][:, :, axis]
        depth = corners[ids][:, :, axis]
        start = flat.reshape(-1, 2)
        stop = np.roll(flat, -1, axis=1).reshape(-1, 2)
        owner = np.repeat(np.arange(len(ids)), 3)
        vertex = np.take_along_axis(model.tri[ids], order, 1)
        tail, head = vertex.reshape(-1), np.roll(vertex, -1, axis=1).reshape(-1)
        level = np.take_along_axis(depth, order, 1)
        level = (level + np.roll(level, -1, axis=1)).reshape(-1) / 2
        run = stop - start
        length = np.linalg.norm(run, axis=1)
        run /= np.maximum(length, 1e-12)[:, None]

        front = np.repeat(normal[ids, axis] * sign > 0.9, 3)
        near_side = (cover_depth * sign).max()

        for i in np.flatnonzero((length > 0.12) & front):
            out = np.array([run[i, 1], -run[i, 0]])
            p, q = start - start[i], stop - start[i]
            tp, tq, gp, gq = p @ run[i], q @ run[i], p @ out, q @ out
            shared = np.minimum(np.maximum(tp, tq), length[i]) - np.maximum(np.minimum(tp, tq), 0)
            near = (shared > 0.06) & (np.abs(run @ run[i]) > 0.99) & (front | (np.maximum(gp, gq) < REACH)) & ((run @ run[i] < 0) | ~front) & (np.minimum(gp, gq) > -0.0005) & (np.maximum(gp, gq) < SLOT)
            near &= (np.maximum(gp, gq) > 0.0001) & (np.abs(level - level[i]) < SETBACK) & (owner != owner[i])

            for j in np.flatnonzero(near):
                lo, hi = max(min(tp[j], tq[j]), 0), min(max(tp[j], tq[j]), length[i])
                t = np.linspace(lo + 0.01, hi - 0.01, 17)
                span = tq[j] - tp[j]
                gap = gp[j] + (gq[j] - gp[j]) * (t - tp[j]) / span
                line = start[i] + run[i] * t[:, None] + out * (gap / 2)[:, None]
                look = (shade_high > line.min(0) - 0.01).all(1) & (shade_low < line.max(0) + 0.01).all(1)
                slot = max(gp[j], gq[j]) >= REACH or abs(level[j] - level[i]) >= STEP

                if slot and (hi - lo < 1 or not front[j] or near_side - level[i] * sign > 1.2):
                    continue

                if not slot:
                    look &= (cover_depth.max(1) > level[i] - STEP - 0.02) & (cover_depth.min(1) < level[i] + STEP + 0.02)

                if slot:
                    look &= (cover_depth * sign).max(1) > level[i] * sign - 0.6

                bare = (within(line, *shade[look].transpose(1, 0, 2)) < -1e-6) & (gap > 0.00005)

                if bare.sum() < (15 if slot else 2):
                    continue

                ends = (tail[i], head[i], *((tail[j], head[j]) if tq[j] < tp[j] else (head[j], tail[j])))
                key = tuple(sorted((tuple(np.rint(model.pos[ends[0]] * 1000)) + tuple(np.rint(model.pos[ends[1]] * 1000)), tuple(np.rint(model.pos[ends[2]] * 1000)) + tuple(np.rint(model.pos[ends[3]] * 1000)))))
                score = (hi - lo) * bare.mean() * (0.002 + gap[bare].mean())

                if key not in found or found[key][0] < score:
                    found[key] = (score, ends, axis, sign, line[bare], slot)

    return sorted(found.values(), key=lambda item: -item[0])


def buries(strips, model, cover, axis, sign):
    if not strips:
        return False

    ways = model.normal[np.array(strips)][:, :, axis] * sign
    sides = model.pos[np.array(strips)].astype(np.float64)
    broad = np.linalg.norm(np.cross(sides[:, 1] - sides[:, 0], sides[:, 2] - sides[:, 0]), axis=1) / 2
    longest = np.linalg.norm(sides - np.roll(sides, 1, axis=1), axis=2).max(1)

    if ((ways.min(1) < 0.8) & (2 * broad / longest > 0.008)).any():
        return True

    share = np.array([(i + 0.5, j + 0.5) for i in range(12) for j in range(12) if i + j < 11]) / 12
    weight = np.column_stack([1 - share.sum(1), share])
    corners = model.pos[np.array(strips)].astype(np.float64)
    spot = np.einsum("sk,tkj->tsj", weight, corners).reshape(-1, 3)
    size = np.linalg.norm(np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0]), axis=1) / 2
    each = np.repeat(size / len(share), len(share))
    a, b, c = (cover[:, k][:, [2 - axis, 1]] for k in range(3))
    depth = cover[:, :, axis] * sign
    e, f = b - a, c - a
    det = e[:, 0] * f[:, 1] - e[:, 1] * f[:, 0]
    good = np.abs(det) > 1e-9
    a, e, f, det, depth = a[good], e[good], f[good], det[good], depth[good]
    d = spot[:, None, [2 - axis, 1]] - a[None]
    u = (d[:, :, 0] * f[:, 1] - d[:, :, 1] * f[:, 0]) / det
    v = (e[:, 0] * d[:, :, 1] - e[:, 1] * d[:, :, 0]) / det
    inside = (u >= 0) & (v >= 0) & (u + v <= 1)
    level = np.where(inside, depth[:, 0] + u * (depth[:, 1] - depth[:, 0]) + v * (depth[:, 2] - depth[:, 0]), -np.inf).max(1)
    front = spot[:, axis] * sign
    lost = (level > front - 0.6) & (level < front + 0.002)

    return each[lost].sum() > 0.004


def patch(model, ends, axis, sign):
    a, b, c, d = ends
    made = []

    for tri in ((b, a, d), (d, c, b)):
        spot = model.pos[list(tri)].astype(np.float64)
        cross = np.cross(spot[1] - spot[0], spot[2] - spot[0])

        if np.linalg.norm(cross) < 1e-8:
            continue

        made.append(tri if cross[axis] * sign > 0 else tri[::-1])

    return made


def trim(path, count):
    data = bytearray(path.read_bytes())
    size = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20 : 20 + size])
    index = doc["meshes"][0]["primitives"][0]["indices"]
    doc["accessors"][index]["count"] = count * 3
    text = json.dumps(doc, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    body = bytes(data[20 + size :])
    head = struct.pack("<4sII", b"glTF", 2, 20 + len(text) + len(body)) + struct.pack("<I4s", len(text), b"JSON")
    path.write_bytes(head + text + body)


def loose(model, name):
    if name not in LOOSE:
        return np.zeros(0, int)

    low, high = np.array(LOOSE[name])
    home = pieces(model)
    out = np.zeros(len(home), bool)

    for mark in np.unique(home):
        part = home == mark
        out |= part & (model.pos[part] > low).all() & (model.pos[part] < high).all()

    return np.flatnonzero(out[model.tri].all(1))


def work(job):
    source, target, drop = job
    model = Model(source)
    corners, normal, area = frames(model)
    tiny = np.flatnonzero(area <= 2e-6)
    gone = loose(model, source.name.split(".")[0])
    spare = list(dict.fromkeys([*gone, *tiny, *hidden(corners, normal, area)]))
    left = np.setdiff1d(np.arange(len(model.tri)), spare)
    slim = model.tri.copy()
    made = []
    skipped = 0

    placed = {}

    for _, ends, axis, sign, line, slot in slits(model, corners, normal, np.where(np.isin(np.arange(len(area)), gone), 0, area)):
        done = placed.setdefault((axis, sign), [])

        if done and (within(line, *np.array(done).transpose(1, 0, 2)) < -1e-6).sum() < (8 if slot else 2):
            continue

        strips = patch(model, ends, axis, sign)

        solid = np.ones(len(area), bool)
        solid[gone] = False

        if buries(strips, model, corners[solid & (normal[:, axis] * sign > 0.03) & (area > 1e-7)], axis, sign):
            continue

        if len(made) + len(strips) > len(spare):
            skipped += 1
            continue

        made += strips

        for tri in strips:
            flat = model.pos[list(tri)][:, [2 - axis, 1]].astype(np.float64)
            turned = (flat[1, 0] - flat[0, 0]) * (flat[2, 1] - flat[0, 1]) - (flat[1, 1] - flat[0, 1]) * (flat[2, 0] - flat[0, 0])
            done.append(flat[::-1] if turned < 0 else flat)

    rows = [slim[left]] + ([np.array(made, slim.dtype)] if made else [])
    kept = np.concatenate(rows)

    if not drop and len(kept) < len(slim):
        kept = np.concatenate([kept, slim[spare][: len(slim) - len(kept)]])

    model.tri[: len(kept)] = kept
    model.tri[len(kept) :] = 0
    target.write_bytes(model.data)

    if len(kept) < len(slim):
        trim(target, len(kept))

    return f"{source.name} triangles {len(slim)} to {len(kept)}, unseen {len(spare)}, strips {len(made)}, slits left {skipped}"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--only", nargs="*")
    parser.add_argument("--keep", action="store_true")
    args = parser.parse_args()

    if args.source.resolve() == args.output.resolve():
        parser.error("source and output must differ")

    args.output.mkdir(parents=True, exist_ok=True)
    files = [f for f in sorted(args.source.glob("*.glb")) if not args.only or f.name.split(".")[0] in args.only]

    with ProcessPoolExecutor(6) as pool:
        for line in pool.map(work, [(f, args.output / f.name, not args.keep) for f in files]):
            print(line, flush=True)


if __name__ == "__main__":
    main()
