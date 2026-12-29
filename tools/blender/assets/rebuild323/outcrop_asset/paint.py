"""Bake an object-space mineral field onto padded face charts, shared between LODs."""

from pathlib import Path
import os
import json
import numpy as np
from PIL import Image
from form import bedrock

out = Path(os.environ["TMPDIR"]) / "outcrop_asset"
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
    rgb = paint([102, 99, 94], tone * 0.85)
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
    # Broad occlusion at grade, deeply shadowed plane at the root of the cleft.
    shade = 0.72 + 0.28 * clamp(z * 4.2)
    if group == "Joint":
        shade *= 0.5 + 0.46 * clamp((-y + 0.14) * 2.95)
    if group == "Core":
        shade *= 1 - 0.21 * clamp((0.62 - z) * 4) * clamp((-y + 0.1) * 4)
    shade *= 0.92 - 0.12 * clamp((0.11 - y) * 2.7)
    if group == "Spur":
        shade *= 0.934
    if group == "Core":
        shade *= 1 - 0.10 * clamp(-x * 3 + 0.4) * clamp(-y * 3)
    # Long shattered light veins break up the broad faces. The adjacent darker wash reveals
    # glacial shearing without tracing the mesh topology.
    zeta = 0.77 * x - 0.49 * z + 0.15 * y + 0.018 * patch + 0.012 * deform + 0.005 * crag
    traces = np.exp(-abs(zeta + 0.726) * 35) * clamp(0.65 + 0.22 * patch + 0.31 * chips)
    traces += np.exp(-abs(zeta - 0.284) * 49) * clamp(0.59 + 0.39 * deform + 0.24 * grain)
    traces += np.exp(-abs(zeta + 1.233) * 43) * clamp(0.51 + 0.32 * patch + 0.43 * chips)
    rgb += traces[..., None] * [62, 59, 55]
    rgb *= shade[..., None]
    rgb += ((chips + grain) * 2.3 + grit * 5.7)[..., None]
    # Blown crystals follow the actual projecting ledge, never the crown.
    snow = paint([216, 225, 237], grit * 6 + crag * 4 + patch * 4)
    broken = crag * 0.011 + knot * 0.008 + chips * 0.007 + grain * 0.006 + grit * 0.006
    cover = 0.003 - z + broken + (0.018 * trap + 0.008 * patch) * clamp(1.1 - z * 3.5)
    if group == "Shelf":
        # A thin dusting runs across the heel of the projecting ledge and breaks up the bank contact.
        residual = 0.081 * np.exp(-np.abs(x - 0.133) * 5) + 0.017 * patch + 0.015 * deform
        cover = np.maximum(cover, residual - z + broken)
        h = 0.372 + 0.093 * x + 0.06 * y
        cover = np.maximum(cover, z - h + broken + 0.019 * deform - 0.053)
    if group == "Joint":
        cover = np.maximum(cover, 0.818 - z + broken + 0.071 * patch - 0.32 * clamp((-y - 0.20) * 7))
    if group == "Foot":
        cover = np.maximum(cover, z - 0.371 + broken * 0.8 + 0.018 * patch)
    rgb = mix(rgb, snow, cover * 93)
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
    for density in range(328, 152, -5):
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
            (0.38 + x * 0.38 + 0.04 * z, 0.74 + y * 0.59 + 0.13 * z)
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
    shadow = np.maximum(0.62 - x, 0) * 51
    powder = paint([243, 247, 253], 9 * smooth + 8 * wind + 9 * grain + 10 * grit - shadow)
    fleck = np.clip((noise((x * 3, y * 4, x * 0.8), 26, 117) - 1.33) * 0.46, 0, 1)
    powder -= fleck[..., None] * [43, 39, 29]
    Image.fromarray(np.clip(powder, 0, 255).astype("uint8")).save(
        out / "Firn.jpg", quality=95, subsampling=0
    )


if __name__ == "__main__":
    make()
