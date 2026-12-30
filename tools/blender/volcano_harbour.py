"""Build the three desktop harbour props for Battle Volcano.

Run python tools/blender/volcano_harbour.py ORIGINALS OUTPUT.
The source GLBs are from 8da270e4, src/client/assets/props/volcano.
Generate into a separate directory. Requires NumPy and Pillow.
"""

import argparse
import hashlib
import io
import itertools
from pathlib import Path

import numpy as np
from PIL import Image
from volcano_relief import face, lip, load, nut, period, ramp, save

SOURCE = {"bollard": "1baf1200e338724f", "freighter": "7674074f972db893", "hangardoor": "0f3fb0136be55472"}
IRON = (0.03, 0.747, 0.205, 0.79)
CREAM = (0.524, 0.705, 0.975, 0.954)
DARK = (0.025, 0.868, 0.216, 0.954)


def rect(box):
    u, v, s, t = box
    return [(u, t), (s, t), (s, v), (u, v)]


def unit(a):
    return a / np.linalg.norm(a, axis=-1, keepdims=True)


class Mesh:
    def __init__(self, src):
        self.src = [a.copy() for a in src]
        self.vertices = []
        self.indices = []

    def copy(self, keep):
        p, n, uv, c, t = self.src
        ids, inv = np.unique(t[keep], return_inverse=True)
        self.indices.extend(inv.reshape(-1, 3) + len(self.vertices))
        self.vertices.extend(np.c_[p[ids], n[ids], uv[ids], c[ids]])

    def polygon(self, points, uv, out, normals=None, shade=255):
        p = np.array(points, dtype="f8")
        face_normal = unit(np.cross(p[1] - p[0], p[2] - p[0]))
        sign = 1 if np.dot(face_normal, out) > 0 else -1
        start = len(self.vertices)
        for i in range(1, len(p) - 1):
            seq = [0, i, i + 1] if sign > 0 else [0, i + 1, i]
            self.indices.append(np.array(seq) + start)
        for i, point in enumerate(p):
            normal = face_normal * sign if normals is None else normals[i]
            value = shade if np.isscalar(shade) else shade[i]
            self.vertices.append([*point, *normal, *uv[i], value, value, value, 255])

    def rod(self, a, b, r, n=4, box=IRON):
        axis = unit(np.subtract(b, a))
        s = unit(np.cross(axis, [0, 0, 1] if abs(axis[1]) > 0.8 else [0, 1, 0]))
        t = np.cross(axis, s)
        angles = np.arange(n) * 2 * np.pi / n
        circle = [s * np.cos(q) + t * np.sin(q) for q in angles]
        for d, e in zip(circle, circle[1:] + circle[:1]):
            self.polygon([a + d * r, a + e * r, b + e * r, b + d * r], rect(box), d + e, [d, e, e, d])

    def finish(self):
        v = np.array(self.vertices)
        t = np.array(self.indices, dtype="<u2")
        return (
            v[:, :3].astype("<f4"),
            v[:, 3:6].astype("<f4"),
            v[:, 6:8].astype("<f4"),
            v[:, 8:].astype("u1"),
            t,
        )


def bollard(m):
    # A turned casting with a rounded crown, forged waist, chamfered square
    # foot and four hexagonal studs. The original used square blocks as studs.
    square = np.array([[-1, -1], [-1, 1], [1, 1], [1, -1]])
    for k, (r0, r1, y0, y1) in enumerate(((0.52, 0.52, 0, 0.052), (0.52, 0.498, 0.052, 0.07))):
        for a, b in zip(square, np.roll(square, -1, axis=0)):
            m.polygon(
                [
                    (r * d[0], y, r * d[1])
                    for r, y, d in [(r0, y0, a), (r0, y0, b), (r1, y1, b), (r1, y1, a)]
                ],
                rect((0.52, 0.51, 0.97, 0.55)),
                (a[0] + b[0], k, a[1] + b[1]),
                shade=215 if k == 0 else 250,
            )
    m.polygon(
        [(0.498 * x, 0.07, 0.498 * z) for x, z in square],
        [(0.248 + 0.225 * x, 0.745 + 0.225 * z) for x, z in square],
        (0, 1, 0),
    )
    for x, z in square * 0.42:
        a = np.arange(6) * np.pi / 3
        rim = np.stack([np.cos(a), np.sin(a)], axis=1)
        for d, e in zip(rim, np.roll(rim, -1, axis=0)):
            m.polygon(
                [
                    (x + s[0] * 0.056, h, z + s[1] * 0.056)
                    for s, h in [(d, 0.07), (e, 0.07), (e, 0.122), (d, 0.122)]
                ],
                rect((0.84, 0.57, 0.92, 0.62)),
                (d[0] + e[0], 0, d[1] + e[1]),
                shade=[172, 172, 233, 233],
            )
        m.polygon(
            [(x + d * 0.056, 0.122, z + e * 0.056) for d, e in rim],
            [(0.875 + d * 0.072, 0.845 + e * 0.072) for d, e in rim],
            (0, 1, 0),
        )
    profile = np.array(
        [[0.403, 0.07], [0.294, 0.164], [0.264, 0.423], [0.455, 0.544], [0.48, 0.65], [0.401, 0.719]]
    )
    v = [0.47, 0.389, 0.269, 0.179, 0.09, 0.015]
    ao = [172, 237, 184, 220, 251, 255]
    angles = np.arange(17) * np.pi / 8
    rad = np.stack([np.cos(angles), np.sin(angles)], axis=1)
    # Smooth only adjacent bands whose tangents agree. Do not round off the lip.
    dn = np.diff(profile, axis=0)
    tangents = unit(np.stack([dn[:, 1], -dn[:, 0]], axis=1))
    for i in range(len(profile) - 1):
        for k in range(16):
            points = []
            normals = []
            uv = []
            colors = []
            for j, l in [(i, k), (i, k + 1), (i + 1, k + 1), (i + 1, k)]:
                r, y = profile[j]
                x, z = rad[l]
                rr, up = tangents[i]
                if j in (1, 3, 4):
                    rr, up = unit(tangents[j - 1] + tangents[j])
                points.append((x * r, y, z * r))
                normals.append((rr * x, up, rr * z))
                uv.append((l / 16, v[j]))
                colors.append(ao[j])
            m.polygon(points, uv, normals[0], normals, colors)
    for a, b in itertools.pairwise(rad):
        m.polygon(
            [(0.401 * x, 0.719, 0.401 * z) for x, z in (a, b)] + [(0, 0.74, 0)],
            [(0.638 + 0.148 * x, 0.754 + 0.148 * z) for x, z in (a, b)] + [(0.638, 0.754)],
            (0, 1, 0),
            [unit(np.array([x * 0.052, 1, z * 0.052])) for x, z in (a, b, np.zeros(2))],
        )


def hangardoor(m):
    p, _, u, _, t = m.src
    # Eliminate unnecessary mid-valley cuts and add the missing twentieth
    # corrugation. Stop beneath the right upright instead of behind its full width.
    # Map the front jamb and crossrail into individual rolled steel strips.
    # Using the entire sheet on these narrow faces stretches rust into bands.
    jamb = np.arange(190 * 4, 191 * 4)
    rail = np.arange(200 * 4, 201 * 4)
    u[jamb, 0] = 0.625 + (0.03 - p[jamb, 0]) * 0.16
    u[rail, 0] = 0.670 + (3.72 - p[rail, 1]) * 0.20
    u[rail, 1] = 0.025 + (-p[rail, 0] - 0.13) * 0.285
    m.copy(np.arange(len(t)) >= 380)
    cuts = [(k + a) * 0.17 for k in range(20) for a in (0.16, 0.34, 0.66, 0.84) if k + a >= 0.66] + [3.4]
    for y0, y1, v0, v1 in [(0, 3.2, 1, 0.30), (3.2, 7.2, 0.30, 0)]:
        for x0, x1 in itertools.pairwise(cuts):

            def rib(x):
                return 0.045 if 0.30 < (x / 0.17) % 1 < 0.70 else 0

            z0, z1 = rib(x0), rib(x1)
            m.polygon(
                [(-x0, y0, z0), (-x1, y0, z1), (-x1, y1, z1), (-x0, y1, z0)],
                rect((x0 * 0.6 / 3.4, v1, x1 * 0.6 / 3.4, v0)),
                [0, 0, 1],
            )
    # Cap the sixteen open latch bolt shafts using their actual hexagonal rims.
    for y in (2.0, 2.72):
        for x in (-0.42, -0.19, -0.105, 0.005):
            for dy in (-0.04, 0.04):
                xy = np.array([x, y + dy])
                rim = np.unique(
                    p[(abs(p[:, 2] - 0.112) < 1e-5) & (np.linalg.norm(p[:, :2] - xy, axis=1) < 0.013)],
                    axis=0,
                )
                assert len(rim) == 6
                rim = rim[np.argsort(np.arctan2(rim[:, 1] - xy[1], rim[:, 0] - xy[0]))]
                m.polygon(rim, (rim[:, :2] - xy) * 5.7 + [0.89, 0.26], [0, 0, 1])


def freighter(m):
    p, n, u, _, t = m.src
    # Merge eight identical, planar midship stations. The exact edge vertices
    # and the original atlas coordinates are reused at both ends.
    keep = np.ones(len(t), dtype=bool)
    for start in (0, 96):
        keep[(start + 12) * 2 : (start + 60) * 2] = False
    for begin in (405, 483):
        keep[begin * 2 : (begin + 8) * 2] = False
    m.copy(keep)
    for start, side in [(0, 1), (96, -1)]:
        for k in range(6):
            indices = []
            for i, far in [(12, False), (54, True)]:
                a = (start + i + k) * 4 + np.arange(4)
                verts = a[p[a, 2] == (5.25 if far else -15.75)]
                indices.extend(verts[np.argsort(p[verts, 1])])
            ids = np.array(indices)[[0, 2, 3, 1]]
            m.polygon(p[ids], u[ids], (side, 0, 0), n[ids])
    # Close the open stern and the very slim bow at the original plating edges.
    for station, direction in [(0, -1), (16, 1)]:
        for k in range(6):
            a = 4 * (min(station, 15) * 6 + k) + np.arange(4)
            a = a[np.isclose(u[a, 0], station / 16)]
            lo, hi = p[a[np.argsort(p[a, 1])]]
            flip = np.array([-1, 1, 1])
            m.polygon(
                [lo * flip, lo, hi, hi * flip],
                rect((0.34, 0.36 - 0.06 * (k + 1), 0.54, 0.36 - 0.06 * k)),
                (0, 0, direction),
            )
    for side in [-1, 1]:
        # Enclosed lifeboats with tapered stems and supporting steel cradles.
        cx = side * 2.9
        hull = np.array(
            [
                [-0.28, -0.46],
                [0.28, -0.46],
                [0.61, -0.03],
                [0.57, 0.23],
                [0.30, 0.49],
                [-0.30, 0.49],
                [-0.57, 0.23],
                [-0.61, -0.03],
            ]
        )
        rings = []
        for z, scale, rise in [(-8.8, 0.46, 0.10), (-8.27, 1, 0), (-6.26, 1, 0), (-5.6, 0.28, 0.12)]:
            rings.append(np.array([(cx + x * scale, 6.2 + y * scale + rise, z) for x, y in hull]))
        for a, b in itertools.pairwise(rings):
            for i in range(8):
                j = (i + 1) % 8
                v = hull[j] - hull[i]
                m.polygon(
                    [a[i], a[j], b[j], b[i]],
                    rect(DARK if i in (2, 6) else CREAM),
                    (v[1], -v[0], 0),
                    shade=195 if i in (0, 1, 7) else 255,
                )
        for i in [0, -1]:
            m.polygon(rings[i], hull * 0.12 + [0.74, 0.82], (0, 0, -1 if i == 0 else 1))
        for z in (-8.08, -6.44):
            m.rod((cx, 2.15, z), (cx, 5.92, z), 0.088)
        m.rod((cx, 5.1, -8.08), (cx, 3.15, -6.44), 0.075, 3)
        # The two loading booms run to the central mast on lifting stays.
        m.rod((0, 14.37, 0.7), (1.6 * side, 11.6, 8.8 if side > 0 else -7.6), 0.035, 3, DARK)


def bollard_casting(x, y, w):
    # The head is unwrapped radially to avoid pinching at the centre.
    u, v = x / w, y / w
    h = np.zeros_like(u)
    h += lip(y - w * 0.449) + 1.3 * face(y - w * 0.370, 1.1, 3.3)
    h += 0.9 * lip(y - w * 0.094) + 0.55 * lip(y - w * 0.057)
    # Wrapping a hawser burnishes parallel grooves around the throat.
    track = 2.3 * np.sin(2 * np.pi * u) + 0.85 * np.cos(6 * np.pi * u)
    for offset in [-8, -3, 3, 7]:
        h -= 0.54 * face(y - w * 0.309 + track + offset, 0.22, 1.68)
    cx = (u - 0.638) * w
    cy = (v - 0.754) * w
    r = np.hypot(cx, cy)
    h += 1.38 * face(r - 63, 1.2, 4) - 1.34 * face(r - 57, 0.5, 2)
    # Raised anchor foundry mark, including an eyelet and stock.
    ax = abs(cx)
    eye = face(np.hypot(cx, cy + 28) - 7, 1.3, 3.6)
    stock = face(cy + 15, 1, 3.7) * face(ax, 17, 20)
    shank = face(ax, 1.25, 4) * face(cy - 4, 25, 28)
    fluke = face(np.hypot(cx, cy) - 29, 1.5, 4.5) * ramp((cy - 9) / 3)
    point = face(ax - 27, 0, 7) * face(cy - 11, 3, 7)
    h += 1.85 * np.maximum.reduce([eye, stock, shank, fluke, point])
    # Base weld toe and captive washers, aligned with the four real studs.
    px = (u - 0.248) * w
    py = (v - 0.745) * w
    h += 1.6 * face(np.hypot(px, py) - 96, 0.9, 3.4)
    h += 2.3 * face(np.hypot(abs(px) - 97.16, abs(py) - 97.16) - 14, 2, 4)
    h += lip(np.maximum(abs(px), abs(py)) - 110)
    screw = np.hypot((u - 0.875) * w, (v - 0.845) * w)
    h += 2.8 * face(screw, 15, 20) - 1.4 * face(screw - 23, 0.75, 2)
    return h


def hull(x, y, w):
    u = x / w
    v = y / w
    # Raised fillets and recessed plate edges match the original 26-bay hull.
    sx = abs(period(x + w / 52, w / 26))
    sy = abs(period(y + w / 52, w / 26))
    grid = 0.85 * face(sx, 0, 2.2) + 1.45 * face(sy, 0, 2.8) - 0.82 * face(sy - 3, 0.25, 1.5)
    h = (grid + 0.89 * lip(y - w * 0.03)) * (v < 0.36)
    # The bow hawse is reinforced with a recessed oval sleeve. The hull
    # unwrap stretches near the prow, so compensate in atlas space.
    hawse = np.hypot((u - 0.872) * w * 1.84, (v - 0.092) * w)
    h += 2.2 * face(hawse - 16, 1, 4) - 3.2 * face(hawse, 10, 14)
    # Recessed bridge glazing with a rolled frame, sill and rain lip.
    dx = abs(period(x, w / 25)) - w * 0.0124
    dy = abs(y - w * 0.49) - w * 0.035
    d = np.maximum(dx, dy)
    frame = 2.36 * face(d, 0.95, 3.4) - 1.73 * ramp((-d - 0.45) / 3.7)
    h += (
        (frame + 1.35 * face(y - w * 0.532, 1, 3.7) + lip(y - w * 0.431))
        * (u < 0.48)
        * (v > 0.395)
        * (v < 0.60)
    )
    deck = (u > 0.52) * (v > 0.4) * (v < 0.66)
    h += deck * (0.86 * face(period(x - w * 0.52, w * 0.08), 0.8, 3) + 0.55 * face(y - w * 0.53, 0, 2))
    # Steel cargo doors have perimeter lips, pressed channels and dogs.
    lx = abs(x - w * 0.75)
    ly = abs(y - w * 0.83)
    rim = np.maximum(lx - w * 0.217, ly - w * 0.119)
    folds = face(period(y - 0.7 * w, 0.026 * w), 1.25, 5.5) * ramp((w * 0.20 - lx) / 8)
    h += (
        (0.92 * lip(rim) + 1.58 * folds + nut(period(x - 0.52 * w, 0.046 * w), ly - w * 0.105, 3.9))
        * (u > 0.52)
        * (v > 0.70)
        * (u < 0.98)
        * (v < 0.96)
    )
    return h


def shutter(x, y, w):
    u = x / w
    v = y / w
    sx = u * 3.4 / 0.6
    sy = np.interp(v, [0.0, 0.30, 1.0], [7.2, 3.2, 0.0])
    # The corrugation is already modelled. Round only the folds, and turn
    # the fasteners printed onto the source sheet into shouldered screw heads.
    phase = sx / 0.17 % 1
    h = 1.1 * face(abs(phase - 0.5) - 0.18, 0.014, 0.079) - 0.79 * face(
        abs(phase - 0.5) - 0.34, 0.013, 0.066
    )
    for line in (0.32, 1.95, 3.7, 5.5):
        h += nut((sx % 0.34 - 0.085) * 180, (sy - line) * 180, 3.2)
    h += 0.84 * lip((sy - 3.72) * 116) + 0.8 * lip((sy - 0.05) * 180)
    h *= u < 0.6
    jamb = (u - 0.6378) * w
    h += (
        (1.43 * face(abs(jamb) - 9, 0.7, 2.4) + nut(jamb, period(y - w * 0.02, w * 0.12), 4.7))
        * (u > 0.622)
        * (u < 0.654)
    )
    rail = (u - 0.676) * w
    h += (
        (0.67 * face(abs(rail) - 4.1, 0.35, 1.5) + nut(rail, period(y - w * 0.025, w * 0.095), 2.95))
        * (u > 0.666)
        * (u < 0.686)
    )
    h -= 1.55 * face(np.hypot(x - w * 0.89, y - w * 0.26) - 32, 0.8, 3)
    return h


def normals(name, image):
    w = image.width
    y, x = np.mgrid[0:w, 0:w].astype("f4") + 0.5
    h = {"bollard": bollard_casting, "freighter": hull, "hangardoor": shutter}[name](x, y, w)
    luma = np.asarray(image.convert("L"), dtype="f4") / 255
    h += np.log(0.35 + luma) * {"bollard": 2.35, "freighter": 0.63, "hangardoor": 0.92}[name]
    dy, dx = np.gradient(h)
    inv = 127.5 / np.sqrt(1 + dx**2 + dy**2)
    rgb = np.stack([127.5 - inv * dx, 127.5 - inv * dy, 127.5 + inv], axis=-1)
    buf = io.BytesIO()
    Image.fromarray(np.rint(rgb).astype("u1")).save(buf, "JPEG", quality=86, subsampling=0, optimize=True)
    return buf.getvalue()


def bake(source, out, name):
    file = source / (name + ".hd.glb")
    if hashlib.sha256(file.read_bytes()).hexdigest()[:16] != SOURCE[name]:
        raise ValueError(f"{file}: unexpected source revision. Use the original HD model from 8da270e4.")
    j, c, *geo, im = load(file)
    m = Mesh(geo)
    {"bollard": bollard, "freighter": freighter, "hangardoor": hangardoor}[name](m)
    p, n, u, colour, t = m.finish()
    assert len(t) <= len(geo[-1])
    assert np.allclose(p.min(0), geo[0].min(0)) and np.allclose(p.max(0), geo[0].max(0))
    assert np.all(np.isfinite(n)) and np.allclose(np.linalg.norm(n, axis=1), 1, atol=0.001)
    fn = unit(np.cross(p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]]))
    assert np.all(np.sum(fn * n[t].mean(1), axis=1) > 0.2)
    for ac, a in zip(j["accessors"], [p, n, u, colour, t.reshape(-1)]):
        ac["count"] = len(a)
        c[ac["bufferView"]] = a.tobytes()
    j["materials"][0]["normalTexture"] = {"index": len(j["textures"])}
    j["textures"].append({"source": len(j["images"])})
    j["images"].append({"mimeType": "image/jpeg", "bufferView": len(c)})
    j["bufferViews"].append({"buffer": 0})
    c.append(normals(name, im))
    q = out / file.name
    save(q, j, c)
    assert load(q)[1] == c
    print(name, len(geo[-1]), len(t), q.stat().st_size - file.stat().st_size)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("target", type=Path)
    args = parser.parse_args()
    if args.source.resolve() == args.target.resolve():
        parser.error("Use a separate output directory")
    for name in SOURCE:
        bake(args.source, args.target, name)
