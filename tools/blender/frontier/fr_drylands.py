"""Author the dryland plant LODs after the Frontier kit exporters.

Run python3 tools/blender/frontier/fr_drylands.py STAGED_ASSET_ROOT.
Start from a fully populated Frontier export, including the embedded Othonna
photographs in frontier_ph and frontier_sections, and the final town atlas.
Use the usual MESHOPT_LIB. Regenerate external ETC and vertex AO after export.
The layout, LOD switch files, materials and mobile cutout path are unchanged.
"""

from io import BytesIO
from math import cos, sin, pi
from pathlib import Path
import os
import sys

import numpy as np

from fr_glb import write_glb
from fr_brush import bleed

UP = np.array((0., 0., 1.))
GOLD = 2.399963
TOOLS = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(TOOLS / "meshlod"))
sys.path.insert(0, str(TOOLS / "foliage"))
os.environ.setdefault("MESHOPT_LIB", os.path.expanduser("~/.cache/battle/libmeshopt.so"))


def axes(values):
    return np.array(values)[:, [0, 2, 1]] * (1, 1, -1)


def unit(n):
    return n / max(np.linalg.norm(n), 1e-8)


def radial(a):
    return np.array((cos(a), sin(a), 0.))


def path_for(folder, name, lod):
    folder.mkdir(exist_ok=True, parents=True)
    return folder / (name + (f".lod{lod}" if lod else "") + ".glb")


class Plant:
    def __init__(self):
        self.pos, self.nrm, self.col, self.uv, self.idx = [], [], [], [], []

    def vertex(self, p, n, c, uv=(0, 0)):
        self.pos.append(p)
        self.nrm.append(unit(n))
        self.col.append(c)
        self.uv.append(uv)
        return len(self.pos) - 1

    def connect(self, a, b, c, d):
        self.idx.extend((a, b, c, a, c, d))

    def save(self, path, textured=True):
        if textured:
            write_glb(path, self.pos, self.nrm, self.col, self.uv, self.idx)
        else:
            # The opaque scan kit has only positions, normals and vertex colours.
            import meshlod

            col = np.column_stack([self.col, np.ones(len(self.col))])
            mat = {"name": "sandstone", "pbrMetallicRoughness": {"metallicFactor": 0, "roughnessFactor": 1}}
            meshlod.write_glb(path, axes(self.pos), axes(self.nrm), col, np.array(self.idx), mat)
        print(path.name, len(self.pos), "vertices", len(self.idx) // 3, "triangles")

    def limb(self, points, radii, sides, colour, phase=0.0):
        """Transport the cross section along the bent limb, preserving bark grain."""
        points = np.asarray(points)
        u = radial(phase)
        start = len(self.pos)
        for i, p in enumerate(points):
            tangent = unit(points[min(i + 1, len(points) - 1)] - points[max(i - 1, 0)])
            v = unit(np.cross(tangent, u))
            u = np.cross(v, tangent)
            for k in range(sides):
                angle = 2 * pi * k / sides
                n = u * cos(angle) + v * sin(angle)
                ridge = sin(3 * angle + phase + i * 0.28)
                tone = (0.82 + 0.16 * min(1, p[2] * 3) + 0.12 * ridge)
                uv = (0.016 + 0.216 * i / (len(points) - 1), 0.092 + 0.067 * cos(angle))
                self.vertex(p + n * radii[i] * (1 + 0.08 * ridge), n + tangent * 0.09,
                            np.array(colour) * tone, uv)
            if i:
                for k in range(sides):
                    a = start + (i - 1) * sides + k
                    b = a + (1 if k < sides - 1 else 1 - sides)
                    self.connect(a, b, b + sides, a + sides)

    def spear(self, root, mid, tip, side, colour, back=False):
        """A tapered, creased leaf with a lighter tip. Back faces on opaque plants only."""
        ramp = np.array(colour)
        normal = unit(np.cross(mid - root, side))
        if normal[2] < 0:
            normal = -normal
            side = -side
        # Neutral padded chart on the town sheet. Other kits use vertex colour.
        i = self.vertex(root, normal, ramp * 0.63, (0.874, 0.940))
        self.vertex(mid - side, normal - unit(side) * 0.36, ramp * 0.93, (0.868, 0.931))
        self.vertex(tip, normal + UP * 0.38, ramp * 1.11, (0.875, 0.918))
        self.vertex(mid + side, normal + unit(side) * 0.36, ramp, (0.882, 0.931))
        self.connect(i, i + 1, i + 2, i + 3)
        if back:
            self.connect(i + 3, i + 2, i + 1, i)


def creosote_atlas():
    from PIL import Image, ImageDraw

    rng = np.random.default_rng(389)
    page = Image.new("RGBA", (1024, 1024))
    for i in range(4):
        x = (i % 2) * 512
        y = (i // 2) * 512
        tile = Image.new("RGBA", (512, 512))
        draw = ImageDraw.Draw(tile)
        # Paint leaflets along the ends of branching shoots. The gaps at
        # their bases are part of the cutout silhouette.
        root = np.array([256, 490])
        for k in range(18):
            heading = rng.uniform(-1.2, 1.2) + (0.09 if i % 2 else -0.06)
            length = rng.uniform(233, 447) * (1 - 0.33 * abs(heading))
            direction = np.array([sin(heading), -cos(heading)])
            tip = root + length * direction
            bend = root + length * 0.46 * direction + [rng.uniform(-29, 29), 0]
            draw.line([tuple(root), tuple(bend), tuple(tip)], (85, 75, 56, 255),
                      width=int(rng.uniform(5, 9)))
            for j in range(9):
                origin = bend + (tip - bend) * (0.035 + 0.114 * j)
                side = (-1) ** (j + k)
                angle = heading + side * rng.uniform(0.46, 1.23)
                out = np.array([sin(angle), -cos(angle)])
                twig = origin + out * rng.uniform(28, 62) * (1 - 0.07 * j)
                draw.line([tuple(origin), tuple(twig)], (107, 98, 71, 255), width=3)
                for t in (0.21, 0.35, 0.49, 0.63, 0.78, 0.92):
                    center = origin + t * (twig - origin)
                    azimuth = angle + rng.uniform(-1.15, 1.15)
                    axis = np.array([cos(azimuth), sin(azimuth)]) * rng.uniform(8, 17)
                    cross = np.array([-axis[1], axis[0]]) * rng.uniform(0.24, 0.43)
                    shade = rng.uniform(0.62, 1.06) * (0.81 + (1 - center[1] / 512) * 0.28)
                    pigment = np.array((156 + 6 * i, 166 + 3 * i, 124 + 5 * i)) * shade
                    points = (center - axis, center - axis * 0.35 + cross,
                              center + axis, center + axis * 0.35 - cross)
                    draw.polygon([tuple(p) for p in points], tuple(int(v) for v in pigment) + (255,))
        page.alpha_composite(tile, (x, y))
    # Sample the woody fork itself for stems. A separate gutter swatch
    # bleeds into the first upper spray and makes floating brown chips.
    draw = ImageDraw.Draw(page)
    draw.polygon([(237, 442), (274, 442), (263, 495), (249, 495)], fill=(117, 91, 63, 255))
    pixels = np.array(page.resize((256, 256), Image.Resampling.LANCZOS))
    pixels[pixels[:, :, 3] < 12] = 0
    atlas = Image.fromarray(bleed(pixels))
    data = BytesIO()
    atlas.save(data, "PNG", optimize=True)
    return data.getvalue()


def brush(output, textures):
    textures.mkdir(exist_ok=True, parents=True)
    (textures / "frontier_bend_brush.png").write_bytes(creosote_atlas())
    # Keep the six dominant stem directions in all LODs. Fold the textured
    # shoots down their midrib to keep a narrow silhouette from the side.
    for level, count in enumerate((16, 11, 6)):
        m = Plant()
        rng = np.random.default_rng(737)
        for i in range(count):
            a = i * GOLD + rng.uniform(-0.19, 0.19)
            axis, side = radial(a), radial(a + pi / 2)
            spread = (0.72, 0.35, 0.82, 0.66, 0.53, 0.9)[i % 6]
            spread *= rng.uniform(0.78, 1.04)
            h = 0.688 - 0.19 * spread + rng.uniform(-0.17, 0.057)
            root = axis * 0.066 - UP * 0.022
            elbow = axis * (0.275 * spread) + UP * (h * (0.22 + 0.093 * sin(3.2 * i + 2.1))) + side * rng.uniform(-0.057, 0.057)
            tip = axis * (spread * 0.87) + UP * h + side * rng.uniform(-0.085, 0.085)
            n = unit(axis * 0.43 + UP * 0.97)
            shade = np.array((0.99, 1.0, 0.93)) * rng.uniform(0.94, 1.07)
            # Root swatch is part of the central fork in the first tile.
            for point, width, tone in ((root, 0.018, 0.68), (elbow + (tip - elbow) * 0.09, 0.009, 0.95)):
                for sign in (-1, 1):
                    m.vertex(point + side * sign * width, axis + UP * 0.34, shade * tone, (0.25, 0.457))
            k = len(m.pos) - 4
            m.connect(k, k + 1, k + 3, k + 2)

            def spray(base, end, right, depth, cell, fold):
                ox, oy = (cell % 2) * 0.5, (cell // 2) * 0.5
                for s in ((-1, 0, 1) if fold else (-1, 1)):
                    u = ox + 0.25 + 0.237 * s
                    off = depth * (1 - abs(s))
                    m.vertex(base + right * s * 0.49 + off * 0.16,
                             n, shade * 0.80, (u, oy + 0.483))
                    m.vertex(end + right * s + off, n + side * (0.31 * s),
                             shade, (u, oy + 0.014))
                    if s != -1:
                        k = len(m.pos) - 4
                        m.connect(k, k + 2, k + 3, k + 1)

            width = (0.246, 0.286, 0.302)[level]
            tilt = (0.33 if i % 2 else -0.41)
            spray(elbow, tip, (side + axis * tilt + UP * (tilt * 0.34)) * width,
                  axis * 0.077 - UP * 0.038, i % 4, level < 2)
            if level == 0:
                twig = elbow * 0.87 + root * 0.13
                out = twig + (tip - elbow) * 0.64 + (side * tilt + UP * 0.14) * 0.39
                spray(twig, out, (axis - side * tilt) * 0.153, axis * 0, (i + 1) % 4, False)
        m.pos = [p * (1.055, 0.883, 1.0) for p in m.pos]
        m.save(path_for(output, "bend_brush", level))


def grass(output, bend=True):
    # Share a branch skeleton across each LOD chain. Offset the dry outer
    # blades away from the central seed-stalks under their own weight.
    for level, count in enumerate((46, 24, 10) if bend else (35, 14, 5)):
        m = Plant()
        rng = np.random.default_rng(713 if bend else 297)
        for i in range(count):
            a = i * GOLD + rng.uniform(-0.28, 0.28)
            axis, side = radial(a), radial(a + pi * 0.5)
            reach = rng.uniform(0.26, 1.0)
            height = (0.405 if bend else 0.425) * (1 - 0.38 * reach) * rng.uniform(0.67, 1.03)
            root = axis * (0.068 if bend else 0.026) * reach - UP * 0.014
            radius = 0.25 if bend else 0.072
            out = axis * radius * reach + side * 0.019
            tip = out + UP * height
            elbow = root + (tip - root) * 0.47 + UP * (height * 0.26 * reach)
            if i % 7 == 0:
                tip = out * 0.54 + UP * (0.405 - 0.024 * (i % 3))
            colour = np.array((0.66, 0.54, 0.33)) * rng.uniform(0.72, 1.09)
            width = (0.0097 if bend else 0.0032) * (1 + level * (0.01 if bend else 0.27))
            # One continuous blade, a bend in the middle, no pinched joints.
            k = len(m.pos)
            for p, s, t in ((root, 0.51, 0.46), (elbow, 1, 0.86)):
                for sign in (-1, 1):
                    m.vertex(p + sign * side * width * s, axis * 0.58 + UP, colour * t)
            m.vertex(tip, axis * 0.85 + UP, colour * 1.10)
            m.connect(k, k + 1, k + 3, k + 2)
            m.idx.extend((k + 2, k + 3, k + 4))
            if not bend:
                m.connect(k + 2, k + 3, k + 1, k)
                m.idx.extend((k + 4, k + 3, k + 2))
        m.save(path_for(output, "bend_grass" if bend else "dry_grass", level), bend)


def sage(output, town):
    # Sage and thorn scrub share a woody base but differ in habit and hue.
    for level, (stems, leaves, sides) in enumerate(((8, 4, 3),) if town else ((12, 8, 4), (7, 3, 3), (4, 2, 3))):
        m = Plant()
        rng = np.random.default_rng(614 if town else 264)
        for i in range(stems):
            a = i * GOLD + rng.uniform(-0.18, 0.18)
            out = radial(a)
            r = (0.388 if town else 0.25) * rng.uniform(0.43, 1.04)
            h = (0.475 if town else 0.473) - 0.29 * r + rng.uniform(-0.08, 0.014)
            root = out * 0.019 - UP * (0.015 if town else 0.042)
            tip = out * r + UP * h
            bend = (root + tip) * 0.45 + radial(a - 0.94) * 0.042 - UP * (i % 3) * 0.012
            wood = (0.94, 0.86, 0.78) if town else (0.40, 0.30, 0.20)
            if level == 2:
                m.limb([root, tip], [0.022, 0.008], sides, wood, a)
                bend = (root + tip) * 0.5
            else:
                m.limb([root, bend, tip], [0.020, 0.012, 0.005], sides, wood, a)
            for j in range(leaves):
                f = ((j * 5) % leaves + 0.67) / leaves
                stem = bend + f * (tip - bend)
                theta = a + (-1 if j % 2 else 1) * (0.48 + 0.36 * (j % 4))
                reach = (0.121 if town else 0.072) * (1 - 0.28 * f) * (1 + level * 0.09)
                end = stem + radial(theta) * reach + UP * (0.035 + 0.033 * f)
                tilt = radial(theta + pi / 2) * (0.034 if town else 0.016) * (1 + level * 0.27)
                mid = (stem + end) / 2 + UP * 0.021
                c = np.array((0.65, 0.68, 0.49) if town else (0.50, 0.51, 0.32))
                if i % 4 == 2:
                    c *= (1.05, 0.94, 0.84)
                m.spear(stem, mid, end, tilt, c * (0.82 + 0.18 * f), True)
        m.pos = [p * ((1.0, 0.803, 1.075) if town else (1, 1.18, 1.04)) for p in m.pos]
        m.save(path_for(output, "sage" if town else "scrub", level), town)


def quiver(output):
    # Hand-retain the trunk at both distances. The scan simplifier previously
    # spent the entire far mesh on disconnected leaf fragments at crown height.
    for level in range(2):
        m = Plant()
        wood = (0.59, 0.46, 0.30)
        m.limb([(0, 0, -0.012), (0.014, 0, 0.15), (-0.03, 0.03, 0.83),
                (-0.009, -0.01, 1.39), (0.03, 0.023, 1.86), (0.016, 0, 2.12)],
               [0.19, 0.153, 0.137, 0.121, 0.098, 0.073], (10, 6)[level], wood)
        shoots = ((0.24, 0.388, 2.43), (2.31, 0.36, 2.51), (4.43, 0.317, 2.34),
                  (3.43, 0.424, 2.39), (1.2, 0.273, 2.66), (5.57, 0.242, 2.73))
        for i, (azimuth, spread, height) in enumerate(shoots):
            base = np.array((0.018, 0, 1.87 + 0.05 * i))
            out = radial(azimuth)
            second = base + out * (0.43 * spread) + UP * 0.177
            end = out * spread + UP * height
            elbow = end - UP * 0.139 - radial(azimuth + 1.12) * 0.038
            m.limb([base, second, elbow, end], [0.073, 0.054, 0.034, 0.024],
                   (6, 4)[level], wood, azimuth)
            for j in range((29, 13)[level]):
                a = azimuth * 2 + GOLD * j
                along = radial(a)
                reach = 0.95 - 0.167 * (j % 6)
                root = end - UP * (reach * 0.040)
                tip = end + along * (0.208 * reach) + UP * (0.254 - 0.342 * reach ** 2)
                mid = (root + tip) / 2 + UP * (0.068 * reach)
                colour = np.array((0.55, 0.54, 0.29)) * (0.82 + 0.13 * sin(i + j * 1.47))
                if reach > 0.88:
                    colour *= (1.04, 0.85, 0.72)
                m.spear(root, mid, tip, radial(a + pi / 2) * (0.029, 0.043)[level], colour, True)
        m.save(path_for(output, "quiver_tree", level), False)


def snag(output):
    # Dead cottonwood at the pool. The old stripped trunk and asymmetric
    # scaffold guide both levels, with fine weather-broken tips on near limbs.
    trunk = [(0, 0, -0.065), (0.07, -0.03, 0.45), (-0.13, 0.06, 1.62),
             (0.08, -0.04, 2.7), (-0.06, 0, 3.39)]
    limbs = [
        (trunk[4], (-0.8, 0.18, 4.28), (-1.68, 0.31, 4.9), (-2.34, 0.18, 6.07), (-2.76, 0.31, 6.68)),
        (trunk[4], (0.53, -0.19, 4.6), (0.44, -0.46, 5.83), (1.07, -0.75, 7.06), (0.91, -0.84, 8.32)),
        (trunk[3], (0.91, 0.54, 3.37), (1.96, 0.93, 3.83), (2.78, 1.22, 4.88)),
        (trunk[4], (-0.25, -0.44, 4.72), (-0.91, -1.02, 5.47), (-1.00, -1.34, 6.61)),
    ]
    twigs = [
        (limbs[0][2], (-2.78, 0.56, 5.04), (-3.43, 0.76, 5.95)),
        (limbs[1][2], (1.64, -0.31, 6.13), (2.32, -0.65, 7.16)),
        (limbs[2][2], (3.14, 0.86, 4.09), (3.77, 0.98, 4.73)),
        (limbs[1][2], (0.04, 0.16, 6.85), (0.17, 0.44, 7.73)),
        (limbs[0][3], (-1.71, 0.06, 6.81), (-1.79, -0.2, 7.36)),
        (limbs[1][3], (1.67, -1.04, 7.34), (2.01, -1.13, 7.98)),
        (limbs[2][1], (0.96, 0.82, 4.01), (1.32, 0.85, 4.55)),
        (limbs[3][2], (-1.78, -1.16, 5.81), (-2.23, -0.93, 6.34)),
        (limbs[0][1], (-1.24, 0.69, 5.13), (-1.41, 0.92, 5.83)),
        (limbs[2][3], (2.8, 1.18, 5.39), (3.2, 1.09, 6.22)),
        (limbs[1][1], (1.18, -0.58, 5.02), (1.82, -0.46, 5.11)),
    ]
    for level in range(2):
        m = Plant()
        wood = (0.97, 0.96, 0.92)
        m.limb(trunk, [0.58, 0.43, 0.33, 0.30, 0.25], (9, 6)[level], wood)
        for i, branch in enumerate(limbs):
            m.limb(branch, np.linspace(0.24 - 0.025 * i, 0.025, len(branch)),
                   (6, 4)[level], wood, 0.41 * i)
        for i, branch in enumerate(twigs):
            m.limb(branch, [0.083, 0.049, 0.012], 3, wood, 0.38 * i)
            if not level and i < 9:
                tip = np.array(branch[1]) + radial(i * GOLD) * (0.26 + 0.16 * sin(i)) + UP * 0.43
                tip[1] = np.clip(tip[1], -1.38, 1.28)
                m.limb([branch[1], tip], [0.042, 0.008], 3, wood, i)
        for i in range(4):
            out = radial(1.57 * i + 0.30)
            m.limb([trunk[1], out * 0.57 + UP * 0.11, out * 0.98 - UP * 0.06],
                   [0.18, 0.13, 0.038], (4, 3)[level], wood, i)
        m.save(path_for(output, "deadtree", level))


def othonna(folder, dense):
    """Keep the CC0 Othonna photo, supporting every leaf with an actual twig."""
    from gltf import write_glb as atlas_glb
    import meshlod

    name = "dense_othonna" if dense else "othonna"
    height = 1.405 if dense else 1.082
    for level, (n, forks, leaves) in enumerate(
            ((9, 3, 8), (7, 1, 7), (4, 1, 4)) if dense else ((10, 3, 8), (8, 2, 6), (6, 1, 7))):
        path = path_for(folder, name, level)
        doc, blob = meshlod.read_glb(path)
        m = Plant()
        wood = (1.0, 0.91, 0.78)

        def twig(points, widths):
            begin = len(m.pos)
            m.limb(points, np.array(widths) * (0.53 if level == 2 else 0.77), 3, wood)
            for k in range(begin, len(m.pos)):
                # Opaque bark patch, separated from the cutout leaf margin.
                m.uv[k] = (0.15 + (k % 3) * 0.048, 0.83 - (k - begin) // 3 * 0.145)

        base = UP * -0.019
        fork = UP * (height * 0.23) + radial(2.9) * 0.038
        twig([base, fork], [0.013, 0.008])
        for i in range(n):
            a = GOLD * i + (0.37 if dense else -0.34)
            axis, right = radial(a), radial(a + pi / 2)
            tall = (0.93, 0.66, 0.48, 0.78, 0.58, 0.70, 0.47, 0.86, 0.63, 0.54)[i]
            end = axis * ((1.08 - tall) * (0.52 if dense else 0.37)) + UP * (tall * height)
            elbow = fork * 0.50 + end * 0.50 + right * 0.061
            if not level:
                twig([fork, elbow, end], [0.006, 0.004, 0.0018])
            else:
                twig([fork, end], [0.007, 0.0025])
                elbow = (fork + end) / 2
            for j in range(forks):
                root = elbow if j == 0 else elbow + (end - elbow) * (0.33 * (j - 1))
                tip = end
                if j:
                    tip = root + UP * (0.124 * height) + radial(a + j * 2.05) * 0.108
                    twig([root, tip], [0.0035, 0.0012])
                for k in range(leaves):
                    t = (k + 1) / leaves
                    b = root + (tip - root) * t
                    angle = a + k * GOLD + j * 1.21
                    shoot = radial(angle) * 0.037 + UP * (0.022 + 0.019 * t)
                    span = (1.0 if dense else 1.17) * (1.0 + 0.22 * level)
                    direction = radial(angle + pi / 2) * (0.0059 * span)
                    centre = b + shoot * 0.53 * span
                    c = np.array((1.03, 0.95, 0.81)) * (0.84 + 0.14 * t)
                    normal = radial(angle) * 0.48 + UP
                    start = m.vertex(b, normal, c * 0.69, (0.333, 0.039))
                    m.vertex(centre - direction, normal, c, (0.433, 0.014))
                    m.vertex(b + shoot * span, normal, c * 1.08, (0.553, 0.038))
                    m.vertex(centre + direction, normal, c, (0.434, 0.066))
                    m.connect(start, start + 1, start + 2, start + 3)

        extent = np.array((1.42, 1.25, 1.03) if dense else (1.38, 0.975, 1.02))
        xyz = axes(np.array(m.pos) * extent)
        normals = axes(np.array(m.nrm) / extent)
        normals /= np.linalg.norm(normals, axis=1, keepdims=True)
        model = dict(pos=xyz, nrm=normals, uv=np.array(m.uv),
                     col=np.column_stack([m.col, np.ones(len(m.col))]),
                     idx=np.array(m.idx).reshape(-1, 3), material=0)
        images = []
        for image in doc.get("images", []):
            view = doc["bufferViews"][image["bufferView"]]
            offset = view.get("byteOffset", 0)
            images.append(blob[offset:offset + view["byteLength"]])
        atlas_glb(path, [model], doc["materials"], images)
        print(path.name, len(m.pos), "vertices", len(m.idx) // 3, "triangles")


def main(root):
    bend, ph, town = (root / "props" / kit for kit in ("frontier_bend", "frontier_ph", "frontier"))
    brush(bend, root / "textures")
    grass(bend)
    grass(ph, False)
    sage(ph, False)
    sage(town, True)
    quiver(ph)
    snag(town)
    othonna(ph, False)
    othonna(root / "props/frontier_sections", True)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
