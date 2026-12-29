"""Embedded material charts for the construction genset."""

from pathlib import Path
import os
import numpy as np
from PIL import Image

DEST = Path(os.environ["TMPDIR"]) / "genset_asset"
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


def sat(a):
    return np.clip(a, 0, 1)


def screw(rgb, x, y, r=0.055):
    rad = np.hypot(U - x, V - y)
    rgb = mix(rgb, paint([28, 20, 16], noise(W, H) * 4), sat((r * 1.26 - rad) * 300))
    face = paint([136, 119, 99], (V - y) * 68 / r + noise(W, H) * 9)
    face += np.exp(-abs(rad - r * 0.8) * 224)[..., None] * 51
    face -= sat((0.13 * r - abs(U - x + (V - y) * 0.58)) * 400)[..., None] * 68
    return mix(rgb, face, sat((r - rad) * 500))


def sheet(zone):
    grain = noise(W, H)
    clouds = fbm(8, 8)
    grit = fbm(87, 87, 3)
    dust = fbm(36, 36, 4)
    stretch = fbm(153, 4, 4)
    edge = np.minimum(np.minimum(U, 1 - U), np.minimum(V, 1 - V))
    if zone in ("band", "skid", "blade", "lip"):
        edge = np.minimum(np.minimum(U, 1 - U) * 5, np.minimum(V, 1 - V)) * 0.26
    trim = np.exp(-np.maximum(edge - 0.009, 0) * 66)
    ding = sat((grit + 0.35 * dust + 0.22 * clouds + 0.41 * grain - 3.34 + 1.26 * trim) * 2)
    line = sat((noise(26, 441) + grit * 0.39 + grain * 0.31 + clouds * 0.45 - 3.6) * 2.5)
    wear = grain * 5 + clouds * 2 + dust * 2.8 + grit * 2.8 + stretch * 1.4
    if zone in ("door", "side", "roof", "band", "blade", "lip"):
        pigment = [216, 156, 0] if zone != "roof" else [221, 171, 16]
        rgb = paint(pigment, wear)
        rgb -= trim[..., None] * np.array([32, 24, 0])
        rgb += np.exp(-abs(edge - 0.021) * 487)[..., None] * np.array([31, 38, 27])
        if zone == "roof":
            ding += sat((grit + dust * 0.63 + clouds * 0.66 - 3.1) * 2) * 0.37
            line *= 2
        if zone in ("blade", "lip"):
            rgb -= sat((V - 0.4) * 1.6)[..., None] * np.array([52, 43, 1])
            rgb += np.exp(-abs(V - 0.093) * 32)[..., None] * np.array([30, 42, 70])
        if zone == "band":
            ding += sat(
                (grit + 0.29 * grain + 0.36 * clouds + 0.47 * dust - 2.73 + sat((0.38 - V) * 3)) * 2.7
            )
            rgb -= np.exp(-V * 3)[..., None] * np.array([43, 26, 1])
        if zone == "side":
            rgb -= np.exp(-(1 - V) * 18)[..., None] * np.array([57, 41, 0])
            rgb -= np.exp(-V * 15)[..., None] * np.array([31, 24, 0])
        if zone == "door":
            rgb -= np.exp(-V * 12)[..., None] * np.array([16, 12, 0])
        # Deep primer breakouts interrupt the long edge of the pressed sheet.
        ding += line
        ding += sat((fbm(77, 91, 3) + 0.22 * grain + 0.22 * dust + trim * 0.49 - 3.04) * 5.8)
        rgb[:, :, 2] = np.minimum(rgb[:, :, 2], 24 if zone == "roof" else 5)
        rgb = mix(rgb, paint([250, 215, 145], wear), np.roll(ding, 2, axis=0) * 0.81)
        rgb = mix(rgb, paint([64, 45, 32], wear * 2.3), ding)
        return image(rgb)
    c = {
        "skid": [59, 52, 47],
        "steel": [65, 62, 60],
        "silver": [154, 144, 129],
        "fin": [133, 119, 109],
        "hinge": [124, 109, 97],
        "rubber": [12, 8, 5],
        "latch": [122, 111, 100],
        "stud": [126, 105, 83],
        "rim": [49, 40, 35],
    }[zone]
    rgb = paint(c, wear * 1.29)
    if zone == "rubber":
        return image(rgb * 0.63)
    if zone == "fin":
        rgb += ((0.55 - V) * 102)[..., None]
    rgb += (-trim * 23 + np.exp(-abs(edge - 0.023) * 234) * 39)[..., None]
    rust = sat(
        (-0.6 + dust * 0.42 + grit * 0.7 + grain * 0.23 + clouds * 0.23 + trim * 1.3 - 1.68) * 3.1
    )
    if zone == "skid":
        rust += sat(
            (dust * 0.53 + grit * 0.31 + clouds * 0.24 + grain * 0.21 - 1.75 + np.exp(-V * 7) * 1.41)
            * 2.6
        )
        rgb += np.exp(-abs(V - 0.122) * 78)[..., None] * 23
    rgb = mix(rgb, paint([113, 72, 39], wear * 1.8), rust * (0.315 if zone == "skid" else 0.61))
    if zone in ("latch", "stud", "hinge"):
        rgb += np.exp(-abs(edge - 0.053) * 151)[..., None] * 26
        rgb -= sat((0.031 - edge) * 98)[..., None] * 41
        if zone == "hinge":
            for x in (0.158, 0.81):
                for y in (0.226, 0.776):
                    rgb = screw(rgb, x, y, 0.078)
            rgb -= np.exp(-abs(U - 0.392) * 53)[..., None] * 99
            rgb += (
                sat((0.094 - abs(U - 0.396)) * 253)[..., None]
                * (64 * np.cos((U - 0.405) * 32) - 12)[..., None]
            )
            rgb -= (
                sat((0.092 - abs(U - 0.396)) * 278)[..., None]
                * (np.exp(-abs(V - 0.328) * 155) + np.exp(-abs(V - 0.671) * 155))[..., None]
                * 82
            )
        if zone == "stud":
            rgb = screw(rgb, 0.5, 0.5, 0.302)
        if zone == "latch":
            rgb = screw(rgb, 0.729, 0.50, 0.156)
            rgb += np.exp(-abs(V - 0.867) * 35)[..., None] * 38
    if zone == "rim":
        for x in (0.037, 0.963):
            for y in (0.038, 0.962):
                rgb = screw(rgb, x, y, 0.013)
    return image(rgb)


def instrument():
    grid(544, 384)
    n = noise(W, H) * 6 + fbm(66, 5) * 3 + fbm(9, 8) * 2
    edge = np.minimum(np.minimum(U, 1 - U), np.minimum(V, 1 - V))
    rgb = paint([92, 87, 82], n + np.exp(-abs(edge - 0.027) * 188) * 41 - np.exp(-edge * 85) * 54)
    for x in (0.056, 0.944):
        for y in (0.076, 0.924):
            rgb = screw(rgb, x, y, 0.022)
    for x, c in zip((0.21, 0.5, 0.79), ([211, 120, 0], [72, 98, 75], [194, 174, 144])):
        d = np.maximum(abs(U - x) - 0.071, (abs(V - 0.697) - 0.096) * 0.7)
        rgb = mix(rgb, paint([18, 14, 12], n), sat((0.019 - d) * 460))
        rgb = mix(
            rgb, paint(c, n + (V - 0.697) * 172 + np.exp(-abs(d + 0.008) * 256) * 51), sat(-d * 381)
        )
    d = np.maximum(abs(U - 0.5) - 0.33, (abs(V - 0.298) - 0.111) * 0.70)
    rgb = mix(rgb, paint([32, 24, 20], n + np.exp(-abs(d - 0.022) * 312) * 72), sat((0.041 - d) * 294))
    return image(mix(rgb, paint([65, 72, 77], n * 0.35 + (V - 0.298) * 56 + U * 8), sat(-d * 384)))


def main():
    grid(512, 512)
    atlas = Image.new("RGB", (1536, 1024))
    for k, name in enumerate(("door", "side", "roof", "band", "blade", "lip")):
        atlas.paste(sheet(name), (k % 3 * 512, (1 - k // 3) * 512))
    write("Enamel", atlas)
    grid(256, 256)
    atlas = Image.new("RGB", (768, 768))
    for k, name in enumerate(
        ("skid", "steel", "silver", "fin", "hinge", "rubber", "latch", "stud", "rim")
    ):
        atlas.paste(sheet(name), (k % 3 * 256, (2 - k // 3) * 256))
    write("Hardware", atlas)
    grid(384, 384)
    dx = (U * 39 + 0.5 * (np.floor(V * 42) % 2)) % 1 - 0.5
    dy = V * 42 % 1 - 0.5
    r = np.hypot(dx, dy)
    panel = paint([8, 6, 3], noise(W, H) * 4 + sat((r - 0.398) * 20) * (32 + dy * 29))
    write("Screen", image(panel))
    write("Instrument", instrument())


main()
