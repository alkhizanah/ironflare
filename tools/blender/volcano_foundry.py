"""Transfer the high resolution Volcano bollard master to the harbour GLB.

Run volcano_foundry.py SOURCE_GLB IRON_NPY OUTPUT_GLB. The source is
the 258-triangle asset from volcano_harbour.py. The single-channel metric
depth image covers the 1.04 m square footprint, from above, +Y up in
Blender. Its rows run along game +Z, the same direction as increasing V
on the crown and plate. Reallocate the same 258 triangles to the outer
profile and reproject the master onto the new UV layout. No runtime
texture or material is added. Requires NumPy and Pillow.
"""

import argparse
import hashlib
import io
from pathlib import Path

import numpy as np
from PIL import Image
from volcano_harbour import Mesh, rect, unit
from volcano_relief import face, load, ramp, save

SIZE = 1024
WIDTH = 1.04


# Unwrap the complete shoulder and cap into a 481-pixel disk. The strip
# above it is for the sides and the bottom-left quadrant holds the plate.
CAP_U, CAP_V, CAP_RADIUS = 0.744, 0.750, 0.235
RINGS = (16, 12, 12, 24, 40, 16)
RADII = (0.403, 0.294, 0.264, 0.468, 0.480, 0.392)
HEIGHTS = (0.070, 0.164, 0.423, 0.562, 0.65, 0.721)
BANDS = (0.47, 0.389, 0.269, 0.179, 0.09, 0.015)


def bridge(a, b):
    """Advance whichever ring has the next angular midpoint, including the seam."""
    i = j = 0
    while i < a or j < b:
        if (2 * i + 1) * b <= (2 * j + 1) * a:
            yield [(0, i), (0, i + 1), (1, j)]
            i += 1
        else:
            yield [(0, i), (1, j + 1), (1, j)]
            j += 1


def round_mesh(doc, chunks):
    """Use 224 triangles for the turned profile, 10 for the plate and 24 for studs."""
    m = Mesh([])
    square = np.array([[-1, -1], [-1, 1], [1, 1], [1, -1]])
    for a, b in zip(square, np.roll(square, -1, axis=0)):
        m.polygon(
            [(0.52 * x, y, 0.52 * z) for (x, z), y in [(a, 0), (b, 0), (b, 0.07), (a, 0.07)]],
            rect((0.54, 0.481, 0.95, 0.501)),
            (a[0] + b[0], 0, a[1] + b[1]),
            shade=[165, 165, 235, 235],
        )

    def deck(x, z):
        return (0.248 + 0.225 * x / 0.52, 0.745 + 0.225 * z / 0.52)

    m.polygon([(0.52 * x, 0.07, 0.52 * z) for x, z in square], [deck(*p) for p in square * 0.52], (0, 1, 0))
    # Shallow six-sided stud heads. Keep the full washer, thread end and nut
    # relief from the four separate sites in the master height field.
    for x, z in square * 0.42:
        ring = np.arange(6) * np.pi / 3
        rim = np.stack([np.cos(ring), np.sin(ring)], axis=1) * 0.056
        for a, b in zip(rim, np.roll(rim, -1, axis=0)):
            pts = [(x + a[0], 0.07, z + a[1]), (x + b[0], 0.07, z + b[1]), (x, 0.133, z)]
            m.polygon(
                pts, [deck(p[0], p[2]) for p in pts], (0, 1, 0), [(0, 1, 0)] * 3, [180, 180, 255]
            )

    def crown_uv(x, z, radius):
        return (CAP_U + CAP_RADIUS * x * radius / RADII[4], CAP_V + CAP_RADIUS * z * radius / RADII[4])

    slope = np.arctan2(np.diff(RADII), np.diff(HEIGHTS))
    ao = [172, 237, 184, 220, 251, 255]
    for i, (lower, upper) in enumerate(zip(RINGS, RINGS[1:])):
        for tri in bridge(lower, upper):
            points, normals, uvs, shades = [], [], [], []
            for offset, k in tri:
                j = i + offset
                u = k / RINGS[j]
                a = 2 * np.pi * (k % RINGS[j]) / RINGS[j]
                x, z = np.cos(a), np.sin(a)
                tilt = slope[i]
                if j in (1, 3, 4):
                    tilt = (slope[j - 1] + slope[j]) * 0.5
                if j == 5:
                    tilt = 0.19 - np.pi / 2
                points.append((x * RADII[j], HEIGHTS[j], z * RADII[j]))
                normals.append((np.cos(tilt) * x, -np.sin(tilt), np.cos(tilt) * z))
                if i == 4:
                    uvs.append(crown_uv(x, z, RADII[j]))
                else:
                    uvs.append((u, BANDS[j]))
                shades.append(ao[j])
            m.polygon(points, uvs, normals[0], normals, shades)

    for i in range(RINGS[-1]):
        a = np.array([i, (i + 1) % RINGS[-1]]) * 2 * np.pi / RINGS[-1]
        ends = [(np.cos(t), np.sin(t)) for t in a]
        m.polygon(
            [(RADII[-1] * x, HEIGHTS[-1], RADII[-1] * z) for x, z in ends] + [(0, 0.74, 0)],
            [crown_uv(x, z, RADII[-1]) for x, z in ends] + [(CAP_U, CAP_V)],
            (0, 1, 0),
            [unit(np.array([x * 0.192, 1, z * 0.192])) for x, z in ends + [(0, 0)]],
        )
    p, n, uv, col, faces = m.finish()
    assert len(faces) == 258
    # Check the actual outside edge for missing segments and visible flat spots.
    rim = np.unique(p[p[:, 1] == np.float32(HEIGHTS[4])][:, [0, 2]], axis=0)
    angles = np.sort(np.arctan2(rim[:, 1], rim[:, 0]))
    assert len(rim) == RINGS[4] and np.allclose(np.linalg.norm(rim, axis=1), RADII[4])
    gaps = np.diff(np.r_[angles, angles[0] + 2 * np.pi])
    assert RADII[4] * (1 - np.cos(gaps.max() / 2)) < 0.0015
    assert np.allclose(p.min(0), doc["accessors"][0]["min"])
    assert np.allclose(p.max(0), doc["accessors"][0]["max"])
    assert np.isfinite(uv).all() and uv.min() >= 0 and uv.max() <= 1
    assert np.allclose(np.linalg.norm(n, axis=1), 1, atol=1e-5)
    fn = unit(np.cross(p[faces[:, 1]] - p[faces[:, 0]], p[faces[:, 2]] - p[faces[:, 0]]))
    assert np.all(np.sum(fn * n[faces].mean(1), axis=1) > 0.2)
    # Avoid paying for three separate vertices on every smooth triangle.
    _, ids, remap = np.unique(np.c_[p, n, uv, col], axis=0, return_index=True, return_inverse=True)
    elements = remap.reshape(-1)[faces].astype("<u2").ravel()
    for ac, values in zip(doc["accessors"], [p[ids], n[ids], uv[ids], col[ids], elements]):
        ac["count"] = len(values)
        chunks[ac["bufferView"]] = values.tobytes()


def blur(a, n):
    # Separable box filter with clamped border and a float64 accumulator.
    for _ in range(2):
        s = np.cumsum(np.pad(a, ((n + 1, n), (0, 0)), mode="edge"), axis=0, dtype="f8")
        a = ((s[2 * n + 1 :] - s[: -2 * n - 1]) / (2 * n + 1)).T.astype("f4")
    return a


def shadow(h):
    """Integrate the maximum visible horizon in twelve radial directions."""
    amount = np.zeros_like(h)
    rmax = 41
    pad = np.pad(h, rmax, mode="edge")
    rows, cols = h.shape
    for angle in np.arange(12) * np.pi / 6:
        slope = np.zeros_like(h)
        for dist in (2, 4, 7, 12, 20, 31, 41):
            x = round(dist * np.cos(angle))
            y = round(dist * np.sin(angle))
            a = rmax + y
            b = rmax + x
            slope = np.maximum(slope, (pad[a : a + rows, b : b + cols] - h) / np.hypot(float(x), float(y)))
        amount += slope / np.sqrt(1 + slope**2)
    return amount / 12


def relief(h):
    """Physical gradients, ambient occlusion and material wear from curvature."""
    s = blur(h, 1)
    dz, dx = np.gradient(s)
    occlusion = shadow(s)
    edge = 0.57 * (s - blur(s, 3)) + 0.18 * (s - blur(s, 9))
    return np.stack([dx, dz, occlusion, edge], axis=-1)


def sample(data, x, z):
    k = len(data) / WIDTH
    px = np.clip((x + 0.52) * k - 0.5, 0, len(data) - 1.01)
    pz = np.clip((z + 0.52) * k - 0.5, 0, len(data) - 1.01)
    i = px.astype("i4")
    j = pz.astype("i4")
    s = (px - i).astype("f4")[:, :, None]
    t = (pz - j).astype("f4")[:, :, None]
    upper = data[j, i] * (1 - s) + data[j, i + 1] * s
    lower = data[j + 1, i] * (1 - s) + data[j + 1, i + 1] * s
    return upper * (1 - t) + lower * t


def paint(a, b, t):
    alpha = np.asarray(t, dtype="f4")[..., None]
    return np.asarray(a, dtype="f4") * (1 - alpha) + np.asarray(b, dtype="f4") * alpha


def projected(depth, u, v):
    # Heights in source pixel units preserve the physical slope of the cast.
    height = depth * (len(depth) / WIDTH)
    hi = relief(height)
    # The overhang obscures the foot under the centre. Reconstruct the flat
    # plate there so the crown cannot cast a second set of features onto it.
    plate = relief(np.where(depth > 0.23, 0.07, depth).astype("f4") * len(depth) / WIDTH)
    features = np.zeros((*u.shape, 4), dtype="f4")
    wear = np.zeros_like(u)
    grime = np.zeros_like(u)
    x = (u - CAP_U) * (RADII[4] / CAP_RADIUS)
    z = (v - CAP_V) * (RADII[4] / CAP_RADIUS)
    r = np.hypot(x, z)
    crown = r < 0.491
    data = sample(hi, x, z)
    # Project cap and bevel as a single continuous disk. Remove the radial
    # part of the interpolated vertex normal before storing the master relief.
    tilt = np.interp(r, [0, RADII[-1], RADII[4]], [0, 0.19, 1.30])
    nx = x / np.maximum(r, 1e-5)
    nz = z / np.maximum(r, 1e-5)
    radial = data[:, :, 0] * nx + data[:, :, 1] * nz
    target = np.arctan(radial)
    corrected = np.tan(np.clip(target + tilt, -1.2, 1.2))
    corrected = np.where(r > 0.472, np.minimum(corrected, 0.12), corrected)
    data[:, :, 0] += (corrected - radial) * nx
    data[:, :, 1] += (corrected - radial) * nz
    data[:, :, 2:] *= (1 - ramp((r - 0.470) / 0.006))[:, :, None]
    features[crown] = data[crown]
    wear[crown] = 0.25 * face(r[crown] - 0.447, 0.006, 0.032)
    x = (u - 0.248) * (0.52 / 0.225)
    z = (v - 0.745) * (0.52 / 0.225)
    foot = np.maximum(abs(x), abs(z)) < 0.534
    r = np.hypot(x, z)
    dist = np.hypot(abs(x) - 0.42, abs(z) - 0.42)
    data = sample(plate, x, z)
    features[foot] = data[foot]
    # Fill and weld bead at the base of the stem. This area is hidden
    # from the orthographic rays by the wider cast head above it.
    weld = 0.0024 * face(r - 0.406, 0.001, 0.006)
    gz, gx = np.gradient(weld, 0.52 / (SIZE * 0.225))
    features[:, :, 0][foot] += gx[foot]
    features[:, :, 1][foot] += gz[foot]
    contact = 0.62 * np.exp(-np.maximum(r - 0.391, 0) / 0.027) + 0.22 * face(r - 0.409, 0, 0.006)
    contact += 0.45 * face(dist, 0.069, 0.098) + 0.29 * face(dist, 0.05, 0.067)
    grime[foot] = ramp(contact[foot])
    wear[foot] = 0.39 * face(np.maximum(abs(x[foot]), abs(z[foot])) - 0.518, 0.002, 0.015) + 0.25 * face(
        r[foot] - 0.406, 0.001, 0.005
    )
    return features, wear, grime, crown | foot


def lathe(u, v):
    # Project the same turned profile used by volcano_casting.py. The conical
    # strips on the runtime mesh have nonuniform texel density, so use the
    # actual height of each ring instead of assuming a linear unwrap.
    uv = np.array(BANDS)
    r = np.array(RADII)
    z = np.array(HEIGHTS)
    y = np.interp(v, uv[::-1], z[::-1]).astype("f4")
    profile = [
        (0.395, 0.066),
        (0.405, 0.073),
        (0.406, 0.081),
        (0.402, 0.09),
        (0.39, 0.097),
        (0.362, 0.101),
        (0.353, 0.104),
        (0.339, 0.112),
        (0.322, 0.125),
        (0.308, 0.146),
        (0.298, 0.163),
        (0.289, 0.184),
        (0.28, 0.211),
        (0.274, 0.245),
        (0.269, 0.289),
        (0.266, 0.336),
        (0.265, 0.381),
        (0.266, 0.4),
        (0.269, 0.418),
        (0.275, 0.436),
        (0.284, 0.449),
        (0.296, 0.459),
        (0.312, 0.469),
        (0.351, 0.482),
        (0.404, 0.499),
        (0.428, 0.511),
        (0.446, 0.523),
        (0.46, 0.54),
        (0.472, 0.56),
        (0.477, 0.58),
        (0.479, 0.599),
        (0.479, 0.632),
        (0.478, 0.648),
        (0.475, 0.661),
        (0.469, 0.676),
        (0.46, 0.69),
        (0.446, 0.701),
        (0.427, 0.711),
        (0.401, 0.719),
        (0.38, 0.723),
        (0.355, 0.726),
    ]
    hr, hz = np.asarray(profile).T
    # The radius derivative defines the angle of the cast surface. Transfer
    # its difference from the interpolated runtime vertex normals.
    high = np.interp(y, (hz[:-1] + hz[1:]) * 0.5, np.arctan(np.diff(hr) / np.diff(hz)))
    slope = np.arctan(np.diff(r) / np.diff(z))
    smooth = (slope[:-1] + slope[1:]) * 0.5
    low = np.zeros_like(y)
    for i, angle in enumerate(slope):
        start = smooth[i - 1] if i in (1, 3, 4) else angle
        end = smooth[i] if i + 1 in (1, 3, 4) else angle
        w = ramp((y - z[i]) / (z[i + 1] - z[i]))
        m = (y >= z[i] - 1e-6) & (y <= z[i + 1] + 1e-6)
        low[m] = (start * (1 - w) + end * w)[m]
    correction = -np.tan(np.clip(high - low, -0.82, 0.82))
    # Avoid a backwards-facing shading normal at the lower lip.
    correction = np.minimum(correction, 0.21 + 0.87 * ramp((y - 0.56) / 0.04))
    # The side casting has two rolled beads and 19 shallow rope scores.
    neck = face(y - 0.294, 0.072, 0.113)
    grooves = np.zeros_like(u)
    wedge = 0.00065 * np.sin(16 * np.pi * u) + 0.00034 * np.sin(44 * np.pi * u)
    for i in range(19):
        grooves += face(y - (0.204 + i * 0.010) + wedge, 0.00014, 0.0019)
    collar = face(y - 0.629, 0.0005, 0.0036) + face(y - 0.586, 0.0006, 0.0037)
    detail = -0.12 * grooves + 0.78 * collar - 0.35 * face(y - 0.608, 0.008, 0.017)
    dy, dx = np.gradient(detail)
    return y, dx, dy + correction, neck, grooves, collar


def defects(rng):
    """Bowl-shaped forging pits with a narrow raised, worn lip."""
    height = np.zeros((SIZE, SIZE), dtype="f4")
    for _ in range(1550):
        x, y = rng.integers(7, SIZE - 7, size=2)
        radius = 0.63 + 3.25 * rng.random() ** 3
        dz, dx = np.ogrid[-6:7, -6:7]
        d = np.hypot(dx, dz * rng.uniform(0.71, 1.33)) / radius
        height[y - 6 : y + 7, x - 6 : x + 7] += radius * (
            0.133 * face(d - 1, 0.03, 0.36) - 0.37 * ramp(1 - d * d)
        )
    return height


def encode(a, quality):
    out = io.BytesIO()
    Image.fromarray(np.rint(np.clip(a, 0, 255)).astype("u1")).save(
        out, format="JPEG", quality=quality, subsampling=0, optimize=True
    )
    return out.getvalue()


def bake(source, depth, target):
    if source.resolve() == target.resolve():
        raise ValueError("Keep the unmodified 258-triangle source in a separate directory")
    if hashlib.sha256(source.read_bytes()).hexdigest()[:16] != "b7d1d9b4c8e590a8":
        raise ValueError("Use the bollard from volcano_harbour.py with the original radial unwrap")
    doc, chunks, *_, img = load(source)
    if depth.shape != (1024, 1024) or not np.isfinite(depth).all() or not 0.71 < depth.max() < 0.81:
        raise ValueError("Expected an orthographic 1024 square height map in metres")
    round_mesh(doc, chunks)
    v, u = (np.mgrid[:SIZE, :SIZE].astype("f4") + 0.5) / SIZE
    features, wear, grime, top = projected(depth.astype("f4"), u, v)
    dx, dz, ao, edge = features.transpose(2, 0, 1)
    old_normal = Image.open(io.BytesIO(chunks[doc["images"][1]["bufferView"]]))
    original = np.array(old_normal.resize((SIZE, SIZE), Image.Resampling.BICUBIC), dtype="f4") - 127.5
    # Preserve the source normal map in the unused padding between islands.
    dx[~top] = (-original[:, :, 0] / np.maximum(30.0, original[:, :, 2]))[~top]
    dz[~top] = (-original[:, :, 1] / np.maximum(30.0, original[:, :, 2]))[~top]
    ox = np.asarray(img.resize((SIZE, SIZE), Image.Resampling.BICUBIC), dtype="f4")
    # Keep the old paint distribution despite the new layout. The height
    # field itself is always sampled at the new resolution.
    on_cap = (u > 0.49) & (v > 0.499)
    src_u = np.where(on_cap, 0.638 + (u - CAP_U) * (0.148 * RADII[4] / (0.401 * CAP_RADIUS)), u)
    src_v = np.where(on_cap, 0.754 + (v - CAP_V) * (0.148 * RADII[4] / (0.401 * CAP_RADIUS)), v)
    ox = sample(ox, (src_u - 0.5) * WIDTH, (src_v - 0.5) * WIDTH)
    patch = (ox[:, :, 0] - ox[:, :, 2]) / 59.0
    freckles = (0.299 * ox[:, :, 0] + 0.587 * ox[:, :, 1] + 0.114 * ox[:, :, 2]) / 80
    # Corrosion follows the old painted atlas, influenced by water traps and
    # raised ridges. Local iron grain helps soften the paint loss boundary.
    rng = np.random.default_rng(7733)
    fleck = rng.normal(size=patch.shape).astype("f4")
    cast = freckles - blur(freckles, 5)
    # Separate fine foundry grain from broad patches of oxide. Preserve the
    # larger changes in patina but break up the smooth interpolation between them.
    grit = blur(fleck, 1) - blur(fleck, 4)
    freckles = 0.65 * freckles + 0.35 * blur(freckles, 10) + 0.14 * grit
    grain = 0.32 * grit + 0.081 * fleck + cast * 0.64
    y, sx, sy, neck, grooves, collar = lathe(u, v)
    dx[v < 0.51] = sx[v < 0.51]
    dz[v < 0.51] = sy[v < 0.51]
    # Follow the machined lip around the plate, below the circular stem strip.
    dz += 0.47 * face(v - 0.481, 0.001, 0.005)
    # A steel anchor cast in relief, without a flat decal.
    x = (u - CAP_U) * (RADII[4] / CAP_RADIUS)
    z = (v - CAP_V) * (RADII[4] / CAP_RADIUS)
    hit = sample(depth[:, :, None], x, z)[:, :, 0]
    emblem = ramp((hit - 0.7312) / 0.0025) * (np.hypot(x, z) < 0.257)
    stud = np.hypot(abs((u - 0.248) * 0.52 / 0.225) - 0.42, abs((v - 0.745) * 0.52 / 0.225) - 0.42)
    washer = abs(stud - 0.062)
    fastener = face(stud, 0.049, 0.055)
    seat = face(washer, 0.008, 0.013)
    sides = (v > 0.480) & (v < 0.5)
    # Oxide collects near washers and the weld foot. Rolling contact scrubs
    # the rim and neck, with narrow circumferential scratches in the metal.
    pits = defects(rng)
    lines = np.asarray(Image.fromarray(fleck[:, :60]).resize((SIZE, SIZE), Image.Resampling.BILINEAR))
    polish = neck * 0.56 + face(y - 0.668, 0.014, 0.053) * 0.51 + face(y - 0.608, 0.013, 0.052) * 0.36
    scuff = polish * ramp((lines - 0.73) * 1.1)
    wear += 0.32 * collar + 0.17 * face(v - 0.482, 0.001, 0.006) * (u > 0.50) + 0.21 * polish
    grime += 0.45 * face(v - 0.466, 0, 0.041) + 0.49 * face(v - 0.181, 0, 0.052)
    edge_exposure = ramp(wear + 0.38 * ramp(edge * 1.53) + 0.56 * scuff + face(stud, 0.023, 0.026) * 0.22)
    water = ramp(grime + 1.07 * ao + 0.24 * ramp(-edge * 1.8) + 0.12 * seat)
    mottling = blur(fleck, 6) * 4.1 + blur(fleck, 17) * 7.8
    iron = ramp(0.43 + 0.36 * (freckles - 0.92) + 0.37 * grain + 0.18 * mottling)
    oxide = ramp(
        (
            0.82 * patch
            + 0.43 * freckles
            + 0.36 * water
            + 0.25 * mottling
            + 0.29 * grain
            - 0.28 * polish
            - 1.53
        )
        * 4.1
    )
    oxide *= 1 - ramp(0.78 * emblem + 0.34 * fastener + 0.43 * scuff)
    shine = ramp(edge_exposure + 0.19 * (freckles - 0.94) + 0.19 * grain + 0.24 * emblem)
    paintwork = paint([40, 35, 33], [76, 69, 65], iron)
    paintwork = paint(paintwork, [116, 113, 109], shine * 0.8)
    paintwork = paint(paintwork, [71, 65, 60], fastener * 0.32 + sides * 0.16)
    rust = paint(
        [63, 45, 35], [128, 70, 36], ramp(0.50 + 0.8 * (freckles - 0.94) + 0.63 * grain + 0.24 * mottling)
    )
    paintwork = paint(paintwork, rust, oxide * 0.93)
    edge_gain = (1 - 0.68 * np.maximum(fastener, seat)) * 0.17
    tint = (
        1.02
        - 0.73 * ao
        - 0.32 * grime
        + edge_gain * np.clip(edge, -1, 1)
        + 0.38 * grain
        + 0.48 * pits
        - 0.045 * grooves
    )
    paintwork *= np.clip(tint, 0.26, 1.24)[:, :, None]
    gz, gx = np.gradient(0.52 * grain - 0.48 * oxide + 0.95 * pits - 0.14 * scuff)
    dx += gx
    dz += gz
    # Tag the turned casting and steel studs using the existing close-range
    # prop finish. This keeps the base plate matte and leaves RGB AO alone.
    points = np.frombuffer(chunks[0], dtype="<f4").reshape(-1, 3)
    indices = np.frombuffer(chunks[4], dtype="<u2").reshape(-1, 3)
    metal = np.max(points[indices, 1], axis=1) > 0.08
    colours = np.frombuffer(chunks[3], dtype="u1").reshape(-1, 4).copy()
    colours[indices[metal].ravel(), 3] = 254
    chunks[3] = colours.tobytes()
    # Do not encode surface noise into the unused atlas gutters.
    blank = (v < 0.075) | ((u > 0.49) & (v > 0.51) & (np.hypot(x, z) > 0.504))
    paintwork[blank] = [63, 55, 50]
    dx[blank] = dz[blank] = 0
    norm = 127.5 / np.sqrt(1 + dx * dx + dz * dz)
    tangent = np.stack([127.5 - dx * norm, 127.5 - dz * norm, 127.5 + norm], axis=-1)
    chunks[doc["images"][0]["bufferView"]] = encode(paintwork, 87)
    chunks[doc["images"][1]["bufferView"]] = encode(tangent, 82)
    save(target, doc, chunks)
    assert load(target)[1] == chunks
    print(target, target.stat().st_size)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("depth", type=Path)
    parser.add_argument("target", type=Path)
    args = parser.parse_args()
    bake(args.source, np.load(args.depth, allow_pickle=False), args.target)
