import math

import numpy as np

import near
import props
from scene import DECAL

PITCH = 8.0
TALL_PITCH = 30.0
JITTER = 0.1
POST_IN = 0.5
TALL_OUT = 1.0
DASH_ON = 3.0
DASH_PERIOD = 6.0
SEAM_PERIOD = 22.0
KERB_STRIPE = 8
PAINT_LAYER = 5
RUT_OFFSETS = (-4.33, 0.0, 4.33)
WHEELS = 0.82


def sample(T, s):
    s = np.asarray(s, float) % T.length
    f = s / T.spacing
    i = np.floor(f).astype(int) % T.n
    j = (i + 1) % T.n
    t = (f - np.floor(f))[..., None]
    p = T.pts[i] * (1 - t) + T.pts[j] * t
    tan = T.tan[i] * (1 - t) + T.tan[j] * t
    tan = tan / np.linalg.norm(tan, axis=-1, keepdims=True)
    nrm = np.stack([tan[..., 1], -tan[..., 0]], -1)

    return p, tan, nrm


def ground_y(T, x, z):
    return T.height(np.atleast_1d(x), np.atleast_1d(z))


def blocked(T, ev, extra=()):
    n = T.n
    mask = np.zeros(n, bool)

    def block(centre, reach):
        mask[(np.arange(centre - reach, centre + reach + 1)) % n] = True

    tunnel = T.cfg.get("tunnel")

    if tunnel:
        a, b = tunnel
        length = (b - a) % n

        for k in range(-10, length + 11):
            mask[(a + k) % n] = True

    for b in T.cfg.get("bridges", []):
        block(b, 14)

    block(0, 5)

    for s in ev.starts:
        for dist in (300, 200, 100, 60):
            block((s - int(dist / T.spacing)) % n, 4)

    for centre, reach in extra:
        block(centre, reach)

    return mask


def slots(T, rng, mask):
    out = []

    for sign in (-1, 1):
        s = rng.uniform(0, PITCH)
        tall = rng.uniform(0, TALL_PITCH)
        run = 0

        while s < T.length:
            i = int(s / T.spacing) % T.n

            if not mask[i]:
                is_tall = tall <= 0

                if is_tall:
                    tall += TALL_PITCH * (1 + rng.uniform(-JITTER, JITTER))
                    run += 1

                out.append((s, sign, is_tall, run))

            step = PITCH * (1 + rng.uniform(-JITTER, JITTER))
            s += step
            tall -= step

    return out


def post_frame(T, s, sign, inset):
    p, tan, nrm = sample(T, s)
    off = T.lim[0, 0 if sign < 0 else 1] + inset
    c = p + nrm * sign * off
    y = float(ground_y(T, c[0], c[1])[0])

    return props.Frame(c[0], y, c[1], nrm[0], nrm[1]), c, y


def snow_pole(scene, f, rng, K):
    h = float(rng.uniform(1.7, 2.0))
    props.beam(scene, f.at(0, -0.15, 0), f.at(0, h, 0), 0.08, props.PAINT, K["body"], (0, 1), 4)
    props.beam(scene, f.at(0, h - 0.42, 0), f.at(0, h, 0), 0.09, props.PAINT, K["top"], (0, 1), 4)
    props.face(scene, [f.at(-0.04, h - 0.34, -0.052), f.at(0.04, h - 0.34, -0.052), f.at(0.04, h - 0.1, -0.052), f.at(-0.04, h - 0.1, -0.052)], -f.v, props.PAINT, K["lens"], 1.0, (0, 1), glow=True)


def stake(scene, f, rng, K):
    h = float(rng.uniform(1.25, 1.5))
    props.beam(scene, f.at(0, -0.15, 0), f.at(0, h, 0), 0.14, props.BARK, K["body"], (0, 1), 4)
    props.beam(scene, f.at(0, h - 0.34, 0), f.at(0, h, 0), 0.15, props.PAINT, K["top"], (0, 1), 4)


def cairn(scene, f, rng, K):
    turn = float(rng.uniform(0, 2 * math.pi))
    g = props.Frame(f.o[0], f.o[1], f.o[2], math.cos(turn), math.sin(turn))
    size = float(rng.uniform(0.85, 1.15))
    h = -0.1

    for width, rise in ((0.95, 0.38), (0.68, 0.34), (0.44, 0.3)):
        w = width * size / 2
        props.box(scene, g, -w, w, h, h + rise * size, -w * 0.85, w * 0.85, props.CONCRETE, K["stone"], 1.2, (0, 1), "udlrfb", h < 0)
        h += rise * size * 0.92
        g = props.Frame(g.o[0], g.o[1], g.o[2], math.cos(turn + 0.6), math.sin(turn + 0.6))
        turn += 0.6


def bamboo(scene, f, rng, K):
    h = float(rng.uniform(1.7, 2.1))
    props.beam(scene, f.at(0, -0.15, 0), f.at(0, h, 0), 0.1, props.PAINT, K["body"], (0, 1), 4)

    for rise in (0.55, 1.1, 1.6):
        if rise < h - 0.1:
            props.beam(scene, f.at(0, rise, 0), f.at(0, rise + 0.05, 0), 0.13, props.PAINT, K["node"], (0, 1), 4)


def wood_post(scene, f, rng, K):
    h = float(rng.uniform(1.2, 1.4))
    props.beam(scene, f.at(0, -0.15, 0), f.at(0, h, 0), 0.14, props.BARK, K["wood"], (0, 1), 4)
    props.beam(scene, f.at(0, h - 0.24, 0), f.at(0, h, 0), 0.15, props.PAINT, K["band"], (0, 1), 4)


def small(scene, f, rng, K, count):
    kind = K["small"]

    if kind == "snow":
        snow_pole(scene, f, rng, K)
    elif kind == "mesa":
        (cairn if count % 3 == 2 else stake)(scene, f, rng, K)
    else:
        (wood_post if count % 4 == 3 else bamboo)(scene, f, rng, K)


def board(scene, f, K):
    props.beam(scene, f.at(0, -0.2, 0), f.at(0, 2.5, 0), 0.12, props.PAINT, K["pole"], (0, 1), 4)
    props.face(scene, [f.at(-0.55, 1.65, -0.08), f.at(0.55, 1.65, -0.08), f.at(0.55, 2.4, -0.08), f.at(-0.55, 2.4, -0.08)], -f.v, props.PAINT, K["plate"], 1.0, (0, 1))
    props.face(scene, [f.at(-0.5, 2.1, -0.09), f.at(0.5, 2.1, -0.09), f.at(0.5, 2.35, -0.09), f.at(-0.5, 2.35, -0.09)], -f.v, props.PAINT, K["mark"], 1.0, (0, 1))
    props.face(scene, [f.at(0.55, 1.65, 0.08), f.at(-0.55, 1.65, 0.08), f.at(-0.55, 2.4, 0.08), f.at(0.55, 2.4, 0.08)], f.v, props.METAL, props.DARK, 1.0, (0, 1))


def mast(scene, f, K, palette, hue):
    h = 6.3
    props.beam(scene, f.at(0, -0.3, 0), f.at(0, h, 0), 0.13, props.METAL if K["metal"] else props.PAINT, K["pole"], (0, 1), 4)

    for k in range(2):
        w = 2.2
        top = h - 0.35 - k * 1.45
        face = [f.at(0.07, top, 0.0), f.at(0.07 + w, top, 0.0), f.at(0.07 + w, top - 1.15, 0.0), f.at(0.07, top - 1.15, 0.0)]
        tint = palette[(hue + k) % len(palette)]
        props.face(scene, face, -f.v, props.BANNER, tint, uv=[[0, 0.75], [1, 0.75], [1, 0.5], [0, 0.5]], lods=(0, 1))
        props.face(scene, face[::-1], f.v, props.BANNER, tint, uv=[[1, 0.5], [0, 0.5], [0, 0.75], [1, 0.75]], lods=(0, 1))


def lamp(scene, f, K):
    props.beam(scene, f.at(0, -0.2, 0), f.at(0, 6.4, 0), 0.14, props.METAL, K["pole"], (0, 1), 4)
    props.beam(scene, f.at(0, 6.3, 0), f.at(0, 6.55, 1.3), 0.09, props.METAL, K["pole"], (0,), 4)
    props.box(scene, f, -0.18, 0.18, 6.46, 6.62, 1.1, 1.75, props.METAL, props.DARK, 0.5, (0,))


def post_crossarm(scene, f, K):
    props.beam(scene, f.at(0, -0.4, 0), f.at(0, 6.6, 0), 0.24, props.BARK, K["pole"], (0, 1), 4)
    props.box(scene, f, -0.1, 0.1, 5.9, 6.05, -0.8, 0.8, props.BARK, K["pole"], 1.0, (0, 1))
    props.box(scene, f, -0.1, 0.1, 5.4, 5.55, -0.55, 0.55, props.BARK, K["pole"], 1.0, (0, 1))


def tall(scene, T, f, sign, K, palette, count):
    kind = K["tall"][count % len(K["tall"])]

    if kind == "board":
        board(scene, f, K)
        return

    out = props.Frame(f.o[0], f.o[1], f.o[2], f.u[0] * sign, f.u[2] * sign)

    if kind == "lamp":
        toward = -f.u * sign
        lamp(scene, props.Frame(f.o[0], f.o[1], f.o[2], toward[2], -toward[0]), K)
    elif kind == "crossarm":
        post_crossarm(scene, f, K)
    else:
        mast(scene, out, K, palette, count)


def place(T, scene, rng, ev, theme, extra=()):
    K = theme["pace"]
    mask = blocked(T, ev, extra)
    palette = theme["flags"]
    near_count = 0
    tall_count = 0
    posts = []

    for s, sign, is_tall, run in slots(T, rng, mask):
        if is_tall:
            f, c, y = post_frame(T, s, sign, TALL_OUT)
            tall(scene, T, f, sign, K, palette, run)
            tall_count += 1
            posts.append((s, sign, True))
        else:
            f, c, y = post_frame(T, s, sign, -POST_IN)
            small(scene, f, rng, K, near_count)
            near_count += 1
            posts.append((s, sign, False))

    print("pace small", near_count, "tall", tall_count)

    return posts


def strip_decal(T, scene, s, offset, width, region, tint, alpha, lift, lods, columns=3):
    u0, v0, u1, v1 = near.REGION[region]
    p, tan, nrm = sample(T, s)
    off = np.broadcast_to(np.asarray(offset, float), s.shape)
    across = np.linspace(-0.5, 0.5, columns) * width
    lateral = off[:, None] + across[None, :]
    x = p[:, 0, None] + nrm[:, 0, None] * lateral
    z = p[:, 1, None] + nrm[:, 1, None] * lateral
    crown = T.cfg.get("crown", 0.0) * np.clip(1 - (lateral / 6.5) ** 2, 0, 1)
    y = T.height(x, z) + lift + crown
    along = np.linspace(0, 1, len(s))[:, None]
    uv = np.stack(np.broadcast_arrays(u0 + (u1 - u0) * along, v0 + (v1 - v0) * (np.linspace(0, 1, columns)[None, :])), -1)
    verts, tris = props.strip(np.stack([x, y, z], -1))
    weight = np.broadcast_to(np.asarray(alpha, float).reshape(-1, 1) if np.ndim(alpha) else alpha, (len(s), columns)).reshape(-1)
    scene.add(DECAL, lods, verts, tris, uv.reshape(-1, 2), tint, T.ground_normal(x, z).reshape(-1, 3), PAINT_LAYER, weight=weight)


def dashes(T, scene, offset, width, tint, alpha):
    s = 0.0

    while s + DASH_ON <= T.length:
        strip_decal(T, scene, s + np.linspace(0, DASH_ON, 4), offset, width, "line", tint, alpha, 0.036, (0, 1))
        s += DASH_PERIOD


def seams(T, scene, rng, theme):
    hl = 6.5 - 0.7
    s = rng.uniform(0, SEAM_PERIOD)
    count = 0

    while s < T.length:
        light = count % 3 == 2
        lateral = np.linspace(-hl, hl, 9)
        p, tan, nrm = sample(T, np.full(2, s))
        x = p[0, 0] + nrm[0, 0] * lateral
        z = p[0, 1] + nrm[0, 1] * lateral
        width = float(rng.uniform(0.1, 0.16))
        lift = 0.035 + 0.001 * (count % 3)
        a = np.stack([x - tan[0, 0] * width / 2, z - tan[0, 1] * width / 2], 1)
        b = np.stack([x + tan[0, 0] * width / 2, z + tan[0, 1] * width / 2], 1)
        rows = np.stack([a, b], 1)
        xx = rows[..., 0]
        zz = rows[..., 1]
        crown = T.cfg.get("crown", 0.0) * np.clip(1 - (lateral[:, None] / 6.5) ** 2, 0, 1)
        yy = T.height(xx, zz) + lift + crown
        verts, tris = props.strip(np.stack([xx, yy, zz], -1))
        u0, v0, u1, v1 = near.REGION["line"]
        uv = np.stack(np.broadcast_arrays(u0 + (u1 - u0) * np.linspace(0, 1, len(lateral))[:, None], v0 + (v1 - v0) * np.array([[0.2, 0.8]])), -1)
        tint = (0.52, 0.52, 0.54) if light else (0.07, 0.07, 0.08)
        alpha = float(rng.uniform(0.12, 0.2)) if light else float(rng.uniform(0.3, 0.45))
        scene.add(DECAL, (0, 1), verts, tris, uv.reshape(-1, 2), tint, T.ground_normal(xx, zz).reshape(-1, 3), PAINT_LAYER, weight=alpha)

        count += 1
        s += SEAM_PERIOD * (1 + rng.uniform(-0.2, 0.2))

    print("pace seams", count)


def ruts(T, scene, rng, line, theme):
    tint = tuple(theme["skid"]["tint"])
    step = 2.0
    s = np.arange(0.0, T.length, step)
    idx = np.arange(len(s)) % T.n
    lanes = [np.full(len(s), c) for c in RUT_OFFSETS]
    lanes.append(line[idx] + 0.0)

    for k, lane in enumerate(lanes):
        fade = 0.35 + 0.65 * near.value_noise(s, np.full(len(s), float(k)), 1 / 40.0, 301 + k)
        fade = np.clip((fade - 0.3) * 1.5, 0, 1)

        for sign in (-1, 1):
            width = 0.5 + 0.12 * (k % 2)
            alpha = (0.09 + 0.17 * fade) * (0.8 if k < 3 else 1.1)

            for a in range(0, len(s) - 1, 12):
                b = min(a + 13, len(s))
                strip_decal(T, scene, s[a:b], lane[a:b] + sign * WHEELS, width, "skid", tint, alpha[a:b], 0.034, (0,))


def features(T, scene, rng, ev, theme, line, extra=()):
    seams(T, scene, rng, theme)
    ruts(T, scene, rng, line, theme)
    P = theme["paint"]
    lane_alpha = float(np.clip(1.08 - P["wear"] * 0.4, 0.7, 0.97))

    for o in (-6.5 / 3, 6.5 / 3):
        dashes(T, scene, o, 0.18, P["centre"], lane_alpha)
