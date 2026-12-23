import io
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(HERE), str(HERE.parent / "frontier")]

from fr_glb import write_glb
from paint import BRUSH, CELLS, brush_atlas, cliff

OUT = ROOT / "src/client/assets/props/desert_race_road"


class Mesh:
    def __init__(self):
        self.pos, self.nrm, self.col, self.uv, self.idx = [], [], [], [], []

    def quad(self, points, normals, colours, uvs):
        k = len(self.pos)
        self.pos += points
        self.nrm += normals
        self.col += colours
        self.uv += uvs
        self.idx += [k, k + 1, k + 2, k, k + 2, k + 3]

    def write(self, stem, image, mime, alpha):
        write_glb(str(OUT / f"{stem}.glb"), self.pos, self.nrm, self.col, self.uv, self.idx, image, mime, alpha)
        lo, hi = np.min(self.pos, 0), np.max(self.pos, 0)
        print(f'{stem}: {len(self.idx) // 3} tris  .min = .{{ {lo[0]:.3f}, {lo[2]:.3f}, {-hi[1]:.3f} }}, .max = .{{ {hi[0]:.3f}, {hi[2]:.3f}, {-lo[1]:.3f} }}')


def cell(name, flip):
    x, y, w, h = CELLS[name]
    x0, x1 = (x + 2) / BRUSH, (x + w - 2) / BRUSH

    return (x1, x0, (y + 2) / BRUSH, (y + h - 1) / BRUSH) if flip else (x0, x1, (y + 2) / BRUSH, (y + h - 1) / BRUSH)


def unit(v):
    v = np.array(v, float)

    return tuple(v / np.linalg.norm(v))


def card(mesh, at, angle, width, height, name, flip, tone, sink=0.12, tilt=0.0):
    ax, ay = math.cos(angle), math.sin(angle)
    half = width / 2
    u0, u1, v0, v1 = cell(name, flip)
    back = (-ay * tilt * height, ax * tilt * height)
    points, normals, colours = [], [], []

    for s, z, k in ((-1, -sink, 0.62), (1, -sink, 0.62), (1, height, 1.12), (-1, height, 1.12)):
        shift = back if z > 0 else (0, 0)
        points.append((at[0] + ax * half * s + shift[0], at[1] + ay * half * s + shift[1], z))
        normals.append(unit((ay * 0.12 + ax * s * 0.26, -ax * 0.12 + ay * s * 0.26, 0.95 if z > 0 else 0.80)))
        colours.append((k * tone, k * tone, k * tone))

    mesh.quad(points, normals, colours, [(u0, v1), (u1, v1), (u1, v0), (u0, v0)])


def bushes(seed, spots, names, crossing):
    rng = np.random.default_rng(seed)
    mesh = Mesh()

    for x, y, size in spots:
        start = rng.uniform(0, math.pi)
        tone = rng.uniform(0.80, 0.89)

        for k in range(crossing):
            name = names[int(rng.integers(len(names)))]
            card(mesh, (x + rng.uniform(-0.05, 0.05), y + rng.uniform(-0.05, 0.05)), start + k * math.pi / crossing, size * rng.uniform(0.92, 1.08), size * rng.uniform(0.46, 0.56), name, bool(rng.integers(2)), tone, sink=size * 0.05)

    return mesh


def mesquite(seed, height):
    rng = np.random.default_rng(seed)
    mesh = Mesh()
    bark = (0.30, 0.26, 0.21)
    x, y, w, h = CELLS["crown_a"]
    solid = ((x + w * 0.5) / BRUSH, (y + h * 0.5) / BRUSH)
    forks = [((0, 0), (0.3, 0.1), 0, height * 0.42, 0.17, 0.10), ((0.3, 0.1), (1.1, 0.5), height * 0.4, height * 0.72, 0.10, 0.05), ((0.3, 0.1), (-0.7, -0.5), height * 0.4, height * 0.74, 0.10, 0.05)]

    for a, b, z0, z1, r0, r1 in forks:
        for k in range(3):
            p, q = k * math.tau / 3, (k + 1) * math.tau / 3
            points = [(a[0] + math.cos(p) * r0, a[1] + math.sin(p) * r0, z0 - 0.2), (a[0] + math.cos(q) * r0, a[1] + math.sin(q) * r0, z0 - 0.2), (b[0] + math.cos(q) * r1, b[1] + math.sin(q) * r1, z1), (b[0] + math.cos(p) * r1, b[1] + math.sin(p) * r1, z1)]
            mesh.quad(points, [unit((math.cos(t), math.sin(t), 0.1)) for t in (p, q, q, p)], [bark] * 4, [solid] * 4)

    clumps = [(0.1, 0.0, 0.76, 3.6), (1.3, 0.7, 0.66, 2.5), (-1.1, -0.6, 0.68, 2.6), (0.2, -1.1, 0.62, 2.2)]

    for cx, cy, cz, size in clumps:
        start = rng.uniform(0, math.pi)

        for k in range(2):
            a = start + k * math.pi / 2
            ax, ay = math.cos(a), math.sin(a)
            u0, u1, v0, v1 = cell("crown_a" if k else "crown_b", bool(rng.integers(2)))
            points, normals, colours = [], [], []

            for s, t in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                z = height * cz + t * size * 0.42
                points.append((cx + ax * s * size / 2, cy + ay * s * size / 2, z))
                normals.append(unit((ay * 0.14 + ax * s * 0.34, -ax * 0.14 + ay * s * 0.34, 0.72 + 0.28 * t)))
                shade = 0.78 + 0.22 * t
                colours.append((shade, shade, shade))

            mesh.quad(points, normals, colours, [(u0, v1), (u1, v1), (u1, v0), (u0, v0)])

    return mesh


def ring_noise(seed, count, octave):
    rng = np.random.default_rng(seed)
    t = np.arange(count) / count * math.tau
    total = np.zeros(count)

    for k in range(1, octave):
        total += np.cos(t * k + rng.uniform(0, math.tau)) * rng.uniform(0.4, 1) / k**0.75

    return total / np.abs(total).max()


def mesa(seed, length, depth, height, count=30, haze=0.0):
    rng = np.random.default_rng(seed)
    broad = ring_noise(seed, count, 5)
    crag = ring_noise(seed + 1, count, 14)
    lift = ring_noise(seed + 2, count, 4)
    turn = np.arange(count) / count * math.tau
    layers = [(0.0, 1.62, 0.02, 0.0), (0.40, 1.10, 0.30, 0.40), (0.45, 1.03, 0.9, 0.44), (0.74, 0.98, 1.0, 0.72), (0.77, 0.90, 1.0, 0.76), (0.975, 0.86, 1.1, 0.985), (1.0, 0.80, 1.0, 1.0)]
    mesh = Mesh()
    rings = []

    for z, reach, rough, _ in layers:
        ring = []

        for k in range(count):
            r = reach * (1 + 0.20 * broad[k] + 0.12 * crag[k] * rough)
            top = height * z * (1 + (0.10 * lift[k] if z > 0.42 else 0.16 * crag[k] * z))
            square = 1 / (abs(math.cos(turn[k])) ** 3 + abs(math.sin(turn[k])) ** 3) ** (1 / 3)
            ring.append((math.cos(turn[k]) * length * 0.5 * r * square, math.sin(turn[k]) * depth * 0.5 * r * square, top))

        rings.append(ring)

    around = [0.0]

    for k in range(count):
        a, b = rings[2][k], rings[2][(k + 1) % count]
        around.append(around[-1] + math.dist(a[:2], b[:2]))

    repeat = max(1, round(around[-1] / (height * 2.9)))
    around = [a / around[-1] * repeat for a in around]
    mist = np.array([0.80, 0.84, 0.90])

    for r in range(len(layers) - 1):
        for k in range(count):
            j = (k + 1) % count
            points = [rings[r][k], rings[r][j], rings[r + 1][j], rings[r + 1][k]]
            a, b, c = (np.array(points[i]) for i in (0, 1, 2))
            flat = np.cross(b - a, c - a)
            flat = flat / np.linalg.norm(flat)
            normals = []

            for p in points:
                out = np.array([p[0] / length**1.3, p[1] / depth**1.3, 0.0])
                out = out / max(np.linalg.norm(out), 1e-6)
                normals.append(unit(flat * 0.8 + out * 0.2))

            v0, v1 = 1 - layers[r][3], 1 - layers[r + 1][3]
            colours = []

            for z in (layers[r][0], layers[r][0], layers[r + 1][0], layers[r + 1][0]):
                tone = np.ones(3) * (0.93 + 0.07 * z) * (0.96 + 0.05 * crag[k])
                colours.append(tuple(np.clip(tone * (1 - haze) + mist * haze, 0, 1)))

            mesh.quad(points, normals, colours, [(around[k], v0), (around[k + 1], v0), (around[k + 1], v1), (around[k], v1)])

    crest = rings[-1]
    centre = (0.0, 0.0, height * 1.01)

    for k in range(count):
        j = (k + 1) % count
        mesh.quad([crest[k], crest[j], centre, centre], [(0, 0, 1)] * 4, [(0.95, 0.93, 0.9)] * 4, [(around[k], 0.92), (around[k + 1], 0.92), (around[k], 0.99), (around[k], 0.99)])
        mesh.idx = mesh.idx[:-3]

    return mesh


def png(image, colours=None):
    data = io.BytesIO()

    if colours:
        image = image.quantize(colors=colours, method=2, dither=0)

    image.save(data, "PNG", optimize=True)

    return data.getvalue()


def tinted(wall, gain, haze):
    rgb = np.asarray(wall, np.float32)
    far = np.array([118, 84, 104]) * (rgb.mean(-1, keepdims=True) / 115)
    rgb = (rgb + (far - rgb) * haze) * np.array(gain)
    data = io.BytesIO()
    Image.fromarray(np.uint8(np.clip(rgb, 0, 255)), "RGB").save(data, "JPEG", quality=89, optimize=True)

    return data.getvalue()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    brush = brush_atlas()
    leaves = png(brush, 256)
    wall = cliff()
    walls = {"mesa_a": tinted(wall, (0.80, 0.76, 0.78), 0), "mesa_b": tinted(wall, (0.80, 0.80, 0.84), 0.30)}
    sage = ["sage_a", "sage_b", "sage_c"]
    leafy = {
        "sage_b": bushes(9, [(0, 0, 2.3), (1.5, -0.5, 1.1)], ["sage_c", "sage_a"], 3),
        "sage_far": bushes(15, [(-1.6, 0.6, 2.0), (0.3, -0.9, 1.7), (1.9, 0.5, 2.1)], sage, 2),
        "straw": bushes(22, [(-0.35, 0.1, 1.15), (0.5, -0.25, 0.9)], ["straw"], 2),
        "mesquite": mesquite(6, 4.6),
    }

    for stem, mesh in leafy.items():
        mesh.write(stem, leaves, "image/png", True)
        (OUT / f"{stem}.lods").write_text("foliage\n")

    for stem, mesh in {"mesa_a": mesa(3, 78, 46, 26, 20, haze=0.10), "mesa_b": mesa(11, 124, 58, 30, 24, haze=0.22)}.items():
        mesh.write(stem, walls[stem], "image/jpeg", False)

    if len(sys.argv) > 1:
        brush.save(sys.argv[1] + "/brush.png")
        wall.save(sys.argv[1] + "/cliff.png")


if __name__ == "__main__":
    main()
