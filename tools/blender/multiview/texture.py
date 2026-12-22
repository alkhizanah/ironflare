import numpy as np
from PIL import Image

import core
import mesh


def vertex_normals(v, f):
    n, area = mesh.face_normals(v, f)
    out = np.zeros_like(v, dtype=np.float64)

    for k in range(3):
        for c in range(3):
            out[:, c] += np.bincount(f[:, k], n[:, c] * area, len(v))

    return (out / np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-20)).astype(np.float32)


def interpolate(values, f, tri, bary):
    a, b, c = (values[f[tri, k]] for k in range(3))
    u, w = bary[:, :1], bary[:, 1:2]

    return a * (1 - u - w) + b * u + c * w


def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)

    return t * t * (3 - 2 * t)


def weights(p, n, view, scene, size, h, sharp):
    right, up, back = view.axes()
    facing = n @ back
    ok = np.flatnonzero(facing > 0.08)
    out = np.zeros(len(p), np.float32)

    if not len(ok):
        return out

    q = p[ok] + n[ok] * 1.2 * h
    seen = np.zeros(len(ok), np.float32)
    spread = 0.006 * size
    offsets = [(0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)]

    for a, b in offsets:
        o = q + (right * a + up * b) * spread + back * 0.5 * h
        tri, _, _ = scene.cast(o, np.broadcast_to(back, o.shape), 10 * size)
        seen += (tri < 0) * (3.0 if a == b == 0 else 1.0)

        if a == b == 0:
            clear = tri < 0

    seen = seen / 7
    x, y, _ = view.project(p[ok])
    inside = -core.bilinear(view.sdf, x, y) / view.scale
    edge = smoothstep(-0.004 * size, 0.008 * size, inside)
    face = smoothstep(0.08, 0.35, facing[ok]) * np.maximum(facing[ok], 0) ** sharp
    out[ok] = np.where(clear, face * (0.08 + 0.92 * edge) * seen * seen, 0)

    return out


def all_weights(p, n, views, scene, size, h, sharp):
    return np.stack([weights(p, n, v, scene, size, h, sharp) for v in views], 1)


def blend(p, views, w):
    total = np.zeros((len(p), 3), np.float32)

    for i, v in enumerate(views):
        ok = np.flatnonzero(w[:, i] > 0)
        x, y, _ = v.project(p[ok])
        total[ok] += core.bilinear(v.colour, x, y) * w[ok, i, None]

    return total, w.sum(1)


def links(f):
    edges = np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]])

    return np.concatenate([edges[:, 0], edges[:, 1]]), np.concatenate([edges[:, 1], edges[:, 0]])


def choose(w, f, hold=0.6, sweeps=30, feather=5):
    count, kinds = w.shape
    a, b = links(f)
    degree = np.maximum(np.bincount(b, minlength=count), 1)
    top = w.max(1, keepdims=True)
    want = w / np.maximum(top, 1e-9)
    label = np.where(top[:, 0] > 0, w.argmax(1), -1)

    for sweep in range(sweeps):
        vote = np.stack([np.bincount(b, label[a] == k, count) for k in range(kinds)], 1) / degree[:, None]
        score = np.where(w > 0.15 * top, want + hold * vote * 2, -1)
        fresh = np.where(top[:, 0] > 0, score.argmax(1), label)
        turn = (np.arange(count) * 2654435761 >> 7) % 2 == sweep % 2
        label = np.where(turn, fresh, label)

    part = (label[:, None] == np.arange(kinds)).astype(np.float32)

    for _ in range(feather):
        part = 0.5 * part + 0.5 * np.stack([np.bincount(b, part[a, k], count) for k in range(kinds)], 1).astype(np.float32) / degree[:, None]

    return part


def spread_over(v, f, colour, weight, rounds=400):
    a, b = links(f)
    n = vertex_normals(v, f)
    grip = np.exp(-((n[a] - n[b]) ** 2).sum(1) / 0.12) + 1e-4
    known = weight > 0.02
    value = np.where(known[:, None], colour / np.maximum(weight, 1e-9)[:, None], 0).astype(np.float64)
    have = known.astype(np.float64)

    for _ in range(rounds):
        if (have > 0).all():
            break

        count = np.bincount(b, have[a] * grip, len(v))
        fresh = (have == 0) & (count > 0)

        if not fresh.any():
            break

        for c in range(3):
            total = np.bincount(b, value[a, c] * have[a] * grip, len(v))
            value[fresh, c] = total[fresh] / count[fresh]

        have[fresh] = 1

    loose = ~known & (have > 0)
    degree = np.bincount(b, grip, len(v))

    for _ in range(120):
        for c in range(3):
            value[loose, c] = (np.bincount(b, value[a, c] * grip, len(v)) / np.maximum(degree, 1e-9))[loose]

    if (have == 0).any():
        value[have == 0] = value[have > 0].mean(0)

    return value.astype(np.float32)


def pad(img, on):
    img, on = img.copy(), on.copy()

    for _ in range(12):
        total, count = np.zeros_like(img), np.zeros(on.shape, np.float32)

        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (1, -1), (-1, 1), (-1, -1)):
            m = np.roll(on, (dy, dx), (0, 1))
            total += np.roll(img, (dy, dx), (0, 1)) * m[..., None]
            count += m

        new = ~on & (count > 0)
        img[new] = total[new] / count[new][:, None]
        on |= new

    img[~on] = img[on].mean(0)

    return img


def tangents(v, uv, normal, f):
    e1, e2 = v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]]
    d1, d2 = uv[f[:, 1]] - uv[f[:, 0]], uv[f[:, 2]] - uv[f[:, 0]]
    det = d1[:, 0] * d2[:, 1] - d2[:, 0] * d1[:, 1]
    det = np.where(np.abs(det) < 1e-14, 1e-14, det)[:, None]
    t = (e1 * d2[:, 1:] - e2 * d1[:, 1:]) / det
    b = (e2 * d1[:, :1] - e1 * d2[:, :1]) / det
    vt, vb = np.zeros_like(v, dtype=np.float64), np.zeros_like(v, dtype=np.float64)

    for k in range(3):
        for c in range(3):
            vt[:, c] += np.bincount(f[:, k], t[:, c], len(v))
            vb[:, c] += np.bincount(f[:, k], b[:, c], len(v))

    vt -= normal * (vt * normal).sum(1, keepdims=True)
    vt /= np.maximum(np.linalg.norm(vt, axis=1, keepdims=True), 1e-20)
    sign = np.sign((np.cross(normal, vt) * vb).sum(1))

    return vt.astype(np.float32), np.where(sign == 0, 1, sign).astype(np.float32)


def bake(low, dense, views, size, h, pixels, sharp=5.0):
    v, normal, uv, f = low
    dv, df = dense
    scene = core.Scene(dv, df)
    dn = vertex_normals(dv, df)
    big = pixels * 2
    tri, bary = core.uv_raster(np.column_stack([uv[:, 0], 1 - uv[:, 1]]), f, big)
    on = tri >= 0
    t, b = tri[on], bary[on]
    p = interpolate(v, f, t, b)
    n = interpolate(normal, f, t, b)
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-20)
    _, near, hit = scene.nearest(p)
    a, bb, c = dv[df[hit, 0]], dv[df[hit, 1]], dv[df[hit, 2]]
    e0, e1, e2 = bb - a, c - a, near - a
    d00, d01, d11 = (e0 * e0).sum(1), (e0 * e1).sum(1), (e1 * e1).sum(1)
    d20, d21 = (e2 * e0).sum(1), (e2 * e1).sum(1)
    den = np.maximum(d00 * d11 - d01 * d01, 1e-30)
    s, w = np.clip((d11 * d20 - d01 * d21) / den, 0, 1), np.clip((d00 * d21 - d01 * d20) / den, 0, 1)
    fine = interpolate(dn, df, hit, np.stack([s, w], 1).astype(np.float32))
    fine /= np.maximum(np.linalg.norm(fine, axis=1, keepdims=True), 1e-20)
    fine = np.where(((fine * n).sum(1) > 0.2)[:, None], fine, n)
    where = np.stack([s, w], 1).astype(np.float32)
    rough = all_weights(dv, dn, views, scene, size, h, sharp)
    part = choose(rough, df)
    vt, vw = blend(dv, views, rough * (part + 0.01))
    mix = all_weights(near, fine, views, scene, size, h, sharp)
    weight = mix.sum(1)
    best = mix.argmax(1)
    mix *= interpolate(part, df, hit, where) + 0.003
    total, used = blend(near, views, mix)
    lift = weight / np.maximum(used, 1e-9)
    total *= lift[:, None]
    flood = interpolate(spread_over(dv, df, vt, vw), df, hit, where)
    ease = 0.02
    colour = (total + flood * ease) / (weight + ease)[:, None]
    unseen = float((weight < 0.02).mean())
    open_ = scene.openness(near + fine * h, fine, 48, 0.4 * size)
    vt, sign = tangents(v, uv, normal, f)
    tan = interpolate(vt, f, t, b)
    tan -= n * (tan * n).sum(1, keepdims=True)
    tan /= np.maximum(np.linalg.norm(tan, axis=1, keepdims=True), 1e-20)
    bit = np.cross(n, tan) * sign[f[t, 0]][:, None]
    local = np.stack([(fine * tan).sum(1), (fine * bit).sum(1), (fine * n).sum(1)], 1)
    maps = {}

    for name, value in (("colour", colour), ("normal", local * 0.5 + 0.5), ("ao", np.repeat(open_[:, None], 3, 1))):
        img = np.zeros((big, big, 3), np.float32)
        img[on] = value
        full = pad(img, on)
        maps[name] = np.clip((full[::2, ::2] + full[1::2, ::2] + full[::2, 1::2] + full[1::2, 1::2]) / 4, 0, 1)

    owner = np.full((big, big), -1, np.int32)
    owner[on] = np.where(weight < 0.02, -1, best)

    return maps, unseen, owner


def write(img, path, **extra):
    Image.fromarray((np.clip(img, 0, 1) * 255 + 0.5).astype(np.uint8)).save(path, **extra)
