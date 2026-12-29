"""Surveyed stone planes in metres, XY horizontal. Z=0 is the bedrock/ground contact."""

from collections import defaultdict
from random import Random
import numpy as np

# Rings trace the buried toe, lower lip, fracture floor, overhanging upper lip, and crown.
# The high end is +X, toward the lee side of the slab.
CORE = [
    [
        (-1.028, 0.012, -0.0373),
        (-0.951, -0.287, -0.009),
        (-0.632, -0.458, -0.026),
        (-0.365, -0.524, -0.029),
        (0.005, -0.523, -0.031),
        (0.384, -0.476, -0.015),
        (0.764, -0.38, -0.024),
        (0.996, -0.204, -0.018),
        (1.012, 0.251, -0.029),
        (0.757, 0.463, -0.011),
        (0.475, 0.555, -0.014),
        (0.092, 0.602, -0.023),
        (-0.481, 0.55, -0.007),
        (-0.833, 0.367, -0.022),
    ],
    [
        (-1.2295, 0.059, 0.118),
        (-1.014, -0.315, 0.095),
        (-0.657, -0.443, 0.071),
        (-0.362, -0.559, 0.136),
        (0.064, -0.531, 0.228),
        (0.41, -0.487, 0.216),
        (0.802, -0.447, 0.326),
        (0.932, -0.187, 0.32),
        (0.928, 0.284, 0.34),
        (0.785, 0.441, 0.354),
        (0.501, 0.52, 0.253),
        (-0.013, 0.587, 0.208),
        (-0.51, 0.581, 0.138),
        (-0.932, 0.383, 0.156),
    ],
    [
        (-1.043, 0.075, 0.168),
        (-0.929, -0.224, 0.123),
        (-0.598, -0.336, 0.098),
        (-0.268, -0.391, 0.157),
        (0.091, -0.411, 0.243),
        (0.42, -0.403, 0.26),
        (0.708, -0.329, 0.351),
        (0.854, -0.148, 0.351),
        (0.859, 0.184, 0.386),
        (0.741, 0.373, 0.374),
        (0.441, 0.45, 0.284),
        (-0.072, 0.413, 0.231),
        (-0.477, 0.419, 0.173),
        (-0.882, 0.296, 0.18),
    ],
    [
        (-1.046, -0.015, 0.181),
        (-0.898, -0.331, 0.154),
        (-0.697, -0.477, 0.139),
        (-0.352, -0.57, 0.213),
        (-0.006, -0.537, 0.266),
        (0.406, -0.557, 0.331),
        (0.798, -0.441, 0.433),
        (1.048, -0.182, 0.443),
        (0.987, 0.224, 0.442),
        (0.809, 0.429, 0.415),
        (0.475, 0.593, 0.352),
        (-0.038, 0.565, 0.264),
        (-0.578, 0.526, 0.245),
        (-0.883, 0.359, 0.211),
    ],
    [
        (-0.956, 0.024, 0.364),
        (-0.826, -0.295, 0.378),
        (-0.61, -0.443, 0.398),
        (-0.344, -0.479, 0.413),
        (0.016, -0.486, 0.427),
        (0.371, -0.428, 0.497),
        (0.775, -0.378, 0.558),
        (0.964, -0.19, 0.566),
        (0.917, 0.243, 0.562),
        (0.766, 0.431, 0.522),
        (0.401, 0.477, 0.482),
        (0.093, 0.491, 0.472),
        (-0.435, 0.433, 0.422),
        (-0.818, 0.361, 0.379),
    ],
]


class Shape:
    def __init__(self):
        self.vertices = []
        self.faces = []
        self.tags = []

    def point(self, p):
        self.vertices.append(tuple(p))
        return len(self.vertices) - 1

    def tri(self, a, b, c, tag):
        self.faces.append((a, b, c))
        self.tags.append(tag)

    def loft(self, rings, tag, peak):
        rows = [[self.point(p) for p in ring] for ring in rings]
        n = len(rows[0])
        for k, (a, b) in enumerate(zip(rows, rows[1:])):
            for i in range(n):
                j = (i + 1) % n
                group = "Joint" if tag == "Core" and k in (1, 2) else tag
                if (i + k) % 2 == 0:
                    self.tri(a[i], a[j], b[j], group)
                    self.tri(a[i], b[j], b[i], group)
                else:
                    self.tri(a[i], a[j], b[i], group)
                    self.tri(a[j], b[j], b[i], group)
        top = self.point(peak)
        for i in range(n):
            self.tri(rows[-1][i], rows[-1][(i + 1) % n], top, tag)


def bedrock():
    rng = Random(3354)
    shape = Shape()
    shape.loft(CORE, "Core", (0.04, 0.025, 0.508))

    def snow(rim, peak, height, width):
        # The first course tucks into the stone, then crystallises into a rounded cornice.
        lower, upper = [], []
        for j, (x, y, z) in enumerate(rim):
            x0, y0, _ = peak
            edge = 0.943 - rng.uniform(0.0, 0.077) * width
            lower.append(
                (x0 + (x - x0) * edge, y0 + (y - y0) * edge, z - height * rng.uniform(0.28, 0.87))
            )
            inset = rng.uniform(0.777, 0.947) if height > 0.06 else rng.uniform(0.51, 0.73)
            upper.append(
                (x0 + (x - x0) * inset, y0 + (y - y0) * inset, z + height * rng.uniform(0.59, 0.93))
            )
        if height > 0.06:
            upper[7] = (0.831, -0.174, 0.65094)
            upper[8] = (0.844, 0.181, 0.641)
        shape.loft([lower, upper], "Snow", peak)

    snow(CORE[-1], (0.09, 0.032, 0.572), 0.079, 1.0)

    def fragment(x, y, rx, ry, h, tag, tilt=0, cap=False, small=False):
        from math import cos, sin, pi

        n = 5 if small else 6
        angles = [pi * 2 * i / n + rng.uniform(-0.19, 0.19) for i in range(n)]
        rings = []
        for fraction, radius in [(0, 0.82), (0.48, 1.0), (0.92, 0.64)]:
            ring = []
            for i, a in enumerate(angles):
                r = radius * rng.uniform(0.8, 1.077)
                u = x + rx * r * cos(a) + h * tilt * fraction
                v = y + ry * r * sin(a)
                w = h * (fraction + rng.uniform(-0.12, 0.078)) if fraction else -0.008
                if tag == "Shoulder" and i == 0 and fraction == 0.48:
                    u = 1.0978
                if tag == "Back" and i == 2 and fraction == 0.48:
                    v = 0.67349
                if tag == "Toe" and i == 4 and fraction == 0.48:
                    v = -0.67661
                ring.append((min(u, 1.0978), max(-0.67661, min(v, 0.67349)), w))
            rings.append(ring)
        if small:
            rings.pop()
        shape.loft(rings, tag, (x + tilt * h, y - 0.008, h))
        if cap:
            snow(rings[-1], (x + tilt * h, y, h + 0.065), 0.057, 0.78)

    fragment(-0.824, -0.463, 0.268, 0.214, 0.165, "Toe", 0.08, True)
    fragment(-0.503, -0.559, 0.201, 0.114, 0.12, "Chip", -0.02, False, True)
    fragment(0.491, -0.504, 0.289, 0.178, 0.271, "Lichen", 0.17)
    fragment(0.78, 0.454, 0.265, 0.213, 0.22, "Back", -0.12, True)
    fragment(0.948, -0.079, 0.173, 0.211, 0.326, "Shoulder", 0.053, False, True)
    return shape


def refine(vertices, faces, uvs, tags, target):
    """Split shared edges in place. Both sides inherit the same mineral field from the base atlas."""
    rng = Random(31024)
    vertices = [np.array(p, dtype=float) for p in vertices]
    faces = list(faces)
    tags = list(tags)
    uv = [np.asarray(q, dtype=float) for q in uvs]
    while len(faces) < target:
        adj = defaultdict(list)
        normals = []
        for f, (i, j, k) in enumerate(faces):
            p, q, r = vertices[i], vertices[j], vertices[k]
            n = np.cross(q - p, r - p)
            normals.append(n / np.linalg.norm(n))
            for a, b in ((i, j), (j, k), (k, i)):
                adj[min(a, b), max(a, b)].append(f)
        picks = []
        for (a, b), links in adj.items():
            if len(links) + len(faces) > target:
                continue
            p, q = vertices[a], vertices[b]
            if p[2] + q[2] < 0.012 or (len(links) == 1 and min(p[2], q[2]) < 0.001):
                continue
            weight = 1.36 if tags[links[0]] in ("Snow", "Joint") else 1
            score = np.linalg.norm(p - q) * weight * rng.uniform(0.82, 1.19)
            picks.append((score, a, b, links))
        _, a, b, links = max(picks)
        p, q = vertices[a], vertices[b]
        t = rng.uniform(0.378, 0.631)
        point = p * (1 - t) + q * t
        n = sum(normals[k] for k in links)
        n /= max(1e-7, np.linalg.norm(n))
        snowy = tags[links[0]] == "Snow"
        scale = min(0.011 if snowy else 0.021, np.linalg.norm(q - p) * 0.108)
        relief = rng.uniform(-0.53, 0.77) if snowy else rng.uniform(-0.75, 1)
        point += n * scale * relief
        point = np.clip(point, [-1.2295, -0.67661, -0.0373], [1.0978, 0.67349, 0.65094])
        mid = len(vertices)
        vertices.append(point)
        for f in links:
            row = faces[f]
            i, j = row.index(a), row.index(b)
            uv_mid = (1 - t) * uv[f][i] + t * uv[f][j]
            if (i + 1) % 3 != j:
                i, j = j, i
            k = 3 - i - j
            faces[f] = (row[i], mid, row[k])
            faces.append((mid, row[j], row[k]))
            tags.append(tags[f])
            uv.append(np.array([uv_mid, uv[f][j], uv[f][k]]))
            uv[f] = np.array([uv[f][i], uv_mid, uv[f][k]])
    return [tuple(p) for p in vertices], faces, uv, tags
