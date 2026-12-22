import io, json, os, struct, sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

LUMA = np.array([0.3, 0.59, 0.11], np.float32)


def read(path):
    b = open(path, "rb").read()
    n = struct.unpack("<I", b[12:16])[0]

    return json.loads(b[20 : 20 + n]), b[28 + n :]


def raw(d, b, i):
    a = d["accessors"][i]
    v = d["bufferViews"][a["bufferView"]]
    t = {5120: "i1", 5121: "u1", 5122: "<i2", 5123: "<u2", 5125: "<u4", 5126: "<f4"}[a["componentType"]]
    w = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}[a["type"]]
    at = v.get("byteOffset", 0) + a.get("byteOffset", 0)
    size = np.dtype(t).itemsize * w
    step = v.get("byteStride", size)
    buf = np.frombuffer(b, "u1", (a["count"] - 1) * step + size, at)
    rows = np.lib.stride_tricks.as_strided(buf, (a["count"], size), (step, 1))

    return np.frombuffer(rows.tobytes(), t).reshape(-1, w)


def hue_weight(rgb, target, width=0.13):
    hsv = np.asarray(Image.fromarray(rgb).convert("HSV"), np.float32) / 255
    d = np.abs(hsv[..., 0] - target)
    d = np.minimum(d, 1 - d)

    return np.clip((width - d) / 0.04, 0, 1) * np.clip((hsv[..., 1] - 0.13) / 0.08, 0, 1) * np.clip((hsv[..., 2] - 0.25) / 0.1, 0, 1)


def means(rgb, m):
    y = rgb.astype(np.float32) / 255 @ LUMA

    return [float((y * m[..., k]).sum() / max(m[..., k].sum(), 1e-6)) or 0.5 for k in range(3)]


def save(m, size, stem):
    Image.fromarray((m * 255).astype(np.uint8)).resize(size, Image.BOX).save(stem + ".png", optimize=True)


def body(glb, stem, hue):
    d, b = read(glb)
    p = d["meshes"][0]["primitives"][0]
    at = p["attributes"]
    uv, J, W = (raw(d, b, at[k]) for k in ("TEXCOORD_0", "JOINTS_0", "WEIGHTS_0"))
    tri = raw(d, b, p["indices"]).astype(int).reshape(-1, 3)
    names = [d["nodes"][i]["name"][4:] for i in d["skins"][0]["joints"]]
    dom = J[np.arange(len(J)), W.argmax(1)]
    kind = np.array([3 if n.startswith(("hand", "foot", "toe", "f_", "thumb")) else 4 if n.startswith("head") else 2 if n.startswith(("thigh", "shin")) else 1 for n in names])[dom]
    kind = np.where((kind == 2) & (raw(d, b, at["POSITION"])[:, 1] < 0.17), 3, kind)
    v = d["bufferViews"][d["images"][0]["bufferView"]]
    im = Image.open(io.BytesIO(b[v.get("byteOffset", 0) : v.get("byteOffset", 0) + v["byteLength"]])).convert("RGB").resize((1024, 1024), Image.BOX)
    zone = Image.new("L", im.size)
    draw = ImageDraw.Draw(zone)

    for t in tri:
        k = np.bincount(kind[t]).argmax()
        draw.polygon([tuple(q) for q in uv[t] * 1024], fill=int(k), outline=int(k))

    zone = np.asarray(zone.filter(ImageFilter.MaxFilter(5)))
    rgb = np.asarray(im)
    y = rgb.astype(np.float32) / 255 @ LUMA
    tone = hue_weight(rgb, hue)
    dark = np.clip((0.42 - y) / 0.08, 0, 1)
    white = np.clip((y - 0.72) / 0.08, 0, 1) * (1 - tone)
    m = np.zeros((1024, 1024, 3), np.float32)
    m[..., 0] = tone * ((zone == 1) | (zone == 2))
    m[..., 1] = dark * (1 - tone) * ((zone == 2) | (zone == 4))
    m[..., 2] = (1 - white) * (zone == 3)
    save(m, (512, 512), stem + ".mask")
    open(stem + ".parts", "wb").write(struct.pack("<3f", *means(rgb, m)))
    print(stem, "cover", m.mean((0, 1)).round(3), "means", np.round(means(rgb, m), 3))


def card(png, stem, hue):
    im = Image.open(png).convert("RGBA")
    a = np.asarray(im, np.float32)[..., 3:] / 255
    rgb = np.asarray(im.convert("RGB"))
    m = np.zeros(rgb.shape, np.float32)
    m[..., 0] = hue_weight(rgb, hue)
    m[..., 1] = np.clip((0.42 - rgb.astype(np.float32) / 255 @ LUMA) / 0.08, 0, 1) * (1 - m[..., 0])
    m *= a > 0.5
    save(m, (im.width // 4, im.height // 4), stem + ".card.mask")
    open(stem + ".card.parts", "wb").write(struct.pack("<3f", *means(rgb, m)))


if __name__ == "__main__":
    folder, name, hue = sys.argv[1], sys.argv[2], float(sys.argv[3])
    stem = os.path.join(folder, name)
    body(stem + ".glb", stem, hue)
    card(stem + ".card.png", stem, hue)
    hands = np.asarray(Image.open(os.path.join(folder, "vmhands_" + name + ".jpg")).convert("RGB"))
    part = np.asarray(Image.open(sys.argv[4]).convert("RGB").resize(hands.shape[1::-1]), np.float32) / 255
    open(os.path.join(folder, "vmhands_" + name + ".parts"), "wb").write(struct.pack("<3f", *means(hands, part)))
