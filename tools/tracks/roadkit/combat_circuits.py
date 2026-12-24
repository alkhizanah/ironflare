"""Bake the driveable profiles and terrain fields for Ironflare's themed circuits."""

import math
import struct
import sys
from pathlib import Path

import numpy as np

from path import centreline, fillets, resample_closed

HALF = 240
CELL = 3
SCALE = float(__import__('os').environ.get('CIRCUIT_SCALE', '1'))

# Corners are x, z and radius in metres. The grid starts on the opening straight.
CIRCUITS = {
    "desert": (
        7.8, (-58, -126), 0, 8,
        [(-174, -126, 60), (30, -126, 75), (177, -62, 62), (167, 94, 58),
         (65, 137, 48), (2, 42, 46), (-111, 99, 49), (-177, 15, 64)],
    ),
    "islands": (
        7.0, (-40, -134), 1, 11,
        [(-142, -136, 55), (124, -130, 50), (159, -35, 47), (106, 29, 46),
         (133, 114, 49), (32, 158, 52), (-142, 112, 57), (-168, -33, 56)],
    ),
    "alpine": (
        7.3, (-35, -144), 2, 18,
        [(-146, -145, 61), (103, -140, 59), (165, -52, 53), (116, 22, 46),
         (142, 101, 52), (21, 163, 53), (-57, 83, 47), (-143, 105, 47), (-166, -7, 49)],
    ),
    "construction": (
        7.3, (-68, -111), 3, 5,
        [(-174, -111, 48), (75, -111, 50), (155, -64, 47), (155, 62, 47),
         (67, 108, 47), (-15, 47, 46), (-89, 112, 47), (-169, 53, 46)],
    ),
    "japan": (
        6.9, (-58, -124), 3, 6,
        [(-155, -124, 46), (86, -124, 48), (150, -53, 47), (119, 29, 46),
         (150, 100, 45), (51, 138, 45), (-42, 89, 46), (-143, 119, 47), (-170, -15, 47)],
    ),
    "lab": (
        7.5, (-53, -126), 3, 4,
        [(-165, -125, 55), (110, -127, 54), (170, -62, 46), (139, 71, 46),
         (107, 126, 46), (-23, 134, 46), (-61, 89, 45), (-130, 104, 46), (-168, 35, 46)],
    ),
}


def course_points(corners):
    turns = fillets(corners)
    for i, turn in enumerate(turns):
        following = turns[(i + 1) % len(turns)]
        # A negative signed gap means the fillets run backwards along the straight.
        if (following["a"] - turn["b"]) @ turn["d1"] < 1:
            raise ValueError(f"corner {i} and {(i + 1) % len(turns)} overlap")

    dense, kinds, step = resample_closed(*centreline(corners), 1)
    # Ease the change in curvature at the circular fillet joins. The short
    # symmetric filter keeps long straights aligned and does not move the grid.
    offsets = np.arange(-10, 11)
    weights = np.exp(-0.5 * (offsets * step / 3.5) ** 2)
    weights /= weights.sum()
    eased = sum(weight * np.roll(dense, offset, axis=0) for offset, weight in zip(offsets, weights))
    return resample_closed(eased, kinds, 2)


# Each silhouette is shaped at terrain-bake time. Ridge height fades away before
# it reaches the venue grounds, shoulders or the race surface.
HILLS = {
    "desert": ((208, 47, 44, 90, 16), (-196, 138, 48, 52, 13)),
    "islands": ((197, 91, 51, 83, 18), (-114, 186, 77, 50, 15)),
    "construction": ((216, 48, 44, 83, 16), (-110, 166, 77, 60, 10)),
    "japan": ((214, -53, 37, 100, 29), (135, 179, 86, 42, 22), (-147, 158, 60, 58, 17)),
    "lab": ((207, 25, 37, 92, 24), (-114, 180, 72, 65, 20)),
}


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def make_field(points, width, theme, lift, name):
    axis = np.arange(-HALF * SCALE, HALF * SCALE + CELL, CELL)
    wx, wz = np.meshgrid(axis, axis)
    x, z = wx / SCALE, wz / SCALE
    distance_sq = np.full(x.shape, np.inf)
    road_height = np.zeros(x.shape)
    phase = np.arange(len(points)) * (2 * math.pi / len(points))
    heights = lift + lift * (0.33 * np.sin(phase - 1.2) + 0.13 * np.sin(2 * phase + 0.6))

    for i, (a, b) in enumerate(zip(points, np.roll(points, -1, axis=0))):
        delta = b - a
        along = np.clip(((wx - a[0]) * delta[0] + (wz - a[1]) * delta[1]) / (delta @ delta), 0, 1)
        d = (wx - a[0] - along * delta[0]) ** 2 + (wz - a[1] - along * delta[1]) ** 2
        best = d < distance_sq
        distance_sq[best] = d[best]
        road_height[best] = heights[i] + along[best] * (heights[(i + 1) % len(points)] - heights[i])

    distance = np.sqrt(distance_sq)
    relief = 1.8 * np.cos(x / 47) * np.sin(z / 43) + 1.4 * np.sin((x + z) / 57)
    rim = smooth(125, 240, np.hypot(x, z))
    if theme == 0:
        scallop = np.maximum(0, np.cos(x / 39 + z / 47)) ** 2
        natural = lift * 0.56 + relief + rim * (9 + 18 * scallop)
    elif theme == 1:
        sea = smooth(145, 224, -z + 17 * np.sin(x / 70))
        natural = lift * 0.69 + relief + rim * (3 + 5 * np.cos(z / 71))
        natural = natural * (1 - sea) - 12 * sea
    elif theme == 2:
        folds = np.maximum(0, np.cos(x / 29 - z / 36)) ** 2
        natural = lift * 0.73 + relief * 2 + rim * (19 + 44 * folds)
    else:
        natural = lift * 0.83 + relief * 0.46 + rim * (4 + 3 * np.cos(x / 52))

    outer = smooth(width + 21, width + 55, distance)
    for cx, cz, wx, wz, height in HILLS.get(name, ()):
        hill = np.exp(-((x - cx) / wx) ** 2 - ((z - cz) / wz) ** 2)
        natural += hill * height * outer

    verge = smooth(width + 3, width + 26, distance)
    surface = road_height * (1 - verge) + natural * verge
    header = struct.pack("<4sIff", b"SCN1", len(axis), HALF * SCALE, CELL)
    return header + surface.astype("<f4").tobytes() + (distance - width).astype("<f4").tobytes() + struct.pack("<I", 0)


def make_course(points, spacing, width):
    grid = []
    for slot in range(11):
        index = -round((8 + slot // 2 * 7) / spacing)
        d = points[index + 1] - points[index - 1]
        d /= np.linalg.norm(d)
        side = min(width - 3, 3.2) * (1 if slot % 2 == 0 else -1)
        x, z = points[index] + np.array([d[1], -d[0]]) * side
        grid.extend((x, z, math.atan2(d[0], d[1])))

    if max(grid[2::3]) - min(grid[2::3]) > math.radians(0.1):
        raise ValueError("starting grid extends into a bend")

    header = struct.pack("<4sIff", b"RCE1", len(points), spacing, width)
    return header + points.astype("<f4").tobytes() + struct.pack("<33f", *grid)


def main():
    out = Path(__file__).resolve().parents[3] / "src/shared/maps/circuits"
    out.mkdir(exist_ok=True)
    only = sys.argv[1].split(",") if len(sys.argv) > 1 else None
    for name, (width, start, theme, lift, corners) in CIRCUITS.items():
        if only and name not in only:
            continue

        corners = [(x * SCALE, z * SCALE, r * SCALE) for x, z, r in corners]
        start = (start[0] * SCALE, start[1] * SCALE)
        points, _, spacing = course_points(corners)
        origin = np.argmin(np.linalg.norm(points - start, axis=1))
        points = np.roll(points, -origin, axis=0)
        (out / f"{name}_field.bin").write_bytes(make_field(points, width, theme, lift, name))
        (out / f"{name}_course.bin").write_bytes(make_course(points, spacing, width))
        print(f"{name:13} {len(points) * spacing:7.1f} m   {len(points):3} samples")


if __name__ == "__main__":
    main()
