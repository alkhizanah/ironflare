import math

import numpy as np


def rx(a):
    c, s = math.cos(a), math.sin(a)

    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


def ry(a):
    c, s = math.cos(a), math.sin(a)

    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def rz(a):
    c, s = math.cos(a), math.sin(a)

    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


def unit(v):
    v = np.asarray(v, float)

    return v / np.linalg.norm(v)


def frame(y, z):
    y = unit(y)
    x = unit(np.cross(y, z))
    z = np.cross(x, y)

    return np.stack([x, y, z], axis=1)


def slerp_rot(a, b, t):
    r = a.T @ b
    angle = math.acos(max(-1.0, min(1.0, (np.trace(r) - 1) / 2)))

    if angle < 1e-6:
        return a

    axis = np.array([r[2, 1] - r[1, 2], r[0, 2] - r[2, 0], r[1, 0] - r[0, 1]]) / (2 * math.sin(angle))
    k = np.array([[0, -axis[2], axis[1]], [axis[2], 0, -axis[0]], [-axis[1], axis[0], 0]])
    th = angle * t

    return a @ (np.eye(3) + math.sin(th) * k + (1 - math.cos(th)) * k @ k)


def ring2d(n, rx_, ry_, p=2.4, start=0.0):
    out = []

    for i in range(n):
        a = 2 * math.pi * i / n + start
        c, s = math.cos(a), math.sin(a)
        out.append((rx_ * math.copysign(abs(s) ** (2 / p), s), ry_ * math.copysign(abs(c) ** (2 / p), c)))

    return np.array(out)


FINGERS = {
    "index": {"base": (-0.0285, 0.097, 0.001), "splay": 0.03, "len": (0.043, 0.026, 0.021), "r": 0.0106},
    "middle": {"base": (-0.0095, 0.101, 0.002), "splay": 0.0, "len": (0.047, 0.028, 0.022), "r": 0.011},
    "ring": {"base": (0.0095, 0.098, 0.001), "splay": -0.025, "len": (0.044, 0.027, 0.021), "r": 0.0105},
    "pinky": {"base": (0.0275, 0.089, -0.001), "splay": -0.06, "len": (0.035, 0.021, 0.019), "r": 0.0096},
}

THUMB = {"base": (-0.021, 0.016, -0.007), "len": (0.044, 0.033, 0.027), "r": (0.0165, 0.0122, 0.0115)}

PALM = [
    (-0.006, 0.060, 0.041, 0.0),
    (0.012, 0.074, 0.039, 0.001),
    (0.035, 0.084, 0.036, 0.002),
    (0.062, 0.089, 0.033, 0.002),
    (0.086, 0.090, 0.030, 0.002),
    (0.099, 0.087, 0.027, 0.002),
    (0.106, 0.074, 0.020, 0.001),
    (0.110, 0.050, 0.010, 0.0),
]

CUFF = [
    (0.004, 0.061, 0.042),
    (-0.012, 0.058, 0.043),
    (-0.030, 0.061, 0.047),
    (-0.048, 0.070, 0.055),
    (-0.062, 0.078, 0.062),
]

N_FINGER = 10
N_THUMB = 10
N_PALM = 16
N_CUFF = 16
N_SLEEVE = 12


class Pose:
    def __init__(self, name, rot, wrist, fingers=None, thumb=(0.75, 0.45, -0.9, 0.25, 0.2), forearm=None, side=1, thumb_base=THUMB["base"]):
        self.name = name
        self.rot = rot
        self.wrist = np.asarray(wrist, float)
        self.fingers = fingers or {f: [0.25, 0.3, 0.2] for f in FINGERS}
        self.thumb = list(thumb)
        self.forearm = forearm
        self.side = side
        self.thumb_base = thumb_base

    def to_world(self, p):
        return self.wrist + self.rot @ np.asarray(p, float)


def finger_rots(pose, f):
    spec = FINGERS[f]
    a = pose.fingers[f]
    r0 = pose.rot @ rz(spec["splay"])
    rots = [r0 @ rx(-a[0])]
    rots.append(rots[0] @ rx(-a[1]))
    rots.append(rots[1] @ rx(-a[2]))

    return r0, rots


def finger_joints(pose, f):
    spec = FINGERS[f]
    _, rots = finger_rots(pose, f)
    p = pose.to_world(spec["base"])
    pts = [p]

    for r, L in zip(rots, spec["len"]):
        p = p + r @ np.array([0, L, 0])
        pts.append(p)

    return pts, rots


def thumb_rots(pose):
    yaw, pitch, roll, a1, a2 = pose.thumb
    r0 = pose.rot @ rz(yaw) @ rx(-pitch) @ ry(roll)
    r1 = r0 @ rx(-a1)
    r2 = r1 @ rx(-a2)

    return [r0, r1, r2]


def thumb_joints(pose):
    rots = thumb_rots(pose)
    p = pose.to_world(pose.thumb_base)
    pts = [p]

    for r, L in zip(rots, THUMB["len"]):
        p = p + r @ np.array([0, L, 0])
        pts.append(p)

    return pts, rots


class Mesh:
    def __init__(self):
        self.v = []
        self.f = []
        self.uv = []
        self.part = []
        self.islands = []
        self.weld = False

    def tube(self, name, stations, n, cap_end=True, cap_start=False, aspect=(1.0, 1.0), power=2.4, closed=True, start=0.0):
        rings = []

        for pos, rot, rxv, ryv in stations:
            r2 = ring2d(n, rxv, ryv, power, start)
            rings.append([pos + rot @ np.array([x, 0.0, z]) for x, z in r2])

        length = sum(np.linalg.norm(stations[i + 1][0] - stations[i][0]) for i in range(len(stations) - 1))
        circ = np.mean([2 * math.pi * math.sqrt((s[2] ** 2 + s[3] ** 2) / 2) for s in stations])
        tip = stations[-1]
        tip_pos = tip[0] + tip[1] @ np.array([0, max(tip[2], tip[3]) * 0.55, 0]) if cap_end else None
        start = stations[0]
        start_pos = start[0] - start[1] @ np.array([0, max(start[2], start[3]) * 0.5, 0]) if cap_start else None
        self.islands.append({"name": name, "w": circ, "h": length + (0.6 * max(tip[2], tip[3]) if cap_end else 0) + (0.5 * max(start[2], start[3]) if cap_start else 0), "rings": rings, "n": n, "tip": tip_pos, "start": start_pos, "first": len(self.v)})
        isl = self.islands[-1]
        dist = [0.0]

        for i in range(1, len(rings)):
            dist.append(dist[-1] + np.linalg.norm(stations[i][0] - stations[i - 1][0]))

        off = 0.5 * max(start[2], start[3]) if cap_start else 0.0
        vs = [(d + off) / isl["h"] for d in dist]
        base = len(self.v)

        for k, ring in enumerate(rings):
            for i in range(n + 1):
                self.v.append(ring[i % n])
                self.uv.append((i / n, vs[k]))

        row = n + 1
        r0 = np.array(rings[0])
        r1 = np.array(rings[1])
        nrm = np.cross(r0[1] - r0[0], r1[0] - r0[0])
        flip = np.dot(nrm, r0[0] - r0.mean(axis=0)) < 0
        isl["first_face"] = len(self.f)

        for k in range(len(rings) - 1):
            for i in range(n):
                a = base + k * row + i
                b = a + 1
                c = a + row + 1
                d = a + row
                self.f.append((d, c, b, a) if flip else (a, b, c, d))
                self.part.append(name)

        if cap_end:
            last = base + (len(rings) - 1) * row
            tip_i = len(self.v)

            for i in range(n):
                self.v.append(tip_pos)
                self.uv.append(((i + 0.5) / n, 1.0))

            for i in range(n):
                tri = (last + i, last + i + 1, tip_i + i)
                self.f.append(tri[::-1] if flip else tri)
                self.part.append(name)

        if cap_start:
            s_i = len(self.v)

            for i in range(n):
                self.v.append(start_pos)
                self.uv.append(((i + 0.5) / n, 0.0))

            for i in range(n):
                tri = (base + i + 1, base + i, s_i + i)
                self.f.append(tri[::-1] if flip else tri)
                self.part.append(name)

        isl["last"] = len(self.v)
        return isl


def hemi(stations, rot_end, r, ry_scale, steps=3):
    pos, rot, rxv, ryv = stations[-1]
    out = []

    for k in range(1, steps + 1):
        th = (math.pi / 2) * k / (steps + 1)
        out.append((pos + rot @ np.array([0, r * math.sin(th) * 0.95, 0]), rot, rxv * math.cos(th), ryv * math.cos(th)))

    return out


def finger_stations(pose, f):
    spec = FINGERS[f]
    pts, rots = finger_joints(pose, f)
    r0, _ = finger_rots(pose, f)
    r = spec["r"]
    taper = [1.0, 0.93, 0.87, 0.8]
    st = []
    d0 = rots[0] @ np.array([0, 1, 0])
    st.append((pts[0] - d0 * 0.016, rots[0], r * 1.08, r * 0.95))

    for k in range(3):
        a, b = pts[k], pts[k + 1]
        rk = rots[k]
        rad = r * taper[k]
        rad_n = r * taper[k + 1]

        if k > 0:
            mid = slerp_rot(rots[k - 1], rk, 0.5)
            st.append((a, mid, rad * 1.05, rad * 0.96))

        for t in (0.3, 0.7) if k < 2 else (0.35, 0.75):
            st.append((a + (b - a) * t, rk, rad + (rad_n - rad) * t, (rad + (rad_n - rad) * t) * 0.86))

    end = (pts[3], rots[2], r * taper[3], r * taper[3] * 0.84)
    st.append(end)
    st += hemi(st, rots[2], r * taper[3], 0.84, 3)

    return st


def thumb_stations(pose):
    pts, rots = thumb_joints(pose)
    rr = THUMB["r"]
    st = []
    d0 = rots[0] @ np.array([0, 1, 0])
    st.append((pts[0] - d0 * 0.004, rots[0], rr[0] * 0.95, rr[0] * 0.85))

    for k in range(3):
        a, b = pts[k], pts[k + 1]
        rk = rots[k]
        rad = rr[k]
        rad_n = rr[k + 1] if k < 2 else rr[2] * 0.9

        if k > 0:
            mid = slerp_rot(rots[k - 1], rk, 0.5)
            st.append((a, mid, rad * 1.04, rad * 0.92))

        ts = (0.3, 0.65) if k == 0 else (0.35, 0.75)

        for t in ts:
            q = rad + (rad_n - rad) * t
            st.append((a + (b - a) * t, rk, q, q * 0.84))

    st.append((pts[3], rots[2], rr[2] * 0.9, rr[2] * 0.9 * 0.8))
    st += hemi(st, rots[2], rr[2] * 0.9, 0.8, 3)

    return st


def palm_stations(pose):
    st = []

    for y, w, t, z in PALM:
        st.append((pose.to_world((0.002, y, z)), pose.rot, w / 2, t / 2))

    return st


def forearm_rot(pose):
    if pose.forearm is None:
        return pose.rot

    d = unit(pose.forearm)
    up = pose.rot @ np.array([0, 0, 1])

    return frame(-d, up)


def wrist_section(pose, fr, y, fitted):
    if not fitted:
        s = min(1.0, max(0.0, (-y - 0.004) / 0.05))
        r = slerp_rot(pose.rot, fr, s)
        p = pose.wrist + slerp_rot(pose.rot, fr, s * 0.5) @ np.array([0.0015, y, 0.0])
        return p, r

    s = min(1.0, max(0.0, (-y - 0.006) / 0.045))
    s = s * s * (3 - 2 * s)
    r = slerp_rot(pose.rot, fr, s)
    mid = slerp_rot(pose.rot, fr, s * 0.5)
    p = pose.to_world((0.002, -0.006, 0)) + mid @ np.array([0, y + 0.006, 0])
    return p, r


def cuff_stations(pose, fitted=False):
    fr = forearm_rot(pose)
    st = []

    sections = [(-0.006, PALM[0][1], PALM[0][2]), *CUFF[1:]] if fitted else CUFF
    for y, w, t in sections:
        p, r = wrist_section(pose, fr, y, fitted)
        st.append((p, r, w / 2, t / 2))

    return st


def strap_stations(pose, fitted=False):
    fr = forearm_rot(pose)
    st = []

    for y in (-0.014, -0.022, -0.030, -0.038):
        p, r = wrist_section(pose, fr, y, fitted)
        w = np.interp(-y, [-c[0] for c in CUFF], [c[1] for c in CUFF])
        t = np.interp(-y, [-c[0] for c in CUFF], [c[2] for c in CUFF])
        bulge = 0.0045 if y in (-0.022, -0.030) else 0.0026
        st.append((p, r, w / 2 + bulge, t / 2 + bulge))

    return st


def sleeve_stations(pose, length=0.64, fitted=False):
    fr = forearm_rot(pose)
    base = pose.wrist + slerp_rot(pose.rot, fr, 0.5) @ np.array([0.0015, -0.040, 0.0])
    d = fr @ np.array([0, -1, 0])
    st = []
    hem = [
        (-0.012, 0.026, 0.021, 0.0),
        (0.008, 0.030, 0.024, 0.0),
        (0.020, 0.0365, 0.030, 0.0),
        (0.030, 0.0455, 0.039, 0.0),
    ]
    folds = [
        (0.045, 0.0475, 0.005, 0.10),
        (0.075, 0.0465, -0.002, -0.06),
        (0.105, 0.0515, 0.006, 0.14),
        (0.140, 0.0505, -0.002, -0.10),
        (0.180, 0.0555, 0.005, 0.08),
        (0.230, 0.0565, -0.001, -0.12),
        (0.300, 0.0615, 0.004, 0.06),
        (0.400, 0.0660, 0.0, -0.04),
        (length, 0.0690, 0.0, 0.0),
    ]

    if fitted:
        # Fit the opening to the cuff and taper the sleeve gradually.
        base, fr = wrist_section(pose, fr, -0.055, True)
        d = fr @ np.array([0, -1, 0])
        hem = [
            (-0.004, 0.036, 0.028, 0.0),
            (0.007, 0.039, 0.030, 0.0),
            (0.018, 0.0415, 0.033, 0.0),
            (0.033, 0.044, 0.037, 0.0),
        ]
        folds[0:3] = [
            (0.053, 0.046, 0.001, 0.02),
            (0.082, 0.048, -0.001, -0.025),
            (0.115, 0.051, 0.002, 0.04),
        ]

    for s, w, t, twist in hem:
        st.append((base + d * s, fr @ ry(twist), w, t))

    for s, w, lump, twist in folds:
        side = fr @ np.array([lump * 0.6, 0.0, -abs(lump) * 0.4])
        st.append((base + d * s + side, fr @ ry(twist), w + lump, w * 0.86 - lump * 0.5))

    return st


def pad_mesh(m, pose):
    st = []

    for x in np.linspace(-0.040, 0.037, 9):
        y = 0.090 - 0.11 * x * x * 10 + (0.002 if x < 0 else -0.004 * (x / 0.037))
        z = np.interp(y, [p[0] for p in PALM], [p[2] / 2 + p[3] for p in PALM]) + 0.0035 - 140 * x * x * 0.01
        r = pose.rot @ rz(-math.pi / 2)
        st.append((pose.to_world((x, y, z)), r, 0.0115, 0.0036))

    m.tube("pad", st, 8, cap_end=True, cap_start=True, power=3.2)


def tab_mesh(m, pose, fitted=False):
    fr = forearm_rot(pose)
    rot = slerp_rot(pose.rot, fr, 0.45)
    center = pose.wrist + rot @ np.array([0, -0.026, 0])
    if fitted:
        center, rot = wrist_section(pose, fr, -0.026, True)
    st = []

    for x in np.linspace(0.006, 0.040, 4):
        a = (x - 0.006) / 0.034
        zz = 0.026 * math.cos(a * 1.1) + 0.0035
        xx = 0.034 * math.sin(a * 1.1)
        p = center + rot @ np.array([xx + 0.004, 0, zz])
        r = rot @ rz(-math.pi / 2) @ ry(-a * 1.1)
        st.append((p, r, 0.0105, 0.0022))

    m.tube("tab", st, 8, cap_end=True, cap_start=True, power=4.0)


def join_thumb(m, palm, thumb):
    # Open the radial side of the palm for the thumb web. Ten boundary
    # edges match the thumb's existing cross section and keep its UV chart.
    removed = {palm["first_face"] + k * N_PALM + i for k in range(1, 4) for i in range(11, 13)}
    loop = [(1, 11), (1, 12), (1, 13), (2, 13), (3, 13),
            (4, 13), (4, 12), (4, 11), (3, 11), (2, 11)]
    border = [palm["first"] + k * (N_PALM + 1) + i for k, i in loop]
    first = thumb["first"]
    row = N_THUMB + 1
    target = [m.v[first + 2 * row + i] for i in range(N_THUMB)]
    order = [side[k:] + side[:k] for side in (border, border[::-1]) for k in range(len(border))]
    border = min(order, key=lambda curve: sum(np.dot(m.v[i] - p, m.v[i] - p) for i, p in zip(curve, target)))
    for i, root in enumerate(border + border[:1]):
        m.v[first + i] = m.v[root].copy()
        m.v[first + row + i] = 0.37 * m.v[root] + 0.63 * target[i % N_THUMB]
    faces = [(face, part) for i, (face, part) in enumerate(zip(m.f, m.part)) if i not in removed]
    m.f, m.part = map(list, zip(*faces))


def build(pose, with_sleeve=True):
    import vmhandmodel

    m = Mesh()
    fitted = pose.name in ("grip_r", "guard_l", "guard_liner")
    m.weld = fitted

    if pose.name in vmhandmodel.FOREGRIP_POSES:
        vmhandmodel.foregrip_surface(m, pose)
    else:
        palm = m.tube("palm", palm_stations(pose), N_PALM, cap_end=False, cap_start=False, power=2.7)
        for f in FINGERS:
            m.tube(f, finger_stations(pose, f), N_FINGER, power=2.3)
        thumb = m.tube("thumb", thumb_stations(pose), N_THUMB, power=2.3)
        if fitted:
            join_thumb(m, palm, thumb)
        pad_mesh(m, pose)

    m.tube("cuff", cuff_stations(pose, fitted), N_CUFF, cap_end=False, power=2.7 if fitted else 2.4)
    m.tube("strap", strap_stations(pose, fitted), N_CUFF, cap_end=False, power=2.4)
    tab_mesh(m, pose, fitted)

    if with_sleeve:
        m.tube("sleeve", sleeve_stations(pose, fitted=fitted), N_SLEEVE, cap_end=True, cap_start=not fitted, power=2.3, start=math.pi)

    return m


DENSITY = {"sleeve": 0.62, "cuff": 0.85, "strap": 0.85, "tab": 0.85}


def layout(m, pad=0.01, fill=1.12):
    dims = {i["name"]: (i["w"] * DENSITY.get(i["name"], 1.0), i["h"] * DENSITY.get(i["name"], 1.0)) for i in m.islands}
    order = sorted(dims, key=lambda k: -dims[k][1])
    total = sum(w * h for w, h in dims.values())

    for _ in range(40):
        rects, used = shelf(dims, order, 1.0 / math.sqrt(total * fill), pad)

        if used <= 1.0:
            break

        fill *= 1.03

    scale = 1.0 / math.sqrt(total * fill)

    return rects, scale


def shelf(dims, order, scale, pad):
    rects = {}
    x = y = row_h = 0.0

    for name in order:
        w, h = dims[name][0] * scale, dims[name][1] * scale

        if x + w > 1.0:
            x = 0.0
            y += row_h + pad
            row_h = 0.0

        rects[name] = (x, y, w, h)
        x += w + pad
        row_h = max(row_h, h)

    return rects, y + row_h


def _old_layout(m, pad=0.012):
    order = sorted(range(len(m.islands)), key=lambda i: -m.islands[i]["h"])
    total = sum(i["w"] * i["h"] for i in m.islands)
    scale = 1.0 / math.sqrt(total * 1.32)
    rects = {}
    x = y = row_h = 0.0

    for idx in order:
        isl = m.islands[idx]
        w, h = isl["w"] * scale, isl["h"] * scale

        if x + w > 1.0:
            x = 0.0
            y += row_h + pad
            row_h = 0.0

        rects[isl["name"]] = (x, y, w, h)
        x += w + pad
        row_h = max(row_h, h)

    fit = 1.0 / max(1.0, y + row_h)

    return {k: (a * fit, b * fit, c * fit, d * fit) for k, (a, b, c, d) in rects.items()}, scale * fit


def apply_layout(m, rects):
    uv = list(m.uv)

    for isl in m.islands:
        x, y, w, h = rects[isl["name"]]

        for i in range(isl["first"], isl["last"]):
            u, v = m.uv[i]
            uv[i] = (x + u * w, y + v * h)

    return uv


def mirror(m):
    v = [np.array([-p[0], p[1], p[2]]) for p in m.v]
    f = [tuple(reversed(face)) for face in m.f]

    return v, f


def rounded_box_sdf(p, c, rot, half, r):
    q = np.abs(rot.T @ (p - c)) - (np.asarray(half) - r)

    return np.linalg.norm(np.maximum(q, 0)) + min(max(q[0], max(q[1], q[2])), 0) - r


def cylinder_sdf(p, a, b, r):
    ba = b - a
    pa = p - a
    t = np.dot(pa, ba) / np.dot(ba, ba)
    radial = np.linalg.norm(pa - ba * t) - r
    axial = (abs(t - 0.5) - 0.5) * np.linalg.norm(ba)

    return np.linalg.norm(np.maximum([radial, axial], 0)) + min(max(radial, axial), 0)


class Proxy:
    def __init__(self):
        self.shapes = []

    def box(self, c, rot, half, r):
        self.shapes.append(("box", np.asarray(c, float), rot, half, r))

        return self

    def cyl(self, a, b, r):
        self.shapes.append(("cyl", np.asarray(a, float), np.asarray(b, float), r))

        return self

    def sdf(self, p):
        d = 1e9

        for s in self.shapes:
            if s[0] == "box":
                d = min(d, rounded_box_sdf(p, s[1], s[2], s[3], s[4]))
            else:
                d = min(d, cylinder_sdf(p, s[1], s[2], s[3]))

        return d


def seg_clear(proxy, a, b, r, give=0.8):
    for t in (0.15, 0.4, 0.65, 0.9, 1.0):
        if proxy.sdf(a + (b - a) * t) < r * give:
            return False

    return True


def grasp(pose, proxy, f, preset=(0.0, 0.18, 0.12), limits=(1.55, 1.75, 1.2), step=0.03):
    spec = FINGERS[f]
    a = list(preset)
    pose.fingers[f] = a
    radii = [spec["r"] * k for k in (0.95, 0.88, 0.8)]

    def clear(from_k):
        pts, _ = finger_joints(pose, f)

        return all(seg_clear(proxy, pts[k], pts[k + 1], radii[k]) for k in range(from_k, 3))

    for k in range(3):
        while a[k] < limits[k]:
            a[k] += step
            pose.fingers[f] = a

            if not clear(k):
                a[k] -= step
                break

        pose.fingers[f] = a

    a[2] = max(a[2], a[1] * 0.45)
    pose.fingers[f] = a

    return a


def reach(pose, f, target, ranges):
    best = None

    for a0 in np.arange(*ranges[0]):
        for a1 in np.arange(*ranges[1]):
            for a2 in np.arange(*ranges[2]):
                pose.fingers[f] = [a0, a1, a2]
                pts, rots = finger_joints(pose, f)
                tip = pts[3] - rots[2] @ np.array([0, 0.006, 0.006])
                d = np.linalg.norm(tip - target)

                if best is None or d < best[0]:
                    best = (d, [a0, a1, a2])

    pose.fingers[f] = best[1]

    return best


def thumb_fit(pose, proxy, target, grid):
    best = None

    for yaw in np.arange(*grid[0]):
        for pitch in np.arange(*grid[1]):
            for roll in np.arange(*grid[2]):
                for a1 in np.arange(*grid[3]):
                    for a2 in np.arange(*grid[4]):
                        pose.thumb = [yaw, pitch, roll, a1, a2]
                        pts, rots = thumb_joints(pose)
                        rr = THUMB["r"]
                        pen = 0.0

                        for k in (1, 2):
                            for t in (0.3, 0.7, 1.0):
                                d = proxy.sdf(pts[k] + (pts[k + 1] - pts[k]) * t)
                                pen += max(0.0, rr[k] * 0.85 - d)

                        tip = pts[3]
                        cost = np.linalg.norm(tip - target) + pen * 4

                        if best is None or cost < best[0]:
                            best = (cost, [yaw, pitch, roll, a1, a2])

    pose.thumb = best[1]

    return best


def palm_pen(pose, proxy):
    worst = 0.0

    for st in palm_stations(pose):
        p, rot, w, t = st

        for x, z in ring2d(16, w, t, 2.7):
            q = p + rot @ np.array([x, 0, z])
            worst = min(worst, proxy.sdf(q))

    return worst
