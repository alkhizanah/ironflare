"""Refine the coarse Frontier sandstone placements and both of their fallback paths.

    python tools/blender/frontier/fr_sandstone_lods.py SOURCE_PROPS OUTPUT_PROPS

Run once on the unmodified ring meshes in a separate directory. The UV splits at
the contact between soft sandstone and hard caprock are retained, as are the
vertex and index order used by the companion ambient-occlusion maps.
"""

import argparse
import json
import struct
from pathlib import Path

import numpy as np

CLIFFS = ("frontier_bend/bend_cliff", "frontier_ph/escarpment", "frontier_ph/shelf")


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def smooth(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


def normal_field(p, faces, width, strips, combat):
    # Weight the two sides of each corner by the angle they subtend. This
    # removes diagonal triangulation marks even on long, narrow ledge faces.
    tri = p[faces]
    cross = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    surface = unit(cross)
    n = np.zeros_like(p)
    for k in range(3):
        a = unit(tri[:, k - 1] - tri[:, k])
        b = unit(tri[:, (k + 1) % 3] - tri[:, k])
        angle = np.arccos(np.clip(np.sum(a * b, axis=1), -1, 1))
        np.add.at(n, faces[:, k], surface * angle[:, None])
    for row in range(strips - 1):
        left, right = width * row, width * (row + 1) - 1
        n[left] = n[right] = n[left] + n[right]
    # Keep the bevel readable across material boundaries, retaining enough
    # of each face's direction to distinguish the lip from the recessed wall.
    n = unit(n)
    for row in range(strips - 2):
        left = slice(row * width, (row + 1) * width)
        right = slice((row + 1) * width, (row + 2) * width)
        if np.array_equal(p[left], p[right]):
            a, b = n[left].copy(), n[right].copy()
            blend = 0.5 if combat else 0.2
            n[left] = (1 - blend) * a + blend * b
            n[right] = (1 - blend) * b + blend * a
    return unit(n)


def shape(rows, name, cut):
    # Distinct fault lines and dip on each outcrop. Repeated angular samples
    # at the UV wrap are evaluated at exactly the same angle.
    shelf = name == "shelf"
    bluff = name == "escarpment"
    h = np.ptp(rows[:, :, 1])
    original = rows.copy()
    t = np.linspace(0, 2 * np.pi, rows.shape[1])
    t[-1] = 0
    x = np.cos(t)
    phase = 1.1 if bluff else -0.58 if shelf else 0.23
    wave = np.sin(4 * t + phase) + 0.44 * np.sin(9 * t + 2 * phase)
    # The bed beneath a resistant lip weathers back more quickly. The widths
    # vary around the face and the crevices continue down several courses.
    if shelf:
        ledge = np.array([0, 0.0, -0.011, -0.028, 0.016, -0.019, 0.01, 0.01, 0.01, 0.018])
        if len(rows) == 7:
            ledge = np.array([0, -0.019, 0.014, 0.008, 0.008, 0.018])
        crown = -0.055 * np.exp(-(((x + 0.45) / 0.19) ** 2)) + 0.017 * np.sin(3 * t)
    else:
        if bluff:
            crown = (
                -0.074 * smooth((-0.28 - x) / 0.20)
                - 0.048 * np.exp(-(((x - 0.39) / 0.12) ** 2))
                - 0.022 * np.exp(-(((x + 0.06) / 0.08) ** 2))
            )
        else:
            crown = (
                -0.042 * np.exp(-(((x - 0.53) / 0.12) ** 2))
                - 0.063 * np.exp(-(((x + 0.23) / 0.14) ** 2))
                - 0.028 * smooth((x - 0.65) / 0.2)
            )
        if len(rows) == 11:
            ledge = np.array([0, 0.016, -0.006, -0.006, 0.009, 0.009, -0.013, -0.012, -0.012, -0.006])
        elif len(rows) == 10:
            ledge = np.array([0, 0.016, -0.006, -0.006, 0.009, -0.012, -0.012, -0.012, -0.006])
        else:
            ledge = np.array([0, -0.006, -0.006, 0.009, -0.012, -0.012, -0.012, -0.006])
    for k, row in enumerate(rows[:-1]):
        f = (row[:, 1].mean() - original[0, :, 1].mean()) / h
        shoulder = smooth((f - 0.48) / 0.48)
        # Preserve the footprint. Vary the angle of the lower buttresses
        # instead of projecting uninterrupted tapered trapezoids.
        flutes = np.sin(8 * t + phase + 0.7 * f) + 0.55 * np.sin(13 * t - 2.4 * phase - 0.34 * f)
        depth = ledge[k] * (0.79 + 0.24 * wave + 0.21 * np.cos(6 * t + 1.4 * f))
        if not shelf:
            depth += (0.012 + 0.011 * (f < 0.5)) * flutes * smooth(f / 0.27)
            if 0 < k < cut:
                depth += 0.021 * np.cos(3 * t + phase) * np.sin(np.pi * f / 0.62)
        else:
            depth += 0.011 * np.sin(5 * t + 0.83 + f) * smooth(f / 0.43)
        # Use elliptical, outward-facing normals so narrow ends do not flare.
        radial = unit(np.stack((np.cos(t) * 0.58, np.sin(t)), axis=1))
        row[:, [0, 2]] += h * depth[:, None] * radial
        row[:, 1] += h * shoulder * crown
        if not shelf:
            row[:, 1] += h * (0.010 * np.sin(6 * t + phase) + 0.005 * np.sin(11 * t + f)) * smooth(f / 0.36)
            if cut <= k <= cut + 2:
                row[:, 1] += h * (0.020 * np.sin(3 * t + phase) + 0.009 * np.sin(7 * t - 0.32))
        elif f > 0.66:
            row[:, 1] += 0.16 * (row[:, 1].mean() - row[:, 1])
    # Soften creases at the thin strip around the top of the shelf.
    if shelf:
        rows[-2, :, 2] += 0.044 * h * (0.5 - 0.5 * np.sin(t))
    rows[-1, :-1] = rows[0, :-1]
    # The final entry of the underside is its center, not a duplicate.
    rows[-1, -1] = original[-1, -1]


def chart(rows, uv, name, cut, center_uv, center):
    # Use real arc lengths of each wall, rather than copying the scalloped
    # base's UV spacing onto the much narrower upper tiers.
    shelf = name == "shelf"
    bluff = name == "escarpment"
    height = np.ptp(rows[:, :, 1])

    def lengths(a, b):
        lengths = np.linalg.norm(np.diff(rows[a:b], axis=1), axis=2).mean(axis=0)
        d = np.r_[0, np.cumsum(lengths)]
        return d / d[-1]

    if not shelf:
        lower = lengths(0, cut + 1)
        for k in range(cut + 1):
            x, y, z = rows[k].T
            uv[k, :, 0] = (y + 0.094 * x - 0.026 * z) / height * (1.44 if bluff else 1.18)
            uv[k, :, 1] = lower * (7 if bluff else 6) + 0.104 * y / height + 0.024 * np.sin(4 * np.pi * lower)
    a = 0 if shelf else cut + 1
    b = len(rows) - 3
    upper = lengths(a, b)
    surface = np.linalg.norm(np.diff(rows[a:b], axis=0), axis=2)
    lift = np.vstack([np.zeros(rows.shape[1]), np.cumsum(surface, axis=0)])
    for k in range(a, b):
        x, y, z = rows[k].T
        uv[k, :, 0] = upper * (5 if shelf else 11 if bluff else 8)
        # Additional flow over sloping and overhanging panels avoids stretching
        # the rock bedding across a nearly horizontal ledge.
        v = lift[k - a]
        bed = (0.51 * y + 0.33 * v + 0.16 * v.mean() - 0.036 * x + 0.035 * z) / height
        uv[k, :, 1] = 0.78 - bed * (1.28 if shelf else 1.86 if bluff else 1.57)
    scale = (2.15 if shelf else 2.05 if bluff else 1.78) / height
    uv[b : b + 2] = rows[b : b + 2, :, [0, 2]] * scale + 0.5
    # Unroll the sloping rim away from the planar crown. A straight
    # projection loses the vertical back wall of the eroded shelf.
    tangent = unit(np.roll(rows[b, :-1], -1, axis=0) - np.roll(rows[b, :-1], 1, axis=0))
    radial = unit(np.column_stack([tangent[:, 2], -tangent[:, 0]]))
    radial = np.vstack([radial, radial[0]])
    rise = abs(rows[b + 1, :, 1] - rows[b, :, 1])
    uv[b] += radial * rise[:, None] * scale * (0.73 if shelf else 0.38)
    center_uv[:] = center[[0, 2]] * scale + 0.5


def mesa(p, name, uv, cut, width):
    # Work in a normalized coordinate frame shared by every LOD. Sample the
    # same bedding planes and fracture fields even when the rings are sparse.
    low, high = p.min(0), p.max(0)
    middle = (low + high) * 0.5
    half = (high - low) * 0.5
    x, y, z = ((p - middle) / half).T
    level = (y + 1) * 0.5
    if name == "rock_2":
        # Chip away the broad domed shoulders on opposing fracture planes.
        q = np.stack((x, y, z), axis=1)
        planes = [
            ((0.33, 0.66, 0.67), 0.81),
            ((-0.72, 0.41, 0.51), 0.80),
            ((0.73, 0.64, -0.25), 0.86),
            ((-0.20, 0.65, -0.72), 0.84),
            ((0.09, 0.18, 0.98), 0.83),
            ((-0.87, -0.21, -0.42), 0.88),
        ]
        for direction, offset in planes:
            normal = unit(np.asarray(direction))
            excess = np.maximum(q @ normal - offset, 0)
            q -= 0.80 * excess[:, None] * normal
        fault = level + 0.117 * x - 0.071 * z + 0.013 * np.sin(7 * x)
        cutback = 0.067 * np.exp(-(((fault - 0.606) / 0.049) ** 2)) * smooth((z + 0.75) * 1.4)
        q[:, [0, 2]] *= 1 - cutback[:, None]
        p[:] = middle + q * half
        return

    slender = name == "mesa_0"
    number = int(name[-1])
    phase = (1.3, 0.57, 2.91)[number]
    angle = np.arctan2(z, x)
    crest = smooth((level - 0.50) / 0.47)
    toe = smooth(level / 0.21)
    # On the wider walls, water follows a few deep faults between compact
    # buttresses. Their position and length vary between successive mesas.
    half_width = 0.075 if slender else 0.049
    joints = [
        (-2.42, -1.23, -0.6, 0.36, 1.07, 1.86, 2.65),
        (-3.03, -2.27, -1.62, -0.93, -0.34, 0.28, 0.88, 1.84, 2.44, 2.68),
        (-2.84, -2.06, -1.42, -0.75, -0.19, 0.51, 1.23, 1.53, 2.19, 2.77),
    ][number]
    incision = np.zeros_like(x)
    for k, a in enumerate(joints):
        axis = a + 0.115 * (level - 0.5) * np.sin(k + phase) + 0.014 * np.sin(10 * level + k)
        d = np.arctan2(np.sin(angle - axis), np.cos(angle - axis))
        roof = 0.74 + 0.22 * np.sin(2.1 * k + phase)
        cut_depth = (0.09 if slender else 0.072) * (0.73 + 0.27 * np.cos(k * 0.9))
        incision += cut_depth * np.exp(-np.square(d / half_width)) * smooth((roof - level) / 0.32)
    # The sandstone top is broken into blocks at alternating elevations;
    # the lower flank is split by angled runoff grooves under the hanging lip.
    if number == 1:
        step = -0.046 * smooth((-x - 0.27) / 0.28) - 0.045 * np.exp(-(((x - 0.42) / 0.12) ** 2))
    elif number == 2:
        step = -0.057 * smooth((x - 0.22) / 0.23) - 0.037 * np.exp(-(((z + 0.15) / 0.16) ** 2))
    else:
        step = -0.019 * smooth((x + 0.26) / 0.21) - 0.016 * np.exp(-(((z + 0.53) / 0.27) ** 2))
    bed = level + 0.014 * x - 0.012 * z + 0.004 * np.sin(3 * x + 2 * z + phase)
    shelf = np.zeros_like(x)
    levels = (0.287, 0.473, 0.664, 0.751, 0.873) if slender else (0.391, 0.614, 0.706, 0.825, 0.909)
    for k, base in enumerate(levels):
        band = bed - base
        strength = 0.79 + 0.21 * np.sin(3 * angle + k * 0.93 + phase)
        w = 0.021 if slender else 0.014
        shelf += strength * (
            0.018 * np.exp(-(((band - w) / w) ** 2)) - 0.041 * np.exp(-(((band + 0.16 * w) / w) ** 2))
        )
    erosion = (shelf - incision) * toe
    p[:, 0] += x * half[0] * erosion
    p[:, 2] += z * half[2] * erosion
    p[:, 1] += 2 * half[1] * crest * step
    # Preserve integer UV wraps on the side-wall charts; leave the cap and
    # underside charts intact. Avoid a falsely identical grain on both mesas.
    wall = uv[: (cut + 1) * width]
    wall[:, 0] *= 4 / 3 if slender else 7 / 5 if number == 1 else 8 / 5
    wall[:, 1] *= 1.22 if slender else 1.57 if number == 1 else 1.49


def limit_rotation(old, p, faces):
    # Protect thin triangles on eroded returns. Apply the same correction to
    # both sides of a UV split to keep all seams geometrically closed.
    def areas(points):
        v = points[faces]
        return np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0])

    original = areas(old)
    for _ in range(12):
        rotated = areas(p)
        bad = np.sum(unit(original) * unit(rotated), axis=1) < 0.34
        bad |= np.linalg.norm(rotated, axis=1) < 0.27 * np.linalg.norm(original, axis=1)
        bad &= np.linalg.norm(original, axis=1) > 1e-10
        if not np.any(bad):
            return
        p[:] = old + 0.88 * (p - old)
    raise ValueError("unsafe sandstone deformations")


def relax_uv(p, tex, faces, width, strips):
    """Unstretch steep faces without sliding the painted courses off the rock."""
    points = p[faces]
    ab, ac = points[:, 1] - points[:, 0], points[:, 2] - points[:, 0]
    tangent = unit(ab)
    bitangent = unit(np.cross(np.cross(ab, ac), ab))
    local = np.empty((len(faces), 2, 2))
    for k, axis in enumerate((tangent, bitangent)):
        local[:, 0, k] = np.sum(axis * ab, axis=1)
        local[:, 1, k] = np.sum(axis * ac, axis=1)
    # Gradients of the three corner weights in each triangle's local plane.
    grad = np.linalg.inv(local) @ np.array([[-1.0, 1.0, 0.0], [-1.0, 0.0, 1.0]])
    src = tex.astype(float)
    work = src.copy()
    corner_norm = np.sum(grad * grad, axis=1)
    wrap = np.arange(strips - 1) * width
    for _ in range(40):
        jac = grad @ work[faces]
        area = np.linalg.det(jac)
        # Conformal energy: (stretch + 1/stretch) / 2.
        energy = np.sum(jac * jac, axis=(1, 2)) / (2 * np.abs(area))
        cofactor = jac[:, ::-1, ::-1].copy()
        cofactor[:, 0, 1] *= -1
        cofactor[:, 1, 0] *= -1
        derivative = (jac - cofactor * (energy * np.sign(area))[:, None, None]) / np.abs(area)[:, None, None]
        forces = grad.transpose(0, 2, 1) @ derivative
        weights = corner_norm * (energy / np.abs(area))[:, None]
        move = np.zeros_like(work)
        mass = np.zeros(len(work))
        for k in range(3):
            np.add.at(move, faces[:, k], forces[:, k])
            np.add.at(mass, faces[:, k], weights[:, k])
        for buf in (move, mass):
            buf[wrap] = buf[wrap + width - 1] = buf[wrap] + buf[wrap + width - 1]
        delta = -0.23 * move / mass[:, None] + 0.012 * (src - work)
        for _ in range(10):
            trial = work + delta
            if np.all(np.linalg.det(grad @ trial[faces]) * area > 0):
                work = trial
                break
            delta *= 0.5
    tex[:] = work


def refine(path, output):
    data = bytearray(path.read_bytes())
    length = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20 : 20 + length])
    (part,) = doc["meshes"][0]["primitives"]

    def array(key):
        index = part["indices"] if key == "indices" else part["attributes"][key]
        attr = doc["accessors"][index]
        view = doc["bufferViews"][attr["bufferView"]]
        fmt = {5123: "<u2", 5126: "<f4"}[attr["componentType"]]
        off = 28 + length + view.get("byteOffset", 0) + attr.get("byteOffset", 0)
        return np.ndarray(
            (attr["count"], {"SCALAR": 1, "VEC2": 2, "VEC3": 3}[attr["type"]]), fmt, buffer=data, offset=off
        )

    pos = array("POSITION")
    normal = array("NORMAL")
    uv = array("TEXCOORD_0")
    faces = array("indices").reshape(-1, 3)
    width = int(faces[0, 1])
    if width < 10 or (len(pos) - 1) % width:
        raise ValueError(f"unexpected sandstone topology in {path}")
    name = path.name.split(".")[0]
    p = pos.astype(np.float64)
    rows = p[:-1].reshape(-1, width, 3)
    splits = np.flatnonzero((rows[1:] == rows[:-1]).all(axis=(1, 2)))
    combat = name.startswith(("mesa_", "rock_"))
    if len(splits) != (1 if combat or name == "shelf" else 2):
        raise ValueError(f"bad chart boundary in {path}")
    if combat:
        mesa(p, name, uv, int(splits[0]), width)
    else:
        shape(rows, name, int(splits[0]))
        p[-1, 1] = rows[-2, :-1, 1].mean()
    limit_rotation(pos.astype(float), p, faces)
    lo, hi = pos.min(0), pos.max(0)
    p[:] = lo + (p - p.min(0)) / np.ptp(p, axis=0) * (hi.astype(float) - lo)
    if not combat:
        chart(rows, uv[:-1].reshape(-1, width, 2), name, int(splits[0]), uv[-1], p[-1])
    relax_uv(p, uv, faces, width, len(rows))
    normal[:] = normal_field(p, faces, width, len(rows), combat)
    pos[:] = p
    if not (np.array_equal(lo, pos.min(0)) and np.array_equal(hi, pos.max(0))):
        raise ValueError("bounds drift")
    if not np.allclose(np.linalg.norm(normal, axis=1), 1, atol=0.001):
        raise ValueError("bad normals")
    if not np.isfinite(uv).all():
        raise ValueError("invalid surface coordinates")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    if args.source.resolve() == args.destination.resolve():
        parser.error("supply a separate output directory")
    for stem in CLIFFS:
        for lod in (".lod1", ".lod1.lod1", ".lod2"):
            name = stem + lod + ".glb"
            refine(args.source / name, args.destination / name)
    for asset in ("mesa_0", "mesa_1", "mesa_2", "rock_2"):
        for lod in ("", ".lod1", ".lod2", ".lod"):
            name = f"frontier/{asset}.hd{lod}.glb"
            refine(args.source / name, args.destination / name)
