"""Bake zoned routes and sculpted terrain for the overhauled race circuits."""

import math
import os
import struct
import sys
from pathlib import Path

import numpy as np

from path import centreline, fillets, resample_closed

HALF = 240
CELL = 3
SCALE = 2.5
LIFT = {"alpine": 1.3, "construction": 1.3, "japan": 1.3}
BANK = {"alpine": 16.0, "forest": 11.0, "islands": 7.0, "construction": 5.0, "japan": 7.0, "lab": 4.0}
BANK_ZONE = {"open": 1.0, "town": 0.0, "cut": 1.6, "shelf": 0.8, "yard": 0.25, "grove": 1.1, "crest": 0.35, "water": 0.0}
CUT = {"alpine": 7.5, "forest": 6.5}
CUT_ZONE = {"open": 1.0, "town": 0.0, "cut": 0.4, "shelf": 0.7, "yard": 0.0, "grove": 1.0, "crest": 0.8, "water": 0.0}
BANK_REACH = {"open": 55.0, "town": 55.0, "cut": 14.0, "shelf": 40.0, "yard": 55.0, "grove": 45.0, "crest": 60.0, "water": 55.0}
ZONES = ("open", "town", "cut", "shelf", "yard", "grove", "crest", "water")


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def ridge(x, z, cx, cz, wx, wz, height, turn=0.0):
    c, s = math.cos(turn), math.sin(turn)
    u = (x - cx) * c + (z - cz) * s
    v = -(x - cx) * s + (z - cz) * c
    return height * np.exp(-((u / wx) ** 2) - (v / wz) ** 2)


def swell(x, z, a, b, phase=0.0):
    return np.cos(x / a + phase) * np.sin(z / b - phase)


def terraces(h, step, sharp):
    level = np.floor(h / step)
    t = h / step - level
    return (level + smooth(0.5 - sharp, 0.5 + sharp, t)) * step


def sandstone(x, z, cx, cz, wx, wz, height, turn, phase):
    c, s = math.cos(turn), math.sin(turn)
    u = ((x - cx) * c + (z - cz) * s) / wx
    v = (-(x - cx) * s + (z - cz) * c) / wz
    shape = (np.abs(u) ** 2.6 + np.abs(v) ** 2.6) ** (1 / 2.6)
    folds = swell(x, z, 12, 17, phase) + 0.45 * swell(x, z, 5, 8, phase)
    shape += 0.085 * folds
    apron = 0.24 * smooth(1.58, 0.76, shape)
    toe = 0.19 * smooth(1.08, 0.92, shape)
    lower = 0.22 * smooth(0.85 + 0.032 * folds, 0.71, shape)
    upper = 0.26 * smooth(0.63, 0.47 + 0.029 * folds, shape)
    cap = 0.09 * smooth(0.42, 0.18, shape)
    seam = 0.06 * swell(x, z, 33, 21, phase) * smooth(0.95, 0.3, shape)
    return height * (apron + toe + lower + upper + cap + seam)


FRONTIER_WASH = ((-290, 121), (-190, 109), (-136, 100), (-100, 91), (-57, 76),
                 (-3, 73), (27, 57), (50, 27), (77, -15), (94, -76), (66, -150), (34, -237))


def desert_land(x, z):
    fan = 5.2 + 2.5 * swell(x, z, 58, 47) + 0.8 * swell(x, z, 21, 19, 0.9)
    fan += ridge(x, z, 160, 19, 71, 113, 12, 0.11) + ridge(x, z, 64, 131, 97, 35, 15, -0.16)
    fan += ridge(x, z, -166, -23, 59, 118, 8, -0.09)
    basin = ridge(x, z, -18, 210, 127, 73, 4.7, 0.14)
    formations = (
        (218, -41, 52, 72, 29, 0.19, 0.5), (226, 57, 45, 55, 43, 0.25, 2.0),
        (123, 18, 34, 55, 22, -0.18, 1.2), (118, 76, 41, 27, 15, 0.38, 2.1),
        (181, 112, 40, 24, 25, 0.37, 1.7), (65, 92, 28, 24, 12, -0.29, 1.9),
        (-80, 56, 35, 24, 16, 0.21, 0.4), (-136, 32, 26, 39, 18, -0.41, 1.4),
        (-219, -22, 44, 78, 33, 0.27, 1.7), (-218, 52, 39, 32, 27, 0.33, 2.3),
        (256, -243, 107, 55, 46, 0.21, 1.2), (336, -23, 65, 129, 64, -0.08, 2.3),
        (241, 277, 95, 52, 52, -0.27, 1.8), (6, 344, 134, 64, 66, -0.19, 0.9),
        (-181, 259, 82, 54, 46, 0.14, 1.6), (-327, 166, 52, 107, 59, 0.3, 0.4),
        (-289, -241, 98, 60, 44, 0.22, 0.8),
    )
    # Leave alluvial aprons under the scans. The exposed walls are mesh props.
    mesas = np.maximum.reduce([sandstone(x, z, *form) for form in formations])
    gullies = smooth(0.65, 0.99, swell(x, z, 6.7, 17, 0.7)) * 1.1
    spur = ridge(x, z, 204, 59, 32, 66, 8.5, 0.3) + ridge(x, z, -223, 14, 35, 80, 7.5, -0.21)
    wash = polyline_distance(x, z, FRONTIER_WASH) + 1.3 * swell(x, z, 6, 8, 0.75)
    ravine = 2.8 * smooth(19, 5, wash) + 1.5 * smooth(7.2, 2.8, wash)
    return fan - basin + mesas * 0.43 + spur * 0.65 - ravine - gullies


def frontier_verges(x, z, distance, side, lap, road_height, surface, width):
    outside = smooth(-0.5, 0.5, side)
    approach = smooth(0.10, 0.19, lap) * smooth(0.45, 0.36, lap)
    edge = distance - width
    gully = smooth(1.7, 3.6, edge) * smooth(8.6, 5.2, edge)
    in_bank = smooth(-0.4, 2.6, surface - road_height)
    drain = gully * (0.38 + approach * 0.41) * (0.4 + 0.6 * in_bank)
    overlook = smooth(0.39, 0.455, lap) * smooth(0.575, 0.53, lap) * outside
    floor = road_height - 5.8 * smooth(7, 28, edge) - 8 * smooth(25, 72, edge)
    shelf = smooth(3.6, 16, edge) * smooth(116, 67, edge) * overlook
    surface = surface - drain - np.maximum(0, surface - floor) * shelf

    # Limit the three roadside studies to 50 m of chainage and keep the
    # pavement and first shoulder vertices as authored.
    def section(lo):
        return smooth(lo, lo + 0.007, lap) * smooth(lo + 0.050, lo + 0.043, lap)

    toe = smooth(2.75, 6.4, edge)
    rough = swell(x, z, 2.4, 3.9, 0.8) * 0.25 + swell(x, z, 5.8, 9, 1.5) * 0.49
    apron = smooth(25, 11, edge)
    # Bedrock rises behind the runoff on both sides of the straight. Overlap
    # the benches along the same bedding, leaving scalloped gaps for the wash.
    study = smooth(0.057, 0.069, lap) * smooth(0.147, 0.124, lap)
    wash_line = z + 131.9 + 0.082 * (x - 35) + 0.85 * np.sin(x * 0.17)
    stream = smooth(4.8, 0.6, np.abs(wash_line))
    wash = stream * (0.77 + 0.25 * swell(x, z, 5.3, 7.8, 1.2))
    left = np.maximum(
        sandstone(x, z, 50, -142, 27, 12, 4.1, -0.19, 0.6),
        sandstone(x, z, 74, -151, 24, 13, 6.6, -0.18, 1.4),
    )
    left += sandstone(x, z, 38, -150, 10, 7, 2.5, -0.35, 1.8)
    right = np.maximum(
        sandstone(x, z, 51, -99, 23, 11, 4.9, 0.24, 2.5),
        sandstone(x, z, 75, -92, 23, 13, 7.7, 0.26, 3.5),
    )
    fan = swell(x, z, 3.9, 5.9, 1.2) * smooth(6.0, 13.0, edge) * (1.0 - stream) * apron
    open_wash = study * (rough * apron + left + right + 0.56 * fan - wash)
    bend = smooth(0.102, 0.123, lap) * smooth(0.178, 0.153, lap)
    outside_bed = np.maximum(
        sandstone(x, z, 94, -144, 29, 12, 8.2, 0.32, 2.3),
        sandstone(x, z, 117, -135, 21, 12, 7.8, 0.41, 3.5),
    )
    inside_fan = sandstone(x, z, 94, -101, 24, 9, 3.4, 0.34, 1.3)
    runoff = smooth(2.4, 0.65, np.abs(edge - 4.7 - 0.7 * np.sin(x * 0.21))) * 0.44
    banks = bend * (outside_bed + inside_fan - runoff)
    canyon = section(0.272) * (rough * apron - np.maximum(surface - road_height - 0.9, 0) * smooth(20, 7, edge) * 0.44)
    ridge_toe = section(0.786) * (rough * apron - np.maximum(surface - road_height - 0.65, 0) * smooth(23, 8, edge) * 0.29)
    return surface + toe * (open_wash + banks + canyon + ridge_toe)


def frontier_rail(lap, side, edge, spec):
    length = spec["length"]
    zones = spec["zones"]
    clearance = 1.55 - edge
    distances = []
    for (start, zone), (end, _) in zip(zones, zones[1:] + [(1.0, "open")]):
        if zone not in ("cut", "crest"):
            continue
        along = np.maximum(start - lap, lap - end) * length
        wrong_side = side if zone == "cut" else -side
        distances.append(np.maximum(np.maximum(clearance, along), wrong_side))
    rail = np.clip(np.minimum.reduce(distances), -50, 49)
    return struct.pack("<4sIff", b"RAIL", len(rail), spec["half"], CELL) + np.rint(rail * 100).astype("<i2").tobytes()


def island_ring(theta, keys):
    angles = np.radians(np.array([k[0] for k in keys] + [keys[0][0] + 360], float))
    values = np.array([k[1] for k in keys] + [keys[0][1]], float)
    t = np.mod(theta - angles[0], 2 * np.pi) + angles[0]
    k = np.clip(np.searchsorted(angles, t, side="right") - 1, 0, len(keys) - 1)
    f = (t - angles[k]) / (angles[k + 1] - angles[k])
    return values[k] + (values[k + 1] - values[k]) * (0.5 - 0.5 * np.cos(np.pi * f))


def island_land(x, z):
    cx, cz = -8.0, 22.0
    u = (x - cx) / np.where(x > cx, 184.0, 196.0)
    v = (z - cz) / np.where(z > cz, 186.0, 196.0 - 8 * smooth(70, 120, x))
    theta = np.arctan2(v, u)
    q = (u ** 4 + v ** 4) ** 0.25 * (1 + 0.025 * np.sin(7 * theta + 0.8) * np.sin(3 * theta))
    d = (1 - q) * 186
    keys = [(-90, 2.4, 0.0, 0.34), (-50, 0.6, 5, 0.2), (-30, 0.6, 18, 0.1), (-10, 8, 22, 0.1), (10, 16, 22, 0.1),
            (30, 21, 8, 0.1), (55, 22, 2, 0.05), (90, 23, 0, 0.04), (130, 16, 2, 0.08), (165, 9, 4, 0.1),
            (200, 8, 4, 0.1), (235, 5, 2, 0.2)]
    cliff = island_ring(theta, [(k[0], k[1]) for k in keys])
    wall = island_ring(theta, [(k[0], k[2]) for k in keys])
    slope = island_ring(theta, [(k[0], k[3]) for k in keys])
    core = smooth(70, 135, d)
    rise = (slope * np.clip(d - 18, 0, 60) + wall * smooth(17, 25, d)) * (1 - core) + 16 * core
    village = terraces(rise, 3.2, 0.22)
    mole = 4.2 * smooth(6, 2, np.abs(x - 88)) * smooth(-206, -200, z) * (1 - smooth(-166, -160, z))
    hill = ridge(x, z, 40, 6, 62, 50, 40, 0.5) + ridge(x, z, -42, 96, 46, 34, 13, 0.4) + ridge(x, z, -90, 40, 50, 40, 8, -0.3)
    hill = terraces(hill, 4.2, 0.1) * 0.85 + hill * 0.15
    land = np.maximum(cliff * smooth(-2, 1.5, d) + village + hill + 1.2 * swell(x, z, 37, 41), mole)
    islets = ridge(x, z, -214, 222, 62, 44, 34) + ridge(x, z, 222, 214, 48, 54, 26)
    land = np.maximum(land, islets - 6)
    return np.where(land < 1.2, -12 + (land + 12) * 0.2, land)


def alpine_pass(x, z):
    spec = CIRCUITS["alpine"]
    points, _, _ = course_points(spec["corners"])
    points = np.roll(points, -np.argmin(np.linalg.norm(points - spec["start"], axis=1)), axis=0)
    count = len(points)
    heights = blur_lap(lap_values(count, spec["profile"]), 6)
    zones = lap_zones(count, spec["zones"])
    ahead = np.roll(points, -1, axis=0) - np.roll(points, 1, axis=0)
    ahead /= np.linalg.norm(ahead, axis=1)[:, None]
    flat_x, flat_z = x.ravel(), z.ravel()
    nearest = np.zeros(flat_x.shape, int)
    distance = np.full(flat_x.shape, np.inf)
    total = np.zeros(flat_x.shape)
    weight = np.zeros(flat_x.shape)

    for i in range(count):
        dx = flat_x - points[i, 0]
        dz = flat_z - points[i, 1]
        d = dx * dx + dz * dz
        closer = d < distance
        distance[closer] = d[closer]
        nearest[closer] = i
        w = np.exp(-d / (2 * 34.0 ** 2))
        total += w * heights[i]
        weight += w

    across = (flat_x - points[nearest, 0]) * ahead[nearest, 1] - (flat_z - points[nearest, 1]) * ahead[nearest, 0]
    trend = 10 + 0.11 * (flat_z + 170)
    base = (total + 0.02 * trend) / (weight + 0.02)
    shape = x.shape
    return (base.reshape(shape), np.sqrt(distance).reshape(shape), across.reshape(shape), zones[nearest].reshape(shape),
            heights[nearest].reshape(shape))


def blur_grid(values, sigma):
    reach = int(sigma * 3)
    kernel = np.exp(-0.5 * (np.arange(-reach, reach + 1) / sigma) ** 2)
    kernel /= kernel.sum()
    padded = np.pad(values, reach, mode="edge")
    rows = np.apply_along_axis(lambda r: np.convolve(r, kernel, "valid"), 1, padded)
    return np.apply_along_axis(lambda c: np.convolve(c, kernel, "valid"), 0, rows)


def alpine_land(x, z):
    base, distance, across, zone, road = alpine_pass(x, z)
    away = smooth(12, 40, distance)
    beside = smooth(10.5, 22, distance)
    zone_is = lambda name: (zone == ZONES.index(name)).astype(float)
    uphill = np.where(across > 0, 1.0, 0.0)
    walls = zone_is("cut") * (13 + 5 * swell(x, z, 17, 13, 0.4)) * beside
    shelf = zone_is("shelf") * (uphill * (11 + 4 * swell(x, z, 19, 23)) * beside - (1 - uphill) * 30 * smooth(10.5, 30, distance))
    grove = zone_is("grove") * (uphill * 7 - (1 - uphill) * 3) * beside
    meadow = (zone_is("open") + zone_is("crest") + zone_is("town")) * (2.5 + 2.5 * swell(x, z, 31, 27, 1.1)) * beside
    valley = -24 * np.exp(-((x + 30) / 62) ** 2 - ((z - 80) / 48) ** 2) * smooth(18, 46, distance)
    spur = ridge(x, z, 135, 82, 42, 36, 34, 0.4) * smooth(16, 40, distance)
    knoll = ridge(x, z, -95, -95, 46, 38, 22, 0.6) * smooth(18, 44, distance)
    rim = (np.abs(x) ** 5 + np.abs(z) ** 5) ** 0.2
    jag = (0.55 * (1 - np.abs(swell(x, z, 53, 47, 2.2))) ** 2 + 0.3 * (1 - np.abs(swell(x, z, 23, 29, 0.9))) ** 2
           + 0.15 * (1 - np.abs(swell(x, z, 11, 13, 1.7))) ** 2)
    peaks = smooth(182, 232, rim) * (30 + 84 * jag) * smooth(48, 105, distance)
    folds = (2.2 * swell(x, z, 41, 37, 0.8) + 1.1 * swell(x, z, 13, 11, 2.1)) * away
    crest = ridge(x, z, 214, -136, 32, 58, 135, 0.15) * (0.68 + 0.42 * jag) * smooth(18, 46, distance)
    horn = ridge(x, z, -50, -83, 42, 26, 118, 1.43) * (0.72 + 0.4 * jag) * smooth(18, 46, distance)
    land = base + walls + shelf + grove + meadow + valley + spur + knoll + np.maximum(np.maximum(peaks, crest), horn) + folds
    return blur_grid(land, 1.3)


def works_land(x, z):
    base = 6 + 0.8 * swell(x, z, 67, 59) + 0.4 * swell(x, z, 23, 19, 0.7)
    box = ((np.abs(x - 92) / 40) ** 6 + (np.abs(z - 38) / 58) ** 6) ** (1 / 6)
    pit = -13 * (1 - smooth(0.86, 1.0, box))
    ramp = 9 * smooth(0, 1, 1 - np.hypot((x - 70) / 14, (z - 100) / 26)) * (1 - smooth(0.86, 1.0, box))
    crest = ridge(x, z, 196, 206, 50, 40, 12) + ridge(x, z, 40, 214, 130, 20, 16) + ridge(x, z, 118, 128, 20, 30, 9)
    spoil = ridge(x, z, -152, -14, 26, 34, 13, 0.3) + ridge(x, z, -72, -12, 24, 40, 12)
    heaps = ridge(x, z, -20, 120, 30, 18, 7, 0.5) + ridge(x, z, 10, -200, 70, 18, 9) + ridge(x, z, 205, -120, 22, 60, 12)
    rim = (np.abs(x) ** 4 + np.abs(z) ** 4) ** 0.25
    hills = (34 + 16 * swell(x, z, 41, 37, 0.4) + 8 * swell(x, z, 17, 13, 1.1)) * smooth(204, 240, rim)
    hills = hills * (1 - np.exp(-((x + 196) ** 2 + (z + 186) ** 2) / 50 ** 2))
    return base + pit + ramp + terraces(crest + spoil, 3.5, 0.12) + heaps + hills


def suburb_land(x, z):
    plain = 6 + 0.8 * swell(x, z, 61, 47) + 0.4 * swell(x, z, 23, 19, 0.7)
    rise = 26 * smooth(70, 240, z) * (0.7 + 0.3 * smooth(-200, 40, x))
    north = ridge(x, z, -10, 238, 240, 42, 30) + ridge(x, z, 150, 232, 90, 36, 16)
    south = ridge(x, z, -40, -262, 250, 34, 40) + ridge(x, z, 150, -250, 70, 40, 26)
    east = ridge(x, z, 236, 70, 44, 150, 26, 0.1) + ridge(x, z, 232, -120, 30, 70, 12)
    west = ridge(x, z, -205, 60, 58, 110, 44) + ridge(x, z, -88, 50, 40, 70, 36, 0.4)
    lots = terraces(plain + rise, 3.2, 0.3)
    return lots + north + south + east + west


def shore_reach(x, z):
    spec = CIRCUITS["lab"]
    points, _, _ = course_points(spec["corners"])
    best = np.full(np.shape(x), np.inf)
    for a, b in zip(points[::2], np.roll(points, -2, axis=0)[::2]):
        delta = b - a
        along = np.clip(((x - a[0]) * delta[0] + (z - a[1]) * delta[1]) / (delta @ delta), 0, 1)
        best = np.minimum(best, np.hypot(x - a[0] - along * delta[0], z - a[1] - along * delta[1]))
    return best


def campus_land(x, z):
    lawn = 8.5 + 1.8 * swell(x, z, 83, 71, 0.4) + 0.8 * swell(x, z, 31, 27, 1.9)
    edge = np.maximum(np.abs(x), np.abs(z)) + 6 * swell(x, z, 37, 43, 0.7)
    hills = (30 + 14 * swell(x, z, 47, 59, 1.3) + 6 * swell(x, z, 19, 23, 0.2)) * smooth(192, 252, edge)
    dish_ridge = ridge(x, z, 214, 40, 30, 150, 30, 0.08) + ridge(x, z, 176, 168, 36, 30, 24, 0.6)
    south = ridge(x, z, 60, 214, 120, 26, 16)
    west = ridge(x, z, -222, -30, 26, 140, 14)
    shore = shore_reach(x, z)
    c, s = math.cos(0.4), math.sin(0.4)
    u = ((x + 106) * c + (z - 84) * s) / 82
    v = (-(x + 106) * s + (z - 84) * c) / 46
    basin = smooth(10.5, 13, shore) * smooth(1.05, 0.85, np.hypot(u, v))
    land = lawn + hills + dish_ridge + south + west
    return land * (1 - basin) + (-2.2 + 0.2 * swell(x, z, 13, 11)) * basin


def forest_pass(x, z):
    spec = CIRCUITS["forest"]
    points, _, _ = course_points(spec["corners"])
    points = np.roll(points, -np.argmin(np.linalg.norm(points - spec["start"], axis=1)), axis=0)
    count = len(points)
    heights = blur_lap(lap_values(count, spec["profile"]), 6)
    zones = lap_zones(count, spec["zones"])
    flat_x, flat_z = x.ravel(), z.ravel()
    distance = np.full(flat_x.shape, np.inf)
    total = np.zeros(flat_x.shape)
    weight = np.zeros(flat_x.shape)
    share = np.zeros((len(ZONES), flat_x.size))

    for i in range(count):
        dx = flat_x - points[i, 0]
        dz = flat_z - points[i, 1]
        d = dx * dx + dz * dz
        distance = np.minimum(distance, d)
        w = np.exp(-d / (2 * 30.0 ** 2))
        total += w * heights[i]
        weight += w
        share[zones[i]] += np.exp(-d / (2 * 16.0 ** 2)) + 1e-30

    share /= share.sum(axis=0)
    base = (total + 0.02 * 9) / (weight + 0.02)
    shape = x.shape
    return base.reshape(shape), np.sqrt(distance).reshape(shape), {name: share[k].reshape(shape) for k, name in enumerate(ZONES)}


def polyline_distance(x, z, line):
    best = np.full(np.shape(x), np.inf)
    for a, b in zip(line[:-1], line[1:]):
        a, b = np.array(a, float), np.array(b, float)
        delta = b - a
        along = np.clip(((x - a[0]) * delta[0] + (z - a[1]) * delta[1]) / (delta @ delta), 0, 1)
        best = np.minimum(best, np.hypot(x - a[0] - along * delta[0], z - a[1] - along * delta[1]))
    return best


FOREST_RIVER = [(-118, -112), (-70, -118), (0, -140), (55, -165), (80, -205), (95, -262)]


def forest_land(x, z):
    base, distance, zone = forest_pass(x, z)
    beside = smooth(10, 24, distance)
    away = smooth(14, 44, distance)
    banks = (zone["grove"] + zone["town"] + zone["water"]) * (3 + 2.5 * swell(x, z, 19, 23, 0.7)) * beside
    slope = smooth(-30, 10, z) * (1 - smooth(110, 135, z)) * smooth(30, 60, x) * 0.16 * (z - 50)
    walls = zone["cut"] * (17 + 5 * swell(x, z, 13, 17, 0.4)) * smooth(10, 15, distance)
    yard = zone["yard"] * (0.6 * swell(x, z, 23, 19)) * beside
    gorge = zone["open"] * 3 * beside
    folds = (2.4 * swell(x, z, 43, 37, 0.8) + 1.2 * swell(x, z, 15, 13, 2.1)) * away
    rim = (np.abs(x) ** 4 + np.abs(z) ** 4) ** 0.25
    jag = 0.6 * (1 - np.abs(swell(x, z, 61, 53, 2.2))) ** 2 + 0.4 * (1 - np.abs(swell(x, z, 31, 37, 0.9))) ** 2
    peaks = smooth(186, 240, rim) * (26 + 48 * jag) * smooth(30, 70, distance)
    north_range = smooth(115, 215, z) * (16 + 10 * swell(x, z, 37, 41)) * smooth(22, 60, distance)
    land = np.maximum(base + banks + slope + walls + yard + gorge + folds, 3 + 1.5 * swell(x, z, 29, 23))
    land = land + peaks + north_range
    c, s = math.cos(0.35), math.sin(0.35)
    u = ((x + 132) * c + (z + 50) * s) / 40
    v = (-(x + 132) * s + (z + 50) * c) / 74
    lake = smooth(1.08, 0.82, np.hypot(u, v) + 0.06 * swell(x, z, 11, 13))
    shore = smooth(1.65, 1.25, np.hypot(u, v) + 0.05 * swell(x, z, 13, 11)) * smooth(5, 8, distance)
    land = land * (1 - shore) + (0.6 + 0.2 * swell(x, z, 7, 9)) * shore
    land = land * (1 - lake) + (-4.5 + 1.5 * swell(x, z, 17, 13)) * lake
    river = polyline_distance(x, z, FOREST_RIVER)
    bed = smooth(13, 4.5, river + 1.5 * swell(x, z, 9, 11, 0.3))
    land = land * (1 - bed) + (-3.2) * bed
    return blur_grid(land, 1.1)


# Corners are x, z and radius in metres. The grid starts on the opening straight.
CIRCUITS = {
    "desert": dict(
        width=5.4, start=(-50.3, -120.67), land=desert_land, half=420, world_space=True,
        sculpt=frontier_verges, rail=frontier_rail, camber=True,
        corners=[(-160.9, -120.67, 50.28), (104.33, -120.67, 87.99), (174.73, -46.51, 67.88),
                 (167.18, 44, 70.39), (108.10, 125.70, 60.34), (-20.11, 138.27, 82.96),
                 (-72.91, 95.53, 59.08), (-138.27, 79.19, 62.85), (-181.01, -5.03, 56.57)],
        profile=[(0, 7), (0.14, 7.5), (0.23, 11), (0.34, 18.5), (0.45, 22), (0.49, 22.5),
                 (0.57, 18.5), (0.66, 13.4), (0.73, 11.2), (0.81, 14), (0.89, 10.9), (0.97, 7.1)],
        zones=[(0, "open"), (0.145, "shelf"), (0.265, "cut"), (0.425, "crest"),
               (0.555, "grove"), (0.785, "yard"), (0.945, "open")],
        verge={"open": (2.5, 15), "shelf": (2.1, 13), "cut": (2, 12),
               "crest": (2.3, 18), "grove": (2.8, 18), "yard": (3.4, 21)},
    ),
    "islands": dict(
        width=8.6, start=(-60, -146), land=island_land,
        corners=[(-180, -146, 38), (112, -146, 46), (160, -60, 60), (162, 70, 70), (118, 160, 44),
                 (20, 172, 46), (-46, 132, 26), (-26, 70, 26), (-100, 40, 30), (-110, -30, 24),
                 (-190, -6, 28), (-190, -84, 40)],
        profile=[(0.0, 3.5), (0.12, 3.5), (0.20, 7), (0.30, 16), (0.38, 23), (0.46, 27), (0.53, 26),
                 (0.61, 20), (0.70, 15), (0.79, 11), (0.88, 8), (0.95, 4)],
        zones=[(0.0, "town"), (0.14, "shelf"), (0.37, "crest"), (0.55, "cut"), (0.66, "grove"),
               (0.81, "water"), (0.94, "town")],
        verge={"town": (3.6, 10), "shelf": (3.5, 8), "grove": (3, 18), "crest": (3, 14), "cut": (3, 12), "water": (4.5, 9)},
    ),
    "alpine": dict(
        width=8.8, start=(-40, -168), land=alpine_land,
        corners=[(150, -168, 34), (170, -105, 24), (40, -100, 22), (35, -42, 22), (165, -38, 22),
                 (170, 18, 22), (45, 22, 28), (65, 140, 34), (-110, 158, 36), (-184, 108, 30),
                 (-60, 40, 36), (-182, -55, 40), (-180, -168, 34)],
        profile=[(0.0, 12), (0.125, 12), (0.255, 22), (0.367, 32), (0.457, 40), (0.53, 44), (0.62, 46), (0.945, 12)],
        zones=[(0.0, "town"), (0.12, "grove"), (0.40, "cut"), (0.53, "shelf"), (0.62, "crest"), (0.70, "open"),
               (0.93, "town")],
        verge={"town": (3, 22), "grove": (3, 14), "cut": (2.5, 8), "shelf": (2.5, 7), "crest": (3, 16), "open": (3, 18)},
    ),
    "construction": dict(
        width=9.0, start=(-60, -166), land=works_land,
        corners=[(-176, -166, 26), (86, -166, 20), (86, -104, 18), (150, -104, 20), (150, 172, 40),
                 (-58, 172, 22), (-58, 110, 20), (-168, 110, 24), (-168, 30, 20), (-108, 30, 18),
                 (-108, -58, 18), (-176, -58, 22)],
        profile=[(0.0, 6), (0.10, 6), (0.19, 7), (0.25, 8), (0.33, 8), (0.43, 17), (0.47, 17), (0.57, 9), (0.65, 6), (0.74, 4),
                 (0.84, 3), (0.92, 5)],
        zones=[(0.0, "yard"), (0.105, "town"), (0.20, "shelf"), (0.34, "crest"), (0.46, "open"), (0.60, "grove"),
               (0.73, "cut"), (0.86, "yard")],
        verge={"yard": (3, 18), "town": (3, 14), "shelf": (2.5, 7), "crest": (3, 12), "open": (3, 20), "grove": (3, 16), "cut": (4.5, 10)},
    ),
    "japan": dict(
        width=8.4, start=(-60, -170), land=suburb_land,
        corners=[(-150, -170, 26), (95, -170, 22), (95, -105, 16), (35, -105, 16), (35, -45, 18), (165, -45, 26),
                 (175, 70, 34), (115, 160, 34), (0, 178, 44), (-110, 150, 34), (-170, 75, 30), (-115, 10, 24), (-178, -60, 30)],
        profile=[(0.0, 7), (0.30, 7), (0.40, 12), (0.50, 22), (0.58, 30), (0.65, 31), (0.75, 22), (0.84, 13), (0.92, 8)],
        zones=[(0.0, "town"), (0.093, "open"), (0.175, "water"), (0.252, "town"), (0.305, "open"), (0.345, "grove"),
               (0.48, "shelf"), (0.60, "crest"), (0.68, "cut"), (0.84, "yard"), (0.915, "open"), (0.955, "town")],
        verge={"town": (3, 16), "open": (3, 16), "water": (3, 16), "grove": (3, 18), "crest": (3, 14), "shelf": (4, 11),
               "cut": (4, 12), "yard": (3, 18)},
    ),
    "forest": dict(
        width=8.6, start=(-60, -165), land=forest_land,
        corners=[(175, -165, 44), (175, 0, 24), (62, 0, 21), (62, 46, 21), (166, 46, 21), (166, 92, 21),
                 (-20, 96, 46), (-138, 150, 34), (-192, 70, 40), (-188, -100, 46), (-185, -165, 20)],
        profile=[(0.0, 10), (0.14, 10.5), (0.19, 11.2), (0.285, 13.5), (0.53, 32), (0.575, 32.5), (0.845, 4.5),
                 (0.905, 4), (0.95, 6.5)],
        zones=[(0.0, "town"), (0.035, "grove"), (0.06, "open"), (0.11, "grove"), (0.19, "yard"), (0.30, "shelf"),
               (0.53, "crest"), (0.635, "cut"), (0.68, "grove"), (0.83, "water"), (0.935, "grove"), (0.985, "town")],
        verge={"town": (3, 20), "grove": (3, 14), "open": (1.6, 5), "yard": (4, 30), "shelf": (2.5, 9), "crest": (3, 14),
               "cut": (2.5, 7), "water": (2.5, 8)},
    ),
    "lab": dict(
        width=9.6, start=(-40, -150), land=campus_land,
        corners=[(-176, -150, 44), (104, -150, 50), (178, -62, 44), (148, 30, 60), (184, 122, 34),
                 (118, 180, 26), (70, 136, 18), (18, 178, 22), (-40, 118, 40), (-150, 152, 40), (-186, 40, 50)],
        profile=[(0.0, 9), (0.12, 9.5), (0.22, 15), (0.33, 23.5), (0.40, 25), (0.64, 4.6),
                 (0.74, 4.6), (0.84, 9), (0.94, 9)],
        zones=[(0.0, "town"), (0.13, "grove"), (0.24, "cut"), (0.34, "crest"), (0.43, "yard"), (0.555, "water"),
               (0.74, "grove"), (0.90, "town")],
        verge={"town": (3, 20), "grove": (3, 18), "cut": (2.5, 9), "crest": (3, 14), "yard": (3, 16), "water": (2.5, 8)},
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


def lap_values(count, marks):
    at = np.arange(count) / count
    fractions = np.array([m[0] for m in marks] + [marks[0][0] + 1])
    values = np.array([m[1] for m in marks] + [marks[0][1]], float)
    k = np.clip(np.searchsorted(fractions, at, side="right") - 1, 0, len(marks) - 1)
    t = (at - fractions[k]) / (fractions[k + 1] - fractions[k])
    return values[k] + (values[k + 1] - values[k]) * (0.5 - 0.5 * np.cos(np.pi * t))


def lap_zones(count, marks):
    at = np.arange(count) / count
    fractions = np.array([m[0] for m in marks])
    k = np.clip(np.searchsorted(fractions, at, side="right") - 1, 0, len(marks) - 1)
    return np.array([ZONES.index(marks[i][1]) for i in k], np.uint8)


def blur_lap(values, reach):
    offsets = np.arange(-reach, reach + 1)
    weights = np.exp(-0.5 * (offsets / (reach / 2.5)) ** 2)
    weights /= weights.sum()
    return sum(w * np.roll(values, o) for o, w in zip(offsets, weights))


def scaled(name, spec):
    if spec.get("world_space"):
        return dict(spec)

    lift = LIFT.get(name, 1.0)
    land = spec["land"]
    out = dict(spec)
    out["half"] = HALF * SCALE
    out["start"] = (spec["start"][0] * SCALE, spec["start"][1] * SCALE)
    out["corners"] = [(x * SCALE, z * SCALE, r * SCALE) for x, z, r in spec["corners"]]
    out["profile"] = [(f, h * lift) for f, h in spec["profile"]]
    out["land"] = lambda x, z: land(x / SCALE, z / SCALE) * lift
    out["bank"] = BANK.get(name, 0.0)
    out["cut"] = CUT.get(name, 0.0)
    out["zones"] = tight_towns(spec["zones"])
    return out


def tight_towns(marks):
    starts = [f for f, _ in marks]
    ends = starts[1:] + [1.0]
    spans = [[a, b, kind] for (a, kind), b in zip(marks, ends)]
    for i, span in enumerate(spans):
        if span[2] != "town":
            continue

        keep = (span[1] - span[0]) / SCALE * 1.25
        if span[0] == 0.0:
            span[1] = keep
            if i + 1 < len(spans):
                spans[i + 1][0] = keep
        elif span[1] == 1.0:
            span[0] = 1.0 - keep
        else:
            middle = (span[0] + span[1]) / 2
            span[0], span[1] = middle - keep / 2, middle + keep / 2
            if i + 1 < len(spans):
                spans[i + 1][0] = span[1]

    return [(round(a, 5), kind) for a, _, kind in spans]


def make_field(points, spec):
    width = spec["width"]
    count = len(points)
    half = spec.get("half", HALF)
    axis = np.arange(-half, half + CELL, CELL)
    x, z = np.meshgrid(axis, axis)
    heights = blur_lap(lap_values(count, spec["profile"]), 6)
    zones = lap_zones(count, spec["zones"])
    near = blur_lap(np.array([spec["verge"][ZONES[k]][0] for k in zones], float), 9)
    far = blur_lap(np.array([spec["verge"][ZONES[k]][1] for k in zones], float), 9)
    distance_sq = np.full(x.shape, np.inf)
    road_height = np.zeros(x.shape)
    inner = np.zeros(x.shape)
    outer = np.zeros(x.shape)
    bank_amp = np.zeros(x.shape)
    bank_far = np.zeros(x.shape)
    cut_amp = np.zeros(x.shape)
    sculpt = spec.get("sculpt")
    camber = spec.get("camber")
    if camber:
        tangents = np.roll(points, -1, axis=0) - points
        tangents /= np.linalg.norm(tangents, axis=1)[:, None]
        previous = np.roll(tangents, 1, axis=0)
        turn = previous[:, 0] * tangents[:, 1] - previous[:, 1] * tangents[:, 0]
        bank = blur_lap(np.clip(turn * 1.2, -0.032, 0.032), 8)
        bank_at = np.zeros(x.shape)
    if sculpt:
        side = np.zeros(x.shape)
        lap = np.zeros(x.shape)
    reach_lap = blur_lap(np.array([BANK_REACH[ZONES[k]] for k in zones], float), 12)
    bank_lap = blur_lap(np.array([BANK_ZONE[ZONES[k]] for k in zones], float), 12) * spec.get("bank", 0.0)
    cut_lap = blur_lap(np.array([CUT_ZONE[ZONES[k]] for k in zones], float), 14) * spec.get("cut", 0.0)

    for i, (a, b) in enumerate(zip(points, np.roll(points, -1, axis=0))):
        j = (i + 1) % count
        delta = b - a
        along = np.clip(((x - a[0]) * delta[0] + (z - a[1]) * delta[1]) / (delta @ delta), 0, 1)
        d = (x - a[0] - along * delta[0]) ** 2 + (z - a[1] - along * delta[1]) ** 2
        best = d < distance_sq
        distance_sq[best] = d[best]
        road_height[best] = heights[i] + along[best] * (heights[j] - heights[i])
        inner[best] = near[i]
        outer[best] = far[i]
        bank_amp[best] = bank_lap[i]
        bank_far[best] = reach_lap[i]
        cut_amp[best] = cut_lap[i]
        if sculpt:
            cross = ((x - a[0]) * delta[1] - (z - a[1]) * delta[0]) / np.linalg.norm(delta)
            side[best] = cross[best]
            lap[best] = ((i + along[best]) / count) % 1
        if camber:
            bank_at[best] = bank[i] + along[best] * (bank[j] - bank[i])

    distance = np.sqrt(distance_sq)
    natural = spec["land"](x, z)
    if spec.get("bank", 0.0) > 0:
        wobble = 0.55 + 0.45 * np.sin(x * 0.011 + z * 0.007) * np.cos(z * 0.013 - x * 0.005)
        rise = smooth(width + inner + 1.5, width + inner + bank_far, distance)
        natural = natural + bank_amp * wobble * rise * smooth(road_height - 3, road_height + 1, natural)
    verge = smooth(width + inner, width + outer, distance)
    if camber:
        road_height = road_height + bank_at * np.clip(side, -width - 2, width + 2) - 0.015 * np.minimum(distance, width + 2)
    surface = road_height * (1 - verge) + natural * verge
    if spec.get("cut", 0.0) > 0:
        wobble = 0.55 + 0.45 * np.sin(x * 0.019 + z * 0.013) * np.cos(z * 0.017 - x * 0.009)
        step = smooth(width + inner + 1.5, width + inner + 7.5, distance) * smooth(110, 60, distance)
        surface = surface + cut_amp * wobble * step * smooth(road_height + 0.5, road_height + 3.5, natural)
    if sculpt:
        surface = sculpt(x, z, distance, side, lap, road_height, surface, width)
    header = struct.pack("<4sIff", b"SCN1", len(axis), half, CELL)
    blob = header + surface.astype("<f4").tobytes() + (distance - width).astype("<f4").tobytes() + struct.pack("<I", 0)
    if rail := spec.get("rail"):
        blob += rail(lap, side, distance - width, spec)
    return blob, surface, distance, heights, zones


def make_course(points, spacing, width, zones):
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
    return header + points.astype("<f4").tobytes() + struct.pack("<33f", *grid) + b"ZONE" + zones.tobytes()


def report(name, points, spacing, heights, surface, distance, width):
    grade = np.abs(np.diff(np.append(heights, heights[0]))) / spacing
    ahead = np.roll(points, -1, axis=0) - points
    turn = np.unwrap(np.arctan2(ahead[:, 0], ahead[:, 1]))
    bend = np.abs(np.gradient(turn)) / spacing
    radius = 1 / max(bend.max(), 1e-6)
    reach = np.abs(points).max()
    gap = np.inf
    for i in range(0, len(points), 4):
        d = np.linalg.norm(points - points[i], axis=1)
        d[np.abs((np.arange(len(points)) - i + len(points) // 2) % len(points) - len(points) // 2) < 45] = np.inf
        gap = min(gap, d.min())
    print(f"{name:13} {len(points) * spacing:7.1f} m {len(points):4} samples  grade {grade.max() * 100:4.1f}%  "
          f"radius {radius:5.1f}  reach {reach:5.1f}  nearest pass {gap:5.1f}  land {surface.min():5.1f}..{surface.max():5.1f}")
    if reach > 214 * SCALE:
        raise ValueError(f"{name} leaves the playable square")
    if gap < 2 * width + 14:
        raise ValueError(f"{name} folds onto itself")
    if grade.max() > 0.125:
        raise ValueError(f"{name} is steeper than 12.5%")


def preview(name, points, surface, zones, out):
    from PIL import Image, ImageDraw

    gz, gx = np.gradient(surface, CELL)
    light = np.clip(0.62 - gx * 0.9 - gz * 0.6, 0.15, 1.0)
    tone = np.clip((surface - surface.min()) / max(np.ptp(surface), 1), 0, 1)
    rgb = np.stack([(90 + 120 * tone) * light, (96 + 100 * tone) * light, (80 + 70 * tone) * light], -1)
    if name != "desert":
        rgb[surface < -1.4] = (70, 110, 130)
    image = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8)).resize((966, 966), Image.BICUBIC)
    draw = ImageDraw.Draw(image)
    colours = [(30, 30, 30), (220, 120, 60), (150, 60, 40), (230, 230, 210), (240, 200, 60), (40, 140, 60), (250, 250, 250), (60, 120, 220)]
    half = (surface.shape[0] - 1) * CELL / 2
    q = [((x + half) * 966 / (2 * half), (z + half) * 966 / (2 * half)) for x, z in points]
    for i in range(len(q)):
        draw.line([q[i], q[(i + 1) % len(q)]], fill=colours[zones[i]], width=7)
    draw.ellipse([q[0][0] - 7, q[0][1] - 7, q[0][0] + 7, q[0][1] + 7], fill=(255, 0, 0))
    draw.text((8, 8), name, fill=(255, 255, 255))
    image.save(Path(out) / f"{name}.png")


def main():
    out = Path(os.environ.get("CIRCUIT_OUT", Path(__file__).resolve().parents[3] / "src/shared/maps/circuits"))
    out.mkdir(exist_ok=True)
    only = sys.argv[1].split(",") if len(sys.argv) > 1 and sys.argv[1] != "all" else None
    sheets = sys.argv[2] if len(sys.argv) > 2 else None

    for name, spec in CIRCUITS.items():
        if only and name not in only:
            continue

        spec = scaled(name, spec)
        points, _, spacing = course_points(spec["corners"])
        origin = np.argmin(np.linalg.norm(points - spec["start"], axis=1))
        points = np.roll(points, -origin, axis=0)
        spec["length"] = len(points) * spacing
        blob, surface, distance, heights, zones = make_field(points, spec)
        report(name, points, spacing, heights, surface, distance, spec["width"])

        if sheets:
            preview(name, points, surface, zones, sheets)
            continue

        (out / f"{name}_field.bin").write_bytes(blob)
        (out / f"{name}_course.bin").write_bytes(make_course(points, spacing, spec["width"], zones))


if __name__ == "__main__":
    main()
