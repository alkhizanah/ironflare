import io
import json
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter
from scipy.spatial import cKDTree

Image.MAX_IMAGE_PIXELS = None
TYPES = {5120: "i1", 5121: "u1", 5122: "<i2", 5123: "<u2", 5125: "<u4", 5126: "<f4"}
WIDTH = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}
WORK, MASTER, SHIP = 4096, 2048, 1024
CHUNK = 1 << 20

LEATHER = ((0.0, 0.4), (0.45, 0.46), (0.53, 0.55), (0.63, 0.6), (0.75, 0.67), (1.0, 0.8))
SHOE = ((0.0, 0.42), (0.33, 0.5), (0.42, 0.55), (0.6, 0.64), (1.0, 0.8))
MATERIALS = {
    "mint_cyclist": (
        ((0.0, 0.1), (0.13, 0.12), (0.34, 0.42), (0.42, 0.72), (0.56, 0.86), (0.7, 0.92), (1.0, 1.0)),
        ("helmet", lambda s: s.dark & ((s.y > 0.935) | ((s.y > 0.9) & (s.z < 0))), ((0.0, 0.25), (0.4, 0.32), (0.6, 0.42), (0.75, 0.55), (1.0, 0.7))),
        ("shoes", lambda s: s.y < 0.083, SHOE),
        ("gloves", lambda s: s.hands & (s.y < 0.51) & s.dark, LEATHER),
    ),
    "olive_sentinel": (
        ((0.0, 0.06), (0.13, 0.1), (0.41, 0.42), (0.5, 0.5), (0.53, 0.58), (0.58, 0.66), (0.64, 0.84), (0.7, 0.9), (1.0, 1.0)),
        ("leather", lambda s: (s.r > s.g + 5) & (s.light < 120), LEATHER),
        ("metal", lambda s: (s.light > 110) & (np.abs(s.r - s.b) < 14), ((0.0, 0.2), (0.4, 0.28), (0.6, 0.4), (1.0, 0.6))),
    ),
    "desert_outlaw": (
        ((0.0, 0.1), (0.39, 0.2), (0.5, 0.4), (0.6, 0.62), (0.63, 0.8), (0.68, 0.88), (0.75, 0.92), (1.0, 1.0)),
        ("boots", lambda s: s.y < 0.1, LEATHER),
        ("gloves", lambda s: s.hands & (s.light < 75), LEATHER),
    ),
    "blue_summit": (
        ((0.0, 0.06), (0.05, 0.07), (0.3, 0.3), (0.45, 0.5), (0.52, 0.75), (0.58, 0.86), (0.65, 0.9), (1.0, 1.0)),
        ("snow trousers", lambda s: (s.y < 0.46) & (s.y > 0.1) & (s.light > 130), ((0.0, 0.5), (0.5, 0.7), (0.58, 0.78), (0.7, 0.85), (1.0, 1.0))),
        ("boots", lambda s: s.y < 0.1, SHOE),
    ),
    "neon_racer": (
        ((0.0, 0.1), (0.17, 0.12), (0.24, 0.22), (0.33, 0.5), (0.5, 0.75), (0.62, 0.85), (0.77, 0.9), (1.0, 1.0)),
        ("gloves", lambda s: s.hands, ((0.0, 0.45), (0.3, 0.55), (0.78, 0.72), (1.0, 0.85))),
        ("shoes", lambda s: s.y < 0.083, SHOE),
    ),
    "neon_vanguard": (((0.0, 0.1), (0.31, 0.32), (0.35, 0.36), (0.5, 0.48), (0.55, 0.58), (0.62, 0.74), (0.67, 0.87), (0.75, 0.9), (1.0, 1.0)),),
}


class Spot:
    def __init__(self, base, points, model):
        low, high = model.points.min(0), model.points.max(0)
        tall = high[1] - low[1]
        self.r, self.g, self.b = np.moveaxis(base, 2, 0)
        self.light = base @ np.array((0.3, 0.59, 0.11), np.float32)
        self.dark = self.light < 45
        self.x = np.abs(points[..., 0] - (low[0] + high[0]) / 2) / tall
        self.y = (points[..., 1] - low[1]) / tall
        self.z = (points[..., 2] - (low[2] + high[2]) / 2) / tall
        self.hands = (self.x > 0.135) & (self.y > 0.36) & (self.y < 0.5)


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


class Model:
    def __init__(self, path):
        self.raw = Path(path).read_bytes()
        size = struct.unpack("<I", self.raw[12:16])[0]
        self.doc, self.start = json.loads(self.raw[20:20 + size]), 28 + size
        self.primitive = self.doc["meshes"][0]["primitives"][0]
        self.points = self.attribute("POSITION")
        self.normals = unit(self.attribute("NORMAL"))
        self.uv = self.attribute("TEXCOORD_0")
        self.triangles = self.view(self.primitive["indices"]).reshape(-1, 3).astype(np.int64)

    def view(self, index):
        a = self.doc["accessors"][index]
        v = self.doc["bufferViews"][a["bufferView"]]
        kind = np.dtype(TYPES[a["componentType"]])
        width = WIDTH[a["type"]]
        at = self.start + v.get("byteOffset", 0) + a.get("byteOffset", 0)
        stride = v.get("byteStride", kind.itemsize * width)

        return np.ndarray((a["count"], width), kind, self.raw, at, (stride, kind.itemsize))

    def attribute(self, name):
        return np.array(self.view(self.primitive["attributes"][name]), np.float64)

    def image(self, slot):
        view = self.doc["bufferViews"][self.doc["images"][self.doc["textures"][slot["index"]]["source"]]["bufferView"]]
        at = self.start + view.get("byteOffset", 0)

        return Image.open(io.BytesIO(self.raw[at:at + view["byteLength"]])).convert("RGB")


def raster(uv, triangles, size):
    owner = np.full((size, size), -1, np.int32)
    q = uv[triangles] * size - 0.5

    for t, (a, b, c) in enumerate(q):
        x0, y0 = np.maximum(np.ceil(np.minimum(np.minimum(a, b), c)), 0).astype(int)
        x1, y1 = np.minimum(np.floor(np.maximum(np.maximum(a, b), c)), size - 1).astype(int)
        det = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])

        if x1 < x0 or y1 < y0 or abs(det) < 1e-12:
            continue

        y, x = np.mgrid[y0:y1 + 1, x0:x1 + 1]
        v = ((x - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (y - a[1])) / det
        w = ((b[0] - a[0]) * (y - a[1]) - (x - a[0]) * (b[1] - a[1])) / det
        inside = (v >= -1e-9) & (w >= -1e-9) & (v + w <= 1 + 1e-9)
        owner[y0:y1 + 1, x0:x1 + 1][inside] = t

    return owner


def weights(uv, triangles, owner, spots, size):
    a, b, c = np.moveaxis(uv[triangles[owner]] * size - 0.5, 1, 0)
    p = np.stack((spots % size, spots // size), 1).astype(np.float64)
    det = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (c[:, 0] - a[:, 0]) * (b[:, 1] - a[:, 1])
    v = ((p[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (c[:, 0] - a[:, 0]) * (p[:, 1] - a[:, 1])) / det
    w = ((b[:, 0] - a[:, 0]) * (p[:, 1] - a[:, 1]) - (p[:, 0] - a[:, 0]) * (b[:, 1] - a[:, 1])) / det

    return np.stack((1 - v - w, v, w), 1)


def fill(image, known):
    image = image.astype(np.float32) * known[..., None]

    if known.all() or min(known.shape) < 2:
        return image

    h, w = known.shape
    weight = known.astype(np.float32).reshape(h // 2, 2, w // 2, 2).sum((1, 3))
    small = image.reshape(h // 2, 2, w // 2, 2, -1).sum((1, 3)) / np.maximum(weight, 1)[..., None]
    small = fill(small, weight > 0)
    grown = np.asarray([np.asarray(Image.fromarray(small[..., k]).resize((w, h), Image.BILINEAR)) for k in range(small.shape[-1])])

    for k in range(small.shape[-1]):
        image[..., k][~known] = grown[k][~known]

    return image


def shrink(image, size):
    return np.dstack([np.asarray(Image.fromarray(image[..., k]).resize((size, size), Image.LANCZOS)) for k in range(image.shape[-1])])


def sample(image, uv):
    h, w = image.shape[:2]
    x = np.clip(uv[:, 0] * w - 0.5, 0, w - 1.001)
    y = np.clip(uv[:, 1] * h - 0.5, 0, h - 1.001)
    i, j = x.astype(np.int64), y.astype(np.int64)
    fx, fy = (x - i)[:, None].astype(np.float32), (y - j)[:, None].astype(np.float32)
    top = image[j, i] * (1 - fx) + image[j, i + 1] * fx

    return top * (1 - fy) + (image[j + 1, i] * (1 - fx) + image[j + 1, i + 1] * fx) * fy


def barycentric(p, a, b, c):
    e, f, g = b - a, c - a, p - a
    ee, ef, ff = (e * e).sum(1), (e * f).sum(1), (f * f).sum(1)
    ge, gf = (g * e).sum(1), (g * f).sum(1)
    det = np.maximum(ee * ff - ef * ef, 1e-18)
    v, w = (ff * ge - ef * gf) / det, (ee * gf - ef * ge) / det
    k = np.maximum(np.stack((1 - v - w, v, w), 1), 0)

    return k / k.sum(1, keepdims=True)


class Source:
    def __init__(self, path, name):
        self.model = m = Model(path)
        material = m.doc["materials"][0]
        surface = material["pbrMetallicRoughness"]
        owner = raster(m.uv, m.triangles, WORK)
        known = owner >= 0
        self.base = fill(np.asarray(m.image(surface["baseColorTexture"]), np.float32), known)
        self.normal = fill(np.asarray(m.image(material["normalTexture"]), np.float32) / 127.5 - 1, known)
        rough = m.image(surface["metallicRoughnessTexture"])
        self.rough = fill(np.asarray(rough, np.float32)[..., 1:2] / 255, raster(m.uv, m.triangles, rough.width) >= 0)
        self.materials(name, rough.width)
        tangent = m.attribute("TANGENT")
        self.tangent, self.hand = unit(tangent[:, :3]), tangent[:, 3]

    def materials(self, name, size):
        m = self.model
        owner = raster(m.uv, m.triangles, size).ravel()
        spots = np.flatnonzero(owner >= 0)
        k = weights(m.uv, m.triangles, owner[spots], spots, size)
        points = np.zeros((size * size, 3), np.float32)
        points[spots] = np.einsum("ij,ijk->ik", k, m.points[m.triangles[owner[spots]]])
        known = (owner >= 0).reshape(size, size)
        spot = Spot(shrink(self.base, size), fill(points.reshape(size, size, 3), known), m)
        plain, *regions = MATERIALS[name]
        rough = self.rough[..., 0]
        out = np.interp(rough, *np.array(plain).T)
        print(name, "roughness mean", rough[known].mean().round(3), "->", end=" ")

        for label, test, curve in regions:
            share = test(spot)
            print(label, ((share & known).sum() / known.sum()).round(3), end=", ")
            share = gaussian_filter(share.astype(np.float32), 0.8)
            out = out * (1 - share) + np.interp(rough, *np.array(curve).T) * share

        self.rough = out[..., None].astype(np.float32)
        print("mean", out[known].mean().round(3))

        if name == "neon_racer":
            r, g, b = np.moveaxis(self.base, 2, 0)
            stain = np.clip((b - 140) / 40, 0, 1) * np.clip((np.minimum(r, g) - 185) / 25, 0, 1) * np.clip((np.minimum(r, g) - b + 2) / 8, 0, 1)
            clean = r[..., None] * np.array((1, 0.945, 0.962), np.float32)
            self.base += (clean - self.base) * stain[..., None]

    def cloud(self):
        m, size = self.model, 2048
        owner = raster(m.uv, m.triangles, size).ravel()
        spots = np.flatnonzero(owner >= 0)
        self.cloud_owner = owner[spots]
        k = weights(m.uv, m.triangles, self.cloud_owner, spots, size)
        corners = m.triangles[self.cloud_owner]
        self.cloud_points = np.einsum("ij,ijk->ik", k, m.points[corners])
        a, b, c = np.moveaxis(m.points[m.triangles], 1, 0)
        self.faces = unit(np.cross(b - a, c - a))
        self.tree = cKDTree(self.cloud_points)

    def locate(self, points, normals):
        pick = self.tree.query(points, k=8, workers=6)[1]
        rows = np.arange(len(points))
        cost = np.full(len(points), np.inf)
        triangle = np.zeros(len(points), np.int64)
        where = np.zeros((len(points), 3))

        for choice in self.cloud_owner[pick].T:
            a, b, c = np.moveaxis(self.model.points[self.model.triangles[choice]], 1, 0)
            k = barycentric(points, a, b, c)
            gap = np.linalg.norm(k[:, :1] * a + k[:, 1:2] * b + k[:, 2:] * c - points, axis=1)
            gap += 0.03 * (1 - np.einsum("ij,ij->i", normals, self.faces[choice]))
            better = rows[gap < cost]
            cost[better], triangle[better], where[better] = gap[better], choice[better], k[better]

        return triangle, where

    def shade(self, triangle, k):
        m = self.model
        corners = m.triangles[triangle]
        uv = np.einsum("ij,ijk->ik", k, m.uv[corners])
        n = np.einsum("ij,ijk->ik", k, m.normals[corners])
        t = np.einsum("ij,ijk->ik", k, self.tangent[corners])
        s = unit(sample(self.normal, uv).astype(np.float64))
        side = np.cross(n, t) * self.hand[corners[:, 0], None]
        world = unit(s[:, :1] * t + s[:, 1:2] * side + s[:, 2:] * n)

        return world, sample(self.base, uv), sample(self.rough, uv)


def align(points, source):
    span = np.ptp(source.model.points, axis=0) / np.ptp(points, axis=0)
    scale = span[1]
    shift = (source.model.points.max(0) + source.model.points.min(0)) / 2 - scale * (points.max(0) + points.min(0)) / 2

    for _ in range(30):
        q = points * scale + shift
        near, pick = source.tree.query(q, workers=6)
        keep = near <= np.quantile(near, 0.8)
        p, r = points[keep], source.cloud_points[pick[keep]]
        pc, rc = p.mean(0), r.mean(0)
        scale = ((p - pc) * (r - rc)).sum() / ((p - pc) ** 2).sum()
        shift = rc - scale * pc

    near = source.tree.query(points * scale + shift, workers=6)[0]

    return scale, shift, np.quantile(near, (0.5, 0.95, 1.0))


def frames(model):
    a, b, c = np.moveaxis(model.points[model.triangles], 1, 0)
    p, q, r = np.moveaxis(model.uv[model.triangles], 1, 0)
    e, f, d, g = b - a, c - a, q - p, r - p
    det = d[:, 0] * g[:, 1] - g[:, 0] * d[:, 1]
    safe = np.where(np.abs(det) < 1e-14, 1e-14, det)[:, None]

    return (e * g[:, 1:] - f * d[:, 1:]) / safe, (f * d[:, :1] - e * g[:, :1]) / safe, np.sign(det)[:, None]


def bake(source, model, same):
    owner = raster(model.uv, model.triangles, WORK).ravel()
    spots = np.flatnonzero(owner >= 0)
    normal = np.zeros((WORK * WORK, 3), np.float32)
    base = np.zeros((WORK * WORK, 3), np.float32)
    rough = np.zeros((WORK * WORK, 1), np.float32)
    du, dv, turn = frames(model)
    points = model.points

    if not same:
        source.cloud()
        scale, shift, error = align(points, source)
        points = points * scale + shift
        print("  aligned scale", round(scale, 5), "vertex error median/95/max", error.round(4))

    for at in range(0, len(spots), CHUNK):
        part = spots[at:at + CHUNK]
        t = owner[part]
        k = weights(model.uv, model.triangles, t, part, WORK)
        corners = model.triangles[t]
        n = unit(np.einsum("ij,ijk->ik", k, model.normals[corners]))
        found, where = (t, k) if same else source.locate(np.einsum("ij,ijk->ik", k, points[corners]), n)
        world, base[part], rough[part] = source.shade(found, where)
        x, y = np.cross(dv[t], n) * turn[t], np.cross(n, du[t]) * turn[t]
        size = np.maximum(np.linalg.norm(x, axis=1), np.linalg.norm(y, axis=1))[:, None]
        x, y = x / np.maximum(size, 1e-12), y / np.maximum(size, 1e-12)
        xx, xy, yy = (x * x).sum(1), (x * y).sum(1), (y * y).sum(1)
        det = np.maximum(xx * yy - xy * xy, 0.02)
        wx, wy, up = (world * x).sum(1), (world * y).sum(1), np.maximum((world * n).sum(1), 0.25)
        normal[part] = unit(np.stack(((yy * wx - xy * wy) / det, (xx * wy - xy * wx) / det, up), 1))

    known = (owner >= 0).reshape(WORK, WORK)

    return tuple(fill(v.reshape(WORK, WORK, -1), known) for v in (normal, base, rough))


def packed(normal, rough, size):
    n = shrink(normal, size)
    length = np.linalg.norm(n, axis=2, keepdims=True)
    n = n / np.maximum(length, 1e-6)
    tilt = np.linalg.norm(n[..., :2], axis=2, keepdims=True)
    limit = np.minimum(1, 0.92 / np.maximum(tilt, 1e-6))
    xy = n[..., :2] * limit
    z = np.sqrt(np.maximum(1 - (xy * xy).sum(2, keepdims=True), 0))
    r = shrink(rough, size)
    spread = np.clip(1 / np.clip(length, 0.7, 1) - 1, 0, 0.15)
    r = np.clip((r ** 4 + 0.5 * spread) ** 0.25, 0.08, 1)

    return np.dstack((xy, z)), r


def encode(channels, path, limit):
    pixels = Image.fromarray(np.uint8(np.clip(np.round(channels), 0, 255)))

    for quality in range(97, 30, -1):
        steps = 1 + (np.add.outer(np.arange(8), np.arange(8)) / 14) * 20 * 1.09 ** (90 - quality)
        table = [int(v) for v in np.clip(np.round(steps), 1, 255).ravel()]
        buffer = io.BytesIO()
        pixels.save(buffer, "JPEG", qtables=[table], subsampling=0, optimize=True, keep_rgb=True)

        if buffer.tell() <= limit:
            break

    Path(path).write_bytes(buffer.getvalue())
    back = np.asarray(Image.open(io.BytesIO(buffer.getvalue())).convert("RGB"), np.float32)

    return quality, buffer.tell(), back


def swap(model, picture, path):
    doc = json.loads(json.dumps(model.doc))
    view = doc["images"][0]["bufferView"]
    body, parts = model.raw[model.start:], []
    at = 0

    for i, v in enumerate(doc["bufferViews"]):
        old = v.get("byteOffset", 0)
        data = picture if i == view else body[old:old + v["byteLength"]]
        v["byteOffset"], v["byteLength"] = at, len(data)
        data += b"\0" * (-len(data) % 4)
        parts.append(data)
        at += len(data)

    doc["buffers"][0]["byteLength"] = at
    head = json.dumps(doc, separators=(",", ":")).encode()
    head += b" " * (-len(head) % 4)
    Path(path).write_bytes(struct.pack("<4sIIII", b"glTF", 2, 28 + len(head) + at, len(head), 0x4E4F534A) + head + struct.pack("<II", at, 0x004E4942) + b"".join(parts))


def colour(base, budget):
    pixels = Image.fromarray(np.uint8(np.clip(np.round(shrink(base, MASTER)), 0, 255)))

    for quality in range(96, 60, -1):
        buffer = io.BytesIO()
        pixels.save(buffer, "JPEG", quality=quality, subsampling=2, optimize=True, progressive=False)

        if buffer.tell() <= budget:
            return buffer.getvalue(), quality

    return buffer.getvalue(), quality


def main():
    name, original, folder, out = sys.argv[1:5]
    limit = int(sys.argv[5]) if len(sys.argv) > 5 else 350000
    out = Path(out)
    (out / "z").mkdir(parents=True, exist_ok=True)
    source = Source(original, name)

    for suffix in ("", ".phone"):
        model = Model(Path(folder) / f"{name}{suffix}.glb")
        same = model.uv.shape == source.model.uv.shape and np.array_equal(model.uv, source.model.uv)
        print(name + suffix, "same layout as source", same)
        normal, base, rough = bake(source, model, same)
        stem = f"{name}{suffix}.normal"
        n, r = packed(normal, rough, MASTER)
        Image.fromarray(np.uint8(np.dstack((n[..., :2] * 127.5 + 128, r * 255)))).save(out / f"{stem}.png")
        n, r = packed(normal, rough, SHIP)
        flat = n * 127.5 + 128
        quality, size, back = encode(np.dstack((flat[..., :2], r * 255)), out / f"{stem}.jpg", limit)
        shown = back[..., :2] / 127.5 - 1.00392
        shown = np.dstack((shown, np.sqrt(np.maximum(1 - (shown ** 2).sum(2), 0))))
        off = np.degrees(np.arccos(np.clip((unit(shown) * n).sum(2), -1, 1)))
        print("  relief jpg", size, "q", quality, "angle error mean/99", off.mean().round(2), np.quantile(off, 0.99).round(2), "rough error", np.abs(back[..., 2] - r[..., 0] * 255).mean().round(2))
        quality, size, _ = encode(flat, out / "z" / f"{stem}.jpg", limit)
        print("  z jpg", size, "q", quality)
        view = model.doc["bufferViews"][model.doc["images"][0]["bufferView"]]
        picture, quality = colour(base, view["byteLength"])
        swap(model, picture, out / f"{name}{suffix}.glb")
        print("  colour", view["byteLength"], "->", len(picture), "q", quality)


main()
