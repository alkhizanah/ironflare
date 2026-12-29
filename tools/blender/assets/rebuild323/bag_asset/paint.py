"""Embedded material charts for the construction bag."""

from pathlib import Path
import os
import numpy as np
from PIL import Image

DEST = Path(os.environ["TMPDIR"]) / "bag_asset"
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


def webbing(u, v):
    strand = u + 0.004 * np.sin(v * 41) + 0.003 * np.sin(v * 73)
    ribs = 18 * np.cos(strand * 2 * np.pi * 11) + 8 * np.sin(strand * 2 * np.pi * 35)
    cross = 8 * np.cos(v * 2 * np.pi * 122)
    piping = np.minimum(u, 1 - u)
    return paint(
        [73, 62, 49],
        ribs
        + cross
        + np.exp(-abs(piping - 0.062) * 88) * 31
        - np.exp(-abs(piping) * 18) * 36
        + noise(W, H) * 11,
    )


def canvas():
    grid(1024, 896)
    atlas = Image.new("RGB", (2 * W, 2 * H))
    for side in range(4):
        rim = U > 0.807
        u = (U - 0.008) / 0.788
        v = (V - 0.01) / 0.98
        x = np.minimum(u, 1 - u)
        warp = fbm(9, 11, 5)
        grit = noise(W, H)
        patches = fbm(21, 25, 4)
        grit2 = fbm(43, 49, 4)
        wind = fbm(4, 4, 5)
        w = v + np.sin(u * 9 + side * 31) * 0.005 + 0.0023 * warp
        # Broad flank folds and dog-ears concentrated at the loaded bottom corners.
        light = 3.3 * wind + 4.4 * warp + grit * 10 + grit2 * 4.5
        for flank in (u, 1 - u):
            for j in range(6):
                slope = rng.uniform(-0.41, 1.1)
                root = rng.uniform(0.014, 0.262)
                track = v - root - slope * flank + 0.010 * warp + 0.007 * wind
                fade = np.clip(1 - flank * rng.uniform(3.1, 6.4), 0, 1)
                light += fade * (29 * np.exp(-abs(track - 0.014) * 55) - 46 * np.exp(-abs(track) * 77))
            for j in range(4):
                lean = rng.uniform(-0.21, 1.08)
                track = flank - 0.036 - lean * (1 - v) + 0.009 * wind + 0.004 * warp
                fade = np.clip(1 - (1 - v) * rng.uniform(1.9, 4), 0, 1)
                light += fade * (32 * np.exp(-abs(track - 0.022) * 43) - 52 * np.exp(-abs(track) * 76))
        light = np.where(
            rim,
            wind * 3 + warp * 4.6 + grit * 11 + grit2 * 4 + 12 * np.sin(83 * w) * np.exp(-v * 6),
            light,
        )
        wa = 2 * np.pi * (U * 191 + 0.38 * warp + 0.19 * wind)
        we = 2 * np.pi * (w * 163 + 0.1 * warp)
        light += 12 * np.sin(wa) + 12 * np.sin(we) + 16 * np.sin(wa * 0.5) * np.cos(we * 0.5)
        dirt = np.clip(0.32 - v + patches * 0.051 + wind * 0.049, 0, 0.7)
        light -= (
            dirt * 102
            + np.exp(-np.abs(v) * 26) * 34
            + np.clip((patches + 0.56 * grit2 - 1.78) * 2, 0, 1) * 22
        )
        rgb = paint([148, 133, 117], light)
        # The taupe warp passes through both panel side seams and the gusset.
        band = np.minimum(abs(w - 0.718), abs(w - 0.782))
        rgb = mix(rgb, paint([106, 93, 80], light * 0.96), np.clip((0.018 - band) * 800, 0, 1) * 0.9)
        # Turned hem, edge binding, lockstitch and slight shadow beside the seam.
        t = x - 0.035 + 0.0027 * warp
        seam = (
            -65 * np.exp(-abs(t) * 304)
            + 39 * np.exp(-abs(t + 0.005) * 298)
            - 12 * np.exp(-abs(t - 0.011) * 66)
        )
        seam += np.exp(-abs(t - 0.005) * 332) * np.sin(v * 514) * 38
        rgb += np.where(rim, 0, seam)[..., None]
        rgb += (
            -47 * np.exp(-abs(w - 0.951) * 245)
            + 27 * np.exp(-abs(w - 0.961) * 203)
            + np.sin(wa * 0.72) * 16 * np.exp(-abs(w - 0.968) * 314)
        )[..., None]
        # Reinforced sewn end of each loop. The strip continues over the mouth as mesh.
        q = (x - 0.035) / 0.083 + 0.5
        t = (v - 0.811) / 0.189
        inset = np.minimum(np.minimum(q, 1 - q), np.minimum(t, 1 - t) * 2.2)
        box = np.minimum(abs(np.minimum(q, 1 - q) - 0.094), abs(np.minimum(t, 1 - t) - 0.055) * 2.2)
        stitch = np.minimum(box, np.minimum(abs(q - t), abs(q + t - 1)) + 0.005)
        sewing = np.clip((0.022 - stitch) * 83, 0, 1) * (0.78 + 0.22 * np.cos(t * 122 + q * 26))
        web = webbing(q, t * 0.16)
        web += sewing[..., None] * 89
        rgb *= 1 - 0.31 * (np.exp(-abs(inset) * 4) * (~rim))[..., None]
        rgb = mix(rgb, web, (inset > 0) & (~rim))
        atlas.paste(image(rgb), ((side % 2) * W, (1 - side // 2) * H))
    write("Canvas", atlas)
    grid(128, 1024)
    write("Web", image(webbing(U, V)))


def quarry():
    grid(768, 768)
    grit = noise(W, H)
    clumps = fbm(53, 48, 4)
    fines = fbm(177, 201, 3)
    fog = fbm(6, 6, 5)
    shadow = np.clip(np.maximum(abs(U - 0.51), abs(V - 0.48)) * 3 - 0.78, 0, 0.68)
    f = grit * 19 + clumps * 6 + fines * 13 + fog * 5 - 82 * shadow
    raw = paint([157, 121, 81], f)
    stones = noise(76, 83) + 0.27 * clumps
    raw = mix(raw, paint([75, 54, 34], f * 0.81), np.clip((stones - 1.91) * 5, 0, 1))
    raw = mix(raw, paint([206, 185, 147], f * 0.76), np.clip((-stones - 1.99) * 4, 0, 1))
    write("Sand", image(raw))


canvas()
quarry()
