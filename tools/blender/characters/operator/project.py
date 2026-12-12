import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import numpy as np
from PIL import Image, ImageFilter

import swat_paint as sp

ROOT = os.path.join(os.path.expanduser(os.environ.get("CHARROOT", "~/.cache/df-patches/operator/chars")), "operator")
SIZE = int(os.environ.get("TEX", "4096"))
DEPTH_RES = 0.5
VIEWS = json.loads(os.environ.get("VIEWS", '{"front": 0, "back": 180, "left": 270, "right": 90}'))
FLATTEN = float(os.environ.get("FLATTEN", "0.55"))
POWER = float(os.environ.get("POWER", "3.0"))
CALIB_K = float(os.environ.get("CALIB_K", "1.0"))
SAT = float(os.environ.get("UNIFORM_SAT", "1.25"))
GAIN = float(os.environ.get("UNIFORM_GAIN", "1.18"))
CLOTH_BLUR = float(os.environ.get("CLOTH_BLUR", "14"))
FACET_TINT = float(os.environ.get("FACET_TINT", "0.14"))
CLOTH_SAT = float(os.environ.get("CLOTH_SAT", "1.45"))
CLOTH_KEEP = float(os.environ.get("CLOTH_KEEP", "0.3"))


def load_views():
    crops = json.load(open(os.path.join(HERE, "ref", "crops.json")))
    gate = json.load(open(os.path.join(ROOT, "gate", "gate.json")))
    render = json.load(open(os.path.join(ROOT, "gate", "render.json")))
    cfg = json.load(open(os.path.join(HERE, "gate.json")))
    out = {}

    for name, az in VIEWS.items():
        c = crops["views"][name]
        img = np.asarray(Image.open(os.path.expanduser(c["file"])).convert("RGB"), np.float32) / 255
        matte = np.asarray(Image.open(os.path.join(HERE, "ref", f"{name}_matte.png")).convert("L").filter(ImageFilter.MinFilter(7)), np.float32) / 255
        lit = delight(img, c, matte)
        soft = np.asarray(Image.fromarray((lit * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(CLOTH_BLUR)), np.float32) / 255
        out[name] = dict(az=az, img=lit, soft=soft, matte=matte, shift=gate[name]["shift_px"], c=c)

    return out, render["m_per_px"], cfg


def delight(img, c, matte):
    lum = img @ np.array((0.3, 0.59, 0.11), np.float32)
    h, w = lum.shape
    k = c["down"]
    wd, hd = w / k, h / k
    region = (c["ox"], c["oy"], c["ox"] + round(wd * c["source_scale"]), c["oy"] + round(hd * c["source_scale"]))
    mask = np.asarray(Image.fromarray((matte * 255).astype(np.uint8)).crop(region).resize((w, h), Image.BILINEAR), np.float32) / 255
    radius = 40
    num = np.asarray(Image.fromarray((lum * mask * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(radius)), np.float32)
    den = np.asarray(Image.fromarray((mask * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(radius)), np.float32)
    blur = num / np.maximum(den, 1)
    target = float((lum * mask).sum() / max(mask.sum(), 1))
    factor = np.clip((target / np.maximum(blur, 0.02)) ** FLATTEN, 0.6, 1.8)

    return np.clip(img * factor[..., None], 0, 1)


def to_image(p, view, mpp, cfg):
    a = math.radians(view["az"])
    right = np.array((math.cos(a), math.sin(a), 0), np.float32)
    toward = np.array((math.sin(a), -math.cos(a), 0), np.float32)
    col = cfg["axis_col"] + (p @ right) / mpp + view["shift"]
    row = cfg["ground_row"] - p[:, 2] / mpp
    c = view["c"]
    k = c["down"]
    x = ((col - c["ox"]) / c["source_scale"] + c["box"][0]) * k
    y = ((row - c["oy"]) / c["source_scale"] + c["box"][1]) * k

    return x, y, p @ toward, col, row


def depth_map(x, y, d, tris, w, h):
    zb = np.full((h, w), -1e9, np.float32)
    xs, ys = x * DEPTH_RES, y * DEPTH_RES

    for t in tris:
        px, py, pd = xs[t], ys[t], d[t]
        x0, x1 = int(max(math.floor(px.min()), 0)), int(min(math.ceil(px.max()), w - 1))
        y0, y1 = int(max(math.floor(py.min()), 0)), int(min(math.ceil(py.max()), h - 1))

        if x1 < x0 or y1 < y0:
            continue

        gy, gx = np.mgrid[y0 : y1 + 1, x0 : x1 + 1].astype(np.float32)
        den = (py[1] - py[2]) * (px[0] - px[2]) + (px[2] - px[1]) * (py[0] - py[2])

        if abs(den) < 1e-9:
            continue

        l0 = ((py[1] - py[2]) * (gx - px[2]) + (px[2] - px[1]) * (gy - py[2])) / den
        l1 = ((py[2] - py[0]) * (gx - px[2]) + (px[0] - px[2]) * (gy - py[2])) / den
        l2 = 1 - l0 - l1
        inside = (l0 >= -0.02) & (l1 >= -0.02) & (l2 >= -0.02)
        z = l0 * pd[0] + l1 * pd[1] + l2 * pd[2]
        sub = zb[y0 : y1 + 1, x0 : x1 + 1]
        np.copyto(sub, np.where(inside & (z > sub), z, sub))

    return zb


def bilinear(img, x, y):
    h, w = img.shape[:2]
    x = np.clip(x, 0, w - 1.001)
    y = np.clip(y, 0, h - 1.001)
    x0, y0 = x.astype(int), y.astype(int)
    fx, fy = (x - x0)[:, None], (y - y0)[:, None]
    a = img[y0, x0] * (1 - fx) + img[y0, x0 + 1] * fx
    b = img[y0 + 1, x0] * (1 - fx) + img[y0 + 1, x0 + 1] * fx

    return a * (1 - fy) + b * fy


def main():
    model = os.path.join(ROOT, "model", "operator.glb")
    doc, blob = sp.read(model)
    prim = doc["meshes"][0]["primitives"][0]
    uv = sp.accessor(doc, blob, prim["attributes"]["TEXCOORD_0"]).astype(np.float64)
    tris = sp.accessor(doc, blob, prim["indices"]).reshape(-1, 3).astype(np.int64)
    sp.PARTS = os.path.join(ROOT, "model", "parts.json")
    names, face_part = sp.part_names(uv, tris)
    P = np.load(os.path.join(ROOT, "work", "posed.npz"))["posed"]
    q = P[tris]
    fn = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])
    fn /= np.maximum(np.linalg.norm(fn, axis=1), 1e-12)[:, None]
    centre = np.array((0, 0, 1.0), np.float32)
    rest = np.load(os.path.join(ROOT, "work", "posed.npz"))["rest"]
    rq = rest[tris]
    rfn = np.cross(rq[:, 1] - rq[:, 0], rq[:, 2] - rq[:, 0])
    gl_n = np.stack([rfn[:, 0], rfn[:, 2], -rfn[:, 1]], 1)
    doc_n = sp.accessor(doc, blob, prim["attributes"]["NORMAL"])[tris].mean(1)
    flip = np.sign((gl_n * doc_n).sum(1))
    fn *= np.where(flip == 0, 1, flip)[:, None]
    tid, bary = sp.raster(uv, tris, SIZE)
    flat = tid.ravel()
    cov = np.flatnonzero(flat >= 0)
    f = flat[cov]
    b = bary.reshape(-1, 2)[cov]
    w3 = np.stack((1 - b[:, 0] - b[:, 1], b[:, 0], b[:, 1]), 1).astype(np.float32)
    pos = (P[tris[f]] * w3[..., None]).sum(1)
    nor = fn[f]
    cloth = np.isin(face_part[f], [i for i, n in enumerate(names) if n.startswith("body_low")])
    views, mpp, cfg = load_views()
    acc = np.zeros((len(cov), 3), np.float32)
    wsum = np.zeros(len(cov), np.float32)

    for name, v in views.items():
        x, y, d, _, _ = to_image(P, v, mpp, cfg)
        h, w = v["img"].shape[:2]
        zb = depth_map(x, y, d, tris, int(w * DEPTH_RES) + 1, int(h * DEPTH_RES) + 1)
        tx, ty, td, col, row = to_image(pos, v, mpp, cfg)
        zx = np.clip((tx * DEPTH_RES).astype(int), 0, zb.shape[1] - 1)
        zy = np.clip((ty * DEPTH_RES).astype(int), 0, zb.shape[0] - 1)
        visible = td >= zb[zy, zx] - 0.012
        a = math.radians(v["az"])
        toward = np.array((math.sin(a), -math.cos(a), 0), np.float32)
        facing = np.clip(nor @ toward, 0, 1)
        inside = bilinear(v["matte"][..., None], col, row)[:, 0]
        weight = np.where(visible, facing ** POWER, 0) * np.clip((inside - 0.5) * 2, 0, 1)
        weight = np.where(facing > 0.34, weight, 0)
        sample = bilinear(v["img"], tx, ty)
        soft = bilinear(v["soft"], tx, ty)
        sample = np.where(cloth[:, None], soft, sample)
        acc += sample * weight[:, None]
        wsum += weight
        print("VIEW", name, "texels", int((weight > 0.05).sum()))

    proj = acc / np.maximum(wsum, 1e-6)[:, None]
    blue = np.clip((proj[:, 2] - np.maximum(proj[:, 0], proj[:, 1]) - 0.03) / 0.08, 0, 1)
    grey = proj @ np.array((0.3, 0.59, 0.11), np.float32)
    boosted = np.clip((grey[:, None] + (proj - grey[:, None]) * SAT) * GAIN, 0, 1)
    proj = proj * (1 - blue[:, None]) + boosted * blue[:, None]
    h = np.sin(f.astype(np.float64) * 12.9898 + 78.233) * 43758.5453
    h = (h - np.floor(h)).astype(np.float32)
    seen = cloth & (wsum > 0.08)
    mean = np.median(proj[seen], 0) if seen.any() else np.array((0.2, 0.25, 0.45), np.float32)
    mg = float(mean @ np.array((0.3, 0.59, 0.11), np.float32))
    mean = np.clip(mg + (mean - mg) * CLOTH_SAT, 0, 1)
    lum = proj @ np.array((0.3, 0.59, 0.11), np.float32)
    lum = np.where(wsum > 0.02, lum, float(mean @ np.array((0.3, 0.59, 0.11), np.float32)))
    lm = float(mean @ np.array((0.3, 0.59, 0.11), np.float32))
    calm = mean[None, :] * (1 + (np.clip(lum / max(lm, 1e-3), 0.5, 1.6) - 1) * CLOTH_KEEP)[:, None]
    calm = calm * (1 + (h - 0.5) * FACET_TINT)[:, None]
    proj = np.where(cloth[:, None], np.clip(calm, 0, 1), proj)
    print("CLOTH mean", [round(float(v), 3) for v in mean])
    painted = np.asarray(Image.open(os.path.join(ROOT, "new", "operator_base.png")).convert("RGB"), np.float32) / 255
    base = painted.reshape(-1, 3)[cov]
    keep = np.isin(face_part[f], [i for i, n in enumerate(names) if n.startswith(tuple(os.environ.get("KEEP_PAINT", "visor").split(",")))])
    blend = np.clip(wsum / 0.08, 0, 1) * (~keep)
    blend = np.where(cloth, 1.0, blend)
    out = painted.reshape(-1, 3).copy()
    out[cov] = base * (1 - blend[:, None]) + proj * blend[:, None]
    tex = np.clip(out.reshape(SIZE, SIZE, 3), 0, 1)
    calib = os.path.join(ROOT, "work", "calib.json")

    if os.path.exists(calib) and os.environ.get("CALIB", "1") == "1":
        flat_tex = tex.reshape(-1, 3)
        part_of = np.full(SIZE * SIZE, -1, np.int64)
        part_of[cov] = face_part[f]

        for region, spec in json.load(open(calib)).items():
            ids = [i for i, n in enumerate(names) if n.startswith(tuple(spec["parts"]))]
            sel = np.flatnonzero(np.isin(part_of, ids))
            g = np.array(spec["gain"], np.float32) ** CALIB_K
            c = flat_tex[sel]
            l = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4) * g
            flat_tex[sel] = np.clip(np.where(l <= 0.0031308, l * 12.92, 1.055 * np.maximum(l, 0) ** (1 / 2.4) - 0.055), 0, 1)
            print("CALIB", region, [round(float(v), 3) for v in g], len(sel))

        tex = flat_tex.reshape(SIZE, SIZE, 3)
    covered = (tid >= 0).astype(np.float32)
    tex = sp.downsample(tex, covered, SIZE) if False else tex
    im = Image.fromarray((tex * 255 + 0.5).astype(np.uint8), "RGB")
    sharp = np.asarray(im.filter(ImageFilter.UnsharpMask(radius=1.4, percent=int(os.environ.get("SHARPEN", "70")), threshold=1)))
    gear = np.zeros(SIZE * SIZE, bool)
    gear[cov] = ~cloth
    im = Image.fromarray(np.where(gear.reshape(SIZE, SIZE, 1), sharp, np.asarray(im)).astype(np.uint8), "RGB")
    im.save(os.path.join(ROOT, "new", "operator_projected.png"))
    cover = np.zeros(SIZE * SIZE, np.float32)
    cover[cov] = blend
    Image.fromarray((cover.reshape(SIZE, SIZE) * 255).astype(np.uint8)).save(os.path.join(ROOT, "new", "operator_projected_cover.png"))
    print("PROJECTED", float(blend.mean()))


main()
