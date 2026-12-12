"""Bake reflected storefront light in world space without runtime lights or a lightmap."""

import math

# Light sources on the exchange, kiosks, tower entrances and transit cabinets.
# Coordinates are game X/Z. Radii give each fixture an independent footprint.
POOLS = [
    (7.1, 7.0, 4.4, 7.0, (1.04, 0.61, 0.23)),
    (-1.0, -7.2, 4.1, 6.2, (0.94, 0.48, 0.20)),
    (-7.4, 15.6, 4.6, 4.9, (0.10, 0.67, 0.94)),
    (5.6, 15.4, 3.9, 5.8, (0.90, 0.30, 0.12)),
    (-17.1, 1.5, 5.0, 5.8, (0.12, 0.66, 0.72)),
    (-17.5, -9.0, 4.3, 5.0, (0.15, 0.47, 0.79)),
    (19.0, 0.6, 4.4, 7.0, (0.72, 0.19, 0.39)),
    (2.0, -18.7, 7.2, 4.8, (0.91, 0.60, 0.32)),
    (-7.4, -13.0, 3.2, 5.6, (0.10, 0.49, 0.82)),
    (9.2, -11.0, 2.9, 5.3, (0.69, 0.16, 0.35)),
    (-16.0, 15.8, 4.2, 4.1, (0.85, 0.52, 0.25)),
    (20.4, -15.8, 4.8, 5.2, (0.14, 0.47, 0.65)),
    (-29, -16, 3.4, 7.0, (0.84, 0.51, 0.28)),
    (26, 21, 5.3, 4.5, (0.13, 0.46, 0.60)),
]


def lighting(x, z):
    # A strip of open sky lights the central route. The underside of each gallery is darker.
    open_lane = math.exp(-(((x + 2 + 0.16 * z) / 8.6) ** 2))
    overpass = math.exp(-((z / 2.6) ** 2)) * math.exp(-((x / 11.7) ** 6))
    galleries = math.exp(-(((abs(x) - 12) / 2.6) ** 2)) * math.exp(-((z / 13) ** 6))
    shade = 0.125 + 0.11 * open_lane - 0.047 * max(overpass, galleries)
    color = [shade * 0.86, shade, shade * 1.11]
    for cx, cz, rx, rz, tint in POOLS:
        k = math.exp(-(((x - cx) / rx) ** 2) - ((z - cz) / rz) ** 2)
        for channel in range(3):
            color[channel] += k * tint[channel]
    return tuple(min(1.0, v) for v in color) + (1.0,)


def build(Part):
    p = Part()
    colors = []
    for tile_x in range(7):
        for tile_z in range(7):
            turn = (tile_x + 2 * tile_z) % 4
            for col in range(6):
                for row in range(6):
                    x = (tile_x - 3) * 12 - 6 + col * 2
                    z = (tile_z - 3) * 12 - 6 + row * 2
                    corners = [(x, z), (x + 2, z), (x + 2, z + 2), (x, z + 2)]
                    # Blender Y points opposite game Z. Preserve upward winding and tile scale.
                    corners.reverse()
                    p.quad([(xx, -zz, 0) for xx, zz in corners], (0, 0, 512, 512))
                    for j, (xx, zz) in enumerate(corners):
                        u = (xx - (tile_x - 3) * 12 + 6) / 12
                        v = (zz - (tile_z - 3) * 12 + 6) / 12
                        for _ in range(turn):
                            u, v = 1 - v, u
                        p.uv[-4 + j] = (u, 1 - v)
                        colors.append(lighting(xx, zz))
    p.export("market_floor", "paving", colors)
