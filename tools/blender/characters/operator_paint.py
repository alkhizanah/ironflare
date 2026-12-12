import io
import math
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import soften
import operator_head as swat3_head
import swat3_paint as base
import swat_paint as sp

ROOT = os.path.join(os.path.expanduser(os.environ.get("CHARROOT", "~/.cache/df-patches/operator/chars")), "operator")
MODEL = os.path.join(ROOT, "model")
OUT = os.path.join(ROOT, "new")
WORK = os.path.join(ROOT, "work")
NAME = "operator"
SIZE, SS = int(os.environ.get("TEX", "4096")), int(os.environ.get("SS", "1"))
rgb, smooth, band, gauss, mix, fbm = sp.rgb, sp.smooth, sp.band, sp.gauss, sp.mix, sp.fbm
line, nylon, hard, tone, bevel, webbing = base.line, base.nylon, base.hard, base.tone, base.bevel, base.webbing

PALETTE = dict(
    CLOTH=rgb(40, 50, 100),
    CLOTH_COOL=rgb(32, 40, 84),
    CLOTH_WARM=rgb(50, 59, 104),
    VEST=rgb(44, 42, 49),
    WEB=rgb(50, 48, 55),
    POUCH=rgb(52, 49, 56),
    FLAP=rgb(60, 57, 64),
    LATCH=rgb(40, 38, 44),
    BELT=rgb(50, 47, 52),
    BUCKLE=rgb(100, 94, 98),
    STRAP=rgb(90, 80, 76),
    PAD=rgb(74, 68, 76),
    SOFT=rgb(38, 36, 42),
    HOLSTER=rgb(46, 44, 50),
    METAL=rgb(98, 94, 100),
    BOOT=rgb(48, 48, 58),
    SOLE=rgb(32, 32, 40),
    LACE=rgb(116, 112, 122),
    GLOVE=rgb(46, 44, 54),
    PALM=rgb(60, 56, 64),
    MASK=rgb(30, 30, 38),
    HELMET=rgb(54, 53, 66),
    CUP=rgb(90, 84, 84),
)

for key, value in PALETTE.items():
    setattr(base, key, value)

ID_TAN = rgb(176, 122, 86)
WING_INK = rgb(226, 226, 230)
PATCH = rgb(36, 36, 40)
TAN_PARTS = ("legstrap", "hanger", "legbuckle", "platform", "idpanel", "cup", "helmet_top")
BLACK_FIXED = ("sleevepatch", "backpatch")
EMBLEM_WING = ((62, 82), (374, 82), (412, 112), (434, 152), (444, 240), (392, 206), (346, 186), (332, 170), (138, 170))
EMBLEM_GEM = ((481, 50), (522, 80), (481, 160), (441, 80))
EMBLEM_CHEVRON = ((170, 208), (372, 208), (481, 320), (590, 208), (792, 208), (698, 310), (622, 312), (481, 434), (340, 312), (264, 310))


def emblem_mask(width=420):
    k = width / 838
    h = int(round(384 * k)) + 8
    im = Image.new("L", (width + 8, h), 0)
    pen = ImageDraw.Draw(im)
    shapes = [EMBLEM_WING, tuple((962 - x, y) for x, y in EMBLEM_WING), EMBLEM_GEM, EMBLEM_CHEVRON]

    for s in shapes:
        pen.polygon([((x - 62) * k + 4, (y - 50) * k + 4) for x, y in s], fill=255)

    return np.asarray(im.filter(ImageFilter.GaussianBlur(1.2)), np.float32) / 255


EMBLEM = emblem_mask()


def emblem(u, v):
    h, w = EMBLEM.shape
    x = np.clip(((u + 1) / 2 * (w - 1)).astype(int), 0, w - 1)
    y = np.clip(((1 - (v + 1) / 2) * (h - 1)).astype(int), 0, h - 1)
    inside = (np.abs(u) <= 1) & (np.abs(v) <= 1)

    return EMBLEM[y, x] * inside


def wing_decal(t, c, u, v, hu, hv, face):
    aspect = EMBLEM.shape[1] / EMBLEM.shape[0]
    half_w = min(hu * 0.8, hv * 0.8 * aspect)
    m = emblem(u / half_w, v / (half_w / aspect)) * face
    ink = t.fill(WING_INK) * (0.9 + 0.12 * sp.vnoise(t.P, 400, 801))[:, None]
    worn = smooth(0.62, 0.8, fbm(t.P, 90, 803, 2)) * 0.35

    return mix(c, ink, m * (1 - worn))


def uniform(t):
    x, y, z = t.x, t.y, t.z
    ax = np.abs(x)
    c = t.fill(base.CLOTH)
    c = mix(c, base.CLOTH_COOL, smooth(0.4, 0.7, fbm(t.P, 4.5, 1, 2)) * 0.6)
    c = mix(c, base.CLOTH_WARM, smooth(0.5, 0.8, fbm(t.P, 7.0, 2, 2)) * 0.5)
    tri = getattr(t, "tri", None)

    if tri is not None:
        h = np.sin(tri * 12.9898 + 78.233) * 43758.5453
        h = h - np.floor(h)
        c *= (1 + (h - 0.5) * FACET_TINT)[:, None]

    arm = (ax > 0.2) & (y > 1.3)
    leg = (y < 0.93) & ~arm
    torso = ~arm & ~leg
    lm = leg.astype(np.float32)
    am = arm.astype(np.float32)
    side = np.where(x >= 0, 1.0, -1.0)
    lx = (x - side * 0.1) * side
    th = np.arctan2(lx, z).astype(np.float32)
    outer = np.angle(np.exp(1j * (th - 1.72))).astype(np.float32) * 0.095
    c = line(c, outer, lm * (y < 0.9), 0.22, 0.1)
    pocket = sp.rect(th * 0.09 - 0.13, y - 0.72, 0.05, 0.07, 0.01)
    c = c * np.where((pocket < 0) & leg, 0.94, 1.0)[:, None]
    c = line(c, pocket, lm, 0.3, 0.16, 0.002)
    flap = sp.rect(th * 0.09 - 0.13, y - 0.77, 0.054, 0.022, 0.006)
    c = c * np.where((flap < 0) & leg, 1.06, 1.0)[:, None]
    c = line(c, flap, lm, 0.32, 0.16, 0.002)
    front = ((y > 0.8) & (y < 0.945) & (z > 0.0)).astype(np.float32)
    c = line(c, x - 0.006, front, 0.3, 0.12)
    ath = np.arctan2(y - 1.438, z + 0.064).astype(np.float32)
    under = np.angle(np.exp(1j * (ath + 1.75))).astype(np.float32) * 0.07
    c = line(c, under, am * (ax < 0.67), 0.2, 0.08)
    yoke = smooth(1.36, 1.38, y) * smooth(0.06, 0.1, ax) * (torso.astype(np.float32) * np.where(z < 0, 1.0, smooth(1.4, 1.43, y)))
    raglan = am * smooth(0.42, 0.4, ax) * smooth(1.43, 1.445, y)
    elbow_patch = am * smooth(0.4, 0.415, ax) * smooth(0.57, 0.555, ax) * smooth(-0.01, 0.01, -(z + 0.064))
    panel = np.clip(yoke + raglan + elbow_patch, 0, 1)
    c = mix(c, c * np.array((0.66, 0.66, 0.72), np.float32), panel)
    c = line(c, (panel - 0.5).astype(np.float32) * 0.02, ((panel > 0.05) & (panel < 0.95)).astype(np.float32), 0.25, 0.12, 0.002)
    cuff = smooth(0.66, 0.665, ax) * am
    c = mix(c, np.clip(c * 1.28 + 0.01, 0, 1), cuff)
    c = line(c, ax - 0.662, am, 0.4, 0.2, 0.0018)
    hem = lm * smooth(0.33, 0.325, y)
    c = mix(c, np.clip(c * 1.12, 0, 1), hem)
    c = line(c, y - 0.33, lm, 0.36, 0.16, 0.0018)
    c = line(c, y - 1.006, (torso & (y < 1.03)).astype(np.float32), 0.26, 0.12)
    c = base.weave(t, c, 0.8, 5)
    c = mix(c, np.clip(c * 1.2, 0, 1), np.clip(gauss(t.d, 0.004) * 0.25, 0, 1))
    c *= (1 - 0.18 * gauss(t.dv, 0.008))[:, None]
    neck = (y > 1.47) & (ax < 0.11)
    inner = neck & ((t.N[:, 1] > 0.35) | (t.FN[:, 1] > 0.35))
    c = mix(c, c * 0.3, inner.astype(np.float32) * 0.9)
    dust = smooth(0.42, 0.28, y) * smooth(0.4, 0.75, fbm(t.P, 11, 14, 2)) * 0.12

    return mix(c, rgb(96, 92, 90), dust * lm)


FACET_TINT = float(os.environ.get("FACET_TINT", "0.16"))


def plate(t):
    c = base_plate(t)
    front = t.name == "plate_front"
    sign = 1 if front else -1
    face = (t.FN[:, 2] * sign > 0.35).astype(np.float32)
    u = t.x * sign
    d = sp.rect(u, t.y - 1.315, 0.15, 0.02, 0.004)

    return line(c, d, face * (np.abs(u) < 0.16), 0.22, 0.12)


def patch_frame(t, axis):
    if axis == "z":
        u = (t.x - t.mid[0]) * np.sign(t.mid[2] or 1.0) * -1
        v = t.y - t.mid[1]
        face = (np.abs(t.FN[:, 2]) > 0.5).astype(np.float32)
        hu = (t.hi[0] - t.lo[0]) / 2
        hv = (t.hi[1] - t.lo[1]) / 2
    else:
        u = -(t.z - t.mid[2]) * np.sign(t.mid[0])
        v = t.y - t.mid[1]
        face = (np.abs(t.FN[:, 0]) > 0.45).astype(np.float32)
        hu = (t.hi[2] - t.lo[2]) / 2
        hv = (t.hi[1] - t.lo[1]) / 2

    return u, v, face, max(hu, 1e-3), max(hv, 1e-3)


def id_panel(t):
    c = tone(t, ID_TAN, 811, 0.6)
    c *= (1 + (sp.vnoise(t.P, 500, 812) - 0.5) * 0.14)[:, None]
    u, v, face, hu, hv = patch_frame(t, "z")
    d = sp.rect(u, v, hu * 0.86, hv * 0.8, 0.003)
    c = line(c, d, face, 0.3, 0.2, 0.0015)

    for sx in (-1, 1):
        r = np.hypot(u - sx * hu * 0.7, v - hv * 0.55)
        c = mix(c, t.fill(rgb(70, 66, 64)), (1 - smooth(0.0028, 0.0042, r)) * face)

    return bevel(t, c, 0.45, 0.0026)


def back_patch(t):
    c = nylon(t, PATCH, 821, 0.007, 0.45)
    u, v, face, hu, hv = patch_frame(t, "z")

    return wing_decal(t, c, u, v, hu, hv, face)


def sleeve_patch(t):
    c = nylon(t, PATCH, base.stable(t.name), 0.005, 0.45)
    u = t.z - t.mid[2]
    v = np.abs(t.mid[0]) - np.abs(t.x)
    hu = (t.hi[2] - t.lo[2]) / 2
    hv = (t.hi[0] - t.lo[0]) / 2
    face = smooth(0.2, 0.5, t.FN[:, 1])
    side = smooth(0.3, 0.6, np.abs(t.FN[:, 2]) + np.abs(t.FN[:, 0]))
    out = np.maximum(face, side)

    return wing_decal(t, c, u, v, hu, hv, out)


def visor(t):
    c = base_visor(t)
    lum = c @ np.array((0.3, 0.59, 0.11), np.float32)
    blue = mix(t.fill(rgb(44, 92, 150)), rgb(120, 172, 220), np.clip((lum - 0.05) * 2.2, 0, 1)[:, None])

    return mix(c, blue, 0.88)


def shoulder_pad(t):
    c = hard(t, rgb(80, 75, 82), base.stable(t.name), 0.6, 0.2, 0.3)

    return c * (1 - 0.28 * band(np.abs(t.x) - 0.226, 0.0022))[:, None]


def elbow(t):
    return hard(t, rgb(88, 80, 80), base.stable(t.name), 0.6, 0.22, 0.35)


def tan_web(t, color=None):
    c = tone(t, base.STRAP if color is None else color, base.stable(t.name), 0.6)
    c *= (1 + 0.03 * np.sin((t.y + (t.x + t.z) * 0.4) * 1250))[:, None]

    return bevel(t, c, 0.18, 0.0028)


base_plate = base.plate
base_visor = base.visor
base.uniform = uniform
base.plate = plate
base.visor = visor
base.sleeve_patch = sleeve_patch
base.shoulder_pad = shoulder_pad
SWAP = {"body_low": uniform, "plate": plate, "visor": visor, "sleevepatch": sleeve_patch, "shoulderpad": shoulder_pad}
base.RULES = (
    ("idpanel", id_panel),
    ("backpatch", back_patch),
    ("bantenna", base.dark_rubber),
    ("shroud_window", lambda t: hard(t, rgb(40, 40, 44), 905, 0.5, 0.2, 0.2)),
    ("shroud", lambda t: hard(t, rgb(118, 114, 110), 903, 0.7, 0.3, 0.3)),
    ("elbow", elbow),
    ("legstrap", tan_web),
    ("kneestrap", lambda t: webbing(t, base.WEB, base.stable(t.name))),
    ("hanger", lambda t: tan_web(t, base.STRAP * 0.95)),
) + tuple((k, SWAP.get(k, f)) for k, f in base.RULES if k not in ("elbow", "legstrap", "kneestrap", "hanger"))


def finish(t, c):
    if t.name.startswith("body_low"):
        f = t.FN * FACET + t.N * (1 - FACET)
        t.facet = f / np.maximum(np.linalg.norm(f, axis=1), 1e-6)[:, None]

    return base_finish(t, c)


FACET = float(os.environ.get("FACET", "0.9"))
base_finish = base.finish
base.finish = finish


def mask_of(name):
    if name.startswith("body_low"):
        return 0

    if name.startswith(TAN_PARTS) or name.startswith(BLACK_FIXED):
        return None

    return original_mask(name)


original_mask = sp.mask_of
sp.mask_of = mask_of


def body():
    sp.PARTS = os.path.join(MODEL, "parts.json")
    base.MODEL, base.OUT, base.WORK = MODEL, OUT, WORK
    doc, blob = sp.read(os.path.join(MODEL, NAME + ".glb"))
    prim = doc["meshes"][0]["primitives"][0]
    P = sp.accessor(doc, blob, prim["attributes"]["POSITION"]).astype(np.float32)
    N = sp.accessor(doc, blob, prim["attributes"]["NORMAL"]).astype(np.float32)
    uv = sp.accessor(doc, blob, prim["attributes"]["TEXCOORD_0"]).astype(np.float64)
    tris = sp.accessor(doc, blob, prim["indices"]).reshape(-1, 3).astype(np.int64)
    res = SIZE * SS
    tid, bary = sp.raster(uv, tris, res)
    names, face_part = sp.part_names(uv, tris)
    lifted = np.flatnonzero([n.startswith(swat3_head.PARTS) for n in names])
    P[np.unique(tris[np.isin(face_part, lifted)]), 1] -= swat3_head.LIFT
    ao_map = np.load(os.path.join(WORK, "ao.npy")).astype(np.float32)
    contact_map = np.load(os.path.join(WORK, "contact.npy")).astype(np.float32)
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

    for k, name in enumerate(names):
        corners = P[tris[face_part == k].ravel()]

        if len(corners):
            base.BOUNDS[name] = (corners.min(0), corners.max(0))

    for k, name in enumerate(names):
        pix = covered[starts[k] : starts[k + 1]]

        if len(pix) == 0:
            continue

        faces = np.flatnonzero(face_part == k)
        ridge, valley = base.edges(P, tris[faces], 24 if name.startswith("body_low") else 25)
        corners = P[tris[faces].ravel()]

        for chunk in np.array_split(pix, max(1, len(pix) // 500_000 + 1)):
            f = flat[chunk]
            b = bary.reshape(-1, 2)[chunk]
            w = np.stack((1 - b[:, 0] - b[:, 1], b[:, 0], b[:, 1]), 1).astype(np.float32)
            pos = (P[tris[f]] * w[..., None]).sum(1)
            nor = (N[tris[f]] * w[..., None]).sum(1)
            nor /= np.maximum(np.linalg.norm(nor, axis=1), 1e-6)[:, None]
            tex = np.stack(((chunk % res + 0.5) / res, (chunk // res + 0.5) / res), 1)
            t = base.Texels(name, pos, nor, face_n[f], sp.bilinear(ao_map, tex), sp.bilinear(contact_map, tex), area[f].astype(np.float32), ridge, valley, corners.min(0), corners.max(0))
            t.tri = f.astype(np.float32)
            canvas.reshape(-1, 3)[chunk] = base.finish(t, base.painter(name)(t))

    out = sp.downsample(canvas, (tid >= 0).astype(np.float32), SIZE)
    im = Image.fromarray((np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8), "RGB")
    im = im.filter(ImageFilter.UnsharpMask(radius=0.8, percent=40, threshold=1))
    im.save(os.path.join(OUT, NAME + "_base.png"))
    pack(im)


def pack(im):
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=int(os.environ.get("JQ", "95")), optimize=True, subsampling=0)
    data = buf.getvalue()
    sp.replace_image(os.path.join(MODEL, NAME + ".glb"), os.path.join(OUT, NAME + ".glb"), data)

    for suffix in (".lod1.glb", ".lod2.glb"):
        base.strip_image(os.path.join(MODEL, NAME + suffix), os.path.join(OUT, NAME + suffix))

    soften.run(OUT, os.path.join(MODEL, "parts.json"), float(os.environ.get("SOFTEN", "0.7")), NAME)
    decoded = Image.open(io.BytesIO(data))
    sp.etc(decoded, os.path.join(OUT, NAME + ".m1.etc"), int(os.environ.get("ETC_SIZE", "2048")))
    means = sp.mask(decoded, os.path.join(OUT, NAME + ".mask"))
    open(os.path.join(OUT, NAME + ".parts"), "wb").write(struct.pack("<3f", *means))
    print("BODY jpeg", len(data), "means", [round(m, 4) for m in means])


def hands():
    import swat_hands

    sp.UNIFORM = base.CLOTH
    sp.UNIFORM_DEEP = base.CLOTH_COOL * 0.86
    sp.UNIFORM_FADE = base.CLOTH_WARM * 1.1
    sp.UNIFORM_LIGHT = rgb(98, 112, 168)
    sp.SEAM = rgb(84, 96, 150)
    sp.GLOVE = base.GLOVE
    sp.SUEDE = base.PALM
    sp.LEGWEB = base.STRAP
    sp.BUCKLE = base.BUCKLE
    sp.THREAD = rgb(96, 94, 100)
    swat_hands.main(OUT, sp.HANDS)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)

    if "pack" in sys.argv[1:]:
        pack(Image.open(sys.argv[-1]).convert("RGB"))
        sys.exit(0)

    if "hands" not in sys.argv[1:]:
        body()

    if "body" not in sys.argv[1:]:
        hands()
