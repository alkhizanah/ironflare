"""Shared surface finish for held weapons and characters, painted from baked surface maps.

Bake the maps first with surfacemaps.py, then run this on the pristine GLBs. Output images keep
their resolution and stay within the byte size of the GLB they replace.
"""

import argparse
import io
import json
import struct
from pathlib import Path

import numpy as np
from PIL import Image


def read_glb(path):
    data = Path(path).read_bytes()
    size = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20 : 20 + size])
    return doc, bytearray(data[28 + size :])


def image_bytes(doc, blob, index):
    view = doc["bufferViews"][doc["images"][index]["bufferView"]]
    start = view.get("byteOffset", 0)
    return bytes(blob[start : start + view["byteLength"]])


def write_glb(doc, blob, replacements, path):
    payload = bytearray()
    for i, view in enumerate(doc["bufferViews"]):
        start = view.get("byteOffset", 0)
        content = replacements.get(i, blob[start : start + view["byteLength"]])
        payload.extend(bytes(-len(payload) % 4))
        view["byteOffset"] = len(payload)
        view["byteLength"] = len(content)
        payload.extend(content)
    doc["buffers"][0]["byteLength"] = len(payload)
    payload.extend(bytes(-len(payload) % 4))
    header = json.dumps(doc, separators=(",", ":")).encode()
    header += b" " * (-len(header) % 4)
    Path(path).write_bytes(
        struct.pack("<4sIII4s", b"glTF", 2, 28 + len(header) + len(payload), len(header), b"JSON")
        + header
        + struct.pack("<I4s", len(payload), b"BIN\0")
        + payload
    )


def encode(img, budget):
    best = None
    for quality in (93, 91, 89, 87, 85, 83, 81, 78, 75, 72, 68, 64, 60):
        stream = io.BytesIO()
        img.save(stream, "JPEG", quality=quality, subsampling=0 if quality >= 85 else 2, optimize=True)
        best = stream.getvalue()
        if len(best) <= budget:
            return best, quality
    return best, 0


def ease(low, high, v):
    t = np.clip((v - low) / (high - low), 0, 1)
    return t * t * (3 - 2 * t)


def lum(c):
    return c @ np.array([0.2126, 0.7152, 0.0722], np.float32)


def hsv(c):
    mx = c.max(-1)
    mn = c.min(-1)
    d = mx - mn
    r, g, b = np.moveaxis(c, -1, 0)
    safe = np.maximum(d, 1e-6)
    h = np.where(mx == r, ((g - b) / safe) % 6, np.where(mx == g, (b - r) / safe + 2, (r - g) / safe + 4)) * 60
    return np.where(d < 1e-6, 0, h), d / np.maximum(mx, 1e-6), mx


def gauss(a, sigma):
    r = int(sigma * 3)
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2).astype(np.float32)
    k /= k.sum()
    p = np.pad(a, r, mode="edge")
    rows = sum(k[i] * p[:, i : i + a.shape[1]] for i in range(2 * r + 1))
    return sum(k[i] * rows[i : i + a.shape[0], :] for i in range(2 * r + 1))


def masked_blur(v, valid, radius):
    def blur(a):
        return gauss(a.astype(np.float32), radius)

    if v.ndim == 3:
        w = blur(valid)
        return np.stack([blur(v[..., k] * valid) for k in range(v.shape[-1])], -1) / np.maximum(w, 1e-4)[..., None]
    return blur(v * valid) / np.maximum(blur(valid), 1e-4)


def lattice(i, seed):
    h = (i[..., 0] * 73856093) ^ (i[..., 1] * 19349663) ^ (i[..., 2] * 83492791) ^ seed
    h = (h ^ (h >> 13)) * 1274126177
    return ((h ^ (h >> 16)) & 0xFFFF).astype(np.float32) / 65535.0


def vnoise(p, seed=0):
    i = np.floor(p).astype(np.int64)
    f = p - i
    u = f * f * (3 - 2 * f)
    out = 0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                w = (u[..., 0] if dx else 1 - u[..., 0]) * (u[..., 1] if dy else 1 - u[..., 1]) * (u[..., 2] if dz else 1 - u[..., 2])
                out = out + w * lattice(i + np.array([dx, dy, dz]), seed)
    return out


def fbm(p, octaves=3, seed=0):
    total, amp, norm = 0, 1.0, 0
    for k in range(octaves):
        total = total + amp * vnoise(p * (2.03**k), seed + k * 7919)
        norm += amp
        amp *= 0.5
    return total / norm


def load_maps(path, size):
    z = np.load(path)
    maps = {k: z[k].astype(np.float32) for k in z.files}
    h = maps["pos"].shape[0]
    if h != size:
        for k, v in maps.items():
            chans = v if v.ndim == 3 else v[..., None]
            up = np.stack(
                [np.asarray(Image.fromarray(chans[..., c]).resize((size, size), Image.Resampling.BILINEAR)) for c in range(chans.shape[-1])],
                -1,
            )
            maps[k] = up if v.ndim == 3 else up[..., 0]
    return maps


BARE = np.array([0.58, 0.59, 0.60], np.float32)
GRIME = np.array([0.80, 0.74, 0.64], np.float32)
COATINGS = {
    "black": None,
    "fde": np.array([0.50, 0.42, 0.31], np.float32),
    "od": np.array([0.30, 0.31, 0.23], np.float32),
}


COATS = {}


def tone(broad):
    return 0.06 + 0.28 * (1 - np.exp(-broad * 1.6))


def gun_rule(albedo, maps, coat="black", scale=1.0):
    a = albedo
    valid = (maps["valid"] > 0.5).astype(np.float32)
    ao_s = np.clip(maps["ao0"], 0, 1)
    ao_l = np.clip(maps["ao1"], 0, 1)
    edge = np.clip((1 - maps["edge"]) * 3.0, 0, 1)
    up = np.clip(maps["nrm"][..., 2], -1, 1)
    pos = maps["pos"]
    l = lum(a)
    hue, sat, _ = hsv(a)
    wood = ease(0.24, 0.40, sat) * ease(4, 12, hue) * (1 - ease(34, 44, hue)) * ease(0.08, 0.16, l)
    tinted = ease(0.12, 0.24, sat) * (1 - wood)
    neutral = np.clip(1 - wood - tinted, 0, 1)
    broad = masked_blur(l, valid, 9 * scale)
    mid = masked_blur(l, valid, 3.0 * scale)
    fine = masked_blur(l, valid, 0.7 * scale)
    relief = (fine - mid) / np.maximum(mid * 0.5 + 0.04, 0.04)
    ridge = ease(0.04, 0.24, relief)
    groove = ease(0.05, 0.40, -relief)
    detail = np.clip(fine / np.maximum(broad, 0.02), 0.45, 2.0)
    target = tone(broad)
    grey = np.array([0.985, 0.995, 1.02], np.float32) * target[..., None] * detail[..., None] ** 0.9
    polymer = 1 - ease(0.18, 0.34, broad)
    grey = grey * (1 + polymer[..., None] * np.array([0.03, 0.0, -0.035], np.float32))
    if COATINGS[coat] is not None:
        furniture = polymer * ease(0.06, 0.12, broad)
        grey = grey + (COATINGS[coat] * detail[..., None] ** 0.9 - grey) * furniture[..., None] * 0.9
    tint_col = a / np.maximum(l, 0.02)[..., None] * (target * detail ** 0.9)[..., None] * 1.15
    wood_col = a * (0.82 + 0.1 * detail[..., None])
    base = grey * neutral[..., None] + tint_col * tinted[..., None] + wood_col * wood[..., None]
    n_mid = fbm(pos * 70.0, 3, 23)
    n_wear = fbm(pos * 140.0, 3, 37)
    n_fine = fbm(pos * 700.0, 2, 11)
    axis = int(np.argmax(np.ptp(pos.reshape(-1, 3)[valid.reshape(-1) > 0], 0)))
    stretched = pos * 500.0
    stretched[..., axis] *= 0.05
    brushed = fbm(stretched, 2, 51)
    metal = (1 - polymer) * neutral
    grain = (n_fine - 0.5) * 0.12 * polymer * neutral + (brushed - 0.5) * 0.14 * metal
    base = base * (1 + grain + (n_mid - 0.5) * 0.12)[..., None]
    base = base * (1 - 0.65 * groove)[..., None]
    convex = edge * ease(0.6, 0.9, ao_s)
    cavity = (0.3 + 0.7 * ao_s ** 1.4) * (0.62 + 0.38 * ao_l)
    base = base * cavity[..., None]
    grime = np.clip((1 - ao_s) * 0.5 + groove * 0.35 + (n_mid - 0.55) * 0.3, 0, 1)
    base = base + (base * GRIME - base) * grime[..., None]
    top = 0.4 + 0.6 * ease(-0.3, 0.7, up)
    chip = ease(0.45, 0.72, n_wear)
    wear = np.clip(ridge * (0.55 + 0.45 * chip) + convex * (0.25 + 0.75 * chip), 0, 1) * top
    bare = BARE * (0.8 + 0.4 * n_wear[..., None])
    lift = base * 1.8 + 0.04
    worn = bare * neutral[..., None] + lift * (1 - neutral)[..., None]
    base = base + (worn - base) * np.clip(wear * 1.0, 0, 1)[..., None]
    spread = gauss(edge, 6 * scale)
    thin = np.clip(edge - spread * 0.85, 0, 1) * valid * (1 - ease(0.3, 0.55, spread))
    line = ease(0.06, 0.3, gauss(thin, 0.9 * scale) * 2.2)
    glint = line * (0.35 + 0.65 * ease(-0.2, 0.6, up)) * (0.7 + 0.3 * chip) * (1 - wood * 0.6)
    shine = BARE * (0.95 + 0.25 * n_wear[..., None])
    gleam = shine * neutral[..., None] + (base * 2.2 + 0.07) * (1 - neutral)[..., None]
    base = base + (gleam - base) * np.clip(glint * 0.9, 0, 1)[..., None]
    base = base * valid[..., None] + a * (1 - valid)[..., None]
    return np.clip(base, 0, 1)


DUST = np.array([0.62, 0.56, 0.47], np.float32)


def char_rule(albedo, maps, dye, dust_on=True):
    a = albedo
    valid = (maps["valid"] > 0.5).astype(np.float32)
    ao_s = np.clip(maps["ao0"], 0, 1)
    ao_l = np.clip(maps["ao1"], 0, 1)
    edge = np.clip((1 - maps["edge"]) * 2.5, 0, 1)
    up = np.clip(maps["nrm"][..., 2], -1, 1)
    pos = maps["pos"]
    cloth, gear, boot = np.moveaxis(dye, -1, 0)
    l = lum(a)
    mid = masked_blur(l, valid, 4.0)
    fine = masked_blur(l, valid, 1.0)
    relief = (fine - mid) / np.maximum(mid * 0.5 + 0.04, 0.04)
    ridge = ease(0.06, 0.35, relief)
    groove = ease(0.06, 0.45, -relief)
    z = pos[..., 2]
    floor = np.percentile(z[valid > 0], 0.5)
    height = z - floor
    n_mid = fbm(pos * 18.0, 3, 5)
    n_fine = fbm(pos * 260.0, 2, 9)
    weave = np.abs(np.sin(pos * 2 * np.pi / 0.006)).min(-1)
    rip = 1 - ease(0.0, 0.12, weave)
    hard = np.clip(gear + 0.6 * boot, 0, 1)
    soft = np.clip(1 - hard, 0, 1)
    base = a * (1 + ((n_mid - 0.5) * 0.16 + (n_fine - 0.5) * 0.10 * soft - rip * 0.05 * soft))[..., None]
    base = base * (1 - 0.45 * groove)[..., None]
    cavity_hard = (0.42 + 0.58 * ao_s ** 1.2) * (0.72 + 0.28 * ao_l)
    cavity_soft = (0.62 + 0.38 * ao_s) * (0.84 + 0.16 * ao_l)
    cavity = cavity_hard * hard + cavity_soft * soft
    base = base * cavity[..., None]
    convex = edge * ease(0.6, 0.9, ao_s) * hard
    scuff = ease(0.48, 0.72, fbm(pos * 60.0, 3, 41))
    lift = np.clip((ridge * 0.6 + convex * 0.8) * (0.45 + 0.55 * scuff) * (0.5 + 0.5 * ease(-0.4, 0.6, up)), 0, 1)
    base = base + (base * 1.55 + 0.035 - base) * lift[..., None] * 0.8
    dust = np.clip((1 - ease(0.05, 0.45, height)) * 0.55 + ease(0.55, 0.95, up) * 0.18 * soft, 0, 1)
    dust = dust * (0.5 + 0.7 * n_mid) * dust_on
    dusty = base + (DUST * (0.55 + 0.45 * lum(base)[..., None]) - base) * 0.4
    base = base + (dusty - base) * np.clip(dust, 0, 1)[..., None]
    _, sat_now, _ = hsv(np.clip(base, 0, 1))
    loud = ease(0.32, 0.65, masked_blur(sat_now, valid, 10.0)) * 0.42
    grey_now = lum(base)[..., None] * np.ones(3, np.float32)
    base = base + (grey_now - base) * loud[..., None]
    base = base * valid[..., None] + a * (1 - valid)[..., None]
    return np.clip(base, 0, 1)


def run_chars(source, bakes, out, names):
    import struct as st

    for name in names:
        path = Path(source) / f"{name}.glb"
        doc, blob = read_glb(path)
        src = Image.open(io.BytesIO(image_bytes(doc, blob, 0))).convert("RGB")
        rgb = np.asarray(src, np.float32) / 255
        size = rgb.shape[0]
        maps = load_maps(Path(bakes) / name / "img0.npz", size)
        mask_img = Image.open(Path(source) / f"{name}.mask.png").convert("RGB")
        dye = np.asarray(mask_img.resize((size, size), Image.Resampling.BILINEAR), np.float32) / 255
        done = Image.fromarray(np.rint(char_rule(rgb, maps, dye) * 255).astype(np.uint8))
        budget = path.stat().st_size - len(image_bytes(doc, blob, 0))
        target = Path(out) / f"{name}.glb"
        data, quality = encode(done, path.stat().st_size - budget - 2048)
        write_glb(doc, blob, {doc["images"][0]["bufferView"]: data}, target)
        decoded = Image.open(io.BytesIO(data)).convert("RGB")
        with open(Path(source) / f"{name}.m1.etc", "rb") as f:
            _, w, _ = st.unpack("<4sHH", f.read(8))
        etc_write(decoded, Path(out) / f"{name}.m1.etc", w)
        l = np.asarray(decoded.resize(mask_img.size, Image.Resampling.BOX), np.float32) @ np.array((0.3, 0.59, 0.11), np.float32)
        regions = np.asarray(mask_img, np.float32) / 255
        means = (l[..., None] * regions).sum((0, 1)) / np.maximum(regions.sum((0, 1)), 1e-6) / 255
        (Path(out) / f"{name}.parts").write_bytes(st.pack("<3f", *means))
        print(name, "bytes", target.stat().st_size, "was", path.stat().st_size, "q", quality, flush=True)


def run_hands(source, out, names):
    import struct as st

    mask_img = Image.open(Path(source) / "vmhands.mask.png").convert("RGB")
    for name in names:
        path = Path(source) / f"vmhands_{name}.jpg"
        src = Image.open(path).convert("RGB")
        rgb = np.asarray(src, np.float32) / 255
        size = rgb.shape[0]
        v, u = np.mgrid[0:size, 0:size].astype(np.float32) / size
        maps = {
            "valid": np.ones((size, size), np.float32),
            "ao0": np.ones((size, size), np.float32),
            "ao1": np.ones((size, size), np.float32),
            "edge": np.ones((size, size), np.float32),
            "nrm": np.zeros((size, size, 3), np.float32),
            "pos": np.stack([u * 0.6, v * 0.6, np.full_like(u, 0.5)], -1),
        }
        dye = np.asarray(mask_img.resize((size, size), Image.Resampling.BILINEAR), np.float32) / 255
        done = Image.fromarray(np.rint(char_rule(rgb, maps, dye, False) * 255).astype(np.uint8))
        data, quality = encode(done, path.stat().st_size)
        (Path(out) / path.name).write_bytes(data)
        decoded = Image.open(io.BytesIO(data)).convert("RGB")
        with open(Path(source) / f"vmhands_{name}.etc", "rb") as f:
            _, w, _ = st.unpack("<4sHH", f.read(8))
        etc_write(decoded, Path(out) / f"vmhands_{name}.etc", w)
        l = np.asarray(decoded.resize(mask_img.size, Image.Resampling.BOX), np.float32) @ np.array((0.3, 0.59, 0.11), np.float32)
        regions = np.asarray(mask_img, np.float32) / 255
        means = (l[..., None] * regions).sum((0, 1)) / np.maximum(regions.sum((0, 1)), 1e-6) / 255
        (Path(out) / f"vmhands_{name}.parts").write_bytes(st.pack("<3f", *means))
        print(name, "hands", len(data), "was", path.stat().st_size, "q", quality, flush=True)


def accessor(doc, blob, index):
    a = doc["accessors"][index]
    v = doc["bufferViews"][a["bufferView"]]
    width = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[a["type"]]
    kind = {5121: np.uint8, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}[a["componentType"]]
    start = v.get("byteOffset", 0) + a.get("byteOffset", 0)
    return np.frombuffer(blob, kind, a["count"] * width, start).reshape(a["count"], width), start


def canonical(points, frame=None):
    ref = points if frame is None else frame
    lo, hi = ref.min(0), ref.max(0)
    order = np.argsort(-(hi - lo))
    return (points - (lo + hi) / 2)[:, order]


def nearest(query, cloud):
    out = np.empty(len(query), np.int64)
    dist = np.empty(len(query), np.float32)
    for i in range(0, len(query), 256):
        d = ((query[i : i + 256, None, :] - cloud[None, :, :]) ** 2).sum(-1)
        out[i : i + 256] = d.argmin(1)
        dist[i : i + 256] = d.min(1)
    return out, dist


def body_samples(doc, blob, images, sigma):
    pos, uv, img = [], [], []
    for m in doc["meshes"]:
        for prim in m["primitives"]:
            attrs = prim["attributes"]
            if "TEXCOORD_0" not in attrs:
                continue
            mat = doc["materials"][prim.get("material", 0)]
            tex = mat.get("pbrMetallicRoughness", {}).get("baseColorTexture")
            if tex is None:
                continue
            p, _ = accessor(doc, blob, attrs["POSITION"])
            t, _ = accessor(doc, blob, attrs["TEXCOORD_0"])
            pos.append(p.astype(np.float32))
            uv.append(t.astype(np.float32))
            img.append(np.full(len(p), doc["textures"][tex["index"]]["source"]))
    return np.concatenate(pos), np.concatenate(uv), np.concatenate(img)


def sample(images, uv, img):
    out = np.zeros((len(uv), 3), np.float32)
    for k, im in enumerate(images):
        sel = img == k
        if not sel.any():
            continue
        h, w = im.shape[:2]
        x = np.clip((uv[sel, 0] % 1.0) * w, 0, w - 1).astype(int)
        y = np.clip((uv[sel, 1] % 1.0) * h, 0, h - 1).astype(int)
        out[sel] = im[y, x]
    return out


def blurred_images(doc, blob, sigma):
    out = []
    for i in range(len(doc.get("images", []))):
        a = np.asarray(Image.open(io.BytesIO(image_bytes(doc, blob, i))).convert("RGB"), np.float32) / 255
        out.append(np.stack([gauss(a[..., c], sigma) for c in range(3)], -1))
    return out


def run_lods(old_dir, new_dir, out, stems):
    for stem in stems:
        old_doc, old_blob = read_glb(Path(old_dir) / f"{stem}.glb")
        new_doc, new_blob = read_glb(Path(new_dir) / f"{stem}.glb")
        old_imgs = blurred_images(old_doc, old_blob, 6)
        new_imgs = blurred_images(new_doc, new_blob, 6)
        pos, uv, img = body_samples(new_doc, new_blob, new_imgs, 6)
        fresh = sample(new_imgs, uv, img)
        old_l = lum(sample(old_imgs, uv, img))
        every = np.concatenate([accessor(new_doc, new_blob, p["attributes"]["POSITION"])[0] for m in new_doc["meshes"] for p in m["primitives"]]).astype(np.float32)
        body = canonical(pos, every)
        pick = np.random.default_rng(1).choice(len(body), min(len(body), 6000), replace=False)
        body = body[pick]
        fresh = fresh[pick]
        old_l = old_l[pick]
        for lod in ("lod1", "lod2"):
            path = Path(old_dir) / f"{stem}.{lod}.glb"
            if not path.exists():
                continue
            doc, blob = read_glb(path)
            blob = bytearray(blob)
            prims = [p for m in doc["meshes"] for p in m["primitives"] if "COLOR_0" in p["attributes"]]
            lpos = np.concatenate([accessor(doc, blob, p["attributes"]["POSITION"])[0] for p in prims]).astype(np.float32)
            base = canonical(lpos)
            best = None
            probe = base[:: max(1, len(base) // 400)]
            for flips in np.array(np.meshgrid([1, -1], [1, -1], [1, -1])).T.reshape(-1, 3):
                _, d = nearest(probe * flips, body)
                if best is None or d.mean() < best[0]:
                    best = (d.mean(), flips)
            idx, _ = nearest(base * best[1], body)
            at = 0
            for p in prims:
                col, start = accessor(doc, blob, p["attributes"]["COLOR_0"])
                n = len(col)
                k = idx[at : at + n]
                at += n
                shade = np.clip(lum(col[:, :3].astype(np.float32) / 255) / np.maximum(old_l[k], 0.02), 0.35, 1.8)
                rgb = np.clip(fresh[k] * shade[:, None] * 255, 0, 255)
                new = col.copy()
                new[:, :3] = np.rint(rgb).astype(np.uint8)
                blob[start : start + new.nbytes] = new.tobytes()
            Path(out).mkdir(parents=True, exist_ok=True)
            write_glb(doc, bytes(blob), {}, Path(out) / path.name)
            print(stem, lod, "fit", round(float(best[0]) ** 0.5, 4), flush=True)


def etc_write(im, path, size):
    import struct as st
    import etcpak

    im = im.convert("RGBA").resize((size, size), Image.Resampling.LANCZOS)
    chain = [im]
    while min(chain[-1].size) > 4:
        w, h = chain[-1].size
        chain.append(chain[-1].resize((max(4, w // 2), max(4, h // 2)), Image.Resampling.LANCZOS))
    out = bytearray(b"DFE2") + st.pack("<HHBB", size, size, len(chain), 0)
    for level in chain:
        w, h = level.size
        data = etcpak.compress_etc2_rgb(level.tobytes(), w, h)
        out += st.pack("<I", len(data)) + data
    Path(path).write_bytes(out)


GUN_ROUGHNESS = 0.72
GUN_METALLIC = 0.4


def set_factors(doc):
    for m in doc.get("materials", []):
        p = m.setdefault("pbrMetallicRoughness", {})
        p["roughnessFactor"] = GUN_ROUGHNESS
        p["metallicFactor"] = GUN_METALLIC


def run_sharp(source, bakes, out, names):
    for stem in names:
        doc, blob = read_glb(Path(source) / f"{stem}.glb")
        src = Image.open(io.BytesIO(image_bytes(doc, blob, 0))).convert("RGB")
        big = src.resize((2048, 2048), Image.Resampling.LANCZOS)
        rgb = np.asarray(big, np.float32) / 255
        maps = load_maps(Path(bakes) / stem / "img0.npz", 2048)
        if "ao0" not in maps:
            soft = load_maps(Path(bakes).parent / "bake" / stem / "img0.npz", 2048)
            maps["ao0"], maps["ao1"] = soft["ao0"], soft["ao1"]
        done = Image.fromarray(np.rint(gun_rule(rgb, maps, "black", 2.0) * 255).astype(np.uint8))
        done.save(Path(out) / f"{stem}.hi.jpg", "JPEG", quality=90, subsampling=0, optimize=True)
        etc_write(done, Path(out) / f"{stem}.hi.etc", 2048)
        print(stem, "hi", (Path(out) / f"{stem}.hi.jpg").stat().st_size, flush=True)


def run_guns(source, bakes, out, budget_dir, coats):
    for path in sorted(Path(source).glob("*.glb")):
        stem = path.stem
        maps_dir = Path(bakes) / stem
        if not maps_dir.is_dir():
            continue
        doc, blob = read_glb(path)
        replacements = {}
        for index, im in enumerate(doc.get("images", [])):
            maps_path = maps_dir / f"img{index}.npz"
            if not maps_path.exists():
                continue
            src = Image.open(io.BytesIO(image_bytes(doc, blob, index)))
            has_alpha = "A" in src.getbands() and src.getchannel("A").getextrema()[0] < 255
            rgb = np.asarray(src.convert("RGB"), np.float32) / 255
            maps = load_maps(maps_path, rgb.shape[0])
            if stem.startswith(("Optic_", "Sight_")):
                glass = ease(0.12, 0.3, rgb.max(-1) - rgb.min(-1))
                done = gun_rule(rgb, maps, "black")
                done = done + (rgb - done) * glass[..., None]
            else:
                done = gun_rule(rgb, maps, coats.get(stem, "black"))
            img = Image.fromarray(np.rint(done * 255).astype(np.uint8))
            view = im["bufferView"]
            if has_alpha:
                img.putalpha(src.getchannel("A"))
                stream = io.BytesIO()
                img.save(stream, "PNG", optimize=True)
                replacements[view] = stream.getvalue()
                im["mimeType"] = "image/png"
                continue
            replacements[view] = img
        target = Path(budget_dir) / path.name
        budget = target.stat().st_size if target.exists() else path.stat().st_size
        fixed = sum(len(v) for v in replacements.values() if isinstance(v, bytes))
        others = sum(doc["bufferViews"][i]["byteLength"] for i in range(len(doc["bufferViews"])) if i not in replacements)
        pending = [k for k, v in replacements.items() if not isinstance(v, bytes)]
        spare = budget - others - fixed - 4096
        pixels = sum(replacements[k].size[0] * replacements[k].size[1] for k in pending) or 1
        used = 0
        for k in pending:
            share = spare * replacements[k].size[0] * replacements[k].size[1] / pixels
            data, quality = encode(replacements[k], int(share))
            replacements[k] = data
            used = max(used, quality)
        for i, im in enumerate(doc.get("images", [])):
            if im["bufferView"] in pending:
                im["mimeType"] = "image/jpeg"
        set_factors(doc)
        write_glb(doc, blob, replacements, Path(out) / path.name)
        near = Path(budget_dir) / f"{stem}.near.glb"
        if near.exists():
            near_doc, near_blob = read_glb(near)
            set_factors(near_doc)
            write_glb(near_doc, near_blob, {}, Path(out) / near.name)
        print(stem, "bytes", (Path(out) / path.name).stat().st_size, "budget", budget, "q", used, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kind", choices=["guns", "chars", "sharp", "hands", "lods"])
    parser.add_argument("source", type=Path)
    parser.add_argument("bakes", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("budget", type=Path)
    parser.add_argument("names", nargs="*")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    if args.kind == "lods":
        run_lods(args.source, args.bakes, args.out, args.names)
    elif args.kind == "hands":
        run_hands(args.source, args.out, args.names)
    elif args.kind == "sharp":
        run_sharp(args.source, args.bakes, args.out, args.names)
    elif args.kind == "chars":
        run_chars(args.source, args.bakes, args.out, args.names)
    else:
        run_guns(args.source, args.bakes, args.out, args.budget, COATS)
