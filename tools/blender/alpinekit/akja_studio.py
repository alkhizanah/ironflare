"""Build the Alpine rescue sled into a staging directory.

blender -b -t 2 --factory-startup --python-exit-code 1 -P tools/blender/alpinekit/akja_studio.py -- STAGE
Coordinates are metres in the game's Y-up frame. +Z faces the towing eye.
The fixed shoe and clasp locations belong to src/client/alpinegear.zig.
"""
import math
import sys
from pathlib import Path

import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import eaves
from scan import RECT

SOURCE = eaves.P / "alpine"
# Untinted sRGB albedo multipliers for the existing scanned material charts.
ENAMEL = ("paint", (235, 108, 50))
SCUFF = ("paint", (208, 87, 41))
EDGE = ("paint", (246, 121, 59))
LINER = ("paint", (196, 80, 35))
PAD = ("canvas", (141, 58, 36))
IRON = ("beam1", (75, 80, 88))
STEEL = ("beam0", (120, 125, 130))
WEB = ("canvas", (78, 80, 80))
CLASP = ("plate", (97, 94, 83))
SNOW = ("firn", (225, 232, 244))


def unit(d):
    return d / np.maximum(np.linalg.norm(d, axis=-1, keepdims=True), 1e-12)


class Skin:
    """Split only chart boundaries and hard edges on the indexed mesh."""
    def __init__(self):
        self.faces = []

    def face(self, points, material, outward, group=None, uv=None):
        p = np.asarray(points, float)
        n = unit(np.cross(p[1] - p[0], p[-1] - p[0]))
        if uv is None:
            plane = np.delete(p, np.argmax(abs(n)), axis=1)
            if np.ptp(plane[:, 0]) < np.ptp(plane[:, 1]):
                plane = plane[:, ::-1]
            uv = (plane - plane.min(0)) / np.maximum(1e-6, np.ptp(plane, axis=0))
        u, v, w, h = RECT[material[0]]
        uv = np.rint(([u + 5, v + 5] + np.asarray(uv) * [w - 10, h - 10]) * (65535 / 1024))
        if n @ outward < 0:
            p, n, uv = p[::-1], -n, uv[::-1]
        self.faces.append((p, n, uv, material[1], group))

    def pack(self, template):
        m = eaves.M(template)
        m.doc["asset"]["generator"] = "ironflare alpinekit akja"
        shared = {}
        for p, n, _, _, tag in self.faces:
            if tag:
                for a in p:
                    shared.setdefault((tag, *a), []).append(n)
        ids, triangles = {}, []
        for p, n, uv, color, tag in self.faces:
            corners = []
            for a, tex in zip(p, uv):
                normal = n
                if tag:
                    near = [q for q in shared[tag, *a] if q @ n > 0.36]
                    normal = unit(np.sum(near, axis=0))
                if tag == "drift":
                    # Snow gathers a smooth crown even at the narrow ends.
                    normal = unit(normal * .6 + np.array([0, 1, 0]))
                if tag == "pad":
                    normal = unit(normal + np.array([0, .46, 0]))
                key = (*a, *np.rint(127 * normal), *color, 255, *tex)
                corners.append(ids.setdefault(key, len(ids)))
            for j in range(1, len(p) - 1):
                triangles.append([corners[0], corners[j], corners[j+1]])
        m.pt, m.nrm, m.col, m.uv = np.split(np.array(list(ids)), [3, 6, 10], axis=1)
        m.tri = np.asarray(triangles)
        return m


def outline(w, back, front, h, rise, coarse=False):
    # Doubly radiused corners with straighter sides where the web hooks seat.
    side = [(w*.62, back, 1), (w*.9, back + .048, .7),
            (w, back + .18, 0), (w, front - .21, 0),
            (w*.9, front - .055, .72), (w*.62, front, 1)]
    if coarse:
        side = [side[i] for i in (0, 2, 3, 5)]
    right = [(x, h + r*rise, z) for x, z, r in side]
    return np.array(right + [(-x, y, z) for x, y, z in reversed(right)])


def bowl(mesh, lod):
    # Keel, lower chine, flared body, undercut flange, rolled lip and inside.
    profiles = [
        (.283, -.756, .605, .125, .025),
        (.345, -.865, .710, .175, .026),
        (.406, -.967, .828, .316, .030),
        (.42838, -1.007, .865, .319, .031),
        (.425, -1.004, .862, .346, .031),
        (.384, -.950, .813, .347, .029),
        (.329, -.846, .605, .216, .010),
        (.275, -.750, .580, .324, -.028),
    ]
    rings = [outline(*p, coarse=lod > 0) for p in profiles]
    if lod == 2:
        rings = [rings[i] for i in (0, 4, 7)]
        bands = [(ENAMEL, "body"), (LINER, None)]
    else:
        bands = [(SCUFF, "body"), (ENAMEL, "body"), (SCUFF, None),
                 (ENAMEL, "roll"), (EDGE, "roll"), (LINER, "inside"), (PAD, "pad")]
    if lod == 1:
        del rings[3]
        del bands[2]
    for k, (a, b) in enumerate(zip(rings, rings[1:])):
        mat, group = bands[k]
        # Continuous U on each long wall. Each short end gets its own chart.
        half = len(a) // 2
        for i in range(len(a)):
            j = (i + 1) % len(a)
            q = np.array([a[i], a[j], b[j], b[i]])
            d = np.mean(q, axis=0) * [1, 0, 1]
            if mat == LINER:
                d = -d
            if mat == EDGE:
                d = [0, 1, 0]
            if lod == 0 and k == 2:
                d = [0, -1, 0]
            if mat == PAD:
                d = [0, 1, 0]
            tex = None
            if (i+1) % half:
                u0, u1 = (a[[i, j], 2] - a[:, 2].min()) / np.ptp(a[:, 2])
                tex = [(u0, .98), (u1, .98), (u1, .04), (u0, .04)]
            mesh.face(q, mat, d, group, tex)
    mesh.face(rings[0], SCUFF, [0, -1, 0])
    crown = rings[-1]
    for i, a in enumerate(crown):
        b = crown[(i+1) % len(crown)]
        p = np.array([a, b, (0, .352, -.054)])
        mesh.face(p, PAD, [0, 1, 0], "pad", p[:, [2, 0]] * [.67, 1.55] + [.55, .5])


def chassis(mesh, lod):
    # Slip the pressed runners over the continuous wear shoes. The toe turns
    # back into the shell, while the other end curls up clear of the ground.
    path = [(-.976, .108), (-.951, .065), (-.900, .033), (-.837, .0214),
            (.555, .0214), (.684, .053), (.762, .119), (.755, .153), (.677, .206)]
    if lod == 1:
        path = [path[i] for i in (0, 3, 4, 5, 6, 8)]
    path = np.array(path)
    for sign in (-1, 1):
        x = .300 * sign
        if lod == 2:
            # At this distance keep the contact, foot silhouette and turned
            # tips, using the outward-facing cheek on each side.
            coarse = [(-.976, .105), (-.850, .025), (.57, .025), (.765, .155)]
            for (a, y), (b, v) in zip(coarse, coarse[1:]):
                mesh.face([(x, y-.025, a), (x, v-.025, b),
                           (x, v+.025, b), (x, y+.025, a)], IRON, [sign, 0, 0])
            for z in (-.5, .4):
                mesh.face([(x, .05, z-.045), (x, .05, z+.045),
                           (x, .193, z+.05), (x, .193, z-.05)], IRON, [sign, 0, 0])
            continue
        rings = []
        for i, (z, y) in enumerate(path):
            dz, dy = unit(path[min(len(path)-1, i+1)] - path[max(0, i-1)])
            # The flat base and oval crown are shaded as a folded section.
            depth = [.009, .018, .021, .023, .023, .023, .021, .017, .015][i] if lod == 0 else .023
            cross = [(-.029, -depth), (.029, -depth), (0, depth*1.1)]
            rings.append(np.array([(x+dx, y+t*dz, z-t*dy) for dx, t in cross]))
        for i, (a, b) in enumerate(zip(rings, rings[1:])):
            for j in range(3):
                k = (j+1) % 3
                q = np.array([a[j], a[k], b[k], b[j]])
                target = q.mean(0) - .5 * (a.mean(0) + b.mean(0))
                mesh.face(q, IRON if j else STEEL, target, ("ski", sign, j))
        mesh.face(rings[0], STEEL, [0, 1, -1])
        mesh.face(rings[-1], IRON, [0, 1, -1])
        for z in (-.5, .4):
            # Splayed steel feet with a larger landing area at the tub.
            lower = np.array([[.022*sign, .018, -.041], [.022*sign, .018, .041],
                              [-.027*sign, .018, 0]]) + [x, 0, z]
            upper = (lower - [x, 0, z]) * [1.6, 0, 1.4] + [.278*sign, .169, z+.023]
            for j in range(3):
                k = (j+1) % 3
                q = np.array([lower[j], lower[k], upper[k], upper[j]])
                mesh.face(q, IRON, q.mean(0) - (lower + upper).mean(0)*.5)


def handle(mesh, lod):
    # A bent tow loop, sunk into the bow at both ends. Its transverse grip
    # establishes the original forward extent, including at distance.
    left = [(-.174, .266, .752), (-.139, .215, 1.0078)]
    if lod == 2:
        mesh.face([(-.16, .237, .741), (-.103, .226, 1.0078),
                   (.103, .226, 1.0078), (.16, .237, .741)], STEEL, [0, 1, 0])
        return
    rings = []
    for x, y, z in left:
        rings.append(np.array([(x, y+.014, z), (x+.029, y+.014, z-.031),
                               (x+.012, y-.017, z-.015)]))
    rings.extend([q * [-1, 1, 1] for q in reversed(rings)])
    for i, (a, b) in enumerate(zip(rings, rings[1:])):
        for j in range(3):
            k = (j+1) % 3
            q = np.array([a[j], a[k], b[k], b[j]])
            target = q.mean(0) - (a+b).mean(0)*.5
            mesh.face(q, SCUFF if i == 1 else STEEL, target)


def rigging(mesh, lod):
    for z in (-.34, .22):
        knots = [(-.407, .347), (-.385, .353), (-.284, .332),
                 (-.011, .351), (.172, .350), (.282, .331), (.385, .353), (.407, .347)]
        if lod:
            knots = [knots[i] for i in (1, 2, 3, 5, 6)]
        for (x, y), (u, v) in zip(knots, knots[1:]):
            def edge(a, b, side):
                return a, b, z + side*.038 + (a-.137)*(.018 if z < 0 else -.014)
            mesh.face([edge(x,y,-1), edge(x,y,1), edge(u,v,1), edge(u,v,-1)], WEB,
                      [0, 1, 0], "strap", [((a+.41)/.82, b) for a,b in [(x,0),(x,1),(u,1),(u,0)]])
        if not lod:
            # Open underside seats against the web. The tier bars wrap this insert.
            top = np.array([[.091, .371, z-.047], [.181, .371, z-.047],
                            [.181, .371, z+.047], [.091, .371, z+.047]])
            mesh.face(top, CLASP, [0, 1, 0])
            for i in (1, 3):
                pair = top[[i, (i+1)%4]]
                mesh.face([*pair, *(pair[::-1]-[0,.029,0])], IRON, pair.mean(0) - top.mean(0))


def drift(mesh, knots):
    # Pinch the ends down into the rolled edge, then follow its rising bow.
    rows = []
    for z, x, w, h, lip in knots:
        row = [(-x, h, z)]
        if w:
            row = [(-x-w, lip-.003, z-.009), *row, (-x+w, lip-.006, z+.006)]
        rows.append(row)
    for a, b in zip(rows, rows[1:]):
        for i in range(2):
            left = a if len(a) == 1 else a[i:i+2]
            right = b if len(b) == 1 else b[i:i+2]
            mesh.face(left + right[::-1], SNOW, [0, 1, 0], "drift")


def build(lod):
    mesh = Skin()
    bowl(mesh, lod)
    chassis(mesh, lod)
    handle(mesh, lod)
    if lod < 2:
        rigging(mesh, lod)
        if not lod:
            drift(mesh, [(-.825,.412,0,.346,.346), (-.737,.405,.020,.368,.346),
                         (-.592,.402,.025,.379,.346), (-.489,.408,.016,.366,.346),
                         (-.384,.405,0,.346,.346)])
        drift(mesh, [(-.299,.403,0,.346,.346), (-.229,.409,.018,.373,.346),
                     (-.038,.399,.023,.378,.346),
                     (.105,.405,.021,.368,.346), (.179,.404,0,.346,.346)])
        x = .333 if lod else .377
        drift(mesh, [(.272,.404,0,.346,.346), (.408,.403,.022,.369,.346),
                     (.611,.406,.022,.377,.346), (.752,x,.024,.41198,.359),
                     (.797,x-.027,0,.366,.366)])
    return mesh


def occlusion(m):
    """Bake propao.zig's 48 cosine samples, ground blend and packed v2 dirt."""
    bvh = BVHTree.FromPolygons(m.pt.tolist(), m.tri.tolist(), all_triangles=True)
    floor = m.pt[:, 1].min()
    directions = []
    for i in range(48):
        t = (i + .5) / 48
        phi = i * 2.39996323
        directions.append((math.sqrt(t)*math.cos(phi), math.sqrt(t)*math.sin(phi), math.sqrt(1-t)))
    out = bytearray([2])
    for p, n in zip(m.pt, m.nrm):
        normal = Vector(n).normalized()
        origin = Vector(p) + normal*.01
        tx = Vector((0, 1, 0) if abs(normal.y) < .9 else (1, 0, 0)).cross(normal).normalized()
        ty = normal.cross(tx)

        def cast(d, reach):
            hit = bvh.ray_cast(origin + .06*d, d, reach-.06)[3]
            return reach if hit is None else hit+.06

        total = 0
        for x, y, z in directions:
            d = tx*x + ty*y + normal*z
            dist = cast(d, 1.4)
            weight = 1
            if d.y < -.01 and (ground := (origin.y-floor)/-d.y) < dist:
                dist, weight = ground, .3
            total += (1-(dist/1.4)**2) * weight
        grime = 0
        if abs(normal.y) < .6:
            grime = max((1-min(1, (p[1]-floor)/.8))**2, .9*(1-cast(Vector((0,1,0)), 3)/3))
        out.append(round(15*(1-total/48))*16 + round(grime*15))
    return np.frombuffer(out, np.uint8)


def main(stage):
    out = stage.resolve() / "props/alpine"
    if out == SOURCE.resolve():
        raise ValueError("Use a staging directory")
    out.mkdir(parents=True, exist_ok=True)
    for lod, suffix in enumerate(("", ".lod1", ".lod2")):
        name = f"akja{suffix}.glb"
        m = build(lod).pack(SOURCE / name)
        print(name, len(m.tri), len(m.pt), m.pt.min(0), m.pt.max(0), flush=True)
        assert len(m.tri) <= (408, 256, 68)[lod]
        m.ao = occlusion(m)
        m.save(out / name)
        check = eaves.M(out / name)
        a, b, c = check.pt[check.tri].transpose(1, 0, 2)
        cross = np.cross(b-a, c-a)
        assert np.all(np.linalg.norm(cross, axis=1) > 1e-8)
        assert np.all(np.sum(cross * check.nrm[check.tri].mean(1), axis=1) > 0)
        assert check.ao[0] == 2 and len(check.ao) == len(check.pt)+1
        if lod == 0:
            original = eaves.M(SOURCE / name)
            for extent in (np.min, np.max):
                assert np.allclose(extent(check.pt, 0), extent(original.pt, 0), atol=m.k)
    (out / "akja.lods").write_bytes((SOURCE / "akja.lods").read_bytes())


if __name__ == "__main__":
    main(Path(sys.argv[sys.argv.index("--")+1]))
