"""Build textured, alpha-card trees, bushes and their LOD and impostor files from Sketchfab sources."""
import argparse
import ctypes
import os
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

sys.path.insert(0, os.path.expanduser("~/.cache/battle/pylib"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import etcpak
from gltf import Source, png_bytes, write_glb
from kinds import KINDS, PACKS

ROOT = Path(__file__).resolve().parents[2]
PROPS = Path(os.environ.get("FOLIAGE_OUT", ROOT / "src/client/assets/props"))
CUT = 0.45
LEAF_MAX = 1024
BARK_MAX = 512
IMP_W, IMP_H = 128, 256
AA = 4


def split(parts):
    bark, leaves = [], []
    for p in parts:
        (leaves if p["material"].get("alphaMode") in ("MASK", "BLEND") else bark).append(p)
    return bark, leaves


def merge(parts):
    if not parts:
        return None
    out = {k: np.concatenate([p[k] for p in parts]) for k in ("pos", "nrm", "uv", "col")}
    base, idx = 0, []
    for p in parts:
        idx.append(p["idx"] + base)
        base += len(p["pos"])
    out["idx"] = np.concatenate(idx)
    out["material"] = parts[0]["material"]
    return out


def texture_path(src, material, slot):
    pbr = material["pbrMetallicRoughness"]
    tex = pbr["baseColorTexture"]["index"]
    source = src.doc["textures"][tex]["source"]
    path = Path(src.dir) / src.doc["images"][source]["uri"]
    if slot == "normal":
        path = path.with_name(path.name.replace("_baseColor", "_normal"))
        return path if path.exists() else None
    return path


def fit(image, cap):
    w, h = image.size
    k = min(1.0, cap / max(w, h))
    size = (max(4, int(w * k)), max(4, int(h * k)))
    return image if size == image.size else image.resize(size, Image.Resampling.LANCZOS)


def dilate(rgba):
    a = np.asarray(rgba, np.float32) / 255
    alpha = a[:, :, 3:4]
    keep = alpha > 0.02
    rgb = a[:, :, :3] * keep
    weight = keep.astype(np.float32)
    filled = rgb.copy()
    known = weight[:, :, 0] > 0
    acc_rgb, acc_w = rgb, weight
    for radius in (2, 4, 8, 16, 32, 64):
        im = Image.fromarray(np.uint8(np.clip(acc_rgb * 255, 0, 255)))
        wm = Image.fromarray(np.uint8(np.clip(acc_w[:, :, 0] * 255, 0, 255)))
        blurred = np.asarray(im.filter(ImageFilter.BoxBlur(radius)), np.float32) / 255
        bw = np.asarray(wm.filter(ImageFilter.BoxBlur(radius)), np.float32)[:, :, None] / 255
        fill = blurred / np.maximum(bw, 1e-4)
        todo = (~known) & (bw[:, :, 0] > 0.001)
        filled[todo] = fill[todo]
        known |= todo
        acc_rgb = filled * known[:, :, None]
        acc_w = known[:, :, None].astype(np.float32)
    mean = rgb.sum((0, 1)) / max(weight.sum(), 1)
    filled[~known] = mean
    out = np.concatenate([filled, alpha], axis=2)
    return Image.fromarray(np.uint8(np.clip(out * 255 + 0.5, 0, 255)), "RGBA")


def mip_chain(image, alpha):
    chain = [image]
    if not alpha:
        while min(chain[-1].size) > 4:
            w, h = chain[-1].size
            chain.append(chain[-1].resize((max(4, w // 2), max(4, h // 2)), Image.Resampling.BOX))
        return chain
    base = np.asarray(image, np.float32)
    target = (base[:, :, 3] > CUT * 255).mean()
    while min(chain[-1].size) > 4:
        w, h = chain[-1].size
        nxt = chain[-1].resize((max(4, w // 2), max(4, h // 2)), Image.Resampling.BOX)
        arr = np.asarray(nxt, np.float32).copy()
        a = arr[:, :, 3]
        lo, hi = 0.25, 8.0
        for _ in range(24):
            s = (lo + hi) / 2
            cover = (np.clip(a * s, 0, 255) > CUT * 255).mean()
            if cover < target:
                lo = s
            else:
                hi = s
        arr[:, :, 3] = np.clip(a * hi, 0, 255)
        chain.append(Image.fromarray(np.uint8(arr + 0.5), "RGBA"))
    return chain


def write_etc(path, image, alpha):
    image = image.convert("RGBA")
    w, h = image.size
    chain = mip_chain(image, alpha)
    out = bytearray(b"DFE2")
    out += struct.pack("<HHBB", w, h, len(chain), 1 if alpha else 0)
    for level in chain:
        data = level.tobytes()
        enc = etcpak.compress_etc2_rgba(data, *level.size) if alpha else etcpak.compress_etc2_rgb(data, *level.size)
        out += struct.pack("<I", len(enc)) + enc
    open(path, "wb").write(out)
    return len(out)


def islands(idx, count):
    parent = np.arange(count)

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for a, b, c in idx:
        ra, rb, rc = find(a), find(b), find(c)
        parent[rb] = ra
        parent[find(rc)] = ra
    roots = np.array([find(i) for i in range(count)])
    tri_root = roots[idx[:, 0]]
    groups = {}
    for t, r in enumerate(tri_root):
        groups.setdefault(r, []).append(t)
    return list(groups.values())


def thin_leaves(leaf, keep, grow, rng):
    groups = islands(leaf["idx"], len(leaf["pos"]))
    centre = leaf["pos"].mean(axis=0)
    scored = []
    for tris in groups:
        verts = np.unique(leaf["idx"][tris])
        c = leaf["pos"][verts].mean(axis=0)
        d = leaf["pos"][verts] - c
        area = np.ptp(d, axis=0).prod() ** (1 / 3) if len(verts) else 0
        outward = np.linalg.norm((c - centre)[[0, 2]]) + 0.5 * (c[1] - centre[1])
        scored.append((area * (1 + 0.15 * outward) * rng.uniform(0.7, 1.3), tris, verts, c))
    scored.sort(key=lambda s: -s[0])
    chosen = scored[: max(1, int(len(scored) * keep))]
    pos = leaf["pos"].copy()
    tri_keep = []
    for _, tris, verts, c in chosen:
        pos[verts] = c + (pos[verts] - c) * grow
        tri_keep.extend(tris)
    out = dict(leaf)
    out["pos"] = pos
    out["idx"] = leaf["idx"][np.array(sorted(tri_keep))]
    return compact(out)


def compact(p):
    used = np.unique(p["idx"])
    remap = np.full(len(p["pos"]), -1)
    remap[used] = np.arange(len(used))
    out = {k: p[k][used] for k in ("pos", "nrm", "uv", "col")}
    out["idx"] = remap[p["idx"]]
    out["material"] = p.get("material")
    return out


def meshopt():
    lib = ctypes.CDLL(os.path.expanduser("~/.cache/battle/libmeshopt.so"))
    lib.meshopt_simplify.restype = ctypes.c_size_t
    lib.meshopt_simplify.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_size_t, ctypes.c_size_t, ctypes.c_float, ctypes.c_uint, ctypes.c_void_p]
    return lib


def simplify(p, ratio, error):
    lib = meshopt()
    idx = np.ascontiguousarray(p["idx"].ravel().astype(np.uint32))
    pos = np.ascontiguousarray(p["pos"].astype(np.float32))
    out = np.zeros_like(idx)
    err = ctypes.c_float(0)
    target = int(len(idx) * ratio) // 3 * 3
    n = lib.meshopt_simplify(out.ctypes.data, idx.ctypes.data, len(idx), pos.ctypes.data, len(pos), 12, target, error, 0, ctypes.byref(err))
    q = dict(p)
    q["idx"] = out[:n].reshape(-1, 3).astype(np.int64)
    return compact(q)


def tint(col, spec, rng_seed, nrm=None):
    col = col.copy()
    rgb = col[:, :3]
    if "hue" in spec:
        lum = rgb @ np.array([0.3, 0.59, 0.11])
        ref = max(float(np.median(lum)), 1e-3)
        rgb = np.array(spec["hue"])[None, :] * (lum / ref)[:, None] ** spec.get("hue_contrast", 0.6)
        if "hue2" in spec:
            rng = np.random.default_rng(rng_seed)
            mix = rng.uniform(0, 1, len(rgb))[:, None] ** 2
            rgb = rgb * (1 - mix) + np.array(spec["hue2"])[None, :] * (lum / ref)[:, None] ** 0.6 * mix
    rgb = rgb * np.array(spec.get("mul", [1, 1, 1]))[None, :]
    col[:, :3] = np.clip(rgb, 0, 1)
    col[:, 3] = 1
    return col


def orient(p):
    idx = p["idx"].copy()
    pos, nrm = p["pos"], p["nrm"]
    face = np.cross(pos[idx[:, 1]] - pos[idx[:, 0]], pos[idx[:, 2]] - pos[idx[:, 0]])
    flip = (face * (nrm[idx[:, 0]] + nrm[idx[:, 1]] + nrm[idx[:, 2]])).sum(axis=1) < 0
    idx[flip] = idx[flip][:, [0, 2, 1]]
    return dict(p, idx=idx)


def oriented(prims, materials):
    return [orient(m) if materials[m["material"]].get("alphaMode") == "MASK" else m for m in prims]


def round_normals(leaf, amount):
    centre = leaf["pos"].mean(axis=0)
    centre[1] = leaf["pos"][:, 1].min() + np.ptp(leaf["pos"][:, 1]) * 0.45
    d = leaf["pos"] - centre
    d[:, 1] *= 0.6
    d = d / np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-6)
    n = leaf["nrm"] * (1 - amount) + d * amount + np.array([0, 0.25, 0])
    leaf["nrm"] = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-6)


def snow_cover(leaf, amount, rng):
    p, idx = leaf["pos"], leaf["idx"]
    face = np.cross(p[idx[:, 1]] - p[idx[:, 0]], p[idx[:, 2]] - p[idx[:, 0]])
    face = np.abs(face[:, 1]) / np.maximum(np.linalg.norm(face, axis=1), 1e-9)
    up = np.zeros(len(p))
    hits = np.zeros(len(p))
    for k in range(3):
        np.add.at(up, idx[:, k], face)
        np.add.at(hits, idx[:, k], 1)
    up = up / np.maximum(hits, 1)
    height = (p[:, 1] - p[:, 1].min()) / max(np.ptp(p[:, 1]), 1e-3)
    noise = rng.uniform(0.85, 1.0, len(p))
    cover = np.clip((up - 0.3) * 2.0, 0, 1) * (0.55 + 0.45 * height) * noise * amount
    return np.clip(cover, 0, 1)


def frost(image, amount):
    a = np.asarray(image, np.float32) / 255
    solid = a[..., 3] > 0.5
    lum = a[..., :3] @ np.array([0.3, 0.59, 0.11])
    peak = max(float(np.percentile(lum[solid], 92)), 1e-3)
    green = a[..., :3][solid].mean(axis=0) / peak
    grey = np.clip(lum / peak, 0, 1) * 0.92
    a[..., :3] = a[..., :3] * (1 - amount) + grey[..., None] * amount
    return Image.fromarray(np.uint8(np.clip(a * 255 + 0.5, 0, 255)), "RGBA"), np.clip(green, 0, 1)


def leaf_palette(image, saturation):
    pixels = np.asarray(image).astype(np.float32)
    rgb = pixels[..., :3]
    light = rgb @ np.array([0.23, 0.65, 0.12], np.float32)
    rgb[:] = light[..., None] + saturation * (rgb - light[..., None])
    return Image.fromarray(np.uint8(np.clip(pixels + 0.5, 0, 255)))


def flare_bole(bark, height, amount):
    pos, normal = bark["pos"], bark["nrm"]
    radial = pos[:, [0, 2]].copy()
    fade_height = height * 0.29
    t = np.clip(pos[:, 1] / fade_height, 0, 1)
    flare = 1 + amount * (1 - t) ** 2
    slope = -2 * amount * (1 - t) / fade_height
    pos[:, [0, 2]] *= flare[:, None]
    normal[:, [0, 2]] /= flare[:, None]
    normal[:, 1] -= np.sum(normal[:, [0, 2]] * radial, axis=1) * slope
    bark["nrm"] = normal / np.maximum(np.linalg.norm(normal, axis=1, keepdims=True), 1e-9)


def leaf_groups_shade(leaf, centre_y, radius):
    p = leaf["pos"]
    r = np.linalg.norm(p[:, [0, 2]], axis=1) / max(radius, 1e-3)
    h = (p[:, 1] - centre_y) / max(radius, 1e-3)
    return np.clip(0.72 + 0.22 * np.clip(r, 0, 1) + 0.12 * np.clip(h, -1, 1), 0.55, 1.08)


def rasterize(meshes, right, depth, width, height):
    W, H = width * AA, height * AA
    allpos = np.concatenate([m["pos"] for m in meshes])
    side, up = allpos @ right, allpos[:, 1]
    pad_x = np.ptp(side) * 0.03
    pad_y = np.ptp(up) * 0.015
    left, bottom = side.min() - pad_x, up.min() - pad_y
    w, h = np.ptp(side) + 2 * pad_x, np.ptp(up) + 2 * pad_y
    zbuf = np.full((H, W), -np.inf)
    rgba = np.zeros((H, W, 4), np.float32)
    for m in meshes:
        tex = m["tex"]
        th, tw = tex.shape[:2]
        pos = m["pos"]
        sx = (pos @ right - left) / w * W
        sy = (1 - (pos[:, 1] - bottom) / h) * H
        sz = pos @ depth
        col = m["col"][:, :3] * m["shade"][:, None]
        for ids in m["idx"]:
            x, y = sx[ids], sy[ids]
            x0, x1 = max(int(x.min()), 0), min(int(x.max()) + 1, W)
            y0, y1 = max(int(y.min()), 0), min(int(y.max()) + 1, H)
            if x0 >= x1 or y0 >= y1:
                continue
            area = (y[1] - y[2]) * (x[0] - x[2]) + (x[2] - x[1]) * (y[0] - y[2])
            if abs(area) < 1e-6:
                continue
            yy, xx = np.mgrid[y0:y1, x0:x1]
            dx, dy = xx + 0.5 - x[2], yy + 0.5 - y[2]
            a = ((y[1] - y[2]) * dx + (x[2] - x[1]) * dy) / area
            b = ((y[2] - y[0]) * dx + (x[0] - x[2]) * dy) / area
            c = 1 - a - b
            inside = (a >= 0) & (b >= 0) & (c >= 0)
            if not inside.any():
                continue
            uv = a[..., None] * m["uv"][ids[0]] + b[..., None] * m["uv"][ids[1]] + c[..., None] * m["uv"][ids[2]]
            tx = (np.mod(uv[..., 0], 1) * tw).astype(int).clip(0, tw - 1)
            ty = (np.mod(uv[..., 1], 1) * th).astype(int).clip(0, th - 1)
            texel = tex[ty, tx]
            z = a * sz[ids[0]] + b * sz[ids[1]] + c * sz[ids[2]]
            region = zbuf[y0:y1, x0:x1]
            keep = inside & (texel[..., 3] > CUT) & (z > region)
            if not keep.any():
                continue
            region[keep] = z[keep]
            vc = a[..., None] * col[ids[0]] + b[..., None] * col[ids[1]] + c[..., None] * col[ids[2]]
            px = rgba[y0:y1, x0:x1]
            px[keep, :3] = texel[keep, :3] * vc[keep]
            px[keep, 3] = 1
    big = rgba
    small = big.reshape(height, AA, width, AA, 4).mean(axis=(1, 3))
    alpha = small[:, :, 3:4]
    rgb = big[:, :, :3] * big[:, :, 3:4]
    rgb = rgb.reshape(height, AA, width, AA, 3).sum(axis=(1, 3)) / np.maximum(big[:, :, 3].reshape(height, AA, width, AA).sum(axis=(1, 3))[..., None], 1e-6)
    out = np.concatenate([rgb, alpha], axis=2)
    return out, (left, bottom, w, h)


def impostor(meshes, stem, exposure):
    atlas = np.zeros((IMP_H, IMP_W * 2, 4), np.float32)
    positions, normals, uvs, indices = [], [], [], []
    for i, (right, front) in enumerate([((1, 0, 0), (0, 0, 1)), ((0, 0, -1), (1, 0, 0))]):
        right = np.asarray(right, np.float64)
        front = np.asarray(front, np.float64)
        image, (left, bottom, w, h) = rasterize(meshes, right, front, IMP_W, IMP_H)
        image[:, :, :3] *= exposure
        atlas[:, i * IMP_W:(i + 1) * IMP_W] = image
        mask = image[:, :, 3] > 0.12
        rows = np.array([0, IMP_H // 4, IMP_H // 2, 3 * IMP_H // 4, IMP_H])
        bands = []
        for lo, hi in zip(rows, rows[1:]):
            occupied = np.where(mask[lo:hi].any(axis=0))[0]
            if len(occupied) == 0:
                occupied = np.array([IMP_W // 2 - 1, IMP_W // 2])
            bands.append((max(0, occupied.min() - 2), min(IMP_W, occupied.max() + 3)))
        first = len(positions)
        for row_index, row in enumerate(rows):
            adjacent = bands[max(0, row_index - 1):row_index + 1]
            for col in (min(a for a, _ in adjacent), max(b for _, b in adjacent)):
                point = right * (left + w * col / IMP_W)
                point[1] = bottom + h * (1 - row / IMP_H)
                positions.append(point)
                normals.append(front)
                uvs.append(((i * IMP_W + col) / (IMP_W * 2), row / IMP_H))
            if row_index:
                s = first + 2 * (row_index - 1)
                indices.extend(((s, s + 2, s + 1), (s + 1, s + 2, s + 3)))
    image = Image.fromarray(np.uint8(np.clip(atlas * 255 + 0.5, 0, 255)), "RGBA")
    image = dilate(image)
    prim = dict(pos=np.array(positions), nrm=np.array(normals), uv=np.array(uvs), col=np.ones((len(positions), 4)), idx=np.array(indices), material=0)
    material = {"name": "impostor", "alphaMode": "MASK", "alphaCutoff": CUT, "doubleSided": True,
                "pbrMetallicRoughness": {"baseColorTexture": {"index": 0}, "metallicFactor": 0, "roughnessFactor": 1}}
    out = f"{stem}.impostor.glb"
    write_glb(out, [prim], [material], [png_bytes(image)])
    write_etc(f"{stem}.impostor.m1.etc", image, True)
    return len(indices), image


def preview(node, out, pack=os.environ.get("FOLIAGE_PACK", "rally"), size=384):
    src = Source(os.path.expanduser(PACKS[pack]["path"]))
    meshes = []
    for m in [merge(p) for p in split(src.parts(node))]:
        if m is None:
            continue
        img = Image.open(texture_path(src, m["material"], "base")).convert("RGBA")
        meshes.append(dict(m, tex=np.asarray(fit(img, 512), np.float32) / 255, shade=np.ones(len(m["pos"]))))
    image, (_, _, w, h) = rasterize(meshes, np.array([1.0, 0, 0]), np.array([0, 0, 1.0]), size, size)
    pic = Image.fromarray(np.uint8(np.clip(image * 255, 0, 255)), "RGBA")
    pic.resize((max(8, int(size * w / h)), size), Image.LANCZOS).save(out)


def credits():
    folders = {}
    for name, spec in KINDS.items():
        folder, kind = name.split("/")
        folders.setdefault(folder, {}).setdefault(spec["pack"], []).append(f"{kind} ({spec['node']})")
    for folder, packs in folders.items():
        lines = ["Trees and bushes made from these Sketchfab models (tools/foliage/foliage.py):", ""]
        for key, kinds in packs.items():
            pack = PACKS[key]
            lines += [f"* title:\t{pack['title']}", f"* source:\t{pack['source']}", f"* author:\t{pack['author']}",
                      "* license type:\tCC-BY-4.0 (http://creativecommons.org/licenses/by/4.0/)",
                      "* changes:\tsplit into single trees, rescaled, recoloured, LODs, impostors and ETC2 textures added",
                      f"* used for:\t{', '.join(kinds)}", ""]
        (PROPS / folder).mkdir(parents=True, exist_ok=True)
        (PROPS / folder / "FOLIAGE_CREDITS.txt").write_text("\n".join(lines))


def place(src, node, spec, base=None, k=None):
    bark_parts, leaf_parts = split(src.parts(node))
    bark, leaf = merge(bark_parts), merge(leaf_parts)
    every = [m for m in (bark, leaf) if m is not None]
    allpos = np.concatenate([m["pos"] for m in every])
    if base is None:
        ref = bark if bark is not None else leaf
        low = ref["pos"][:, 1].min()
        foot = ref["pos"][ref["pos"][:, 1] < low + 0.4]
        base = np.array([foot[:, 0].mean(), allpos[:, 1].min(), foot[:, 2].mean()])
    if k is None:
        k = spec["height"] / (allpos[:, 1].max() - base[1])
    stretch = np.array(spec.get("stretch", [1, 1, 1]), np.float64)
    for m in every:
        m["pos"] = (m["pos"] - base) * k * stretch
        if np.any(stretch != 1):
            n = m["nrm"] / stretch
            m["nrm"] = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
    if bark is not None and "bole_flare" in spec:
        flare_bole(bark, spec["height"], spec["bole_flare"])
    if "yaw" in spec:
        c, s = np.cos(spec["yaw"]), np.sin(spec["yaw"])
        rot = np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])
        for m in every:
            m["pos"] = m["pos"] @ rot.T
            m["nrm"] = m["nrm"] @ rot.T
    return bark, leaf, every, base, k


def colour_leaf(leaf, spec, seed, green):
    leaf["col"] = tint(leaf["col"], spec.get("leaf", {}), seed, leaf["nrm"])
    if "crown_depth" in spec:
        p = leaf["pos"]
        radius = np.linalg.norm(p[:, [0, 2]], axis=1)
        exterior = np.clip(radius / max(np.quantile(radius, 0.9), 1e-3), 0, 1)
        depth = 1 - spec["crown_depth"] * (1 - exterior) ** 1.5
        leaf["col"][:, :3] *= depth[:, None]
    snow = spec.get("leaf", {}).get("snow", 0)
    if snow:
        cover = snow_cover(leaf, snow, np.random.default_rng(seed + 7))
        leaf["col"] = leaf["col"].copy()
        tone = leaf["col"][:, :3] * (green[None, :] if spec.get("frost", 1.0) > 0.5 else 1)
        leaf["col"][:, :3] = np.clip(tone * (1 - cover[:, None]) + np.array([0.95, 0.97, 1.0]) * cover[:, None], 0, 1)
    if spec.get("round", 0):
        round_normals(leaf, spec["round"])


def authored_lod(src, node, spec, base, k, seed, green, bark0, leaf0):
    bark, leaf, _, _, _ = place(src, node, spec, None, k)
    out = []
    if bark is not None and bark0 is not None:
        bark["col"] = tint(bark["col"], spec.get("bark", {}), seed)
        out.append(bark | {"material": bark0["material"]})
    if leaf is not None and leaf0 is not None:
        colour_leaf(leaf, spec, seed, green)
        out.append(leaf | {"material": leaf0["material"]})
    return out


def build(name, spec):
    pack = PACKS[spec["pack"]]
    src = Source(os.path.expanduser(pack["path"]))
    bark, leaf, every, base, k = place(src, spec["node"], spec)
    top = spec["height"] / k
    seed = abs(hash(name)) % 2**31

    materials, images, prims = [], [], []
    stem = str(PROPS / name)
    textures = {}
    if bark is not None:
        bark["col"] = tint(bark["col"], spec.get("bark", {}), seed)
        img = fit(Image.open(texture_path(src, bark["material"], "base")).convert("RGB"), BARK_MAX)
        textures["bark"] = img
        mat = {"name": "bark", "pbrMetallicRoughness": {"baseColorTexture": {"index": len(images)}, "metallicFactor": 0, "roughnessFactor": 1}}
        images.append(png_bytes(img))
        npath = texture_path(src, bark["material"], "normal")
        if npath is not None:
            mat["normalTexture"] = {"index": len(images)}
            images.append(png_bytes(fit(Image.open(npath).convert("RGB"), BARK_MAX)))
        bark["material"] = len(materials)
        materials.append(mat)
        prims.append(bark)
    green = np.ones(3)
    if leaf is not None:
        if "keep0" in spec:
            leaf = thin_leaves(leaf, spec["keep0"], spec.get("grow0", 1.2), np.random.default_rng(seed + 1)) | {"material": leaf["material"]}
        img = fit(Image.open(texture_path(src, leaf["material"], "base")).convert("RGBA"), LEAF_MAX)
        if "leaf_saturation" in spec:
            img = leaf_palette(img, spec["leaf_saturation"])
        img = dilate(img)
        if spec.get("leaf", {}).get("snow", 0):
            frosted, green = frost(img, spec.get("frost", 1.0))
            img = dilate(frosted)
        colour_leaf(leaf, spec, seed, green)
        textures["leaf"] = img
        mat = {"name": "leaves", "alphaMode": "MASK", "alphaCutoff": CUT, "doubleSided": True,
               "pbrMetallicRoughness": {"baseColorTexture": {"index": len(images)}, "metallicFactor": 0, "roughnessFactor": 1}}
        images.append(png_bytes(img))
        leaf["material"] = len(materials)
        materials.append(mat)
        prims.append(leaf)

    for old in PROPS.glob(f"{name}.*"):
        if old.name.split(".")[-1] in ("glb", "ao", "lods", "etc", "occ"):
            old.unlink()

    os.makedirs(os.path.dirname(stem), exist_ok=True)
    write_glb(f"{stem}.glb", oriented(prims, materials), materials, images)
    etc_bytes = 0
    for j, m in enumerate(prims):
        key = "leaf" if materials[m["material"]].get("alphaMode") == "MASK" else "bark"
        etc_bytes += write_etc(f"{stem}.m{j + 1}.etc", textures[key], key == "leaf")

    tris0 = sum(len(m["idx"]) for m in prims)
    rng = np.random.default_rng(seed)
    lod1 = []
    if bark is not None:
        lod1.append(simplify(bark, spec.get("bark_lod", 0.25), 0.04) | {"material": bark["material"]})
    if leaf is not None:
        lod1.append(thin_leaves(leaf, spec.get("leaf_keep", 0.3), spec.get("leaf_grow", 1.25), rng) | {"material": leaf["material"]})
    bare = [{"name": m["name"], "pbrMetallicRoughness": {"metallicFactor": 0, "roughnessFactor": 1}} for m in materials]
    nodes = spec.get("lod_nodes", [])
    if nodes:
        lod1 = authored_lod(src, nodes[0], spec, base, k, seed, green if leaf is not None else None, bark, leaf)
    write_glb(f"{stem}.lod1.glb", oriented(lod1, materials), bare, [])
    tris1 = sum(len(m["idx"]) for m in lod1)
    lod2 = []
    if bark is not None:
        lod2.append(simplify(bark, spec.get("bark_lod2", 0.12), 0.08) | {"material": bark["material"]})
    if leaf is not None:
        lod2.append(thin_leaves(leaf, spec.get("leaf_keep2", 0.16), spec.get("leaf_grow2", 1.35), np.random.default_rng(seed + 3)) | {"material": leaf["material"]})
    if len(nodes) == 1:
        lod2 = []
        for m in lod1:
            if materials[m["material"]].get("alphaMode") == "MASK":
                lod2.append(thin_leaves(m, spec.get("leaf_keep2", 0.45), spec.get("leaf_grow2", 1.1), np.random.default_rng(seed + 3)) | {"material": m["material"]})
            else:
                lod2.append(simplify(m, 0.4, 0.08) | {"material": m["material"]})
    if len(nodes) > 1:
        lod2 = authored_lod(src, nodes[1], spec, base, k, seed, green if leaf is not None else None, bark, leaf)
    write_glb(f"{stem}.lod2.glb", oriented(lod2, materials), bare, [])
    tris2 = sum(len(m["idx"]) for m in lod2)

    radius = max(np.linalg.norm(m["pos"][:, [0, 2]], axis=1).max() for m in every)
    centre_y = leaf["pos"][:, 1].mean() if leaf is not None else top * k / 2
    raster = []
    for m in prims:
        is_leaf = materials[m["material"]].get("alphaMode") == "MASK"
        tex = np.asarray(textures["leaf" if is_leaf else "bark"].convert("RGBA"), np.float32) / 255
        shade = leaf_groups_shade(m, centre_y, radius) if is_leaf else np.full(len(m["pos"]), 0.8)
        raster.append(dict(m, tex=tex, shade=shade))
    imp_tris, _ = impostor(raster, stem, spec.get("impostor_exposure", 1.0))
    if os.environ.get("FOLIAGE_SHOT"):
        image, (_, _, w, h) = rasterize(raster, np.array([1.0, 0, 0]), np.array([0, 0, 1.0]), 384, 384)
        pic = Image.fromarray(np.uint8(np.clip(image * 255, 0, 255)), "RGBA").resize((max(8, int(384 * w / h)), 384), Image.LANCZOS)
        pic.save(os.path.join(os.environ["FOLIAGE_SHOT"], name.replace("/", "_") + ".png"))

    err = spec.get("lod_error", 0.03)
    tokens = ["foliage", f"{err:.5f}", f"{err * spec.get('lod2_scale', 3.5):.5f}", "impostor", str(spec.get("impostor_px", 200))]
    open(f"{stem}.lods", "w").write(" ".join(tokens) + "\n")

    size = sum(p.stat().st_size for p in PROPS.glob(f"{name}.*"))
    leaf_px = textures["leaf"].size if "leaf" in textures else (0, 0)
    print(f"BUILT {name} tris {tris0} lod1 {tris1} lod2 {tris2} impostor {imp_tris} leaf {leaf_px} bytes {size} etc {etc_bytes}")
    return dict(name=name, tris=tris0, lod1=tris1, impostor=imp_tris, bytes=size)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("names", nargs="*")
    parser.add_argument("--preview")
    parsed = parser.parse_args()
    if parsed.preview:
        for node in parsed.names:
            preview(node, os.path.join(parsed.preview, node.replace(" ", "_").replace("(", "").replace(")", "") + ".png"))
        raise SystemExit
    names = parsed.names
    for name, spec in KINDS.items():
        if not names or any(name == n or name.startswith(n + "/") for n in names):
            build(name, spec)
    credits()
