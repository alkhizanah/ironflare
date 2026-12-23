import json
import os
import shutil
import struct
import sys

sys.path.insert(0, os.environ.get("PYLIB", os.path.expanduser("~/.cache/battle/pylib")))

import etcpak
import numpy as np
from PIL import Image, ImageFilter

desktop = (3456, 1440)
phone = (2304, 960)
anchor = (0.301, 0.847)
canvas, wood, planks = 183, 88, 32
CAMP = (
    ("walltent", "forest/walltent.glb", {canvas: (82, 71, 49)}),
    ("tent", "forest/tent.glb", {canvas: (68, 72, 45)}),
    ("crate", "frontier/crate.glb", {canvas: (72, 74, 44), wood: (66, 70, 42)}),
    ("chest", "frontier/box.glb", {canvas: (96, 83, 57), wood: (88, 76, 51), planks: (88, 76, 51)}),
)


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)

    return t * t * (3 - 2 * t)


def grade(im):
    sharp = np.asarray(im.filter(ImageFilter.GaussianBlur(0.7)), dtype=np.float32) / 255
    soft = np.asarray(im.filter(ImageFilter.GaussianBlur(1.7)), dtype=np.float32) / 255
    w, h = im.size
    u = np.linspace(0, 1, w, dtype=np.float32)[None, :, None]
    y = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
    near = smooth(0.74, 0.84, y)
    c = soft + (sharp - soft) * near
    luma = np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    lum = (c @ luma)[..., None]
    c = lum + (c - lum) * (0.7 + 0.14 * smooth(0.55, 0.75, y))
    sky = smooth(0.46, 0.18, y) * smooth(0.32, 0.55, lum)
    c = c * (1 - sky * 0.1) - 0.2 * smooth(0.55, 0.95, lum) * smooth(0.46, 0.3, y)
    dull = smooth(0.58, 0.36, y)
    c = c + ((c @ luma)[..., None] - c) * 0.24 * dull
    far = np.array([0.78, 0.81, 0.9], dtype=np.float32)
    close = np.array([1.14, 0.99, 0.83], dtype=np.float32)
    c = c * (far + (close - far) * smooth(0.5, 0.72, y))
    c = c * (1 - 0.36 * smooth(0.34, 0.0, y))
    haze = np.array([0.44, 0.49, 0.58], dtype=np.float32)
    c = c + (haze - c) * 0.2 * np.exp(-(((y - 0.46) / 0.15) ** 2))
    dusk = np.array([0.2, 0.09, 0.0], dtype=np.float32)
    c = c + dusk * np.exp(-(((u - 0.4) / 0.24) ** 2 + ((y - 0.4) / 0.075) ** 2)) * smooth(0.28, 0.5, lum)
    glow = np.array([0.46, 0.52, 0.63], dtype=np.float32)
    lift = np.exp(-(((u - anchor[0]) / 0.085) ** 2 + ((y - 0.42) / 0.24) ** 2))
    c = c + (glow - c) * 0.2 * lift * (1 - near)
    c = np.clip(c, 0, 1)
    c = c + (c ** 0.78 - c) * smooth(0.34, 0.6, y)
    c = c + (c * c * (3 - 2 * c) - c) * 0.18
    reach = np.sqrt(((u - 0.42) / 0.56) ** 2 + ((y - 0.52) / 0.64) ** 2)
    c = c * (1 - 0.26 * smooth(0.55, 1.25, reach))
    c = c * (1 - 0.24 * smooth(0.9, 1.0, y))
    c = c + (np.random.default_rng(7).random((h, w, 1), dtype=np.float32) - 0.5) / 255

    return Image.fromarray((np.clip(c, 0, 1) * 255 + 0.5).astype(np.uint8), "RGB")


def home_skyline(construction, alpine):
    # Clean in-game stills. Construction: 2160x900, fov 62, DF_CAM=-22,-999,-26,0.92,0.10.
    # Alpine: 1600x900, DF_CAM=8,11,53,2.95,-0.14.
    if construction.size != (2160, 900) or alpine.size != (1600, 900):
        raise ValueError("Home skyline expects a 2160x900 Construction still and a 1600x900 Alpine still")

    width, height = construction.size
    ridge = alpine.crop((90, 0, 1570, 365)).resize((width, 455), Image.LANCZOS)
    mountains = Image.new("RGB", construction.size)
    mountains.paste(ridge, (0, 20))

    frame = np.asarray(construction, dtype=np.float32) / 255
    lightness = frame @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    blue = frame[:, :, 2] - frame[:, :, 0]
    cool = np.clip((blue - 0.032) / 0.13, 0, 1)
    pale = np.clip((lightness - 0.54) / 0.12, 0, 1)
    light = np.clip((lightness - 0.43) / 0.13, 0, 1)
    x = np.arange(width, dtype=np.float32)[None, :]
    y = np.arange(height, dtype=np.float32)[:, None]
    open_sky = np.clip(np.maximum((1120 - x) / 130, (x - 1690) / 150), 0, 1)
    matte = np.maximum(cool * 0.98, pale) * light * 0.84 * open_sky
    matte *= np.clip((465 - y) / 25, 0, 1) * np.clip((y - 24) / 65, 0, 1)
    mask = Image.fromarray((matte * 255 + 0.5).astype(np.uint8), "L").filter(ImageFilter.GaussianBlur(1))

    return Image.composite(mountains, construction, mask)


def home_dusk(im):
    w, h = im.size
    sharp = np.asarray(im, dtype=np.float32) / 255
    soft = np.asarray(im.filter(ImageFilter.GaussianBlur(1.9)), dtype=np.float32) / 255
    x = np.linspace(0, 1, w, dtype=np.float32)[None, :, None]
    y = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
    c = soft + (sharp - soft) * (0.18 + 0.44 * smooth(0.63, 1.0, y))
    luma = (c @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32))[..., None]
    sky = 1 - smooth(0.42, 0.69, y)
    zenith = smooth(0.46, 0.0, y)
    glow = np.exp(-((y - 0.37) / 0.24) ** 2 - ((x - 0.77) / 0.48) ** 2)
    source_warm = smooth(-0.08, 0.35, c[..., :1] - c[..., 2:])
    color = c * np.array([0.88, 0.83, 0.91], dtype=np.float32)
    color += (luma * np.array([0.56, 0.63, 0.82], dtype=np.float32) - color) * (0.41 + 0.39 * sky)
    color *= (1 - (0.36 + 0.21 * sky) * zenith) * (0.80 + 0.19 * glow)
    color += glow * sky * np.array([0.19, 0.06, 0.045], dtype=np.float32) * smooth(0.29, 0.75, luma)
    color += glow * sky * np.array([0.17, 0.063, 0.052], dtype=np.float32) * smooth(0.64, 0.91, luma)
    color += (1 - zenith) * (0.35 + 0.65 * glow) * (1.12 - sky) * source_warm * np.array([0.16, 0.065, -0.012], dtype=np.float32)
    haze = np.exp(-((y - 0.54) / 0.17) ** 2) * (0.38 + 0.62 * glow)
    color += haze * (np.array([0.45, 0.44, 0.57], dtype=np.float32) - color) * 0.21
    vignette = np.sqrt(((x - 0.56) / 0.65) ** 2 + ((y - 0.43) / 0.76) ** 2)
    color *= 1 - 0.23 * smooth(0.56, 1.25, vignette)

    return Image.fromarray((np.clip(color, 0, 1) * 255 + 0.5).astype(np.uint8), "RGB")


def ledge(source, target):
    data = bytearray(open(source, "rb").read())
    head = struct.unpack("<I", data[12:16])[0]
    doc = json.loads(data[20:20 + head])
    start = 28 + head

    def view(index, width, kind):
        acc = doc["accessors"][index]
        bv = doc["bufferViews"][acc["bufferView"]]
        at = start + bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
        size = np.dtype(kind).itemsize * width
        stride = bv.get("byteStride", size)

        return [at + i * stride for i in range(acc["count"])], acc

    for mesh in doc["meshes"]:
        for prim in mesh["primitives"]:
            spots, acc = view(prim["attributes"]["POSITION"], 3, "<f4")
            points = np.array([struct.unpack_from("<3f", data, s) for s in spots])
            cap = 0.86
            over = points[:, 1] > cap
            points[over, 1] = cap + (points[over, 1] - cap) * 0.1
            points *= np.array([0.56, 0.7, 0.62])
            indices, ia = view(prim["indices"], 1, "<u2")
            fmt = {5123: "<H", 5125: "<I"}[ia["componentType"]]
            order = np.array([struct.unpack_from(fmt, data, s)[0] for s in indices]).reshape(-1, 3)
            normals = np.zeros_like(points)
            a, b, c = (points[order[:, i]] for i in range(3))
            face = np.cross(b - a, c - a)

            for i in range(3):
                np.add.at(normals, order[:, i], face)

            normals /= np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-9)

            for s, p in zip(spots, points):
                struct.pack_into("<3f", data, s, *p)

            ns, _ = view(prim["attributes"]["NORMAL"], 3, "<f4")

            for s, n in zip(ns, normals):
                struct.pack_into("<3f", data, s, *n)

            acc["min"] = points.min(0).tolist()
            acc["max"] = points.max(0).tolist()

    text = json.dumps(doc, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    rest = bytes(data[20 + head:])
    out = b"glTF" + struct.pack("<II", 2, 20 + len(text) + len(rest)) + struct.pack("<I", len(text)) + b"JSON" + text + rest
    open(target, "wb").write(out)


def recolour(source, target, paints):
    data = bytearray(open(source, "rb").read())
    head = struct.unpack("<I", data[12:16])[0]
    doc = json.loads(data[20:20 + head])

    for mesh in doc["meshes"]:
        for prim in mesh["primitives"]:
            acc = doc["accessors"][prim["attributes"]["COLOR_0"]]
            bv = doc["bufferViews"][acc["bufferView"]]
            at = 28 + head + bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
            stride = bv.get("byteStride", 4)
            spots = at + np.arange(acc["count"])[:, None] * stride + np.arange(4)[None, :]
            raw = np.frombuffer(data, np.uint8)[spots]
            out = raw.astype(np.float32)

            for layer, colour in paints.items():
                pick = raw[:, 3] == layer

                if not pick.any():
                    continue

                lum = out[pick, :3] @ np.array([0.3, 0.59, 0.11], np.float32)
                ratio = (lum / max(lum.mean(), 1))[:, None] ** 0.75
                out[pick, :3] = ratio * np.array(colour, np.float32)

            np.frombuffer(data, np.uint8)[spots] = np.clip(out + 0.5, 0, 255).astype(np.uint8)

    open(target, "wb").write(data)
    ao = source[:-4] + ".ao"

    if os.path.exists(ao):
        shutil.copyfile(ao, target[:-4] + ".ao")


def tuft(target):
    rng = np.random.default_rng(11)
    sides, bands = 8, (0.0, 0.62, 1.12)
    points, colours, tris = [], [], []

    for blob in range(9):
        turn = blob * 2.4
        reach = 0.4 * np.sqrt(blob / 9)
        centre = np.array([np.cos(turn) * reach, 0, np.sin(turn) * reach])
        radius = rng.uniform(0.15, 0.23) * (1.15 - 0.4 * reach)
        tall = radius * rng.uniform(0.45, 0.7)
        shade = rng.uniform(0.9, 1.1)
        warm = rng.uniform(0, 1)
        low = np.array([58, 66, 34]) * shade
        high = (np.array([86, 96, 46]) * (1 - warm) + np.array([108, 98, 54]) * warm) * shade
        base = len(points)

        for k, lat in enumerate(bands):
            for i in range(sides):
                a = (i + 0.5 * k) / sides * np.pi * 2
                r = radius * np.cos(lat) * rng.uniform(0.86, 1.14)
                y = tall * np.sin(lat) * rng.uniform(0.9, 1.1) - 0.02 * (k == 0)
                points.append(centre + [np.cos(a) * r, y, np.sin(a) * r])
                colours.append(low + (high - low) * np.sin(lat))

        top = len(points)
        points.append(centre + [0, tall, 0])
        colours.append(high * 1.04)

        for k in range(len(bands) - 1):
            for i in range(sides):
                a, b = base + k * sides + i, base + k * sides + (i + 1) % sides
                tris += [(a, a + sides, b), (b, a + sides, b + sides)]

        for i in range(sides):
            a, b = base + 2 * sides + i, base + 2 * sides + (i + 1) % sides
            tris.append((a, top, b))

    pos = np.array(points, np.float32)
    order = np.array(tris, np.uint16)
    normals = np.zeros_like(pos)
    a, b, c = (pos[order[:, i]] for i in range(3))
    face = np.cross(b - a, c - a)

    for i in range(3):
        np.add.at(normals, order[:, i], face)

    normals /= np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-9)
    uv = np.stack((0.5 + (pos[:, 0] + pos[:, 2]) / 40, 0.5 + pos[:, 1] / 40), 1)
    rgba = np.full((len(pos), 4), 4, np.uint8)
    rgba[:, :3] = np.clip(np.array(colours) + 0.5, 0, 255).astype(np.uint8)
    parts = (pos, normals.astype(np.float32), (uv * 65535 + 0.5).astype(np.uint16), rgba, order.ravel())
    kinds = ((5126, "VEC3", False), (5126, "VEC3", False), (5123, "VEC2", True), (5121, "VEC4", True), (5123, "SCALAR", False))
    blob, views, accessors = bytearray(), [], []

    for array, (kind, shape, scaled) in zip(parts, kinds):
        raw = array.tobytes()
        views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": len(raw)})
        accessors.append({"bufferView": len(accessors), "componentType": kind, "count": len(array), "type": shape, "normalized": scaled})
        blob += raw + b"\0" * (-len(raw) % 4)

    accessors[0]["min"] = pos.min(0).tolist()
    accessors[0]["max"] = pos.max(0).tolist()
    doc = {
        "asset": {"version": "2.0"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0}],
        "meshes": [{"primitives": [{"attributes": {"POSITION": 0, "NORMAL": 1, "TEXCOORD_0": 2, "COLOR_0": 3}, "indices": 4, "material": 0}]}],
        "materials": [{"name": "kit", "pbrMetallicRoughness": {"metallicFactor": 0, "roughnessFactor": 1}}],
        "buffers": [{"byteLength": len(blob)}],
        "bufferViews": views,
        "accessors": accessors,
    }
    text = json.dumps(doc, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    out = b"glTF" + struct.pack("<II", 2, 28 + len(text) + len(blob)) + struct.pack("<I", len(text)) + b"JSON" + text + struct.pack("<I", len(blob)) + b"BIN\0" + bytes(blob)
    open(target, "wb").write(out)


def camp(source, folder):
    os.makedirs(folder, exist_ok=True)

    for name, kit, paints in CAMP:
        recolour(os.path.join(source, kit), os.path.join(folder, name + ".glb"), paints)

    tuft(os.path.join(folder, "tuft.glb"))


def etc(im, path):
    w, h = im.size
    data = etcpak.compress_etc2_rgb(im.convert("RGBA").tobytes(), w, h)

    with open(path, "wb") as out:
        out.write(b"DFE2" + struct.pack("<HHBBI", w, h, 1, 0, len(data)) + data)


if sys.argv[1] == "ledge":
    os.makedirs(os.path.dirname(sys.argv[3]), exist_ok=True)
    ledge(sys.argv[2], sys.argv[3])
    sys.exit()

if sys.argv[1] == "camp":
    camp(sys.argv[2], sys.argv[3])
    sys.exit()

if sys.argv[1] == "home":
    _, _, foreground, ridge, folder = sys.argv
    os.makedirs(folder, exist_ok=True)
    skyline = home_skyline(Image.open(foreground).convert("RGB"), Image.open(ridge).convert("RGB"))
    done = home_dusk(skyline)
    done.resize(desktop, Image.LANCZOS).save(os.path.join(folder, "home.jpg"), quality=88, optimize=True)
    etc(done.resize(phone, Image.LANCZOS), os.path.join(folder, "home.etc"))
    print("home plate written to", folder)
    sys.exit()

if sys.argv[1] in ("street", "yard"):
    _, kind, source, folder = sys.argv
    im = Image.open(source).convert("RGB")
    c = (np.asarray(im, dtype=np.float32) / 255) ** 2.2

    if kind == "street":
        y = np.linspace(0, 1, im.size[1], dtype=np.float32)[:, None, None]
        c = c * (0.62 - 0.27 * smooth(0.62, 0.95, y))
    else:
        y = np.linspace(0, 1, im.size[1], dtype=np.float32)[:, None, None]
        ground = smooth(0.62, 0.7, y)
        gray = (c * np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)).sum(axis=2, keepdims=True)
        c = c + (gray - c) * (0.42 * ground)
        c = c * (1 - 0.34 * ground)

    name = "background" if kind == "street" else "home"
    done = Image.fromarray((np.clip(c, 0, 1) ** (1 / 2.2) * 255 + 0.5).astype(np.uint8), "RGB")
    done.save(os.path.join(folder, name + ".jpg"), quality=84, optimize=True)
    etc(done.resize((1920, 800), Image.LANCZOS), os.path.join(folder, name + ".etc"))
    print(kind, "plate written to", folder)
    sys.exit()

source, folder = sys.argv[1], sys.argv[2]
os.makedirs(folder, exist_ok=True)
done = grade(Image.open(source).convert("RGB").resize(desktop, Image.LANCZOS))
done.save(os.path.join(folder, "background.jpg"), quality=88, optimize=True, progressive=False)
etc(done.resize(phone, Image.LANCZOS), os.path.join(folder, "background.etc"))
print("menu plate written to", folder)
