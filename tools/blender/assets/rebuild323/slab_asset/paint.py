"""Bake an object-space mineral field onto padded face charts, shared between LODs."""

from pathlib import Path
import os
import json
import numpy as np
from PIL import Image
from form import bedrock

out = Path(os.environ["TMPDIR"]) / "slab_asset"
out.mkdir(exist_ok=True)
W = 2048
guard = 5
rng = np.random.default_rng(11609)
field = rng.standard_normal(131072, dtype="f")


def noise(axis, scale, seed):
    x, y, z = axis
    x = x * scale + seed * 0.691
    y = y * scale + seed * 0.157
    z = z * scale + seed * 0.884
    i, j, k = np.floor(x).astype("i"), np.floor(y).astype("i"), np.floor(z).astype("i")
    x, y, z = x - i.astype("f"), y - j.astype("f"), z - k.astype("f")
    x = x * x * (3 - 2 * x)
    y = y * y * (3 - 2 * y)
    z = z * z * (3 - 2 * z)
    h = i + j * 239 + k * 3797 + seed * 11429

    def sample(dx):
        return field[(h + dx) & 131071] * (1 - x) + field[(h + dx + 1) & 131071] * x

    return (
        (sample(0) * (1 - y) + sample(239) * y) * (1 - z)
        + (sample(3797) * (1 - y) + sample(4036) * y) * z
    ) * 1.48


def clamp(t):
    return np.clip(t, 0, 1)


def paint(c, t):
    return np.asarray(c, dtype="f") + t[..., None]


def mix(a, b, x):
    return a + (b - a) * clamp(x)[..., None]


def minerals(xyz, group):
    x, y, z = xyz
    # Quartzo-feldspathic grains and clusters of biotite. The geometry bakes from a common
    # field in metres so even adjacent triangle islands share every visible vein and fleck.
    trap = noise(xyz, 3.8, 13)
    patch = noise(xyz, 9.2, 43)
    deform = noise(xyz, 21, 9)
    crag = noise(xyz, 39, 25)
    knot = noise(xyz, 62, 7)
    chips = noise(xyz, 111, 89)
    grain = noise(xyz, 185, 5)
    grit = noise(xyz, 318, 2)
    iron = noise(xyz, 31, 11)
    mica = clamp((-chips * 0.68 - grain * 0.61 - 0.35 * knot + 0.16 * crag - 0.85) * 1.63)
    quartz = clamp((0.56 * knot + 0.51 * chips + 0.58 * grain + 0.25 * grit - 0.79) * 1.43)
    warm = clamp((0.67 * iron + 0.43 * crag + patch * 0.19 + grain * 0.16 - 0.63) * 1.3)
    tone = (
        trap * 6.9
        + patch * 8.7
        + deform * 8.4
        + crag * 9.2
        + knot * 5
        + chips * 6.7
        + grain * 10
        + grit * 13
    )
    # Thin inclined seams of milky quartz, broken by weathered granular divots.
    path = (
        0.88 * x + 0.39 * y - 0.63 * z + 0.075 * trap + 0.025 * patch + 0.012 * deform + 0.006 * chips
    )
    vein = np.exp(-np.abs(path + 0.549) * 54) * clamp(0.48 + patch * 0.31 + crag * 0.46)
    vein += np.exp(-np.abs(path - 0.79) * 83) * clamp(0.64 + 0.26 * knot)
    tone += vein * 51
    # Long inclined mineral swarms weather into ledges over the scale of several hand spans.
    slip = x * 0.74 + y * 0.61 - z * 0.58 + 0.048 * trap + 0.013 * patch + 0.008 * deform + 0.004 * knot
    finefault = y * 0.59 - 0.68 * x + 0.28 * z + 0.034 * trap + 0.008 * deform + 0.004 * chips
    band = noise((x, y, slip * 4), 4.8, 74)
    tone += band * 9.6 + 0.46 * crag
    for line, position in [(slip, -0.358), (finefault, 0.514), (slip, 0.673), (finefault, -0.43)]:
        dist = line - position
        fade = clamp(0.50 + 0.46 * trap + 0.18 * patch + 0.21 * grain)
        tone += fade * (37 * np.exp(-abs(dist - 0.024) * 59) - 58 * np.exp(-abs(dist) * 89))
    rgb = paint([108, 102, 96], tone * 0.85)
    rgb = mix(rgb, paint([148, 122, 99], tone * 0.78), warm * 0.85)
    rgb = mix(rgb, paint([44, 43, 42], tone * 0.42), mica * 0.82)
    rgb = mix(rgb, paint([179, 175, 168], tone * 0.44), quartz * 0.97)
    # Irregular ochre feldspar, with small pale lichen colonies on protected surfaces.
    speck = clamp((iron * 0.52 + deform * 0.19 + chips * 0.34 + grit * 0.31 - 1.42) * 2.8)
    rgb = mix(rgb, paint([144, 106, 60], tone * 0.32), speck)
    colony = noise(xyz, 14, 51) + crag * 0.27 + grain * 0.25 + grit * 0.15
    crust = clamp((colony - 2.19) * 4.6)
    rgb = mix(rgb, paint([126, 132, 91], tone * 0.47 + 20 * grain), crust * 0.6)
    # Sparse secondary fractures have tapering chipped lips. The primary joint is sculpted.
    cleave = (
        x * 0.61 + y * 0.9 + z * 0.27 + trap * 0.032 + patch * 0.009 + chips * 0.0017 + grit * 0.001
    )
    cut = np.exp(-abs(cleave + 0.46) * 184) * clamp(0.37 + 0.6 * patch)
    rgb -= cut[..., None] * 59
    rgb += np.exp(-np.abs(cleave + 0.451) * 231)[..., None] * clamp(0.7 + 0.41 * patch)[..., None] * 23
    # Iron oxide and lichen concentrate on the toe where meltwater leaves the joint.
    if group in ("Lichen", "Back", "Toe", "Shoulder"):
        algae = clamp((colony + 0.37 * chips + 0.34 * grit - 1.12) * 3.8)
        rgb = mix(rgb, paint([151, 155, 118], tone * 0.58), algae * 0.78)
        rgb = mix(
            rgb,
            paint([177, 122, 42], tone * 0.5),
            clamp((knot * 0.49 + chips * 0.53 + grain * 0.37 - 1.14) * 3.7),
        )
    shade = (0.71 + 0.29 * clamp(z * 8.6)) * (0.865 - 0.171 * clamp(z * 4))
    if group == "Chip":
        shade *= 0.62
    if group in ("Core", "Joint"):
        # A trace of iron and a wet, cold centre run across both lips. The stone darkens
        # beneath the snow and along the undercut. Small drips split away down the face.
        cross = x + 0.021 * patch + 0.004 * knot + 0.003 * grain + 0.005 * chips - 0.092 * z
        damp = np.zeros_like(x)
        for start, width in ((-0.667, 27), (0.122, 18), (0.622, 28)):
            delta = abs(cross - start)
            damp += np.exp(-delta * width) * 1.29
            damp += np.exp(-abs(cross - start + 0.052) * 53) * 0.77
        damp += np.exp(-abs(y + 0.102 + 0.032 * patch) * 21) * clamp(x * 9 - 5)
        damp = clamp(damp * clamp(3.2 * z + 0.18 * trap + 0.09 * crag))
        shade *= 1 - 0.37 * damp
        rgb = mix(rgb, paint([75, 74, 77], tone * 0.68), damp * 0.51)
        slide = z - 0.237 - 0.169 * x - 0.024 * patch - 0.006 * crag
        shade *= 1 - 0.27 * np.exp(-abs(slide) * 31)
        if group == "Joint":
            shade *= 1.06
        shade *= 1 - 0.22 * clamp((z - 0.396 - 0.107 * x) * 28)
    rgb *= shade[..., None]
    rgb += ((chips + grain) * 2.3 + grit * 5.7)[..., None]
    if group == "Core":
        # Irregular rime left by receding snow follows the stone's own upward tilt.
        broken = 0.008 * crag + 0.006 * chips + 0.004 * grain + 0.003 * grit
        cover = z - (0.436 + 0.111 * x + 0.013 * patch + 0.009 * deform) + broken
        rgb = mix(rgb, paint([206, 212, 226], grit * 8 + grain * 8 + crag * 6), clamp(cover * 124))
    return np.clip(rgb, 0, 255).astype("uint8")


def charts(s):
    charts = []
    pts = np.asarray(s.vertices, dtype="f")
    for i, face in enumerate(s.faces):
        if s.tags[i] == "Snow":
            continue
        tri = pts[list(face)]
        start = np.argmax(np.linalg.norm(np.roll(tri, -1, axis=0) - tri, axis=1))
        a, b, c = np.roll(tri, -start, axis=0)
        width = np.linalg.norm(b - a)
        tangent = (b - a) / width
        u = (c - a).dot(tangent)
        across = c - a - u * tangent
        height = np.linalg.norm(across)
        charts.append((i, start, a, tangent, across / height, width, u, height))
    charts.sort(key=lambda r: -r[-1])
    for density in range(574, 260, -5):
        x = y = row = 0
        placed = []
        for c in charts:
            w, h = [int(np.ceil(k * density)) + 2 * guard + 1 for k in (c[5], c[-1])]
            if x + w > W:
                x = 0
                y += row
                row = 0
            placed.append((x, y, w, h, c))
            row = max(row, h)
            x += w
        if y + row <= W:
            return density, placed
    raise RuntimeError("insufficient atlas area")


def make():
    s = bedrock()
    density, islands = charts(s)
    print("Stone texel density", density, "px/m on", len(islands), "islands", flush=True)
    uv = [
        [
            (0.5 + x * 0.424 + 0.027 * z, 0.45 + y * 0.65 + 0.081 * z)
            for x, y, z in [s.vertices[j] for j in f]
        ]
        for f in s.faces
    ]
    atlas = np.full((W, W, 3), 94, dtype="uint8")
    for x, y, w, h, c in islands:
        i, start, a, along, across, width, u, height = c
        r, q = np.mgrid[:h, :w].astype("f")
        axis = [a[k] + ((q - guard) * along[k] + (r - guard) * across[k]) / density for k in range(3)]
        atlas[y : y + h, x : x + w] = minerals(axis, s.tags[i])
        local = np.array([(0, 0), (width, 0), (u, height)]) * density + (
            x + guard + 0.5,
            y + guard + 0.5,
        )
        local[:, 1] = W - local[:, 1]
        uv[i] = (np.roll(local, start, axis=0) / W).tolist()
    Image.fromarray(atlas).save(out / "Granite.jpg", quality=95, subsampling=0)
    (out / "uv.json").write_text(json.dumps(uv))
    y, x = np.mgrid[:512, :512].astype("f") / 512
    smooth = noise((x, y, 0.08 * x), 9, 5)
    wind = noise((x, y * 1.54, x * 0.09), 27, 68)
    grain = noise((x, y, 0.01 * y), 163, 18)
    grit = rng.standard_normal(x.shape, dtype="f")
    shadow = np.maximum(0.25 - x, 0) * 51
    powder = paint([223, 231, 246], 9 * smooth + 8 * wind + 9 * grain + 10 * grit - shadow)
    fleck = np.clip((noise((x * 3, y * 4, x * 0.8), 26, 117) - 1.33) * 0.46, 0, 1)
    powder -= fleck[..., None] * [43, 39, 29]
    Image.fromarray(np.clip(powder, 0, 255).astype("uint8")).save(
        out / "Firn.jpg", quality=95, subsampling=0
    )


if __name__ == "__main__":
    make()
