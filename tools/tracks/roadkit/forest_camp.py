import math
import struct
from pathlib import Path

import numpy as np

import path

HALF = 288
CELL = 2
TERRAIN_FACET = 4
ROAD_HALF = 7.8
CORNERS = (
    (-177, -137, 60), (34, -153, 110), (160, -112, 75),
    (216, 14, 85), (167, 164, 72), (73, 174, 50),
    (35, 83, 43), (-59, 75, 50), (-168, 140, 50),
    (-222, 61, 55), (-223, -48, 75),
)


def smooth(lo, hi, value):
    t = np.clip((value - lo) / (hi - lo), 0, 1)
    return t * t * (3 - 2 * t)


def escarpment(along, outward, foot, phase, relief):
    # Two overlapping shoulders rise at different rates along the valley wall.
    foot = foot + 11 * np.sin(along / 54 + phase) + 5 * np.cos(along / 23 - phase)
    rise = outward - foot
    spur = np.sin(along / 32 + phase + rise / 76)
    face = rise + 6 * spur
    lower = (11 + 4 * spur) * smooth(-12, 35, face)
    crest = 32 + 9 * np.sin(along / 79 + phase) + 4 * np.sin(along / 27 - phase)
    upper = (crest - lower) * smooth(24, 98, rise)
    # Shallow branching gullies run across the contours and soften at both ends.
    drainage = np.sin(along / 12 + rise / 22 + 1.2 * np.sin(along / 33))
    gully = (1 - smooth(0.05, 0.73, np.abs(drainage))) * smooth(3, 35, rise)
    return relief * (lower + upper - 2.3 * gully)


def valley_height(x, z):
    floor = 4.2 + 1.5 * np.cos(x / 46) * np.sin(z / 38) + 1.7 * np.sin((x + z) / 80)
    north = escarpment(x, -z, 180, 0.3, 1.13)
    south = escarpment(-x, z, 170, 1.7, 0.96)
    east = escarpment(z, x, 196, 0.9, 1.02)
    west = escarpment(-z, -x, 191, -0.4, 1.04)
    # Smooth joins at the corners keep the horizon continuous.
    walls = (north ** 4 + south ** 4 + east ** 4 + west ** 4) ** 0.25
    # A rolling moraine separates the starting straight from the lake.
    spine = -84 + 11 * np.sin((x + 40) / 57) + 4 * np.sin(x / 22)
    flank = (z - spine) / np.where(z < spine, 37, 48)
    saddle = 13 + 6 * np.cos((x + 22) / 55) + 3 * np.sin((x + 67) / 24)
    moraine = saddle * np.exp(-flank ** 2) * smooth(-214, -136, x) * (1 - smooth(97, 188, x))
    woodland = 15 * np.exp(-((x + 138 + 0.25 * z) / 47) ** 2 - ((z - 31) / 98) ** 2)
    woodland += 13 * np.exp(-((x - 130 + 0.32 * z) / 37) ** 2 - ((z - 39) / 103) ** 2)
    lake_radius = np.hypot((x - 8 + 9 * np.sin(z / 22)) / 70, (z - 11 + 7 * np.sin(x / 26)) / 57)
    return floor + walls + moraine + woodland - 10 * (1 - smooth(0.74, 1.26, lake_radius))


def deck_drainage(x, z, distance, road_height):
    # Coordinates around the driven surface extend one grid diagonal into the
    # embankment for triangle interpolation. Keep the original drainage profile there.
    valley = 4.2 + 1.7 * np.cos(x / 46) * np.sin(z / 38) + 1.8 * np.sin((x + z) / 80)
    lake = np.hypot((x - 8 + 9 * np.sin(z / 22)) / 70, (z - 11 + 7 * np.sin(x / 26)) / 57)
    valley -= 9 * (1 - smooth(0.75, 1.22, lake))
    rim = smooth(184, 275, np.hypot(x * 0.92, z * 0.97))
    valley += rim * (7 + 7 * np.sin(x / 41 + z / 43) + 5 * np.cos(z / 28))
    valley += 17 * np.exp(-((x + 127) ** 2 + (z - 32) ** 2) / 3700)
    valley += 9 * np.exp(-((x + 18) ** 2 / 4400 + (z + 90) ** 2 / 920))
    valley += 7 * np.exp(-((x - 113) ** 2 / 2700 + (z + 54) ** 2 / 1800))
    verge = smooth(ROAD_HALF + 3, ROAD_HALF + 26, distance)
    height = road_height * (1 - verge) + valley * verge
    side = smooth(ROAD_HALF + 2.2, ROAD_HALF + 8.5, distance)
    centre = -125 + 3 * np.sin((x + 120) / 44) + 0.008 * np.maximum(x - 13, 0) ** 2
    span = smooth(-208, -173, x) * (1 - smooth(91, 130, x))
    cut = (1 - smooth(6, 11, np.abs(z - centre))) * span * side
    floor = -2.4 + 3.8 * smooth(-161, -120, x) * (1 - smooth(-19, 25, x))
    height -= np.maximum(height - floor, 0) * cut
    west_z = -159.6 - 0.075 * (x + 92.8) + 0.9 * np.sin((x + 110) / 32)
    span = smooth(-174, -149, x) * (1 - smooth(-44, -15, x))
    offset = np.abs(z - west_z) * np.where(z < west_z, 0.75, 1)
    cut = (1 - smooth(5.8, 9, offset)) * span * smooth(ROAD_HALF + 1.8, ROAD_HALF + 3.5, distance)
    bank = smooth(9, 14.4, west_z - z) * (1 - smooth(20, 31, west_z - z))
    height += np.maximum(road_height - 0.25 - height, 0) * bank * span
    return height + (road_height - 1.1 - height) * cut


def road_field(points, elevation):
    axis = np.arange(-HALF, HALF + CELL, CELL)
    x, z = np.meshgrid(axis, axis)
    distance_sq = np.full(x.shape, np.inf)
    road_height = np.zeros(x.shape)

    for i, (a, b) in enumerate(zip(points, np.roll(points, -1, axis=0))):
        delta = b - a
        along = np.clip(((x - a[0]) * delta[0] + (z - a[1]) * delta[1]) / (delta @ delta), 0, 1)
        distance = (x - a[0] - along * delta[0]) ** 2 + (z - a[1] - along * delta[1]) ** 2
        nearer = distance < distance_sq
        distance_sq[nearer] = distance[nearer]
        road_height[nearer] = elevation[i] + along[nearer] * (elevation[(i + 1) % len(points)] - elevation[i])

    distance = np.sqrt(distance_sq)
    valley = valley_height(x, z)
    verge = smooth(ROAD_HALF + 3, ROAD_HALF + 25, distance)
    height = road_height * (1 - verge) + valley * verge

    # The spectator bank backs onto the first wooded slope. A low floodplain
    # bench provides level ground beside the water before the hillside climbs.
    straight_z = -143.4 - 0.075 * (x + 92.8)
    bank_offset = z - straight_z
    bank_span = smooth(-167, -114, x) * (1 - smooth(-6, 45, x))
    shelf = smooth(14, 26, bank_offset) * (1 - smooth(39, 64, bank_offset)) * bank_span
    height -= np.maximum(height - road_height - 1.45, 0) * shelf

    # The inside channel follows the straight then turns through the moraine into the lake.
    river_z = -125 + 2.8 * np.sin((x + 105) / 31) + 0.026 * np.maximum(x - 11, 0) ** 2
    river_span = smooth(-197, -161, x) * (1 - smooth(77, 88, x))
    width = 7.4 + 1.5 * np.sin((x + 95) / 23)
    # Measure width perpendicular to the channel on its turn into the lake.
    bend = np.maximum(x - 11, 0)
    offset = np.abs(z - river_z) / np.sqrt(1 + (0.052 * bend) ** 2)
    cut = (1 - smooth(width - 3, width + 4, offset)) * river_span
    cut *= smooth(ROAD_HALF + 2.2, ROAD_HALF + 6.5, distance)
    raised_water = smooth(-175, -140, x) * (1 - smooth(6, 48, x))
    channel_floor = -3.4 + raised_water * (road_height + 1.65)
    height -= np.maximum(height - channel_floor, 0) * cut
    west_z = -159.6 - 0.075 * (x + 92.8) + 0.9 * np.sin((x + 110) / 32)
    # The bridge holds its original bed and abutment elevations. The waterway
    # opens into a longer sweep on either side of this crossing.
    west_z -= smooth(-73, -25, x) * (2.8 * np.sin((x + 73) / 27) + 2)
    west_span = smooth(-192, -158, x) * (1 - smooth(-16, 24, x))
    west_offset = np.abs(z - west_z) * np.where(z < west_z, 0.75, 1)
    west_channel = (1 - smooth(5.8, 9.0, west_offset)) * west_span
    west_channel *= smooth(ROAD_HALF + 1.8, ROAD_HALF + 3.5, distance)
    river_bed = road_height - 1.1
    # Raise the far bank with the channel so the bridge has dry land at both ends.
    north_bank = smooth(9, 14.4, west_z - z) * (1 - smooth(20, 31, west_z - z))
    height += np.maximum(road_height - 0.25 - height, 0) * north_bank * west_span
    height += (river_bed - height) * west_channel
    deck = deck_drainage(x, z, distance, road_height)
    blend = smooth(ROAD_HALF + math.sqrt(2) * TERRAIN_FACET, ROAD_HALF + 9, distance)
    height = deck + blend * (height - deck)
    edges = distance - ROAD_HALF

    return struct.pack('<4sIff', b'SCN1', len(axis), HALF, CELL) + (
        height.astype('<f4').tobytes() + edges.astype('<f4').tobytes() + struct.pack('<I', 0)
    )


def route_zig(points, spacing):
    start = np.array([-92.0, -143.5])
    origin = np.argmin(np.linalg.norm(points - start, axis=1))
    points = np.roll(points, -origin, axis=0)
    elevation = 6 + 3.5 * np.cos((points[:, 0] + 127) / 100) + 2.1 * np.sin(points[:, 1] / 80)
    samples = [f'    .{{ .x = {x:.4f}, .z = {z:.4f}, .left = half_width, .right = half_width }},' for x, z in points]
    grid = []

    for slot in range(11):
        index = -round((8 + slot // 2 * 7) / spacing)
        tangent = points[index + 1] - points[index - 1]
        tangent /= np.linalg.norm(tangent)
        lateral = np.array([tangent[1], -tangent[0]]) * (-3.4 if slot % 2 == 0 else 3.4)
        x, z = points[index] + lateral
        yaw = math.atan2(*tangent)
        grid.append(f'        .{{ .x = {x:.4f}, .z = {z:.4f}, .yaw = {yaw:.6f} }},')

    code = '\n'.join([
        'const api = @import("api.zig");', '', f'pub const half_width: f32 = {ROAD_HALF};',
        'const samples = [_]api.RouteSample{', *samples, '};', '',
        'pub const route: api.Route = .{', '    .samples = &samples,',
        f'    .spacing = {spacing:.8f},', '    .grid = .{', *grid, '    },', '};', '',
    ])

    return points, elevation, code


def main():
    maps = Path(__file__).resolve().parents[3] / 'src/shared/maps'
    points, _, spacing = path.resample_closed(*path.centreline(CORNERS), 2)
    points, elevation, code = route_zig(points, spacing)
    (maps / 'forest_race_route.zig').write_text(code)
    (maps / 'forest_race_field.bin').write_bytes(road_field(points, elevation))
    print(f'Forest Camp: {len(points) * spacing:.0f} m, {len(points)} samples')


if __name__ == '__main__':
    main()
