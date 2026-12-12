import io
import math
import os
import shutil
import struct
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np
from PIL import Image, ImageFilter

import soften
import swat3_paint as s3
import swat_paint as sp

SIZE, SS = 2048, int(os.environ.get("SS", "2"))
HANDS = os.path.expanduser(os.environ.get("HANDS", "~/.cache/df-patches/rpgview/hands/work"))
ASSETS = os.path.join(sp.REPO, "src/client/assets/characters")
rgb, smooth, band, gauss, mix, fbm, vnoise, dashes, rect, panel = sp.rgb, sp.smooth, sp.band, sp.gauss, sp.mix, sp.fbm, sp.vnoise, sp.dashes, sp.rect, sp.panel
tone, bevel, stitch, line, nylon, hard, leather, webbing, molle, stable = s3.tone, s3.bevel, s3.stitch, s3.line, s3.nylon, s3.hard, s3.leather, s3.webbing, s3.molle, s3.stable
KEY_A, KEY_B = s3.KEY_A, s3.KEY_B
Texels, edges = s3.Texels, s3.edges
BOUNDS = {}


def paths(name):
    root = os.path.expanduser(os.environ.get("CHARROOT", "/home/siduck/ssd/battle/chars/build"))
    model, work, out = (os.path.join(root, name, k) for k in ("model", "work", "new"))
    os.makedirs(out, exist_ok=True)

    return model, work, out


def frame_of(t, facing=None):
    if facing is None:
        f = np.array((t.mid[0], 0.0, t.mid[2]), np.float32)
    else:
        f = np.array(facing, np.float32)

    f /= max(np.linalg.norm(f), 1e-5)
    r = np.cross((0.0, 1.0, 0.0), f).astype(np.float32)
    r /= max(np.linalg.norm(r), 1e-5)
    rel = t.P - t.mid
    u, v = rel @ r, rel[:, 1]
    face = smooth(0.45, 0.75, t.FN @ f)

    return u, v, face, max(float(np.abs(u).max()), 1e-3), max(float(np.abs(v).max()), 1e-3)


def cloth(t, color, cool, warm, seed=1, weave=0.045, ridge=0.28, crease=0.24, dust=None):
    c = t.fill(color)
    c = mix(c, cool, smooth(0.38, 0.66, fbm(t.P, 5.5, seed, 2)) * 0.75)
    c = mix(c, warm, smooth(0.52, 0.78, fbm(t.P, 8.5, seed + 1, 2)) * 0.65)
    c *= (1 + (fbm(t.P, 26, seed + 2, 2) - 0.5) * 0.07 + (vnoise(t.P, 300, seed + 3) - 0.5) * weave)[:, None]
    c = mix(c, np.clip(c * 1.22, 0, 1), np.clip(gauss(t.d, 0.0045) * ridge, 0, 1))
    c *= (1 - crease * gauss(t.dv, 0.009))[:, None]

    if dust is not None:
        low = smooth(0.44, 0.27, t.y) * smooth(0.35, 0.75, fbm(t.P, 11, seed + 13, 2)) * 0.26
        c = mix(c, dust, low)

    return c


def regions(t):
    x, y, z = t.x, t.y, t.z
    ax = np.abs(x)
    arm = (ax > 0.2) & (y > 1.3)
    leg = (y < 0.93) & ~arm
    torso = ~arm & ~leg
    side = np.where(x >= 0, 1.0, -1.0)
    lx = (x - side * 0.1) * side
    th = np.arctan2(lx, z).astype(np.float32)
    ath = np.arctan2(y - 1.438, z + 0.064).astype(np.float32)

    return arm, leg, torso, th, ath


def wrap_angle(a):
    return np.angle(np.exp(1j * a)).astype(np.float32)


def speckle(t, c, color, scale, seed, low=0.62, high=0.8, amount=0.5):
    return mix(c, color, smooth(low, high, fbm(t.P, scale, seed, 2)) * amount)


def quilt(t, c, h, pitch, depth=0.34, lift=0.2, mask=1.0):
    d = (np.mod(h / pitch, 1.0) - 0.5) * pitch
    seam = pitch / 2 - np.abs(d)
    c = c * (1 - depth * gauss(seam, pitch * 0.09) * mask)[:, None]
    c = c * (1 + lift * gauss(seam - pitch * 0.24, pitch * 0.13) * mask)[:, None]

    return c * (1 - 0.1 * gauss(seam - pitch * 0.5, pitch * 0.2) * mask)[:, None]


def gloss(t, c, light, power=6, amount=0.45):
    spec = np.clip(t.facet @ KEY_A, 0, 1) ** power + 0.6 * np.clip(t.facet @ KEY_B, 0, 1) ** power

    return mix(c, light, np.clip(spec * amount, 0, 1))


def knit(t, color, seed, rib=0.0085, depth=0.2):
    c = tone(t, color, seed, 0.8)
    h = np.arctan2(t.x, t.z - 0.0) * 0.115
    ribs = np.sin(h * math.tau / rib)
    c *= (1 + depth * ribs + (vnoise(t.P, 420, seed + 4) - 0.5) * 0.12)[:, None]
    c *= (1 + 0.07 * np.sin(t.y * math.tau / 0.0055 + np.abs(ribs) * 2))[:, None]

    return bevel(t, c, 0.3, 0.003, 0.2, np.clip(color * 1.9, 0, 1))


def lens(t, deep, sky, glint, low, high, streaks=((-0.058, 0.015, 0.34), (-0.026, 0.0045, 0.32), (0.07, 0.007, 0.18))):
    x, y = t.x, t.y
    a = np.arctan2(x, np.maximum(t.z, 1e-3)).astype(np.float32)
    f = np.clip((y - low) / (high - low), 0, 1)
    zero = np.zeros(t.n, np.float32)
    q = np.stack((a, f * 0.3, zero), 1)
    hz = 0.42 + 0.04 * np.sin(a * 2.3 + 0.6) + 0.035 * (vnoise(q, (9, 1, 1), 3) - 0.5)
    top = mix(t.fill(sky * 0.8), np.clip(glint * 1.1, 0, 1), smooth(hz, 0.96, f))
    cloud = smooth(0.5, 0.75, fbm(np.stack((a * 0.4, f * 0.25, zero), 1), (3, 5, 1), 9, 3))
    top = mix(top, np.clip(glint * 1.2, 0, 1), cloud * smooth(hz + 0.1, 0.9, f) * 0.3)
    skyline = smooth(0.55, 0.62, vnoise(q, (26, 1, 1), 5)) * 0.1 + smooth(0.5, 0.8, vnoise(q, (60, 1, 1), 6)) * 0.04
    top = mix(top, deep * 1.25, (f < hz + skyline).astype(np.float32) * 0.9)
    ground = mix(t.fill(deep * 0.8), deep * 1.6 + np.array((0.04, 0.03, 0.02), np.float32), smooth(0.0, hz, f))
    c = mix(ground, top, smooth(hz - 0.012, hz + 0.012, f))
    c = mix(c, np.clip(glint * 0.95, 0, 1), gauss(f - hz - 0.02, 0.035) * 0.35)
    c = mix(c, deep * 1.2, smooth(0.88, 1.0, f) * 0.75)
    c = mix(c, deep * 0.8, smooth(0.12, 0.0, f) * 0.6)
    skew = x * 0.9 + (y - (low + high) / 2) * 1.1

    for pos, w, k in streaks:
        c = mix(c, np.clip(glint * 1.5, 0, 1), (1 - smooth(w * 0.5, w, np.abs(skew - pos))) * min(k * 1.25, 1.0) * smooth(0.1, 0.35, f))

    c = mix(c, np.clip(c * 1.2 + 0.03, 0, 1), smooth(0.7, 1.35, np.abs(a)) * 0.45)

    return mix(c, c * 0.55, smooth(0.085, 0.13, np.abs(x)) * 0.6)


def glove_paint(color, palm_color, seed=91):
    def paint(t):
        c = tone(t, color, seed, 0.8)
        palm = smooth(-0.25, -0.65, t.N[:, 1])
        c = mix(c, tone(t, palm_color, seed + 2, 0.9), palm)
        c = c * (1 - 0.25 * band(t.N[:, 1] + 0.12, 0.08))[:, None]
        c = mix(c, c * 1.45, band(t.N[:, 1] - 0.05, 0.05) * dashes(t.x + t.z, 0.01) * 0.6)

        if t.name.startswith(("finger", "thumb")):
            span = max(float(t.hi[0] - t.lo[0]), 1e-4)
            s = (np.abs(t.x) - min(abs(float(t.lo[0])), abs(float(t.hi[0])))) / span

            for at in (0.34, 0.66):
                c = c * (1 - 0.34 * gauss(s - at, 0.035))[:, None]
                c = c * (1 + 0.22 * gauss(s - at - 0.07, 0.035) * (1 - palm))[:, None]
        else:
            d = rect(np.abs(t.x) - 0.8, t.z + 0.067, 0.033, 0.032, 0.012)
            c = line(c, d, (t.N[:, 1] > 0.4).astype(np.float32), 0.35, 0.25, 0.0019)

        return bevel(t, c, 0.35, 0.0026)

    return paint


def strap_paint(color):
    return lambda t: webbing(t, color, stable(t.name))


def hard_paint(color, edge=0.6, shine=0.2, scuff=0.35):
    return lambda t: hard(t, color, stable(t.name), edge, shine, scuff)


def nylon_paint(color, inset=0.008, edge=0.42, sew=True):
    return lambda t: nylon(t, color, stable(t.name), inset, edge, sew)


def leather_paint(color):
    return lambda t: leather(t, color, stable(t.name))


def buckle_paint(color):
    def paint(t):
        c = hard(t, color, stable(t.name), 0.7, 0.3, 0.35)
        u, v, face, hu, hv = frame_of(t)
        d = rect(u, v, hu * 0.5, hv * 0.42, 0.003)
        c = c * (1 - 0.5 * (1 - smooth(-0.0004, 0.0004, d)) * face)[:, None]

        return mix(c, np.clip(c * 1.8, 0, 1), gauss(d - 0.0018, 0.0012) * face * 0.6)

    return paint


def pouch_paint(color, facing=None):
    def paint(t):
        c = nylon(t, color * (0.93 + 0.13 * (stable(t.name.split("_")[0]) % 5) / 4), stable(t.name), 0.0075, 0.42)
        u, v, face, hu, hv = frame_of(t, facing)
        c *= (0.86 + 0.24 * smooth(-hv, hv * 0.7, v))[:, None]
        d = rect(u, v + hv * 0.28, hu * 0.62, hv * 0.46, 0.008)

        return line(c, d, face * (hv > 0.03), 0.3, 0.2, 0.0019)

    return paint


def mask_groups(uniform, gear, hands):
    def group(name):
        for k, words in ((2, hands), (0, uniform), (1, gear)):
            if name.startswith(words):
                return k

        return None

    return group


def finish(t, c, style):
    cloth_like = t.name.startswith(style.get("cloth", ("body_low",)))
    limb = t.name.startswith("body_low")
    flat = t.name.startswith(style.get("flat", ("visor", "bootlace")))
    soft = t.FN * 0.35 + t.N * 0.65
    facet = s3.damp(soft / np.maximum(np.linalg.norm(soft, axis=1), 1e-6)[:, None], s3.limb_axis(t), 0.4) if limb else t.facet
    key = np.maximum(facet @ KEY_A, (facet @ KEY_B) * 0.86)
    amount = 0.56 if cloth_like else 0.38
    floor = 0.66 if cloth_like else 0.58

    if limb:
        floor = 0.72

    if flat:
        amount = 0.12

    if t.name.startswith(style.get("bright", ("visor", "bootlace"))):
        floor = 0.8

    light = 1 - amount * 0.5 + amount * smooth(-0.25, 1.0, key) + 0.05 * facet[:, 1]
    ao = smooth(0.06, 0.9, t.ao)
    contact = smooth(0.08, 0.95, t.contact)

    if not cloth_like and not flat:
        ao = ao ** 1.6
        floor -= 0.1

    shade = (floor + (1 - floor) * ao) * (0.72 + 0.28 * contact)
    cool = np.array(style.get("cool", (0.9, 0.93, 1.08)), np.float32)
    dn = t.FN - t.N

    if limb:
        axis = s3.limb_axis(t)
        dn = dn - axis * ((dn * axis).sum(1) * 0.65)[:, None]

    crisp = dn @ KEY_A + 0.7 * (dn @ KEY_B) + 0.5 * dn[:, 1]
    light = light * (1 + np.clip(crisp, -0.4, 0.4) * (0.22 if limb else 0.62 if cloth_like else 0.3))
    c = c * (light * shade)[:, None] * mix(np.ones((t.n, 3), np.float32), np.broadcast_to(cool, (t.n, 3)), np.clip((1.04 - light * shade) * 1.2, 0, 1))
    warm = np.array(style.get("warm", (1.06, 1.0, 0.93)), np.float32)
    c = c * mix(np.ones((t.n, 3), np.float32), np.broadcast_to(warm, (t.n, 3)), smooth(0.55, 1.0, key))

    if not cloth_like and not flat and not t.name.startswith(style.get("bright", ("visor",))):
        rim = gauss(t.d, 0.0032) * smooth(-0.3, 0.7, t.up) * smooth(0.25, 0.7, ao)
        c = mix(c, np.clip(c * 1.45 + 0.04, 0, 1), rim * 0.7)
        c = c * (1 + 0.08 * np.clip(facet[:, 1], 0, 1))[:, None]

    if limb:
        c = c * (1 + 0.1 * np.clip(t.N[:, 1], 0, 1) - 0.06 * np.clip(-t.N[:, 1], 0, 1))[:, None]

    return np.clip(c * (0.93 + 0.13 * smooth(0.15, 1.75, t.y))[:, None], 0, 1)


def pick(rules, name):
    for prefix, fn in rules:
        if prefix.startswith("*") and name.endswith(prefix[1:]):
            return fn

        if name.startswith(prefix):
            return fn

    raise KeyError("no painter for part " + name)


def body(name, rules, group, lift_parts=(), lift=0.0, style=None, mean_gain=(1.0, 1.0, 1.0), unsharp=40):
    style = style or {}
    model, work, out = paths(name)
    sp.PARTS = os.path.join(model, "parts.json")
    sp.mask_of = group
    doc, blob = sp.read(os.path.join(model, name + ".glb"))
    prim = doc["meshes"][0]["primitives"][0]
    P = sp.accessor(doc, blob, prim["attributes"]["POSITION"]).astype(np.float32)
    N = sp.accessor(doc, blob, prim["attributes"]["NORMAL"]).astype(np.float32)
    uv = sp.accessor(doc, blob, prim["attributes"]["TEXCOORD_0"]).astype(np.float64)
    tris = sp.accessor(doc, blob, prim["indices"]).reshape(-1, 3).astype(np.int64)
    res = SIZE * SS
    tid, bary = sp.raster(uv, tris, res)
    names, face_part = sp.part_names(uv, tris)

    if lift_parts:
        lifted = np.flatnonzero([n.startswith(lift_parts) for n in names])
        P[np.unique(tris[np.isin(face_part, lifted)]), 1] -= lift

    ao_map = np.load(os.path.join(work, "ao.npy")).astype(np.float32)
    contact_map = np.load(os.path.join(work, "contact.npy")).astype(np.float32)
    q = P[tris]
    cross = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])
    area = np.linalg.norm(cross, axis=1) / 2
    face_n = (cross / np.maximum(area * 2, 1e-12)[:, None]).astype(np.float32)
    flip = np.sign((face_n * N[tris].mean(1)).sum(1))
    face_n *= np.where(flip == 0, 1, flip)[:, None].astype(np.float32)
    canvas = np.zeros((res, res, 3), np.float32)
    flat = tid.ravel()
    covered = np.flatnonzero(flat >= 0)
    owner = face_part[flat[covered]]
    order = np.argsort(owner, kind="stable")
    covered, owner = covered[order], owner[order]
    starts = np.searchsorted(owner, np.arange(len(names) + 1))
    BOUNDS.clear()

    for k, part in enumerate(names):
        corners = P[tris[face_part == k].ravel()]

        if len(corners):
            BOUNDS[part] = (corners.min(0), corners.max(0))

    for k, part in enumerate(names):
        pix = covered[starts[k] : starts[k + 1]]

        if len(pix) == 0:
            continue

        faces = np.flatnonzero(face_part == k)
        ridge, valley = edges(P, tris[faces], 24 if part.startswith("body_low") else 25)
        corners = P[tris[faces].ravel()]
        painter = pick(rules, part)

        for chunk in np.array_split(pix, max(1, len(pix) // 500_000 + 1)):
            f = flat[chunk]
            b = bary.reshape(-1, 2)[chunk]
            w = np.stack((1 - b[:, 0] - b[:, 1], b[:, 0], b[:, 1]), 1).astype(np.float32)
            pos = (P[tris[f]] * w[..., None]).sum(1)
            nor = (N[tris[f]] * w[..., None]).sum(1)
            nor /= np.maximum(np.linalg.norm(nor, axis=1), 1e-6)[:, None]
            at = np.stack(((chunk % res + 0.5) / res, (chunk // res + 0.5) / res), 1)
            t = Texels(part, pos, nor, face_n[f], sp.bilinear(ao_map, at), sp.bilinear(contact_map, at), area[f].astype(np.float32), ridge, valley, corners.min(0), corners.max(0))
            canvas.reshape(-1, 3)[chunk] = finish(t, painter(t), style)

    done = sp.downsample(canvas, (tid >= 0).astype(np.float32), SIZE)
    im = Image.fromarray((np.clip(done, 0, 1) * 255 + 0.5).astype(np.uint8), "RGB")
    im = im.filter(ImageFilter.UnsharpMask(radius=0.8, percent=unsharp, threshold=1))
    im.save(os.path.join(out, name + "_base.png"))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=int(os.environ.get("JQ", "88")), optimize=True, subsampling=0)
    data = buf.getvalue()
    sp.replace_image(os.path.join(model, name + ".glb"), os.path.join(out, name + ".glb"), data)

    for lod in (name + ".lod1.glb", name + ".lod2.glb"):
        s3.strip_image(os.path.join(model, lod), os.path.join(out, lod))

    soften.run(out, os.path.join(model, "parts.json"), 0.45, name)

    decoded = Image.open(io.BytesIO(data))
    sp.etc(decoded, os.path.join(out, name + ".m1.etc"), 1024)
    means = sp.mask(decoded, os.path.join(out, name + ".mask"))
    means = [m * g for m, g in zip(means, mean_gain)]
    open(os.path.join(out, name + ".parts"), "wb").write(struct.pack("<3f", *means))
    print("BODY", name, "jpeg", len(data), "means", [round(m, 4) for m in means])


def hands(name, colors, paint=None):
    import swat_hands

    out = paths(name)[2]

    for key, value in colors.items():
        if not hasattr(sp, key):
            raise KeyError(key)

        setattr(sp, key, value)

    swat_hands.PAINT.update(paint or {})

    with tempfile.TemporaryDirectory(dir=out) as tmp:
        swat_hands.main(tmp, HANDS)

        for ext in ("png", "jpg", "etc"):
            shutil.move(os.path.join(tmp, "vmhands_swat." + ext), os.path.join(out, f"vmhands_{name}.{ext}"))


def install(name):
    out = paths(name)[2]
    files = [f"{name}{s}" for s in (".glb", ".lod1.glb", ".lod2.glb", ".m1.etc", ".mask.etc", ".mask.png", ".parts")] + [f"vmhands_{name}.etc", f"vmhands_{name}.jpg"]

    for f in files:
        shutil.copyfile(os.path.join(out, f), os.path.join(ASSETS, f))

    print("INSTALLED", name, sum(os.path.getsize(os.path.join(ASSETS, f)) for f in files), "bytes")


def run(name, rules, group, hand_colors, hand_paint=None, **kw):
    if "hands" not in sys.argv[1:]:
        body(name, rules, group, **kw)

    if "body" not in sys.argv[1:]:
        hands(name, hand_colors, hand_paint)

    if "install" in sys.argv[1:]:
        install(name)
