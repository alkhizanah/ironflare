NAME = "F1 test"
LENGTH = 4.29
WHEEL_R = 0.325
TYRE_W = 0.28
AXLES = (0.82, 3.54)
PAINT = "car_white"
DARK = "carbon"
ACCENT = "car_red"
RIM = "rim_dark"
CALIPER = "car_red"

BODY_U = (0.0, 0.07, 0.25, 0.5, 0.82, 1.1, 1.4, 1.8, 2.2, 2.6, 3.0, 3.3, 3.54, 3.85, 4.12, 4.29)
CABIN_U = (1.16, 1.32, 1.62, 1.92, 2.22, 2.52, 2.82, 3.08, 3.3, 3.44)

ZB = ((0, 0.2), (0.07, 0.15), (0.25, 0.14), (4.0, 0.15), (4.2, 0.24), (4.29, 0.3))
W = ((0, 0.66), (0.07, 0.77), (0.25, 0.85), (0.5, 0.89), (0.82, 0.91), (3.6, 0.91), (4.0, 0.88), (4.2, 0.83), (4.29, 0.79))
ZSH = ((0, 0.32), (0.07, 0.35), (0.25, 0.41), (0.82, 0.53), (1.4, 0.54), (2.2, 0.55), (3.0, 0.6), (3.54, 0.64), (4.29, 0.65))
ZF = ((0, 0.42), (0.07, 0.49), (0.25, 0.6), (0.5, 0.73), (0.82, 0.8), (1.1, 0.79), (1.4, 0.76), (2.2, 0.76), (3.0, 0.81), (3.54, 0.87), (4.0, 0.87), (4.29, 0.85))
ZH = ((0, 0.42), (0.07, 0.47), (0.25, 0.53), (0.5, 0.59), (0.82, 0.63), (1.1, 0.66), (1.4, 0.71), (2.2, 0.74), (3.0, 0.79), (3.3, 0.84), (3.54, 0.86), (4.29, 0.86))
WH = ((0, 0.3), (0.25, 0.36), (0.82, 0.44), (1.1, 0.5), (1.4, 0.6), (2.2, 0.72), (3.0, 0.7), (3.54, 0.62), (4.29, 0.56))

ROOF = ((1.16, 0.73), (1.32, 0.82), (1.62, 0.97), (1.92, 1.08), (2.22, 1.135), (2.52, 1.145), (2.82, 1.11), (3.08, 1.03), (3.3, 0.95), (3.44, 0.9))
BELT = ((1.16, 0.69), (1.32, 0.72), (1.62, 0.745), (2.22, 0.765), (2.82, 0.79), (3.08, 0.83), (3.44, 0.865))
WB = ((1.16, 0.56), (1.32, 0.66), (1.62, 0.75), (1.92, 0.8), (2.22, 0.83), (2.52, 0.83), (2.82, 0.8), (3.08, 0.73), (3.3, 0.64), (3.44, 0.56))
WR = ((1.16, 0.4), (1.32, 0.43), (1.62, 0.46), (1.92, 0.49), (2.22, 0.51), (2.52, 0.51), (2.82, 0.49), (3.08, 0.44), (3.3, 0.39), (3.44, 0.35))

BODY_CREASES = {2: 0.6, 4: 0.85, 8: 1.0}
BODY_RING_CREASES = [(0, 0, 4, 1.0), (-1, 0, 10, 1.0), (-2, 6, 10, 0.7)]
CABIN_CREASES = {2: 1.0, 3: 1.0}
CABIN_RING_CREASES = [(0, 0, 5, 1.0), (-1, 0, 5, 1.0)]

HOOD_PANEL = ((0.06, 0.26), (1.25, 0.5))
LAMP_BAY = (0.1, 0.56, 0.82)
LAMPS = ((0.34, 0.5), (0.31, 0.68))
FLASH = ((1.95, 0.27), (3.9, 0.66))
FLASH_FRONT = (0.62, 1.0)
STRIPE = 0.028
INTAKE = (2.45, 3.05, 0.05, 0.16)
INDICATOR = (0.3, 0.345, 0.36, 0.58)
DECK_VENT = (3.5, 4.08, 0.42)
TAIL_LAMPS = ((0.52, 0.6), (0.68, 0.6))


def at(table, u):
    if u <= table[0][0]:
        return table[0][1]

    for (u0, v0), (u1, v1) in zip(table, table[1:]):
        if u <= u1:
            t = (u - u0) / (u1 - u0)
            t = t * t * (3 - 2 * t)

            return v0 + (v1 - v0) * t

    return table[-1][1]


def body_stations():
    out = []

    for u in BODY_U:
        zb, w, zsh, zf, zh, wh = (at(t, u) for t in (ZB, W, ZSH, ZF, ZH, WH))
        p2 = zb + min(0.05, 0.25 * (zsh - zb))
        p3 = max(zb + 0.6 * (zsh - zb), p2 + 0.01)
        crown = w - 0.1
        inner = max(wh + 0.05, crown - 0.06)
        out.append((u, [
            (0, zb),
            (w - 0.16, zb),
            (w - 0.03, p2),
            (w, p3),
            (w + 0.01, zsh),
            (w - 0.02, zsh + (zf - zsh) * 0.6),
            (crown, zf),
            (inner, zf - 0.015),
            (wh, zh + 0.03),
            (wh * 0.5, zh),
            (0, zh),
        ]))

    return out


def cabin_stations():
    out = []

    for u in CABIN_U:
        roof, belt, wb, wr = (at(t, u) for t in (ROOF, BELT, WB, WR))
        out.append((u, [
            (0, belt - 0.1),
            (wb, belt - 0.1),
            (wb, belt),
            (wr, roof - 0.045),
            (wr * 0.5, roof),
            (0, roof + 0.004),
        ]))

    return out


def dress(v, Y, body, cabin):
    import bmesh
    from mathutils import Matrix, Vector
    from mathutils.bvhtree import BVHTree

    k, lpm, c = v.k, v.lpm, v.c
    half_l = LENGTH / 2

    def U(y):
        return y + half_l

    def bisect(ob, planes):
        bm = bmesh.new()
        bm.from_mesh(ob.data)

        for co, no in planes:
            geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
            bmesh.ops.bisect_plane(bm, geom=geom, plane_co=co, plane_no=Vector(no).normalized())

        bm.to_mesh(ob.data)
        bm.free()

    def xplane(u0, x0, u1, x1):
        out = []

        for sx in (-1, 1):
            out.append((Vector((sx * x0, Y(u0), 0)), (Y(u1) - Y(u0), -sx * (x1 - x0), 0)))

        return out

    def zline(u0, z0, u1, z1):
        return (Vector((0, Y(u0), z0)), (0, -(z1 - z0), u1 - u0))

    (pu0, px0), (pu1, px1) = HOOD_PANEL

    def panel_x(u):
        return px0 + (px1 - px0) * (u - pu0) / (pu1 - pu0)

    (fu0, fz0), (fu1, fz1) = FLASH

    def flash_z(u):
        return fz0 + (fz1 - fz0) * (u - fu0) / (fu1 - fu0)

    bu0, bu1, bx1 = LAMP_BAY
    gap = 0.07
    iu0, iu1, iz0, iz1 = INTAKE
    nz0, nz1, nx0, nx1 = INDICATOR
    du0, du1, dx = DECK_VENT
    planes = []
    planes += xplane(pu0, px0, pu1, px1)
    planes += xplane(pu0, px0 + gap, pu1, px1 + gap)
    planes += [(Vector((0, Y(u), 0)), (0, 1, 0)) for u in (pu0, bu0, bu1, iu0, iu1, du0, du1)]
    planes += [(Vector((sx * x, 0, 0)), (1, 0, 0)) for x in (bx1, nx0, nx1, dx) for sx in (-1, 1)]
    ff_du, ff_dz = FLASH_FRONT
    planes += [zline(fu0, fz0, fu1, fz1), zline(fu0, fz0 - STRIPE, fu1, fz1 - STRIPE), zline(fu0, fz0, fu0 + ff_du, fz0 + ff_dz)]
    planes += [zline(fu0, fz0 + iz0, fu1, fz1 + iz0), zline(fu0, fz0 + iz1, fu1, fz1 + iz1)]
    planes += [(Vector((0, 0, z)), (0, 0, 1)) for z in (nz0, nz1, 0.27, at(ZF, LENGTH) - 0.1)]
    bisect(body, planes)

    def region(cc, n):
        u = U(cc.y)
        x = abs(cc.x)
        zf = at(ZF, u)

        if n.z < -0.35:
            return DARK

        if n.y < -0.35 and u < 0.35:
            if cc.z < 0.27:
                return DARK

            if nz0 < cc.z < nz1 and nx0 < x < nx1:
                return "car_amber"

        if n.y > 0.45 and u > 4.0 and cc.z < zf - 0.1:
            return DARK

        if n.z > 0.2 and pu0 < u < pu1 and x < panel_x(u):
            return DARK

        if n.z > 0.15 and bu0 < u < bu1 and panel_x(u) + gap < x < bx1:
            return DARK

        if n.z > 0.5 and du0 < u < du1 and x < dx:
            return DARK

        if abs(n.x) > 0.35 and fu0 - 0.3 < u < fu1 + 0.3:
            fz = flash_z(u)

            if iu0 < u < iu1 and fz + iz0 < cc.z < fz + iz1 and abs(n.x) > 0.6:
                return "void"

            ahead = u < fu0 + (cc.z - fz0) * ff_du / ff_dz

            if fz < cc.z and abs(n.x) > 0.5 and not ahead:
                return DARK

            if fz - STRIPE < cc.z <= fz and u > fu0:
                return ACCENT

        return PAINT

    me = body.data
    attr = me.attributes["lpm_color"]

    for poly in me.polygons:
        attr.data[poly.index].value = c(region(poly.center, poly.normal))

    bisect(cabin, [(Vector((0, Y(u), 0)), (0, 1, 0)) for u in (1.98, 2.92)])
    me = cabin.data
    attr = me.attributes["lpm_color"]

    for poly in me.polygons:
        u = U(poly.center.y)

        x = abs(poly.center.x)
        edge = ((x - at(WR, u)) ** 2 + (poly.center.z - at(ROOF, u) + 0.045) ** 2) ** 0.5

        if poly.center.z < at(BELT, u) + 0.006:
            col = DARK
        elif poly.normal.z > 0.45 and 1.98 < u < 2.92:
            col = PAINT
        else:
            col = "glass"

        attr.data[poly.index].value = c(col)

    frame = set()
    crease = me.attributes.get("crease_edge")

    if crease is not None:
        for e in me.edges:
            if crease.data[e.index].value > 0.99:
                mid = (me.vertices[e.vertices[0]].co + me.vertices[e.vertices[1]].co) / 2

                if mid.z > at(BELT, U(mid.y)) + 0.12:
                    frame.update(e.vertices)

    for poly in me.polygons:
        if sum(1 for vi in poly.vertices if vi in frame) >= 2 and attr.data[poly.index].value == c("glass"):
            attr.data[poly.index].value = c(DARK)

    dg = bpy_context().evaluated_depsgraph_get()
    tree_body = BVHTree.FromObject(body, dg)
    tree_cabin = BVHTree.FromObject(cabin, dg)
    parts = [body, cabin]

    def place(ob, point, normal, lift=0.0):
        rot = normal.to_track_quat("Z", "Y").to_matrix().to_4x4()
        ob.data.transform(Matrix.Translation(point + normal * lift) @ rot)
        parts.append(ob)

    def hit(tree, origin, direction):
        loc, nor, _, _ = tree.ray_cast(Vector(origin), Vector(direction).normalized())

        return loc, nor

    for sx in (-1, 1):
        for u, x in LAMPS:
            loc, nor = hit(tree_body, (sx * x, Y(u), 2), (0, 0, -1))

            if loc is None:
                continue

            ring = lpm.prism("lamp_ring", 20, 0.092, 0.02, (0, 0, 0), c("rim_dark"))
            place(ring, loc, nor, -0.004)
            lens = lpm.lathe("lamp", [(0.078, 0.0), (0.074, 0.018), (0.042, 0.032), (0.0, 0.035)], 20, (0, 0, 0), c("headlight"))
            place(lens, loc, nor, 0.0)

        mu = 1.74
        belt = at(BELT, mu)
        mx = at(WB, mu)
        mz = belt + 0.09
        loc, nor = hit(tree_cabin, (sx * 2, Y(mu), mz), (-sx, 0, 0))
        root = abs(loc.x) if loc is not None else mx
        reach = root + 0.15
        pod = k.beveled_box("mirror", (0.075, 0.17, 0.1), (sx * reach, Y(mu), mz - 0.035), c(DARK), bevel=0.03)
        parts.append(pod)
        stalk = k.beveled_box("stalk", (reach - root + 0.04, 0.05, 0.035), (sx * (root + reach) / 2, Y(mu + 0.03), mz - 0.01), c(DARK), bevel=0)
        parts.append(stalk)

        loc, nor = hit(tree_body, (sx * 2, Y(1.22), 0.56), (-sx, 0, 0))

        if loc is not None:
            rep = lpm.prism("repeater", 12, 0.028, 0.012, (0, 0, 0), c("car_amber"))
            place(rep, loc, nor, -0.004)

        for x, z in TAIL_LAMPS:
            loc, nor = hit(tree_body, (sx * x, Y(LENGTH + 1), z), (0, -1, 0))

            if loc is None:
                continue

            lamp = lpm.lathe("tail", [(0.07, 0.0), (0.066, 0.012), (0.0, 0.016)], 18, (0, 0, 0), c("taillight"))
            place(lamp, loc, nor, 0.0)

    loc, nor = hit(tree_cabin, (0, Y(2.62), 2), (0, 0, -1))

    if loc is not None:
        sc = k.beveled_box("scoop", (0.26, 0.46, 0.07), (0, Y(2.62), loc.z - 0.025), c(DARK), bevel=0.03, taper_top=(0.8, 0.85))
        parts.append(sc)
        mouth = k.beveled_box("mouth", (0.2, 0.02, 0.035), (0, Y(2.62) - 0.235, loc.z + 0.002), c("void"), bevel=0)
        parts.append(mouth)

    return parts


def bpy_context():
    import bpy

    return bpy.context
