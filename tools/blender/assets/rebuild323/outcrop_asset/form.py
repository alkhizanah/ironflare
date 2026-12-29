"""Surveyed stone planes in metres, XY horizontal. Z=0 is the bedrock/ground contact."""

from collections import defaultdict
from random import Random
import numpy as np

# The fourth and sixth stations are the two lips. The inset fifth track describes
# the root of the fracture. The root moves back into the granite at each bench.
CORE = [
    [
        (-0.74, -0.27, 0),
        (-0.41, -0.57, 0),
        (0.07, -0.615, 0),
        (0.35, -0.57, 0),
        (0.45, -0.51, 0),
        (0.55, -0.56, 0),
        (0.87, -0.5, 0),
        (1.075, -0.34, 0),
        (1.167, 0.203, 0),
        (0.91, 0.674, 0),
        (0.323, 0.854, 0),
        (-0.236, 0.813, 0),
        (-0.749, 0.452, 0),
    ],
    [
        (-0.788, -0.16, 0.52),
        (-0.496, -0.486, 0.465),
        (0.02, -0.573, 0.636),
        (0.225, -0.597, 0.527),
        (0.462, -0.185, 0.571),
        (0.494, -0.429, 0.599),
        (0.74, -0.56, 0.49),
        (1.161, -0.37, 0.579),
        (1.164, 0.352, 0.54),
        (0.911, 0.59, 0.69),
        (0.57, 0.815, 0.516),
        (-0.31, 0.742, 0.67),
        (-0.724, 0.391, 0.421),
    ],
    [
        (-0.589, -0.203, 1.17),
        (-0.452, -0.298, 1.264),
        (0.061, -0.499, 0.935),
        (0.555, -0.554, 1.135),
        (0.651, -0.034, 1.165),
        (0.689, -0.305, 1.207),
        (0.788, -0.395, 1.042),
        (0.993, -0.244, 1.263),
        (1.001, 0.147, 1.26),
        (0.768, 0.679, 1.271),
        (0.243, 0.811, 1.426),
        (-0.254, 0.624, 1.183),
        (-0.612, 0.337, 1.312),
    ],
    [
        (-0.333, -0.093, 1.685),
        (-0.135, -0.182, 1.742),
        (0.215, -0.441, 1.489),
        (0.472, -0.347, 1.626),
        (0.581, 0.071, 1.662),
        (0.582, -0.147, 1.537),
        (0.692, -0.241, 1.637),
        (0.795, -0.107, 1.585),
        (0.836, 0.237, 1.552),
        (0.584, 0.491, 1.719),
        (0.202, 0.61, 1.759),
        (-0.104, 0.511, 1.68),
        (-0.378, 0.281, 1.632),
    ],
    [
        (-0.09, 0.016, 1.944),
        (-0.018, -0.04, 1.952),
        (0.219, -0.138, 2.002),
        (0.527, -0.156, 1.945),
        (0.537, 0.197, 1.747),
        (0.648, -0.019, 1.858),
        (0.687, -0.012, 1.825),
        (0.72, 0.097, 1.824),
        (0.701, 0.294, 1.794),
        (0.539, 0.417, 1.917),
        (0.315, 0.432, 1.998),
        (0.054, 0.455, 1.973),
        (-0.124, 0.319, 1.921),
    ],
]
BUTTRESS = [
    [
        (-1.28, -0.605, 0),
        (-0.89, -0.741, 0),
        (-0.538, -0.63, 0),
        (-0.389, -0.302, 0),
        (-0.494, 0.112, 0),
        (-0.88, 0.235, 0),
        (-1.191, 0.12, 0),
        (-1.331, -0.235, 0),
    ],
    [
        (-1.38, -0.581, 0.437),
        (-1.049, -0.777, 0.551),
        (-0.48, -0.67, 0.596),
        (-0.351, -0.246, 0.562),
        (-0.495, 0.191, 0.477),
        (-0.806, 0.327, 0.368),
        (-1.277, 0.17, 0.591),
        (-1.46652, -0.18, 0.658),
    ],
    [
        (-1.344, -0.564, 1.08),
        (-1.097, -0.71, 1.101),
        (-0.622, -0.595, 1.208),
        (-0.454, -0.297, 1.016),
        (-0.626, 0.194, 1.192),
        (-0.978, 0.237, 1.119),
        (-1.368, 0.043, 1.001),
        (-1.439, -0.19, 0.941),
    ],
    [
        (-1.19, -0.352, 1.324),
        (-1.07, -0.52, 1.216),
        (-0.794, -0.407, 1.311),
        (-0.625, -0.191, 1.274),
        (-0.749, 0.084, 1.327),
        (-1.017, 0.125, 1.36),
        (-1.216, 0.036, 1.329),
        (-1.273, -0.23, 1.253),
    ],
]
SHELF = [
    [
        (0.075, -0.865, 0),
        (0.526, -0.959, 0),
        (0.953, -1.017, 0),
        (1.268, -0.84, 0),
        (1.334, -0.427, 0),
        (1.201, -0.122, 0),
        (0.528, -0.161, 0),
        (0.11, -0.355, 0),
    ],
    [
        (0.104, -0.806, 0.202),
        (0.369, -0.93, 0.323),
        (1.111, -1.04223, 0.312),
        (1.298, -0.902, 0.39),
        (1.41032, -0.507, 0.427),
        (1.183, -0.16, 0.364),
        (0.61, -0.101, 0.418),
        (0.197, -0.329, 0.278),
    ],
    [
        (0.191, -0.76, 0.359),
        (0.491, -0.912, 0.393),
        (1.001, -0.978, 0.494),
        (1.342, -0.763, 0.488),
        (1.306, -0.427, 0.561),
        (1.126, -0.215, 0.483),
        (0.643, -0.196, 0.521),
        (0.319, -0.423, 0.373),
    ],
]
FOOT = [
    [
        (-0.849, 0.617, 0),
        (-0.371, 0.418, 0),
        (0.012, 0.578, 0),
        (0.077, 0.9, 0),
        (-0.312, 1.088, 0),
        (-0.733, 1.038, 0),
    ],
    [
        (-0.877, 0.804, 0.205),
        (-0.619, 0.467, 0.231),
        (0.034, 0.69, 0.251),
        (0.096, 0.925, 0.144),
        (-0.362, 1.10269, 0.23),
        (-0.77, 0.996, 0.237),
    ],
    [
        (-0.694, 0.767, 0.33),
        (-0.452, 0.614, 0.373),
        (-0.21, 0.701, 0.458),
        (-0.148, 0.838, 0.325),
        (-0.388, 0.951, 0.373),
        (-0.749, 0.94, 0.309),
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
                group = "Joint" if tag == "Core" and i in (3, 4) else tag
                if (i + k) % 2 == 0:
                    self.tri(a[i], a[j], b[j], group)
                    self.tri(a[i], b[j], b[i], group)
                else:
                    self.tri(a[i], a[j], b[i], group)
                    self.tri(a[j], b[j], b[i], group)
        fans = (
            [(peak, list(range(n)))]
            if tag != "Core"
            else [(peak, [0, 1, 2, 3, 4, 10, 11, 12]), ((0.613, 0.238, 1.918), [4, 5, 6, 7, 8, 9, 10])]
        )
        for top, order in fans:
            vertex = self.point(top)
            for i, j in zip(order, order[1:] + order[:1]):
                self.tri(rows[-1][i], rows[-1][j], vertex, tag)

    def drift(self, edge, peak):
        q = [self.point(p) for p in edge]
        top = self.point(peak)
        for i, j in zip(q, q[1:] + q[:1]):
            self.tri(i, j, top, "Snow")

    def shelf_drift(self):
        # Cross sections run from the broken front lip, through the lee, into the steep core.
        lanes = [
            [
                (-1.06, -0.821, 0),
                (-0.923, -0.794, 0),
                (-0.792, -0.748, 0),
                (-0.729, -0.535, 0),
                (-0.641, -0.434, 0),
            ],
            [
                (-0.347, -0.938, 0),
                (-0.352, -0.88, 0.042),
                (-0.318, -0.768, 0.132),
                (-0.359, -0.593, 0.208),
                (-0.388, -0.329, 0.014),
            ],
            [
                (-0.067, -1.011, 0),
                (-0.027, -0.883, 0.075),
                (-0.038, -0.718, 0.221),
                (0.014, -0.628, 0.296),
                (0.012, -0.346, 0.178),
            ],
            [
                (0.047, -0.93, 0),
                (0.065, -0.85, 0.065),
                (0.123, -0.80, 0.275),
                (0.243, -0.596, 0.452),
                (0.32, -0.395, 0.369),
            ],
            [
                (0.229, -0.675, 0.046),
                (0.303, -0.722, 0.283),
                (0.437, -0.81, 0.491),
                (0.587, -0.567, 0.628),
                (0.556, -0.156, 0.627),
            ],
            [
                (0.731, -0.897, 0.37),
                (0.786, -0.884, 0.46),
                (0.793, -0.751, 0.577),
                (0.821, -0.542, 0.741),
                (0.834, -0.298, 0.699),
            ],
            [
                (1.063, -0.902, 0.41),
                (1.089, -0.85, 0.566),
                (1.059, -0.732, 0.621),
                (1.04, -0.566, 0.691),
                (1.007, -0.276, 0.57),
            ],
            [
                (1.272, -0.763, 0.439),
                (1.324, -0.71, 0.526),
                (1.282, -0.62, 0.573),
                (1.261, -0.443, 0.593),
                (1.205, -0.224, 0.511),
            ],
            [
                (1.276, -0.672, 0.377),
                (1.293, -0.612, 0.412),
                (1.303, -0.48, 0.482),
                (1.251, -0.344, 0.476),
                (1.16, -0.242, 0.373),
            ],
        ]
        grid = [[self.point(p) for p in r] for r in lanes]
        for a, b in zip(grid, grid[1:]):
            for i in range(4):
                self.tri(a[i], b[i], b[i + 1], "Snow")
                self.tri(a[i], b[i + 1], a[i + 1], "Snow")
        self.drift(
            [
                (-1.035, 0.408, 0),
                (-0.841, 0.298, 0.014),
                (-0.718, 0.31, 0.024),
                (-0.667, 0.615, 0.041),
                (-0.773, 0.995, 0),
                (-0.895, 0.76, 0),
            ],
            (-0.815, 0.541, 0.112),
        )


def bedrock():
    s = Shape()
    for rows, part, peak in [
        (CORE, "Core", (0.189, 0.157, 2.02672)),
        (BUTTRESS, "Spur", (-1.011, -0.171, 1.386)),
        (SHELF, "Shelf", (0.769, -0.515, 0.541)),
        (FOOT, "Foot", (-0.493, 0.828, 0.45)),
    ]:
        s.loft(rows, part, peak)
    s.shelf_drift()
    return s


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
        scale = min(0.032 if snowy else 0.047, np.linalg.norm(q - p) * 0.108)
        relief = rng.uniform(-0.53, 0.77) if snowy else rng.uniform(-0.75, 1)
        point += n * scale * relief
        point = np.clip(point, [-1.46652, -1.04223, 0], [1.41032, 1.10269, 2.02672])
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
