"""Larch refuge. UV strips for the individual trunks, quarter-sawn boards, glazing and roof."""

from pathlib import Path
import os
import numpy as np
from PIL import Image, ImageDraw

DEST = Path(os.environ["TMPDIR"]) / "refuge_asset"
DEST.mkdir(exist_ok=True)
rng = np.random.default_rng(297042)


def grid(w, h):
    global U, V, W, H
    W, H = w, h
    V, U = np.mgrid[:h, :w].astype("f")
    V = 1 - (V + 0.5) / h
    U = (U + 0.5) / w


def noise(w, h):
    g = rng.standard_normal((h, w)).astype("f")
    return np.asarray(
        Image.fromarray(np.pad(g, 2, mode="wrap")).transform(
            (W, H), Image.Transform.AFFINE, (w / W, 0, 2, 0, h / H, 2), Image.Resampling.BICUBIC
        )
    )


def fbm(w, h, n=5):
    return sum(noise(w * 2**i, h * 2**i) * 0.67**i for i in range(n))


def paint(c, t):
    return np.asarray(c, dtype="f") + t[..., None]


def mix(a, b, t):
    return a + (b - a) * np.clip(t, 0, 1)[..., None]


def image(rgb):
    return Image.fromarray(np.clip(rgb, 0, 255).astype("uint8"))


def write(name, im):
    im.save(DEST / (name + ".jpg"), quality=95, subsampling=0)


def timber(length, fibres, tone, knots):
    """Peeling bark, old axe checks, pin knots and frost-silvered earlywood."""
    shift = 0.006 * fbm(4, 3, 3) + 0.004 * noise(17, 4) + 0.003 * noise(38, 7)
    knot = np.zeros_like(U)
    for i in range(knots):
        dx = (U - rng.uniform(0.015, 0.985)) * length * rng.uniform(5.6, 10.2)
        dy = (V - rng.uniform(0.04, 0.94)) * fibres * rng.uniform(5.2, 10.4)
        r2 = dx * dx + dy * dy
        shift += dy * 0.115 / fibres * np.exp(-0.85 * r2)
        knot += (np.sin(18 * np.sqrt(r2)) * 24 - 52) * np.exp(-1.2 * r2) + 15 * np.exp(-0.49 * r2)
    phase = (V + shift) * fibres
    early = np.sin(136 * phase + noise(8, 6) * 3)
    rough = fbm(8, 8)
    grit = noise(W, H)
    fine = fbm(23, 68, 3)
    splits = -np.maximum(0, noise(11, 85) + 0.3 * fine - 1.24) * 58
    f = (
        6 * noise(15, 123)
        + 4 * rough
        + grit * 13
        + 6 * fine
        + 6 * early
        + 5 * np.sin(249 * phase)
        + knot
        + splits
    )
    hue = np.array(tone, dtype="f")
    rgb = paint(hue, f)
    bleached = np.clip(0.23 * fbm(20, 104) + 0.07 * rough - 0.09, 0, 0.58)
    rgb = mix(rgb, paint([144, 128, 116], f * 0.68), bleached)
    skin = np.clip(0.45 * fbm(24, 98) + 0.21 * fine + 0.07 * rough - 0.79, 0, 0.8)
    return mix(rgb, paint([61, 43, 34], f * 0.43), skin)


def trunks():
    grid(768, 64)
    atlas = Image.new("RGB", (W, H * 12))
    for row in range(12):
        base = np.array([96, 70, 56]) + rng.uniform(-11, 8)
        rgb = timber(7, 0.7, base, 12)
        # Remnants of the cambium layer are darkest near the damp course edges, with honey wood showing through.
        flake = fbm(26, 9, 5)
        fissure = fbm(82, 20, 3)
        lit = fbm(20, 12, 4)
        dry = np.clip((flake * 0.89 + fissure * 0.66 + lit * 0.41 - 0.42) * 1.5, 0, 1)
        rough = noise(W, H) * 12 + 9 * lit + fissure * 8
        rgb = mix(rgb, paint([136, 95, 62], rough), dry * 0.79)
        rgb = mix(
            rgb,
            paint([60, 49, 48], rough * 0.72),
            np.clip(-0.45 * flake - fissure * 0.21 - 0.17, 0, 0.9),
        )
        rgb = mix(rgb, paint([79, 69, 64], rough), np.clip((V - 0.45) * 2 + lit * 0.16 - 0.22, 0, 0.52))
        # A narrow compression shadow where every saddle touches its neighbour.
        d = np.minimum(V, 1 - V)
        side = np.minimum(U, 1 - U)
        shed = 0.38 + 0.565 * np.clip((d - 0.032) * 3.3, 0, 1)
        shed *= 1 - 0.31 * np.exp(-(((side - 0.084) / 0.032) ** 2))
        rgb *= shed[..., None]
        rgb += (np.exp(-(((V - 0.48) / 0.145) ** 2)) * 14)[..., None]
        im = image(rgb)
        brush = ImageDraw.Draw(im, "RGBA")
        for i in range(60):
            x = rng.uniform(-80, W)
            y = rng.uniform(1, H - 1)
            l = rng.uniform(15, 225)
            h = rng.uniform(-4, 4)
            points = [
                (x, y),
                (x + l * 0.34, y + h),
                (x + l * 0.51, y + h - 0.67),
                (x + l, y + h * 0.18 + 1),
            ]
            brush.line(
                points,
                fill=(33, 19, 13, int(rng.uniform(100, 234))),
                width=int(rng.choice([1, 1, 2, 3])),
            )
            brush.line([(a, b + 1.8) for a, b in points[1:]], fill=(226, 179, 123, 94), width=1)
        atlas.paste(im, (0, (11 - row) * H))
    write("Pine", atlas)
    grid(160, 160)
    ends = Image.new("RGB", (W * 4, H * 4))
    for row in range(16):
        x = U - 0.5 + rng.uniform(-0.06, 0.054)
        y = V - 0.5 + rng.uniform(-0.05, 0.063)
        coarse = fbm(5, 5, 4)
        grit = noise(W, H)
        r = np.hypot(x, y) + coarse * 0.006
        a = np.arctan2(x, y)
        ring = r * 224 + 1.4 * np.sin(27 * r) + 0.68 * coarse
        f = (
            grit * 14
            + coarse * 6
            + 6 * np.sin(r * 115)
            - 26 * np.maximum(0, np.sin(ring) - 0.04)
            + rng.uniform(-15, 6)
        )
        f -= np.exp(-np.abs(r) * 22) * 53
        for j in range(5):
            q = a - rng.uniform(-3.14, 3.14)
            split = abs(np.sin(q) + 0.013 * coarse + 0.009 * grit)
            f -= (
                np.clip((0.046 - split) * 38, 0, 1)
                * np.clip((r - rng.uniform(0.039, 0.32)) * 19, 0, 1)
                * (np.cos(q) > 0)
                * 92
            )
        rgb = paint([168, 125, 81], f)
        rgb = mix(
            rgb,
            paint([65, 44, 33], f * 0.52),
            (np.hypot(U - 0.5, V - 0.5) + 0.008 * coarse - 0.388) * 20,
        )
        ends.paste(image(rgb), ((row % 4) * W, (3 - row // 4) * H))
    write("Heartwood", ends)


def trim():
    grid(1024, 512)
    rgb = timber(4, 1.42, [153, 109, 70], 5)
    write("Trim", image(rgb))
    # Long grain runs up each gable. Both roof verges throw a shadow on the top of the boards.
    for name, w, h, count, tone in (
        ("Gable", 1536, 1024, 36, [154, 117, 95]),
        ("Door", 512, 896, 9, [133, 104, 79]),
    ):
        grid(h, w)
        # Individual sawn faces. Keep fibres long through the entire height,
        # with a few local grain reversals around pin knots and split edges.
        gable = name == "Gable"
        pigment = np.array(tone, dtype="f")
        phase = (V + 0.00064 * noise(4, 14) + 0.00025 * noise(26, 31)) * count
        board = np.floor(phase).astype(int) % count
        t = phase % 1
        gap = np.minimum(t, 1 - t)
        warp = noise(4, count * 2) * .041 + noise(9, count * 4) * .019
        vein = 0
        for i in range(count):
            x = (t - rng.uniform(.25, .75)) * 6
            y = (U - rng.uniform(.07, .96)) * (21 if gable else 16)
            dist = x*x + y*y
            ring = np.exp(-dist * 1.54) * (board == i)
            warp += x * ring * .24
            vein = vein + ring * (np.sin(21*np.sqrt(dist))*31 - 78)
        frequency = rng.uniform(24, 52, count)[board]
        grain = (t + warp) * frequency
        bands = np.sin(grain) + .4 * np.sin(grain * 1.9)
        split = np.maximum(0, noise(6, count*7) + .29*noise(27, count*11) - 1.02)
        shade = (5 * bands + 7 * noise(6, count * 8) + 6 * noise(25, count * 9)
                 + 16 * noise(W, H) + 7 * noise(43, count * 12) + vein - 36 * split)
        # A narrow, shaded joint with a sunlit bevel on one side.
        shade += -155*np.exp(-gap*16) + 31*np.exp(-((t-.095)/.039)**2)
        shade += rng.uniform(-22, 23, count)[board]
        if gable:
            shade += 19*np.clip((V - .45)*3.5,0,1)
            shade += 6*np.clip((U - .48)*4,0,1)
            # Sill and soffit occlusion. The wall UVs share the same
            # vertical origin through the triangular part of the gable.
            edge = .975 - .762 * np.abs(V-.5) - U
            shade -= 46*np.clip(1-edge*13,0,1) + 28*np.exp(-U*37)
            shade -= 18*np.minimum(1, np.exp(-np.abs(V-.407)*100)+np.exp(-np.abs(V-.777)*100))
        else:
            shade -= 39 * np.exp(-np.minimum(V,1-V)*24)
            for u in (.214, .783):
                shade -= 42 * np.exp(-abs(U-u)*48)
                for v in (.091,.29,.51,.726,.89):
                    shade -= 75 * np.clip((.013-np.hypot(1.72*(U-u),V-v))*370,0,1)
        # Break up the saw cuts with split fibres and short flaked streaks.
        strand = noise(65, count*5)
        checking = np.clip((noise(18,count*4)+.8*strand-.94)*1.25,0,1)
        shade += 5*strand + 6*noise(32, count*6) - 23*checking
        shade += 17 * np.roll(checking, 3, axis=0)
        raw = paint(pigment, shade)
        if gable:
            raw += np.clip((U-.42)*4,0,1)[..., None]*[9,-2,-9]
            raw += (V<.415)[..., None]*[0,3,6]
        silver = np.clip(.14 + .12*noise(5, count*3) + .085*noise(13, count*9), 0, .52)
        raw = mix(raw, paint([155,139,121], shade*.92), silver)
        boards = image(raw.transpose(1, 0, 2)[::-1, ::-1, :])
        # Split fibres pull away along the grain. Hairline checks end at
        # different heights and catch light on one side of the split.
        pen = ImageDraw.Draw(boards, "RGBA")
        marks = np.random.default_rng(31731 + count)
        for i in range(count*34):
            x = marks.uniform(.05, count-.05)*w/count
            y = marks.uniform(-.17,1.)*h
            length = marks.uniform(.012,.21)**1.22*h
            dx = marks.uniform(-3,3)
            line = [(x,y),(x+.35*dx,y+.18*length),
                    (x+.45*dx-1.6,y+.46*length),(x+dx,y+length)]
            pen.line([(a+2.2,b) for a,b in line[1:]],(247,203,136,128),2)
            pen.line(line,(42,30,22,int(marks.uniform(90,195))),int(marks.choice([1,2,2,3])))
        write(name, boards)


def winter():
    grid(1024, 768)
    grit = noise(W, H)
    churn = fbm(39, 34, 5)
    ridge = fbm(5, 7)
    ski = fbm(14, 17, 5)
    fine = fbm(114, 72, 4)
    shade = 6.9 * churn + 4.55 * ski + 6.55 * grit + 2.1 * ridge + 5.2 * fine
    shade += np.clip(noise(128, 86) - 1.24, 0, 1) * 26
    wind = fbm(25, 68, 4)
    shade += np.clip(wind * 8 + noise(18, 140) * 6, -18, 19)
    edge = np.minimum(V, 1 - V)
    shade -= np.clip(1 - edge * 18, 0, 1) * (17 + wind * 5 + churn * 4)
    # Low relief from wind-compacted pillows. Bake a broad, directional
    # response so each roof slope and the banks retain their own shape.
    drift = fbm(11, 12, 4) + .23*fbm(37, 45, 3) + .085*fine
    dv, du = np.gradient(drift)
    n = np.clip(137*du - 189*dv,-49,38)
    pocket = np.clip((.18 - drift)*.38,0,1)
    snow = paint([248, 253, 267], .64*shade + n)
    snow -= pocket[...,None]*[44,35,21]
    write("Snow", image(snow))
    grid(256, 256)
    g = noise(W, H)
    tint = fbm(8, 7, 5) * 5 + g * 7 + noise(52, 6) * 4
    write("Iron", image(paint([68, 62, 63], tint)))
    write("Zinc", image(paint([115, 122, 131], tint)))
    # Twelve hand-hewn blocks with an occlusion margin around each face.
    grid(320, 166)
    atlas = Image.new("RGB", (W * 3, H * 4))
    for i in range(12):
        mineral = fbm(15, 11)
        grain = noise(W, H)
        large = fbm(4, 3)
        chips = noise(65, 44)
        edge = (
            np.minimum(np.minimum(U, 1 - U) * 1.9, np.minimum(V, 1 - V))
            + 0.009 * mineral
            + 0.008 * chips
        )
        val = grain * 13 + mineral * 9 + chips * 7 + large * 7 + rng.uniform(-7, 7)
        # Split faces with a raised arris, pale seams and a broken lower lip.
        bedding = V * 4.9 + .26*large + .095*mineral
        val += 24*np.exp(-((bedding % 1-.5)/.091)**2) - 22*np.exp(-((bedding % 1-.425)/.072)**2)
        val -= np.clip((0.154 - edge) * 10, 0, 1) * 58
        val += np.exp(-abs(edge - 0.126) * 32) * 31 + np.clip(chips - 1, 0, 1) * 27
        # Lower courses are damper and darker. Reserve the top atlas
        # rows for the drier granite, with lighter freshly split edges.
        slope = np.gradient(mineral + .82*large,axis=0) * 73
        val += np.clip(slope,-32,32)
        rock = paint([109, 98, 88] if i >= 6 else [91, 82, 75], val)
        atlas.paste(image(rock), (W * (i % 3), H * (3 - i // 3)))
    write("Sill", atlas)
    grid(1536, 768)
    boards = timber(6, 3, [93, 73, 63], 7)
    boards = (boards - [93, 73, 63]) * 0.54 + [93, 73, 63]
    phase = (V + 0.00075 * noise(6, 26)) * 11
    crack = np.minimum(phase % 1, 1 - phase % 1)
    wear = fbm(38, 124, 3)
    skin = np.clip((wear - 1) * 0.47, 0, 0.9)
    boards = mix(boards, paint([116, 84, 57], noise(W, H) * 18), skin)
    boards += (
        -83 * np.exp(-crack * 18)
        + 33 * np.exp(-(((phase % 1 - 0.087) / 0.048) ** 2))
        + rng.uniform(-12, 15, 11)[np.floor(phase).astype(int) % 11]
    )[..., None]
    # Exposed heartwood at the ridges and broken horizontal checks.
    boards -= 22*np.clip((V-.64)*5.,0,1)[...,None]
    lap = image(boards)
    line = ImageDraw.Draw(lap, "RGBA")
    wear_rng = np.random.default_rng(1075)
    for k in range(780):
        x = wear_rng.uniform(-100, W)
        y = wear_rng.uniform(0, H)
        span = wear_rng.uniform(9, 173)
        points = [(x,y),(x+span*.27,y+1),(x+span*.56,y-1),(x+span,y+1)]
        line.line(points,(31,21,19,146),2)
        line.line([(a,b+2.5) for a,b in points[1:]],(196,125,67,102),2)
    # Timber inside the recessed entry is sheltered from the sky. Store
    # the two jambs and lintel above the largest side-wall UV (8/11).
    shade = np.asarray(lap, dtype="f") * [.755, .807, .926]
    shadow = image(shade)
    for x, v in [(-.52,.756),(1.08,.876)]:
        u=(x+2.83)/5.66
        # Dest U follows original V and dest V follows original U.
        patch = shadow.crop((round(u*W)-4,round(.49*H)-2,round((u+.085)*W)+4,H))
        patch = patch.transpose(Image.Transpose.TRANSVERSE).resize((round(.51*W)+8,round(.085*H)+4))
        lap.paste(patch,(round(.033*W)-4,round((1-v-.085)*H)-2))
    patch = shadow.crop((round(.49*W)-4,round(.49*H)-3,round(.70*W)+3,round(.62*H)+3))
    lap.paste(patch,(round(.713*W)-4,round(.107*H)-3))
    write("Lap", lap)
    grid(1024, 256)
    write("Dark", image(timber(4, 0.85, [78, 68, 65], 3) * 0.85))


def glass():
    grid(512, 512)
    sky = paint([49, 61, 76], V * 13 + fbm(4, 4) * 6)
    g = noise(W, H)
    for i in range(2):
        slope = (
            0.5
            - i * 0.24
            + abs(U - 0.56) * 0.53
            + 0.119 * np.sin(U * 11 + 2 * i)
            + 0.042 * noise(12, 1)
            + 0.019 * noise(41, 1)
        )
        snow = np.clip((V - slope) * 6 + fbm(13, 9) * 0.32 + 0.42, 0, 1)
        rock = paint([23 - i * 8, 30 - i * 8, 43 - i * 8], snow * 48 + fbm(12, 15) * 4)
        sky = mix(sky, rock, (slope - V) * 380)
    for i in range(38):
        x = rng.uniform(-0.22, 1.22)
        z = rng.uniform(0.21, 0.62) + (0.39 if i in (1, 2, 3, 4) else 0)
        h = z - V
        d = np.abs(U - x)
        w = (h * 0.217 + 0.006) * (0.89 + 0.2 * np.cos(168 * h) + 0.17 * noise(34, 146))
        branch = (h > 0) & (w > d)
        sky = mix(
            sky,
            paint([18, 26, 35], fbm(8, 14, 4) * 4 + np.maximum(0, np.sin(170 * h) + g * 0.54) * 9),
            branch * 0.79,
        )
    edge = np.minimum(np.minimum(U, 1 - U), np.minimum(V, 1 - V))
    sky *= (0.52 + 0.48 * np.clip(edge * 9, 0, 1))[..., None]
    write("Glass", image(sky + [24, 39, 58] + g[..., None] * 5.6))


trunks()
trim()
winter()
glass()
