"""Faction accent dye masks and skin cover for imported characters.

Usage: python3 accent.py <assets dir> <name> [<name> ...]
Env: SKIN=1 also repaints visible skin (head, neck, hands) as balaclava or glove fabric.

The dye mask channels feed partTint in the lit shader:
  R  armbands on both upper arms
  G  helmet band and a chest patch
  B  gloves, at partial strength
Everything else keeps the authored texture.
"""

import io
import os
import struct
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import swat_paint as sp

RES = 512
GLOVE = float(os.environ.get("GLOVE", "0.55"))
LUMA = np.array((0.3, 0.59, 0.11), np.float32)


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)

    return t * t * (3 - 2 * t)


def band(lo, hi, x, soft):
    return smooth(lo - soft, lo + soft, x) * (1 - smooth(hi - soft, hi + soft, x))


def accessor(doc, blob, index):
    a = doc["accessors"][index]
    v = doc["bufferViews"][a["bufferView"]]
    width = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}[a["type"]]
    kind = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}[a["componentType"]]
    start = v.get("byteOffset", 0) + a.get("byteOffset", 0)
    stride = v.get("byteStride", 0) or width * np.dtype(kind).itemsize
    raw = np.frombuffer(blob, np.uint8, (a["count"] - 1) * stride + width * np.dtype(kind).itemsize, start)
    rows = np.lib.stride_tricks.as_strided(raw, (a["count"], width * np.dtype(kind).itemsize), (stride, 1))
    out = np.ascontiguousarray(rows).view(kind).reshape(a["count"], width).astype(np.float64)

    if a.get("normalized") and kind != np.float32:
        out /= np.iinfo(kind).max

    return out


def load(path):
    doc, blob = sp.read(path)
    prim = doc["meshes"][0]["primitives"][0]
    a = prim["attributes"]
    P = accessor(doc, blob, a["POSITION"]).astype(np.float32)
    N = accessor(doc, blob, a["NORMAL"]).astype(np.float32)
    uv = accessor(doc, blob, a["TEXCOORD_0"]).astype(np.float64)
    J = accessor(doc, blob, a["JOINTS_0"]).astype(np.int64)
    W = accessor(doc, blob, a["WEIGHTS_0"]).astype(np.float32)

    tris = accessor(doc, blob, prim["indices"]).reshape(-1, 3).astype(np.int64)
    skin = doc["skins"][0]
    names = [doc["nodes"][j]["name"] for j in skin["joints"]]
    ibm = accessor(doc, blob, skin["inverseBindMatrices"]).reshape(-1, 4, 4)
    heads = np.array([np.linalg.inv(m.T)[:3, 3] for m in ibm], np.float32)
    top = names_of(J, W, names)

    return doc, blob, P, N, uv, tris, names, heads, top


def names_of(J, W, names):
    best = J[np.arange(len(J)), W.argmax(1)]

    return np.array([names[k] for k in best])


def frame(names, heads):
    at = {n: heads[i] for i, n in enumerate(names)}
    up = at["DEF-head"] - at["DEF-hips"]
    up /= np.linalg.norm(up)
    fwd = (at["DEF-toe.L"] + at["DEF-toe.R"]) / 2 - (at["DEF-foot.L"] + at["DEF-foot.R"]) / 2
    fwd -= up * (fwd @ up)
    fwd /= np.linalg.norm(fwd)
    side = at["DEF-upper_arm.L"] - at["DEF-upper_arm.R"]
    side -= up * (side @ up) + fwd * (side @ fwd)
    side /= np.linalg.norm(side)

    return at, up, fwd, side


def texels(uv, tris):
    tid, bary = sp.raster(uv, tris, RES)
    ok = tid >= 0
    t = tris[np.maximum(tid, 0)]
    b1, b2 = bary[..., 0], bary[..., 1]
    w = np.stack((1 - b1 - b2, b1, b2), -1)

    return ok, tid, t, w


def accent(path):
    doc, blob, P, N, uv, tris, names, heads, top = load(path)
    at, up, fwd, side = frame(names, heads)
    ok, tid, t, w = texels(uv, tris)
    pos = (P[t] * w[..., None]).sum(-2)
    nrm = (N[t] * w[..., None]).sum(-2)
    nrm /= np.maximum(np.linalg.norm(nrm, axis=-1, keepdims=True), 1e-6)
    face = np.array([max(set(top[f]), key=list(top[f]).count) for f in tris])
    owner = face[np.maximum(tid, 0)]
    R = np.zeros((RES, RES), np.float32)
    G = np.zeros((RES, RES), np.float32)
    B = np.zeros((RES, RES), np.float32)

    for s in ("L", "R"):
        h = at["DEF-upper_arm." + s]
        e = at["DEF-forearm." + s]
        d = e - h
        u = ((pos - h) @ d) / (d @ d)
        arm = np.isin(owner, ["DEF-upper_arm." + s, "DEF-shoulder." + s])
        R = np.maximum(R, arm * band(0.36, 0.56, u, 0.02))

    head = np.isin(owner, ["DEF-head", "DEF-neck"])
    hp = P[np.isin(top, ["DEF-head"])]
    crown = float((hp @ up).max()) if len(hp) else float(at["DEF-head"] @ up) + 0.2
    hy = pos @ up
    rel = pos - at["DEF-head"]
    ahead = (rel @ fwd) / np.maximum(np.linalg.norm(rel - up * (rel @ up)[..., None], axis=-1), 1e-6)
    G = np.maximum(G, head * band(crown - 0.125, crown - 0.085, hy, 0.006) * (1 - smooth(0.2, 0.45, ahead)))
    chest = np.isin(owner, ["DEF-spine.003", "DEF-spine.002"])
    neck = float(at["DEF-neck"] @ up)
    lateral = (pos - at["DEF-spine.003"]) @ side
    facing = nrm @ fwd
    G = np.maximum(G, chest * smooth(0.55, 0.75, facing) * band(neck - 0.2, neck - 0.11, hy, 0.004) * band(0.05, 0.14, lateral, 0.004))
    hand = np.array([o.startswith(("DEF-hand", "DEF-f_", "DEF-thumb")) for o in owner.ravel()]).reshape(owner.shape)
    B = hand * GLOVE
    out = np.stack((R, G, B), -1) * ok[..., None]
    print("ACCENT", os.path.basename(path), "cover", [round(float((out[..., k] > 0.5).mean()), 4) for k in range(3)], flush=True)

    return Image.fromarray(np.rint(out * 255).astype(np.uint8)), doc, blob, (pos, owner, ok)


def albedo(doc, blob):
    view = doc["bufferViews"][doc["images"][0]["bufferView"]]
    start = view.get("byteOffset", 0)

    return Image.open(io.BytesIO(blob[start : start + view["byteLength"]])).convert("RGB")


def cover_skin(img, geo, path, folder, name):
    pos, owner, ok = geo
    size = img.size[0]
    a = np.asarray(img, np.float32) / 255
    exposed = np.isin(owner, ["DEF-head", "DEF-neck"]) | np.array([o.startswith(("DEF-hand", "DEF-f_", "DEF-thumb")) for o in owner.ravel()]).reshape(owner.shape)
    exposed &= ok
    region = np.asarray(Image.fromarray((exposed * 255).astype(np.uint8)).resize((size, size), Image.NEAREST)) > 127
    mx, mn = a.max(-1), a.min(-1)
    sat = (mx - mn) / np.maximum(mx, 1e-6)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    hue = np.where(mx == r, ((g - b) / np.maximum(mx - mn, 1e-6)) % 6, 9) * 60
    skin = (hue > 3) & (hue < 28) & (sat > 0.22) & (sat < 0.7) & (mx > 0.3) & (r - g > 0.08) & (r - g > 1.1 * (g - b)) & (g > b) & region
    soft = np.asarray(Image.fromarray((skin * 255).astype(np.uint8)).resize((size // 8, size // 8), Image.BOX).resize((size, size), Image.BILINEAR), np.float32) / 255
    soft = np.maximum(soft, skin * 1.0)
    lum = a @ LUMA
    ref = float(np.median(lum[skin])) if skin.any() else 0.5
    fabric = np.array((0.085, 0.085, 0.09), np.float32) * np.clip(lum / max(ref, 0.05), 0.5, 1.6)[..., None]
    a = a * (1 - soft[..., None]) + fabric * soft[..., None]
    print("SKIN", name, "texels", int(skin.sum()), flush=True)
    pic = Image.fromarray(np.rint(np.clip(a, 0, 1) * 255).astype(np.uint8))
    store(pic, path, folder, name)

    return pic


def smoke_visor(img, geo):
    pos, owner, ok = geo
    size = img.size[0]
    head = np.asarray(Image.fromarray((np.isin(owner, ["DEF-head", "DEF-neck"]) & ok).astype(np.uint8) * 255).resize((size, size), Image.NEAREST)) > 127
    a = np.asarray(img, np.float32) / 255
    mx, mn = a.max(-1), a.min(-1)
    lum = a @ LUMA
    glass = head & (lum > 0.62) & ((mx - mn) < 0.12)
    soft = np.asarray(Image.fromarray((glass * 255).astype(np.uint8)).resize((size // 4, size // 4), Image.BOX).resize((size, size), Image.BILINEAR), np.float32) / 255
    soft = np.maximum(soft * glass, glass * 0.0) + soft * 0.5 * ~glass
    v = np.linspace(0, 1, size, dtype=np.float32)[:, None]
    tint = np.array((0.11, 0.125, 0.15), np.float32) * (0.75 + 0.5 * np.clip(lum, 0, 1))[..., None] + 0.04 * np.sin(v * 40)[..., None] ** 8
    a = a * (1 - soft[..., None]) + tint * soft[..., None]
    print("VISOR texels", int(glass.sum()), flush=True)

    return Image.fromarray(np.rint(np.clip(a, 0, 1) * 255).astype(np.uint8))


def region(geo, size, prefixes):
    pos, owner, ok = geo
    hit = np.array([o.startswith(prefixes) for o in owner.ravel()]).reshape(owner.shape) & ok

    return np.asarray(Image.fromarray((hit * 255).astype(np.uint8)).resize((size, size), Image.NEAREST)) > 127


def colour(hexes):
    return np.array([int(hexes[i : i + 2], 16) for i in (0, 2, 4)], np.float32) / 255


def feather(mask, size, k):
    soft = np.asarray(Image.fromarray((mask * 255).astype(np.uint8)).resize((size // k, size // k), Image.BOX).resize((size, size), Image.BILINEAR), np.float32) / 255

    return soft * mask


def noise(size, cells, seed):
    rng = np.random.default_rng(seed)
    total = np.zeros((size, size), np.float32)

    for octave, weight in ((1, 1.0), (2, 0.5), (4, 0.25)):
        n = max(2, cells * octave)
        grid = Image.fromarray((rng.random((n, n)) * 255).astype(np.uint8))
        total += np.asarray(grid.resize((size, size), Image.BICUBIC), np.float32) / 255 * weight

    return total / 1.75


def woodland(size):
    a = noise(size, 22, 7)
    b = noise(size, 30, 11)
    c = noise(size, 40, 13)
    out = np.empty((size, size, 3), np.float32)
    out[:] = colour("6f7a55")
    out[a > 0.52] = colour("3c4a2e")
    out[b > 0.56] = colour("5e4632")
    out[(c > 0.6) & (a < 0.5)] = colour("1f201c")

    return out


def recolor(img, geo, target, level):
    size = img.size[0]
    a = np.asarray(img, np.float32) / 255
    keep = region(geo, size, ("DEF-head", "DEF-neck", "DEF-hand", "DEF-f_", "DEF-thumb", "DEF-foot", "DEF-toe"))
    pos, owner, ok = geo
    body = np.asarray(Image.fromarray((ok * 255).astype(np.uint8)).resize((size, size), Image.NEAREST)) > 127
    cloth = body & ~keep
    mx, mn = a.max(-1), a.min(-1)
    sat = (mx - mn) / np.maximum(mx, 1e-6)
    lum = np.clip(a @ LUMA, 1e-3, 1)
    weight = feather(cloth, size, 16) * (1 - smooth(0.25, 0.5, sat))
    tl = np.clip(target @ LUMA, 1e-3, 1)
    m = float(np.median(lum[cloth]))
    g = float(np.clip(np.log(float(level)) / np.log(max(m, 1e-3)), 0.35, 2.2))
    new = lum ** g
    dyed = target / tl[..., None] * (new * tl / float(level))[..., None] if target.ndim == 3 else target / tl * (new / float(level) * tl)[..., None]
    a = a + (dyed - a) * weight[..., None]
    print("RECOLOR median", round(m, 3), "gamma", round(g, 2), flush=True)

    return Image.fromarray(np.rint(np.clip(a, 0, 1) * 255).astype(np.uint8))


def gloves(img, geo, hexes):
    size = img.size[0]
    a = np.asarray(img, np.float32) / 255
    hand = region(geo, size, ("DEF-hand", "DEF-f_", "DEF-thumb"))
    target = colour(hexes)
    tl = max(float(target @ LUMA), 1e-3)
    lum = a @ LUMA
    ref = float(np.median(lum[hand])) if hand.any() else 0.3
    glove = target * np.clip(lum / max(ref, 0.03), 0.55, 1.5)[..., None]
    w = feather(hand, size, 32)
    w = np.maximum(w, hand * 0.9)
    a = a * (1 - w[..., None]) + glove * w[..., None]
    print("GLOVES texels", int(hand.sum()), "ref", round(ref, 3), flush=True)

    return Image.fromarray(np.rint(np.clip(a, 0, 1) * 255).astype(np.uint8))


def grade(img, spec):
    hexes, amount, lift = spec.split(":")
    target = np.array([int(hexes[i : i + 2], 16) for i in (0, 2, 4)], np.float32) / 255
    a = np.asarray(img, np.float32) / 255
    mx, mn = a.max(-1), a.min(-1)
    sat = (mx - mn) / np.maximum(mx, 1e-6)
    lum = a @ LUMA
    neutral = (1 - smooth(0.12, 0.32, sat)) * float(amount)
    dyed = target / max(float(target @ LUMA), 1e-3) * lum[..., None]
    a = a + (dyed - a) * neutral[..., None]
    a = a * (1 + float(lift) * (1 - smooth(0.05, 0.35, lum)))[..., None]

    return Image.fromarray(np.rint(np.clip(a, 0, 1) * 255).astype(np.uint8))


def store(img, path, folder, name):
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=92, subsampling=0, optimize=True)
    sp.replace_image(path, path, buf.getvalue())
    etc_size = struct.unpack("<HH", open(os.path.join(folder, name + ".m1.etc"), "rb").read(8)[4:8])[0]
    sp.etc(img, os.path.join(folder, name + ".m1.etc"), etc_size)


def clusters(px, k):
    rng = np.random.default_rng(3)
    px = px[rng.choice(len(px), min(len(px), 4000), replace=False)]
    order = np.argsort(px @ LUMA)
    centres = px[order[np.linspace(0, len(px) - 1, k).astype(int)]]

    for _ in range(10):
        near = np.argmin(((px[:, None] - centres[None]) ** 2).sum(-1), 1)
        centres = np.array([px[near == i].mean(0) if (near == i).any() else centres[i] for i in range(k)])

    share = np.bincount(near, minlength=k) / len(px)

    return centres, share


def sleeve_colour(px, size):
    flat = np.median(px, 0)
    centres, share = clusters(px, 3)
    spread = float(np.ptp(centres @ LUMA))

    if os.environ.get("CAMO") != "1" or spread < 0.12 or share.min() < 0.08:
        return np.broadcast_to(flat, (size, size, 3)), flat

    field = noise(size, 7, 5)
    cut = np.cumsum(share[np.argsort(-share)])
    pick = np.searchsorted(np.quantile(field, cut[:-1]), field)
    out = centres[np.argsort(-share)][pick]
    print("CAMO sleeve", [[int(v * 255) for v in c] for c in centres], np.round(share, 2).tolist(), flush=True)

    return out, flat


def sleeves(img, geo, template, out):
    pos, owner, ok = geo
    c = np.asarray(img.resize((RES, RES), Image.BOX), np.float32) / 255
    flat = owner.ravel()
    upper = (np.array([o.startswith("DEF-upper_arm") for o in flat]).reshape(owner.shape)) & ok
    hand = (np.array([o.startswith(("DEF-hand", "DEF-f_", "DEF-thumb")) for o in flat]).reshape(owner.shape)) & ok
    im = np.asarray(Image.open(template).convert("RGB"), np.float32) / 255
    size = im.shape[0]
    arm_px = c[upper] if upper.sum() > 50 else np.full((60, 3), 0.5, np.float32)
    hand_px = c[hand] if hand.sum() > 50 else np.full((60, 3), 0.2, np.float32)
    arm, arm_flat = sleeve_colour(arm_px, size)
    glove = np.median(hand_px, 0)
    sat = (im.max(2) - im.min(2)) / np.maximum(im.max(2), 1e-6)
    sleeve = np.clip((im[..., 2] - np.maximum(im[..., 0], im[..., 1]) - 0.06) / 0.1, 0, 1) * np.clip((sat - 0.25) / 0.15, 0, 1)
    result = im.copy()

    for wm, tgt in ((sleeve, arm), (1 - sleeve, np.broadcast_to(glove, im.shape))):
        mean = (im * wm[..., None]).sum((0, 1)) / max(wm.sum(), 1)
        lum = (im @ LUMA) / max(mean @ LUMA, 1e-3)
        result = result * (1 - wm[..., None]) + np.clip(lum[..., None] * tgt, 0, 1) * wm[..., None]

    pic = Image.fromarray((np.clip(result, 0, 1) * 255 + 0.5).astype(np.uint8), "RGB")
    pic.save(out + ".jpg", quality=92, subsampling=0)
    sp.etc(pic, out + ".etc", pic.width)
    print("SLEEVES", os.path.basename(out), [int(v * 255) for v in arm_flat], [int(v * 255) for v in glove], flush=True)


def main():
    folder = sys.argv[1]

    for name in sys.argv[2:]:
        path = os.path.join(folder, name + ".glb")
        mask, doc, blob, geo = accent(path)
        img = albedo(doc, blob)

        if os.environ.get("SKIN") == "1":
            img = cover_skin(img, geo, path, folder, name)

        if os.environ.get("VISOR") == "1":
            img = smoke_visor(img, geo)
            store(img, path, folder, name)

        if os.environ.get("BASE"):
            hexes, level = os.environ["BASE"].split(":")
            target = woodland(img.size[0]) if hexes == "woodland" else colour(hexes)
            img = recolor(img, geo, target, level)
            store(img, path, folder, name)

        if os.environ.get("GLOVES"):
            img = gloves(img, geo, os.environ["GLOVES"])
            store(img, path, folder, name)

        if os.environ.get("GRADE"):
            img = grade(img, os.environ["GRADE"])
            store(img, path, folder, name)
            print("GRADE", name, os.environ["GRADE"], flush=True)

        if os.environ.get("SLEEVES"):
            sleeves(img, geo, os.environ["SLEEVES"], os.path.join(folder, "vmhands_" + name))

        mask.save(os.path.join(folder, name + ".mask.png"), optimize=True)
        sp.etc(mask, os.path.join(folder, name + ".mask.etc"), RES)
        L = np.asarray(img.resize((RES, RES), Image.BOX), np.float32) @ LUMA / 255
        m = np.asarray(mask, np.float32) / 255
        means = [float((L * m[..., k]).sum() / m[..., k].sum()) if m[..., k].sum() > 1 else 0.5 for k in range(3)]
        open(os.path.join(folder, name + ".parts"), "wb").write(struct.pack("<3f", *means))
        print("PARTS", name, [round(v, 3) for v in means], flush=True)


if __name__ == "__main__":
    main()
