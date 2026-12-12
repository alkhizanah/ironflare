import math

from mathutils import Matrix, Vector

import opkit as ok
import vsv_shapes as s
from vsv_shapes import X, Y, Z, SIDES


def loose(ob):
    ob["unwrapped"] = False

    return ob


def cable(name, pts, radius, weight, steps=3, n=4, sharp=60):
    path = s.smooth_path(pts, steps)

    return loose(ok.pipe(name, [(p, radius) for p in path], weight, n, True, True, sharp))


def hose(name, pts, outer, inner, weight, count, n=7, sharp=34):
    path = s.smooth_path(pts, 12)
    run = [0.0]

    for a, b in zip(path, path[1:]):
        run.append(run[-1] + (b - a).length)

    out = []

    for i in range(count + 1):
        at = run[-1] * i / count
        k = max(j for j in range(len(run)) if run[j] <= at + 1e-9)
        k = min(k, len(path) - 2)
        t = (at - run[k]) / max(run[k + 1] - run[k], 1e-6)
        out.append((path[k].lerp(path[k + 1], t), outer if i % 2 else inner))

    return loose(ok.pipe(name, out, weight, n, True, True, sharp))


def prism(name, outline, at, yaw, layers, weight, pitch=0.0, roll=0.0, sharp=34):
    m = Matrix.Translation(Vector(at)) @ Matrix.Rotation(yaw, 4, "Z") @ Matrix.Rotation(pitch, 4, "X") @ Matrix.Rotation(roll, 4, "Y")
    rings = [[m @ Vector((u * k, -depth, w * k)) for u, w in outline] for depth, k in layers]

    return loose(ok.tube(name, rings, [0] * len(rings), weight, True, True, True, sharp))


def rect(w, h, cut):
    a, b = w / 2, h / 2

    return ((-a + cut, -b), (a - cut, -b), (a, -b + cut), (a, b - cut), (a - cut, b), (-a + cut, b), (-a, b - cut), (-a, -b + cut))


def shield(w, h, round_by):
    a, b = w / 2, h / 2

    return ((-a + round_by, -b), (a - round_by, -b), (a - round_by * 0.25, -b + round_by * 0.4), (a, -b + round_by), (a, b), (-a, b), (-a, -b + round_by), (-a + round_by * 0.25, -b + round_by * 0.4))


def buckle(name, at, yaw, width, height, weight, pitch=0.0, roll=0.0):
    prism(name, rect(width, height, height * 0.24), at, yaw, ((-0.006, 1.0), (0.01, 1.0), (0.014, 0.86)), weight, pitch, roll)
    m = Matrix.Rotation(yaw, 3, "Z") @ Matrix.Rotation(pitch, 3, "X") @ Matrix.Rotation(roll, 3, "Y")
    prism(name + "_bar", rect(width * 0.36, height * 0.62, height * 0.1), Vector(at) + m @ Vector((0, -0.014, 0)), yaw, ((-0.002, 1.0), (0.006, 0.88)), weight, pitch, roll)


def around(tree, centre, route, extra=0.0, floor=0.08):
    out = []

    for angle, z, gap in route:
        c = Vector((centre[0], centre[1], z))
        d = Vector((math.sin(math.radians(angle)), -math.cos(math.radians(angle)), 0))
        r = ok.reach(tree, c, d, 0.5)
        out.append(c + d * ((floor if r is None else r) + gap + extra))

    return out


def band(name, tree, z, a0, a1, n, height, gap, weight, tilt=0.0, centre=(0.0, 0.012), push=0.008):
    rows = [[], [], [], []]

    for i in range(n + 1):
        k = i / n
        a = ok.lerp(a0, a1, k)
        zc = z + tilt * math.sin(math.radians(a))

        for row, (dz, p) in enumerate(((-height / 2, -push), (-height / 2 + 0.003, push), (height / 2 - 0.003, push), (height / 2, -push))):
            rows[row].append(around(tree, centre, [(a, zc + dz, gap + p)])[0])

    return loose(ok.tube(name, rows, [0] * 4, weight, False, False, False, 40))


def cloth_weights(ob, rig_bones, plan):
    names = sorted({n for _, weights in plan for n in weights})
    groups = {n: ob.vertex_groups.new(name=n) for n in names}

    for v in ob.data.vertices:
        z = v.co.z
        low, high = plan[0], plan[-1]

        for a, b in zip(plan, plan[1:]):
            if a[0] <= z <= b[0]:
                low, high = a, b
                break

        if z <= plan[0][0]:
            low = high = plan[0]

        if z >= plan[-1][0]:
            low = high = plan[-1]

        t = 0.0 if high[0] == low[0] else (z - low[0]) / (high[0] - low[0])
        sides = {"L": min(max(0.5 + v.co.x / 0.16, 0.0), 1.0)}
        sides["R"] = 1.0 - sides["L"]
        mixed = {}

        for part, k in ((low[1], 1 - t), (high[1], t)):
            for n, w in part.items():
                mixed[n] = mixed.get(n, 0.0) + w * k

        total = {}

        for n, w in mixed.items():
            if n.endswith(".*"):
                for side, f in sides.items():
                    key = n[:-1] + side
                    total[key] = total.get(key, 0.0) + w * f
            else:
                total[n] = total.get(n, 0.0) + w

        for n, w in total.items():
            if w > 0.001:
                if n not in groups:
                    groups[n] = ob.vertex_groups.new(name=n)

                groups[n].add([v.index], w, "REPLACE")

    for n in names:
        if n.endswith(".*"):
            ob.vertex_groups.remove(groups[n])

    ob["weight"] = "keep"


def shoulders(arm, name, xs, a0, a1, gap, thick, sides=SIDES, n=6, weight="body_gear"):
    for side, sx in sides:
        tree = ok.tree_of(arm[side])
        grid, normals = [], []

        for x in xs:
            row, rn = [], []

            for k in range(n):
                a = math.radians(ok.lerp(a0, a1, k / (n - 1)))
                d = Vector((0, -math.sin(a), math.cos(a)))
                origin = Vector((sx * x, 0.064, 1.441))
                r = max((ok.reach(tree, origin + X * sx * dx, d, 0.25) or 0.085) for dx in (-0.016, 0.0, 0.016))
                row.append(origin + d * (r + gap))
                rn.append(d)

            grid.append(row)
            normals.append(rn)

        ok.slab(name + side, grid, normals, thick, weight, 36, 0.009)


def knees(leg, name, grow, layers, z=0.516):
    for side, sx in SIDES:
        tree = ok.tree_of(leg[side])
        shape = [(u * grow[0], w * grow[1]) for u, w in ok.OCT]
        ok.pad(name + side, tree, Vector((sx * 0.098, 0.0, z)), -Y, Z, shape, layers, f"rigid:DEF-shin.{side}", 0.8)


def sheet(name, grid, normals, thick, weight, sharp=30):
    nv, nu = len(grid), len(grid[0])
    verts = [grid[j][i] + normals[j][i] * (thick / 2) for j in range(nv) for i in range(nu)]
    verts += [grid[j][i] - normals[j][i] * (thick / 2) for j in range(nv) for i in range(nu)]
    idx = lambda k, j, i: k * nv * nu + j * nu + i
    probe = (grid[0][1] - grid[0][0]).cross(grid[1][0] - grid[0][0])
    flip = probe.dot(normals[0][0]) < 0
    faces = []

    for j in range(nv - 1):
        for i in range(nu - 1):
            outer = (idx(0, j, i), idx(0, j, i + 1), idx(0, j + 1, i + 1), idx(0, j + 1, i))
            inner = (idx(1, j, i), idx(1, j + 1, i), idx(1, j + 1, i + 1), idx(1, j, i + 1))
            faces.append(outer[::-1] if flip else outer)
            faces.append(inner[::-1] if flip else inner)

    edge = [(0, i) for i in range(nu)] + [(j, nu - 1) for j in range(1, nv)] + [(nv - 1, i) for i in range(nu - 2, -1, -1)] + [(j, 0) for j in range(nv - 2, 0, -1)]

    for a, b in zip(edge, edge[1:] + edge[:1]):
        side = (idx(0, *a), idx(1, *a), idx(1, *b), idx(0, *b))
        faces.append(side[::-1] if flip else side)

    return ok.add(name, verts, faces, weight, None, sharp)
