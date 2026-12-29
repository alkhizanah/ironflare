"""Weathered Alpine barn swatches. All relief patterns are synthetic, in sRGB."""

import os
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "alpine_asset"))
import paint as sw

OUT = Path(os.environ["TMPDIR"]) / "if-barn003-asset"
OUT.mkdir(exist_ok=True)
sw.out = OUT
rng = np.random.default_rng(32653)


def fieldstone():
    sw.setup(1024)
    x, y = sw.U, sw.V
    grit = sw.noise(1024)
    chips = sw.fbm(17, 6)
    low = sw.fbm(5, 6)
    rock = sw.paint([139, 129, 117], grit * 13 + chips * 10 + low * 8 + sw.noise(230) * 9)
    sw.write("granite", rock[::2, ::2])
    a = x + sw.noise(14, 18) * 0.009 + chips * 0.0026
    b = y + sw.noise(17, 14) * 0.009 + chips * 0.0031
    d0 = np.full_like(x, 99.0)
    d1 = d0.copy()
    base = np.zeros_like(x)
    age = base.copy()
    vv = base.copy()
    for j in range(6):
        for i in range(4):
            X = (i + 0.5 + 0.48 * (j % 2) + rng.uniform(-0.25, 0.25)) / 4
            Y = (j + 0.54 + rng.uniform(-0.22, 0.22)) / 6
            rx = a - X
            ry = b - Y
            rx -= np.round(rx)
            ry -= np.round(ry)
            dx = (rx + ry * rng.uniform(-0.21, 0.21)) * rng.uniform(3.7, 4.4)
            dy = (ry + rx * rng.uniform(-0.15, 0.15)) * rng.uniform(5.5, 6.2)
            metric = (np.abs(dx) ** 2.56 + np.abs(dy) ** 2.56) ** 0.39
            inside = metric < d0
            d1 = np.minimum(np.maximum(d0, metric), d1)
            d0 = np.minimum(metric, d0)
            base = np.where(inside, rng.uniform(-25, 28), base)
            age = np.where(inside, rng.uniform(-0.78, 0.69), age)
            vv = np.where(inside, dy - 0.36 * dx, vv)
    gap = d1 - d0
    rim = np.exp(-(((gap - 0.12) / 0.093) ** 2))
    light = (
        base
        + vv * 23
        + rim * vv * 62
        - np.exp(-gap * 16) * 70
        + np.clip(low * 0.12 + grit - 0.97, 0, 1) * 9
    )
    rgb = rock + light[:, :, None] + age[:, :, None] * [16, 7, -3]
    mortar = sw.paint([60, 56, 52], chips * 7 + grit * 9)
    sw.write("rubble", sw.mix(mortar, rgb, (gap - 0.017) * 46))


def timber():
    sw.setup(1024)
    x, y = sw.U, sw.V
    warp = sw.noise(4, 8)
    grain = y + 0.004 * sw.noise(5, 27) + 0.0017 * sw.noise(9, 66) + warp * 0.0041
    knots = np.zeros_like(x)
    for _ in range(29):
        dx = (x - rng.random()) * 41
        dy = (y - rng.random()) * 61
        r2 = dx * dx + dy * dy
        grain += 0.016 * dy * np.exp(-1.27 * r2)
        knots += np.exp(-r2 * 1.8) * (24 * np.sin(np.sqrt(r2) * 28) - 79)
    grainlines = sw.noise(7, 454) * 10 + np.sin(grain * 1530) * 6 + sw.noise(17, 212) * 11
    flakes = sw.fbm(16, 5)
    value = grainlines + knots * 0.75 + sw.noise(5, 44) * 9 + sw.noise(1024) * 8 + flakes * 5
    checks = np.clip((sw.noise(5, 422) + 0.2 * sw.noise(64, 74) - 1.64) * 1.93, 0, 1)
    value -= checks * 64
    bleaching = np.clip((sw.noise(7, 35) + flakes * 0.24 - 0.16) * 0.33, 0, 0.52)
    wood = sw.mix(sw.paint([126, 96, 73], value), sw.paint([149, 135, 127], value * 0.91), bleaching)
    sw.write("log", wood)
    sw.write("oak", np.clip(wood[::2, ::2] * [1.21, 1.20, 1.22], 0, 255))
    sw.write("heart", wood[::2, ::2] * [0.61, 0.55, 0.52])
    sw.write("door", wood[::2, ::2] * [0.79, 0.84, 0.95])
    sw.setup(512)
    x, y = sw.U - 0.492, sw.V - 0.53
    r = np.hypot(x, y) + sw.noise(8) * 0.009 + sw.noise(21) * 0.0028
    t = np.arctan2(y, x)
    rings = np.sin(377 * r + 1.9 * np.sin(r * 61))
    aging = sw.fbm(6, 6)
    f = rings * 20 + aging * 9 + sw.noise(512) * 12 - r * 33
    for _ in range(9):
        angle = rng.uniform(-np.pi, np.pi)
        dl = abs(np.sin(t - angle) + 0.007 * sw.noise(19)) * r
        f -= np.exp(-dl * 315) * rng.uniform(81, 136) * np.clip((r - rng.uniform(0.04, 0.43)) * 18, 0, 1)
    sw.write("ends", sw.paint([150, 112, 81], f))


def winter():
    sw.setup(512)
    x, y = sw.U, sw.V
    k = sw.fbm(5, 6)
    noise = sw.noise(512)
    sw.write("snow", sw.paint([222, 231, 244], k * 6.2 + noise * 4.6 + sw.noise(10, 18) * 3))
    sw.write("ice", sw.paint([172, 190, 212], k * 4 + sw.noise(140, 3) * 10))
    sw.write("iron", sw.paint([51, 49, 49], k * 7 + noise * 9)[::2, ::2])
    sw.write("pin", sw.paint([102, 94, 85], k * 4 + noise * 11)[::4, ::4])
    dusk = sw.paint([48, 56, 70], y * 31 + sw.noise(5, 11) * 3 + noise * 1.9)
    for _ in range(20):
        p = rng.uniform(0, 1)
        h = rng.uniform(0.12, 0.747)
        width = (h - y) * rng.uniform(0.15, 0.31)
        saw = (1 + np.sin(y * rng.uniform(85, 136) + sw.noise(18) * 0.6)) * 0.25
        cover = (width * (0.55 + saw) + sw.noise(224) * 0.006 - np.abs(x - p)) * 540
        dusk = sw.mix(dusk, sw.paint([28, 32, 38], k * 2 + noise * 2), cover)
    frost = np.maximum(0, 0.046 - np.minimum.reduce([x, 1 - x, y, 1 - y]) + sw.fbm(16) * 0.015) * 9
    sw.write("glass", sw.mix(dusk, sw.paint([165, 178, 194], noise * 4), frost))


if __name__ == "__main__":
    timber()
    fieldstone()
    winter()
