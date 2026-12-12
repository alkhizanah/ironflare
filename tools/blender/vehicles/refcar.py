import colorsys
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import vkit as v

k = v.k
lpm = v.lpm
c = v.c
bpy = v.bpy
np = __import__("numpy")
OUT = os.environ.get("OUT", "/tmp/refcar")
M = json.load(open(os.environ["MEASURE"]))
SHEET = os.environ["SHEET"]
BOXES = json.loads(os.environ["BOXES"])
AXLES = [float(a) for a in os.environ.get("AXLES", "1.15 3.98").split()]
R = float(os.environ.get("WHEEL_R", "0.366"))
PAINT = os.environ.get("PAINT", "car_orange")
L = M["length"]
STATIONS = int(os.environ.get("STATIONS", "72"))
RINGS = int(os.environ.get("RINGS", "22"))
RIDE = 0.12


def Y(u):
    return u - L / 2


def sample(table, x):
    xs = [a for a, _ in table]
    ys = [b for _, b in table]

    return float(np.interp(x, xs, ys))


def smooth(values, k_):
    out = []

    for i in range(len(values)):
        w = values[max(0, i - k_): i + k_ + 1]
        out.append(sum(w) / len(w))

    return out


def front_profile():
    rows = sorted(M["front"])
    body = M["body_half"]
    zs = [z for z, _ in rows]
    ws = [min(w, body) for _, w in rows]
    peak = max(range(len(ws)), key=lambda i: (ws[i], -zs[i]))

    for i in range(peak + 1, len(ws)):
        ws[i] = min(ws[i], ws[i - 1])

    return list(zip(zs, smooth(ws, 2)))


def area(poly):
    return abs(sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1]))) / 2


FRONT = front_profile()
ROOF = list(zip([u for u, _ in M["roof"]], smooth([z for _, z in M["roof"]], 7)))
HALF = list(zip([u for u, _ in M["half"]], smooth([min(w, M["body_half"]) for _, w in M["half"]], 6)))
M["side_dark"] = [p for p in M["side_dark"] if area(p) > 0.03]
M["top_dark"] = [p for p in M["top_dark"] if area(p) > 0.03]


def belly(u):
    b = sample(M["belly"], u)

    for a in AXLES:
        if abs(u - a) < R * 1.25:
            return RIDE

    return max(b, RIDE)


def section(u):
    top = sample(ROOF, u)
    bot = min(belly(u), top - 0.05)
    w = sample(HALF, u)
    pts = [(0.0, bot)]

    for i in range(1, RINGS):
        t = 0.5 - 0.5 * math.cos(math.pi * i / RINGS)
        z = bot + (top - bot) * t
        e = abs(2 * t - 1)
        bulge = (1 - e ** 3.2) ** (1 / 3.2)
        x = min(w * (0.9 + 0.1 * bulge), sample(FRONT, z))
        pts.append((max(x, 0.01), z))

    pts.append((0.0, top))

    return pts


def body():
    us = [L * (0.5 - 0.5 * math.cos(math.pi * i / (STATIONS - 1))) for i in range(STATIONS)]
    us[0] += 0.004
    us[-1] -= 0.004

    return v.loft("body", [(Y(u), section(u)) for u in us], c(PAINT))


def load_sheet():
    img = bpy.data.images.load(SHEET)
    w, h = img.size
    arr = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)[::-1]

    return arr


def classify(rgb):
    r, g, b = [float(x) for x in rgb[:3]]
    hh, s, vv = colorsys.rgb_to_hsv(r, g, b)
    deg = hh * 360

    if vv > 0.82 and s < 0.22:
        return "headlight"

    if s > 0.5 and (deg < 12 or deg > 340) and vv > 0.35:
        return "taillight"

    if s > 0.35 and 12 <= deg <= 48 and vv > 0.35:
        return PAINT

    if vv < 0.36:
        return "carbon"

    return None


def inside(pt, poly):
    x, y = pt
    hit = False

    for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1]):
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
            hit = not hit

    return hit


def facing(n):
    ax, ay, az = abs(n.x), abs(n.y), abs(n.z)

    if ax >= ay and ax >= az * 0.9:
        return "side"

    if az >= ay:
        return "top"

    return "front" if n.y < 0 else "rear"


def cut_outlines(ob):
    import bmesh
    from mathutils import Vector

    bm = bmesh.new()
    bm.from_mesh(ob.data)
    jobs = []

    for poly in M["side_dark"]:
        for (u0, z0), (u1, z1) in zip(poly, poly[1:] + poly[:1]):
            jobs.append(("side", (u0, z0), (u1, z1)))

    for poly in M["top_dark"]:
        for (u0, x0), (u1, x1) in zip(poly, poly[1:] + poly[:1]):
            jobs.append(("top", (u0, x0), (u1, x1)))

    belt = M["height"] * 0.66
    canopy = [p for p in M["side_dark"] if max(z for _, z in p) > M["height"] * 0.85]
    us = [u for p in canopy for u, _ in p]

    if us:
        geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
        bmesh.ops.bisect_plane(bm, geom=geom, plane_co=Vector((0, 0, belt)), plane_no=Vector((0, 0, 1)))

        for u in (min(us), max(us)):
            geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
            bmesh.ops.bisect_plane(bm, geom=geom, plane_co=Vector((0, Y(u), 0)), plane_no=Vector((0, 1, 0)))

    for view, (a0, b0), (a1, b1) in jobs:
        lo, hi = min(a0, a1) - 0.03, max(a0, a1) + 0.03
        faces = [f for f in bm.faces if lo <= f.calc_center_median().y + L / 2 <= hi and facing(f.normal) == view]

        if not faces:
            continue

        verts = list({v_ for f in faces for v_ in f.verts})
        edges = list({e for f in faces for e in f.edges})
        da, db = a1 - a0, b1 - b0

        if view == "side":
            co, no = Vector((0, Y(a0), b0)), Vector((0, -db, da))
        else:
            co, no = Vector((b0, Y(a0), 0)), Vector((da, -db, 0))

        if no.length < 1e-6:
            continue

        bmesh.ops.bisect_plane(bm, geom=verts + edges + faces, plane_co=co, plane_no=no.normalized())

    bm.to_mesh(ob.data)
    bm.free()


def project(ob, sheet):
    front, rear = BOXES["front"], BOXES["rear"]
    f_mid = (front[0] + front[2]) / 2
    f_ground = front[1] + M["front_ground_px"]
    r_mid = (rear[0] + rear[2]) / 2
    r_ground = rear[1] + M["rear_ground_px"]
    belt = M["height"] * 0.66

    def pick(px_, py_):
        votes = {}

        for dx in range(-2, 3):
            for dy in range(-2, 3):
                y = min(max(int(py_) + dy, 0), sheet.shape[0] - 1)
                x = min(max(int(px_) + dx, 0), sheet.shape[1] - 1)
                cl = classify(sheet[y, x])

                if cl:
                    votes[cl] = votes.get(cl, 0) + 1

        if not votes:
            return PAINT

        best = max(votes, key=votes.get)

        return best if votes[best] >= 15 else PAINT

    canopy = [p for p in M["side_dark"] if max(z for _, z in p) > M["height"] * 0.85]
    us = [u for p in canopy for u, _ in p]
    c0, c1 = (min(us), max(us)) if us else (L * 0.3, L * 0.7)

    def above_belt(u, z, x):
        return c0 <= u <= c1 and z > belt and abs(x) < sample(FRONT, z) * 0.98

    def where(cc, n):
        u = cc.y + L / 2
        view = facing(n)

        if c0 <= u <= c1 and cc.z > belt:
            return "tint"

        if view == "side":
            dark = any(inside((u, cc.z), p) for p in M["side_dark"])

            return ("tint" if cc.z > belt else "carbon") if dark else PAINT

        if view == "top":
            return PAINT

        if view == "front":
            got = pick(f_mid - cc.x / M["front_mpp"], f_ground - cc.z / M["front_mpp"])

            if got == "headlight":
                return got

            return "carbon" if cc.z < 0.36 else PAINT

        got = pick(r_mid + cc.x / M["rear_mpp"], r_ground - cc.z / M["rear_mpp"])

        if got == "taillight":
            return got

        return "carbon" if cc.z < 0.52 else PAINT

    me = ob.data
    attr = me.attributes.get("lpm_color")

    for poly in me.polygons:
        attr.data[poly.index].value = c(where(poly.center.copy(), poly.normal.copy()))


def details(width):
    p = []
    nose_z = 0.10

    p.append(k.beveled_box("splitter", (width * 1.7, 0.30, 0.035), (0, Y(0.10), nose_z), c("carbon"), bevel=0.01))
    p.append(k.beveled_box("diffuser", (width * 1.5, 0.34, 0.06), (0, Y(L - 0.12), 0.13), c("carbon"), bevel=0.01))

    for i in range(5):
        p.append(k.box("fin", (0.03, 0.28, 0.12), ((i - 2) * 0.26, Y(L - 0.14), 0.14), c("carbon")))

    for sx in (-1, 1):
        pipe = lpm.prism("pipe", 14, 0.065, 0.10, (0, 0, 0), c("steel_dark"))
        lpm.rotate(pipe, -90, "X")
        lpm.move(pipe, sx * 0.12, Y(L - 0.06), 0.42)
        p.append(pipe)

    mu = AXLES[0] + 0.95
    mz = sample(ROOF, mu) * 0.0 + M["height"] * 0.66
    mx = sample(HALF, mu)

    for sx in (-1, 1):
        p.append(k.box("mirror_stalk", (0.16, 0.05, 0.05), (sx * (mx - 0.02), Y(mu), mz - 0.02), c("carbon")))
        p.append(k.beveled_box("mirror", (0.15, 0.20, 0.11), (sx * (mx + 0.10), Y(mu - 0.04), mz - 0.04), c(PAINT), bevel=0.03))

    return p


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    ob = body()
    width = max(w for _, w in HALF)
    v.arches(ob, [(Y(a), R) for a in AXLES], R * 1.08, width + 0.02, depth=0.5)
    cut_outlines(ob)
    project(ob, load_sheet())
    car = k.finish("body", [ob] + details(width), ground=False, center=False)
    os.makedirs(OUT, exist_ok=True)
    k.export(car, os.path.join(OUT, "body_dense.glb"))
    track = width - 0.3 / 2 - 0.04
    wheel = v.wheel("wheel", R, 0.30, spokes=10, rim="rim_dark", rim_dark="carbon", style="single")
    k.export(wheel, os.path.join(OUT, "wheel.glb"))
    cal = v.caliper("caliper", R, 0.30, "car_red")
    k.export(cal, os.path.join(OUT, "caliper.glb"))
    print("STATS", json.dumps({"dense_tris": k.stats(car)["tris"], "wheel": k.stats(wheel)["tris"], "dims": k.stats(car)["dims_m"]}))
    print("FLEET", f".front = vec({-track:.3f}, {R:.3f}, {-Y(AXLES[0]):.3f}), .rear = vec({-track:.3f}, {R:.3f}, {-Y(AXLES[1]):.3f})")


main()
