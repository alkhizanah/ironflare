import io
import json
import os
import struct
import sys

import cv2
import numpy as np
from PIL import Image
from scipy import ndimage as nd
from scipy.sparse import coo_matrix, diags
from scipy.sparse.csgraph import dijkstra
from scipy.spatial import cKDTree

from shape import cover, flow, pixels, sample

SIZE = 2048


def raster(q, tri, values, shape):
    h, w = shape
    z = np.full((h, w), -np.inf, np.float32)
    out = np.zeros((h, w, values.shape[-1]), np.float32)
    owner = np.full((h, w), -1, np.int32)

    for k, t in enumerate(tri):
        a, b, c = q[t]
        x0, y0 = np.floor(np.min((a, b, c), 0)).astype(int)
        x1, y1 = np.ceil(np.max((a, b, c), 0)).astype(int) + 1
        x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, w), min(y1, h)
        area = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])

        if x1 <= x0 or y1 <= y0 or abs(area) < 1e-9:
            continue

        gx, gy = np.meshgrid(np.arange(x0, x1) + 0.5, np.arange(y0, y1) + 0.5)
        u = ((b[0] - gx) * (c[1] - gy) - (b[1] - gy) * (c[0] - gx)) / area
        v = ((c[0] - gx) * (a[1] - gy) - (c[1] - gy) * (a[0] - gx)) / area
        m = 1 - u - v
        val = u[..., None] * values[k, 0] + v[..., None] * values[k, 1] + m[..., None] * values[k, 2]
        ok = (u >= -1e-4) & (v >= -1e-4) & (m >= -1e-4) & (val[..., 0] > z[y0:y1, x0:x1])
        z[y0:y1, x0:x1][ok] = val[..., 0][ok]
        out[y0:y1, x0:x1][ok] = val[ok]
        owner[y0:y1, x0:x1][ok] = k

    return out, owner


def spread(img):
    rgb = img[..., :3].astype(np.float32)
    solid = nd.binary_erosion(img[..., 3] > 250, iterations=7)
    i = nd.distance_transform_edt(~solid, return_distances=False, return_indices=True)

    return rgb[i[0], i[1]]


def smooth(t):
    t = np.clip(t, 0, 1)

    return t * t * (3 - 2 * t)


def look(views, p, n):
    color = np.zeros((len(p), 3), np.float32)
    total = np.zeros(len(p), np.float32)

    for sign, back, top, u, pic in views:
        at = pixels(p, back).astype(np.float32)
        seen = sign * p[:, 2] > sample(top, at, 0)[:, 0] - 0.014
        weight = np.where(seen, np.clip((sign * n[:, 2] - 0.08) / 0.5, 0, 1) ** 2, 0).astype(np.float32)
        color += np.clip(sample(pic, at + sample(u, at), 3), 0, 255) * weight[:, None]
        total += weight

    color[total > 0] /= total[total > 0, None]

    return color, total


def folded(P, N, g, ok, origin):
    at = np.where(ok, origin, np.arange(len(P)))
    reach = np.hypot(P[:, 0] - P[at, 0], P[:, 2] - P[at, 2])
    x = P[at, 0] - np.sign(N[at, 0]) * reach
    links = g.copy()
    links.data[:] = 1
    out = np.zeros((len(P), 4), np.float32)

    for k, m in enumerate((N[at, 2] > 0, N[at, 2] <= 0)):
        m = m.astype(np.float32)
        v, w = x * m, m.copy()

        for _ in range(50):
            v = links @ v + v
            w = links @ w + w
            top = np.maximum(w, 1e-6)
            v, w = v / top * m, m.copy()

        out[:, k * 2], out[:, k * 2 + 1] = v, m

    return out


def along(P, N, I, color, sure):
    E = np.unique(np.sort(np.concatenate((I[:, :2], I[:, 1:], I[:, [2, 0]])), 1), axis=0)
    L = np.maximum(np.linalg.norm((P[E[:, 0]] - P[E[:, 1]]) * (1, 5, 1), axis=1), 1e-5)
    g = coo_matrix((np.r_[L, L], (np.r_[E[:, 0], E[:, 1]], np.r_[E[:, 1], E[:, 0]])), (len(P), len(P))).tocsr()
    known = sure > 0.3
    _, _, origin = dijkstra(g, indices=np.flatnonzero(known), min_only=True, return_predecessors=True)
    out = color.copy()
    ok = ~known & (origin >= 0)
    fold = folded(P, N, g, ok, origin)
    out[ok] = color[origin[ok]]
    metric = np.c_[P * (1, 2.5, 1), N * 0.05]
    some = np.random.default_rng(1).permutation(len(P))[:60000]
    rows = np.flatnonzero(~known)
    dist, j = cKDTree(metric[some]).query(metric[rows], k=40, workers=8)
    k = np.exp(-((dist / 0.028) ** 2)) + 1e-6
    out[rows] = (out[some][j] * k[..., None]).sum(1) / k.sum(1, keepdims=True)
    rows = np.flatnonzero(~known & (P[:, 1] < P[:, 1].min() + np.ptp(P[:, 1]) * 0.075))
    base = np.flatnonzero(sure > 0.45)
    metric = np.c_[P * (1, 9, 1), N * 0.03]
    dist, j = cKDTree(metric[base]).query(metric[rows], k=8, workers=8)
    k = 1 / (dist + 0.004) ** 3
    out[rows] = (color[base[j]] * k[..., None]).sum(1) / k.sum(1, keepdims=True)
    g.data[:] = 1
    step = diags(1 / np.maximum(np.asarray(g.sum(1)).ravel(), 1)) @ g
    keep = smooth(sure / 0.3)[:, None]
    base = out.copy()

    for _ in range(12):
        out = base * keep + (step @ out) * (1 - keep)

    return out, fold


def main():
    name, work = sys.argv[1:3]
    s = np.load(f"{work}/{name}.shape.npz")
    w = np.load(f"{work}/{name}.uv.npz")
    P, T, U = w["P"], w["T"], w["U"]
    _, near = cKDTree(s["P"]).query(P)
    fine = s["N"][near]
    face = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]])
    flat = np.zeros_like(P)

    for k in range(3):
        np.add.at(flat, T[:, k], face)

    flat /= np.maximum(np.linalg.norm(flat, axis=1, keepdims=True), 1e-9)
    N = np.where((fine * flat).sum(1, keepdims=True) > 0.5, fine, flat)
    N /= np.linalg.norm(N, axis=1, keepdims=True)
    uv = np.stack((U[..., 0] * SIZE, (1 - U[..., 1]) * SIZE), -1).reshape(-1, 2)
    packed = np.concatenate((np.zeros((len(T), 3, 1), np.float32), P[T], N[T]), -1)
    tex, own = raster(uv, np.arange(len(uv)).reshape(-1, 3), packed, (SIZE, SIZE))
    ys, xs = np.nonzero(own >= 0)
    p, n = tex[ys, xs, 1:4], tex[ys, xs, 4:7]
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
    views = []

    for img, back in ((s["F"], False), (s["B"], True)):
        sign = -1 if back else 1
        depth, own_view = raster(pixels(P, back), T, (sign * P[:, 2])[T][..., None], img.shape[:2])
        depth[own_view < 0] = -9
        views.append((sign, back, nd.maximum_filter(depth[..., 0], 3), flow(cover(P, T, back), img[..., 3] > 127), spread(img)))

    color, total = look(views, p, n)
    skin, sure = look(views, s["P"], s["N"])
    skin, fold = along(s["P"], s["N"], s["I"], skin, sure)
    print(name, "painted", round(float((total > 0.05).mean()), 3), flush=True)
    rest = np.flatnonzero(total < 0.35)
    dist, j = cKDTree(np.c_[s["P"], s["N"] * 0.02]).query(np.c_[p[rest], n[rest] * 0.02], k=6, workers=8)
    k = 1 / (dist + 0.001) ** 2
    fill = (skin[j] * k[..., None]).sum(1) / k.sum(1, keepdims=True)
    mix = smooth(total[rest] / 0.35)[:, None]
    calm = 1 - (1 - float(os.environ.get("HEAD", "1"))) * smooth((p[rest, 1] - P[:, 1].max() + 0.36) / 0.06)
    share = (fold[j] * k[..., None]).sum(1) / k.sum(1, keepdims=True)

    for q, (sign, back, _, u, pic) in enumerate(views):
        fine = np.clip(pic - cv2.GaussianBlur(pic, (0, 0), 8), -34, 34)
        w = share[:, q * 2 + 1]
        x = share[:, q * 2] / np.maximum(w, 1e-4)
        at = pixels(np.stack((x, p[rest, 1], p[rest, 2]), 1), back).astype(np.float32)
        fill += sample(fine, at + sample(u, at)) * (smooth(w) * calm)[:, None]

    color[rest] = color[rest] * mix + fill * (1 - mix)
    out = np.zeros((SIZE, SIZE, 3), np.float32)
    out[ys, xs] = color
    i = nd.distance_transform_edt(own < 0, return_distances=False, return_indices=True)
    out = np.clip(out[i[0], i[1]], 0, 255).astype(np.uint8)
    Image.fromarray(out).save(f"{work}/{name}.color.png")
    write(f"{work}/{name}.glb", P, N, T, U, out)
    print(name, "wrote", len(T), "tris")


def write(path, P, N, T, U, image):
    flat = np.concatenate((P[T].reshape(-1, 3), N[T].reshape(-1, 3), U.reshape(-1, 2)), 1)
    flat[:, 7] = 1 - flat[:, 7]
    _, first, inv = np.unique(np.round(flat, 5), axis=0, return_index=True, return_inverse=True)
    v = flat[first].astype("<f4")
    idx = inv.ravel().astype("<u4")
    buf = io.BytesIO()
    Image.fromarray(image).save(buf, "JPEG", quality=95, subsampling=0)
    blob = b""
    views = []

    for data in (v[:, :3].tobytes(), v[:, 3:6].tobytes(), v[:, 6:].tobytes(), idx.tobytes(), buf.getvalue()):
        blob += b"\0" * (-len(blob) % 4)
        views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": len(data)})
        blob += data

    blob += b"\0" * (-len(blob) % 4)
    doc = {
        "asset": {"version": "2.0"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0, "name": "Body"}],
        "meshes": [{"primitives": [{"attributes": {"POSITION": 0, "NORMAL": 1, "TEXCOORD_0": 2}, "indices": 3, "material": 0}]}],
        "materials": [{"name": "body", "pbrMetallicRoughness": {"baseColorTexture": {"index": 0}, "metallicFactor": 0, "roughnessFactor": 0.8}}],
        "textures": [{"source": 0, "sampler": 0}],
        "samplers": [{}],
        "images": [{"bufferView": 4, "mimeType": "image/jpeg"}],
        "accessors": [
            {"bufferView": 0, "componentType": 5126, "count": len(v), "type": "VEC3", "min": v[:, :3].min(0).tolist(), "max": v[:, :3].max(0).tolist()},
            {"bufferView": 1, "componentType": 5126, "count": len(v), "type": "VEC3"},
            {"bufferView": 2, "componentType": 5126, "count": len(v), "type": "VEC2"},
            {"bufferView": 3, "componentType": 5125, "count": len(idx), "type": "SCALAR"},
        ],
        "bufferViews": views,
        "buffers": [{"byteLength": len(blob)}],
    }
    text = json.dumps(doc, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    open(path, "wb").write(struct.pack("<4sII", b"glTF", 2, 28 + len(text) + len(blob)) + struct.pack("<II", len(text), 0x4E4F534A) + text + struct.pack("<II", len(blob), 0x004E4942) + blob)


if __name__ == "__main__":
    main()
