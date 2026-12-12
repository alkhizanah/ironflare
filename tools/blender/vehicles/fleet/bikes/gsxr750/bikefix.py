import io
import json
import os
import re
import struct
import subprocess
import sys

sys.path.insert(0, os.environ.get("PYLIB", os.path.expanduser("~/.cache/battle/pylib")))

import numpy as np
from PIL import Image

here = os.path.dirname(os.path.abspath(__file__))
repo = os.path.abspath(os.path.join(here, "..", "..", "..", ".."))
TYPES = {5126: np.float32, 5123: np.uint16, 5125: np.uint32, 5121: np.uint8}
SIZES = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}
LUMA = np.array([0.3, 0.59, 0.11], np.float32)

FIXES = {
    "nomad": {
        "drop": [((-0.27, 0.02, -0.33), (-0.1, 0.29, -0.19))],
        "lamps": [{"circle": (0.0, 0.781, 0.068), "front": 0.1}],
        "tyres": True,
    },
    "sport": {
        "lamps": [
            {"shape": [(-0.235, 0.85), (-0.17, 0.835), (-0.025, 0.725), (-0.035, 0.7), (-0.12, 0.712), (-0.185, 0.765)], "front": 0.2},
            {"shape": [(0.235, 0.85), (0.17, 0.835), (0.025, 0.725), (0.035, 0.7), (0.12, 0.712), (0.185, 0.765)], "front": 0.2},
        ],
        "tyres": True,
    },
    "gsxr": {
        "lamps": [
            {"shape": [(-0.235, 0.85), (-0.17, 0.835), (-0.025, 0.725), (-0.035, 0.7), (-0.12, 0.712), (-0.185, 0.765)], "front": 0.2},
            {"shape": [(0.235, 0.85), (0.17, 0.835), (0.025, 0.725), (0.035, 0.7), (0.12, 0.712), (0.185, 0.765)], "front": 0.2},
        ],
        "tyres": True,
    },
    "cafe": {"tyres": True},
    "shade": {"tyres": True, "tyre_in": 0.71},
    "enduro": {"spokes": True},
    "diesel": {"spin": ["R"]},
    "cruiser": {"spin": ["R"]},
    "classic": {"cut": [((-0.4, -0.1, -0.3), (0.4, 0.158, 0.3))]},
}


class Glb:
    def __init__(self, path):
        data = open(path, "rb").read()
        n = struct.unpack("<I", data[12:16])[0]
        self.path = path
        self.doc = json.loads(data[20 : 20 + n])
        blob = data[28 + n :]
        self.views = [blob[v.get("byteOffset", 0) : v.get("byteOffset", 0) + v["byteLength"]] for v in self.doc["bufferViews"]]
        self.prim = self.doc["meshes"][0]["primitives"][0]

        if len(self.doc["meshes"]) != 1 or len(self.doc["meshes"][0]["primitives"]) != 1:
            raise SystemExit(f"{path}: expected one primitive")

    def read(self, i):
        a = self.doc["accessors"][i]
        v = self.doc["bufferViews"][a["bufferView"]]
        t = TYPES[a["componentType"]]
        k = SIZES[a["type"]]
        size = k * np.dtype(t).itemsize
        step = v.get("byteStride", size)
        raw = np.frombuffer(self.views[a["bufferView"]], np.uint8, (a["count"] - 1) * step + size, a.get("byteOffset", 0))
        rows = np.lib.stride_tricks.as_strided(raw, (a["count"], size), (step, 1))

        return np.ascontiguousarray(rows).view(t).reshape(a["count"], k).copy()

    def write(self, i, array):
        a = self.doc["accessors"][i]
        v = self.doc["bufferViews"][a["bufferView"]]
        v.pop("byteStride", None)
        a["byteOffset"] = 0
        a["count"] = len(array)

        if a["type"] == "VEC3" and "min" in a:
            a["min"] = [float(x) for x in array.min(0)]
            a["max"] = [float(x) for x in array.max(0)]

        self.views[a["bufferView"]] = np.ascontiguousarray(array).tobytes()

    def attributes(self):
        return {k: self.read(i) for k, i in self.prim["attributes"].items()}

    def triangles(self):
        return self.read(self.prim["indices"]).reshape(-1, 3).astype(np.int64)

    def store(self, attrs, tris):
        used, inverse = np.unique(tris, return_inverse=True)

        for key, i in self.prim["attributes"].items():
            self.write(i, attrs[key][used])

        index = inverse.reshape(-1, 1)
        a = self.doc["accessors"][self.prim["indices"]]
        a["componentType"] = 5125 if len(used) > 65535 else 5123
        self.write(self.prim["indices"], index.astype(TYPES[a["componentType"]]))

    def image(self):
        view = self.doc["images"][0]["bufferView"]

        return Image.open(io.BytesIO(self.views[view])).convert("RGB")

    def set_image(self, img):
        out = io.BytesIO()

        if self.doc["images"][0].get("mimeType") == "image/png":
            img.save(out, "PNG", optimize=True)
        else:
            img.save(out, "JPEG", quality=90)
            self.doc["images"][0]["mimeType"] = "image/jpeg"

        self.views[self.doc["images"][0]["bufferView"]] = out.getvalue()

    def save(self):
        blob = bytearray()

        for v, data in zip(self.doc["bufferViews"], self.views):
            while len(blob) % 4:
                blob.append(0)

            v["byteOffset"] = len(blob)
            v["byteLength"] = len(data)
            blob += data

        while len(blob) % 4:
            blob.append(0)

        self.doc["buffers"][0]["byteLength"] = len(blob)
        text = json.dumps(self.doc, separators=(",", ":")).encode()

        while len(text) % 4:
            text += b" "

        with open(self.path, "wb") as f:
            f.write(struct.pack("<III", 0x46546C67, 2, 28 + len(text) + len(blob)))
            f.write(struct.pack("<II", len(text), 0x4E4F534A) + text)
            f.write(struct.pack("<II", len(blob), 0x004E4942) + bytes(blob))


def components(pos, tris):
    _, weld = np.unique(np.round(pos * 2000).astype(np.int64), axis=0, return_inverse=True)
    weld = weld.reshape(-1)
    parent = np.arange(weld.max() + 1)

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]

        return i

    for a, b, c in weld[tris]:
        root = find(a)
        parent[find(b)] = root
        parent[find(c)] = root

    return np.array([find(i) for i in weld[tris[:, 0]]])


def inside(points, box):
    lo, hi = np.array(box[0]), np.array(box[1])

    return np.all((points >= lo) & (points <= hi), -1)


def axles(name):
    fleet = open(os.path.join(repo, "src", "client", "fleet.zig")).read()
    kind = int(re.search(r'\.kind = (\d+), \.dir = "%s"' % name, fleet).group(1))
    table = open(os.path.join(repo, "src", "shared", "vehicle.zig")).read()
    body = table[table.index("pub const axles") :]
    rows = re.findall(r"\.\{ \.\{ ([^}]*) \}, \.\{ ([^}]*) \} \}", body)

    def vec(text):
        return [float(re.search(r"\.%s = ([-\d.]+)" % k, text).group(1)) for k in "xyz"]

    front, rear = rows[kind]

    return {"F": np.array(vec(front)), "R": np.array(vec(rear))}


def removed_parts(cfg, pos, tris):
    gone = np.zeros(len(tris), bool)

    if cfg.get("drop"):
        comp = components(pos, tris)

        for box in cfg["drop"]:
            for c in np.unique(comp):
                pick = comp == c

                if inside(pos[tris[pick]], box).all():
                    gone |= pick

    for box in cfg.get("cut", []):
        gone |= inside(pos[tris].mean(1), box)

    return gone


def rotating_parts(cfg, name, folder, pos, tris):
    taken = {}

    if not (cfg.get("spokes") or cfg.get("spin")):
        return taken

    comp = components(pos, tris)

    for label, axle in axles(name).items():
        wheel = Glb(os.path.join(folder, f"wheel{label}.glb")).attributes()["POSITION"]
        reach = float(np.hypot(wheel[:, 1], wheel[:, 2]).max())
        half = float(np.abs(wheel[:, 0]).max())
        pick = np.zeros(len(tris), bool)

        for c in np.unique(comp):
            part = comp == c
            v = pos[tris[part].reshape(-1)]
            r = np.hypot(v[:, 1] - axle[1], v[:, 2] - axle[2])

            if r.max() > reach * 1.02 or np.abs(v[:, 0]).max() > half * 1.3:
                continue

            if cfg.get("spokes") and np.abs(v[:, 0]).max() < 0.036 and r.min() > 0.03:
                pick |= part
                continue

            if label in cfg.get("spin", []):
                tri = pos[tris[part]]
                mids = np.concatenate([tri.mean(1), (tri + np.roll(tri, 1, 1)).reshape(-1, 3) / 2, v])
                rm = np.hypot(mids[:, 1] - axle[1], mids[:, 2] - axle[2])
                angle = np.arctan2(mids[:, 1] - axle[1], mids[:, 2] - axle[2])[rm > r.max() * 0.3]
                cover = len(np.unique(((angle + np.pi) / (2 * np.pi) * 12).astype(int).clip(0, 11)))
                off = max(abs((v[:, 1].min() + v[:, 1].max()) / 2 - axle[1]), abs((v[:, 2].min() + v[:, 2].max()) / 2 - axle[2]))

                if cover >= 10 and off < 0.03 and r.max() > 0.05:
                    pick |= part

        if pick.any():
            taken[label] = (pick, axle)

    return taken


def raster(uv, values, tris, size):
    mask = np.zeros(size[::-1], bool)
    out = np.zeros((size[1], size[0], values.shape[1]), np.float32)
    scale = np.array(size, np.float64)

    for t in tris:
        a, b, c = uv[t] * scale
        lo = np.clip(np.floor(np.minimum(np.minimum(a, b), c) - 1.5), 0, scale - 1).astype(int)
        hi = np.clip(np.ceil(np.maximum(np.maximum(a, b), c) + 1.5), 0, scale - 1).astype(int)
        det = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])

        if abs(det) < 1e-9:
            continue

        xs, ys = np.meshgrid(np.arange(lo[0], hi[0] + 1) + 0.5, np.arange(lo[1], hi[1] + 1) + 0.5)
        w0 = ((b[1] - c[1]) * (xs - c[0]) + (c[0] - b[0]) * (ys - c[1])) / det
        w1 = ((c[1] - a[1]) * (xs - c[0]) + (a[0] - c[0]) * (ys - c[1])) / det
        w2 = 1 - w0 - w1
        slack = 1.0 / np.sqrt(abs(det))
        hit = (w0 >= -slack) & (w1 >= -slack) & (w2 >= -slack)
        value = np.stack([w0, w1, w2], -1) @ values[t]
        iy = (ys[hit] - 0.5).astype(int)
        ix = (xs[hit] - 0.5).astype(int)
        mask[iy, ix] = True
        out[iy, ix] = value[hit]

    return mask, out


def tyre_paint(pos, normal, reach, half):
    r = np.hypot(pos[:, 1], pos[:, 2]) / reach
    angle = np.arctan2(pos[:, 1], pos[:, 2])
    across = np.abs(pos[:, 0])
    side = np.abs(normal[:, 0]) > 0.65
    along = angle * reach
    chevron = np.mod((along + across * 1.4) / 0.052, 1.0)
    groove = ((chevron < 0.2) & (across > half * 0.16)) | (np.abs(across - half * 0.12) < 0.0045)
    edge = (chevron >= 0.2) & (chevron < 0.28) & (across > half * 0.16)
    tread = np.where(groove, 0.045, np.where(edge, 0.2, 0.135))
    ring = (np.abs(r - 0.8) < 0.008) | (np.abs(r - 0.935) < 0.007)
    dash = (np.abs(r - 0.865) < 0.016) & (np.mod(angle * 34 / (2 * np.pi), 1.0) < 0.42)
    wall = 0.11 + ring * 0.09 + dash * 0.055 + 0.03 * np.clip((r - 0.72) / 0.28, 0, 1)
    value = np.where(side, wall, tread)
    grain = np.sin(pos[:, 0] * 911) * np.sin(pos[:, 1] * 733) * np.sin(pos[:, 2] * 857)
    value = value * (1 + 0.12 * grain)

    return np.stack([value, value, value * 1.05], -1)


def tyre_surface(pos, normal, reach):
    r = np.hypot(pos[:, 1], pos[:, 2]) / reach
    side = np.abs(normal[:, 0]) > 0.65
    ring = (np.abs(r - 0.8) < 0.008) | (np.abs(r - 0.935) < 0.007)
    rough = np.where(side, 0.64 - 0.14 * ring, 0.86)

    return rough, np.zeros(len(pos))


def polygon(points, shape):
    x, y = points[:, 0], points[:, 1]
    result = np.zeros(len(points), bool)
    n = len(shape)

    for i in range(n):
        (x0, y0), (x1, y1) = shape[i], shape[(i + 1) % n]
        crosses = (y0 > y) != (y1 > y)
        at = x0 + (y - y0) / (y1 - y0 + 1e-12) * (x1 - x0)
        result ^= crosses & (x < at)

    return result


def lamp_paint(pos, lamp):
    if "circle" in lamp:
        cx, cy, radius = lamp["circle"]
        dx, dy = (pos[:, 0] - cx) / radius, (pos[:, 1] - cy) / radius
    else:
        shape = np.array(lamp["shape"])
        cx, cy = shape.mean(0)
        dx = (pos[:, 0] - cx) / (np.ptp(shape[:, 0]) * 0.55)
        dy = (pos[:, 1] - cy) / (np.ptp(shape[:, 1]) * 0.55)

    d = np.hypot(dx, dy)
    glass = np.array([0.93, 0.95, 0.97])
    deep = np.array([0.42, 0.5, 0.58])
    k = np.clip(d / 0.85, 0, 1)[:, None] ** 1.4
    col = glass * (1 - k) + deep * k
    col *= (0.9 + 0.1 * np.cos(d * 26))[:, None]
    flute = np.mod(dx * 5.5, 1.0) < 0.18
    col = np.where(flute[:, None], col * 0.86, col)
    bulb = np.hypot(dx, dy + 0.05) < 0.24
    col = np.where(bulb[:, None], np.array([1.0, 0.96, 0.82]), col)
    spark = np.hypot(dx + 0.38, dy - 0.36) < 0.15
    col = np.where(spark[:, None], np.array([1.0, 1.0, 1.0]), col)

    if "circle" in lamp:
        rim = (d > 0.84) & (d <= 1.02)
        col = np.where(rim[:, None], np.array([0.72, 0.74, 0.78]) * (0.8 + 0.25 * dy)[:, None], col)

    return np.clip(col, 0, 1)


def fix(name, folder):
    cfg = FIXES.get(name)

    if not cfg:
        return

    body = Glb(os.path.join(folder, "body.glb"))
    attrs = body.attributes()
    tris = body.triangles()
    pos = attrs["POSITION"]
    gone = removed_parts(cfg, pos, tris)
    taken = rotating_parts(cfg, name, folder, pos, tris)

    for label, (pick, axle) in taken.items():
        wheel = Glb(os.path.join(folder, f"wheel{label}.glb"))
        have = wheel.attributes()
        moved = tris[pick & ~gone]
        used, inverse = np.unique(moved, return_inverse=True)
        extra = {key: attrs[key][used].copy() for key in have}
        extra["POSITION"] = (extra["POSITION"] - axle.astype(np.float32)).astype(np.float32)
        base = len(have["POSITION"])
        merged = {key: np.concatenate([have[key], extra[key].astype(have[key].dtype)]) for key in have}
        wheel.store(merged, np.concatenate([wheel.triangles(), inverse.reshape(-1, 3) + base]))
        wheel.save()
        gone |= pick
        print("SPIN", name, label, len(moved), "triangles moved onto the wheel")

    if gone.any():
        print("REMOVED", name, int(gone.sum()), "triangles")
        tris = tris[~gone]
        body.store(attrs, tris)

    for level in ("lod1", "lod2"):
        path = os.path.join(folder, f"body.{level}.glb")

        if (cfg.get("drop") or cfg.get("cut")) and os.path.exists(path):
            low = Glb(path)
            a = low.attributes()
            t = low.triangles()
            drop = removed_parts(cfg, a["POSITION"], t)

            if drop.any():
                low.store(a, t[~drop])
                low.save()

    if cfg.get("tyres") or cfg.get("lamps"):
        attrs = body.attributes()
        tris = body.triangles()
        img = body.image()
        albedo = np.asarray(img).astype(np.float32) / 255
        mat_path = os.path.join(folder, "body.mat.png")
        mat = np.asarray(Image.open(mat_path).convert("RGB")).astype(np.float32) / 255 if os.path.exists(mat_path) else None

        def paint(uv, values, faces, shade, surface):
            for target, which in ((albedo, "colour"), (mat, "surface")):
                if target is None:
                    continue

                mask, data = raster(uv, values, faces, (target.shape[1], target.shape[0]))

                if not mask.any():
                    continue

                if which == "colour":
                    old = target[mask] @ np.array([0.2126, 0.7152, 0.0722], np.float32)
                    keep = np.clip(old / max(float(np.median(old)), 1e-3), 0.55, 1.15)[:, None] if callable(surface) else 1.0
                    target[mask] = np.clip(shade(data[mask]) * keep, 0, 1)
                elif callable(surface):
                    target[mask, 0], target[mask, 1] = surface(data[mask])
                else:
                    target[mask, 0], target[mask, 1] = surface

        for lamp in cfg.get("lamps", []):
            p = attrs["POSITION"]
            centre = p[tris].mean(1)
            forward = attrs["NORMAL"][tris].mean(1)[:, 2] > lamp.get("front", 0.1)

            if "circle" in lamp:
                cx, cy, radius = lamp["circle"]
                area = np.hypot(centre[:, 0] - cx, centre[:, 1] - cy) < radius
            else:
                area = polygon(centre[:, :2], lamp["shape"])

            near = area & (centre[:, 2] > 0.35)
            deepest = centre[near & forward, 2].max()
            faces = tris[near & forward & (centre[:, 2] > deepest - 0.11)]
            uv = attrs["TEXCOORD_0"]
            paint(uv, p, faces, lambda q, lamp=lamp: lamp_paint(q, lamp), (0.07, 0.3))
            print("LAMP", name, len(faces), "triangles")

        if cfg.get("tyres"):
            for label in ("F", "R"):
                wheel = Glb(os.path.join(folder, f"wheel{label}.glb"))
                a = wheel.attributes()
                t = wheel.triangles()
                p = a["POSITION"]
                radius = np.hypot(p[:, 1], p[:, 2])
                reach = float(radius.max())
                faces = t[radius[t].min(1) > reach * cfg.get("tyre_in", 0.74)]
                half = float(np.abs(p[faces.reshape(-1), 0]).max())
                values = np.concatenate([p, a["NORMAL"]], 1)
                paint(a["TEXCOORD_0"], values, faces, lambda q: tyre_paint(q[:, :3], q[:, 3:], reach, half), lambda q: tyre_surface(q[:, :3], q[:, 3:], reach))
                print("TYRE", name, label, len(faces), "triangles")

        body.set_image(Image.fromarray(np.clip(albedo * 255 + 0.5, 0, 255).astype(np.uint8)))

        if mat is not None:
            Image.fromarray(np.clip(mat * 255 + 0.5, 0, 255).astype(np.uint8)).save(mat_path)

    body.save()
    env = dict(os.environ, ETC_MAX=os.environ.get("ETC_MAX", "1024"))
    subprocess.run([sys.executable, os.path.join(repo, "tools", "etcpack.py"), os.path.join(folder, "body.glb")], check=True, env=env)

    if os.path.exists(os.path.join(folder, "body.mat.png")):
        subprocess.run([sys.executable, os.path.join(here, "pbrpack.py"), os.path.join(folder, "body.mat.png")], check=True)


for folder in sys.argv[1:]:
    fix(os.path.basename(os.path.normpath(folder)), folder)
