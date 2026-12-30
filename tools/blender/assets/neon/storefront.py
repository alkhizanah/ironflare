import bpy, math, random, sys, os
from pathlib import Path
import subprocess, tempfile

O = os.path.abspath(sys.argv[sys.argv.index("--") + 1]) + os.sep
os.makedirs(O, exist_ok=True)


def reset():
    ACC.clear()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    s.cycles.samples = 12
    s.cycles.use_denoising = False
    s.view_layers[0].cycles.denoising_store_passes = True
    s.cycles.device = "CPU"
    s.render.threads_mode = "FIXED"
    s.render.threads = 2
    s.view_settings.view_transform = "Standard"
    s.view_settings.look = "None"
    s.cycles.max_bounces = 3
    s.cycles.diffuse_bounces = 2
    s.cycles.glossy_bounces = 2
    s.cycles.sample_clamp_indirect = 3
    s.cycles.use_auto_tile = True
    s.cycles.tile_size = 512
    s.cycles.seed = 7
    s.render.image_settings.media_type = "MULTI_LAYER_IMAGE"
    s.render.image_settings.file_format = "OPEN_EXR_MULTILAYER"
    s.render.image_settings.color_depth = "32"
    w = bpy.data.worlds.new("w")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.004, 0.005, 0.009, 1)
    s.world = w
    return s


def mat(c, r=0.7, metal=0, scale=8, amt=0.45, emit=None, power=0, glass=False):
    m = bpy.data.materials.new("m")
    m.use_nodes = True
    n = m.node_tree.nodes
    l = m.node_tree.links
    b = n["Principled BSDF"]
    if emit:
        b.inputs["Base Color"].default_value = (0, 0, 0, 1)
        b.inputs["Emission Color"].default_value = (*emit, 1)
        b.inputs["Emission Strength"].default_value = power
        return m
    t = n.new("ShaderNodeTexCoord")
    z = n.new("ShaderNodeTexNoise")
    z.inputs["Scale"].default_value = scale
    z.inputs["Detail"].default_value = 3
    z.inputs["Roughness"].default_value = 0.7
    q = n.new("ShaderNodeValToRGB")
    q.color_ramp.elements[0].position = 0.3
    q.color_ramp.elements[1].position = 0.72
    q.color_ramp.elements[0].color = (*[k * (1 - amt) for k in c], 1)
    q.color_ramp.elements[1].color = (*[min(1, k * (1 + amt * 0.5)) for k in c], 1)
    u = n.new("ShaderNodeBump")
    u.inputs["Strength"].default_value = 0.11
    u.inputs["Distance"].default_value = 0.02
    l.new(t.outputs["Object"], z.inputs["Vector"])
    l.new(z.outputs["Fac"], q.inputs["Fac"])
    l.new(q.outputs["Color"], b.inputs["Base Color"])
    l.new(z.outputs["Fac"], u.inputs["Height"])
    l.new(u.outputs["Normal"], b.inputs["Normal"])
    b.inputs["Roughness"].default_value = r
    b.inputs["Metallic"].default_value = metal
    return m


ACC = {}
TURN = [None]


def add(m, v, f, smooth=False):
    if TURN[0]:
        g, ox, oy = TURN[0]
        cg, sg = math.cos(g), math.sin(g)
        v = [(ox + x * cg - y * sg, oy + x * sg + y * cg, z) for x, y, z in v]
    a = ACC.setdefault(m.name, [m, [], [], []])
    n = len(a[1])
    a[1] += v
    a[2] += [tuple(i + n for i in q) for q in f]
    a[3] += [smooth and len(q) == 4 for q in f]


def flush():
    for m, v, f, k in ACC.values():
        d = bpy.data.meshes.new("g")
        d.from_pydata(v, [], f)
        d.materials.append(m)
        for p, q in zip(d.polygons, k):
            p.use_smooth = q
        o = bpy.data.objects.new("g", d)
        bpy.context.scene.collection.objects.link(o)
    ACC.clear()


def fbox(x0, y0, z0, x1, y1, z1, m):
    add(
        m,
        [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)],
        [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)],
    )


def fcyl(x, y, z, r, h, m, v=10):
    P = [
        (x + r * math.cos(6.28318 * i / v), y + r * math.sin(6.28318 * i / v), z + q) for q in (0, h) for i in range(v)
    ]
    add(m, P, [(i, (i + 1) % v, v + (i + 1) % v, v + i) for i in range(v)] + [tuple(range(v, 2 * v))], True)


def box(x0, y0, z0, x1, y1, z1, m, bev=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
    o = bpy.context.object
    o.scale = (x1 - x0, y1 - y0, z1 - z0)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    o.data.materials.append(m)
    if bev:
        b = o.modifiers.new("b", "BEVEL")
        b.width = bev
        b.segments = 2
    return o


def cyl(x, y, z, r, h, m, v=14, top=None):
    bpy.ops.mesh.primitive_cone_add(
        vertices=v, radius1=r, radius2=r if top is None else top, depth=h, location=(x, y, z + h / 2)
    )
    o = bpy.context.object
    o.data.materials.append(m)
    for p in o.data.polygons:
        p.use_smooth = len(p.vertices) < 5
    return o


def ball(x, y, z, r, m):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=8, radius=r, location=(x, y, z))
    o = bpy.context.object
    o.data.materials.append(m)
    for p in o.data.polygons:
        p.use_smooth = True
    return o


def area(x, y, z, sx, sy, c, p, rot=(0, 0, 0)):
    d = bpy.data.lights.new("a", "AREA")
    d.shape = "RECTANGLE"
    d.size = sx
    d.size_y = sy
    d.color = c
    d.energy = p
    o = bpy.data.objects.new("a", d)
    o.location = (x, y, z)
    o.rotation_euler = rot
    bpy.context.scene.collection.objects.link(o)


def point(x, y, z, c, p, r=0.05):
    d = bpy.data.lights.new("p", "POINT")
    d.color = c
    d.energy = p
    d.shadow_soft_size = r
    o = bpy.data.objects.new("p", d)
    o.location = (x, y, z)
    bpy.context.scene.collection.objects.link(o)


def cam(w, h, px, py, back=3.2, name="x"):
    flush()
    s = bpy.context.scene
    c = bpy.data.cameras.new("c")
    o = bpy.data.objects.new("c", c)
    o.location = (0, -back, h * 0.52)
    o.rotation_euler = (math.pi / 2, 0, 0)
    s.collection.objects.link(o)
    s.camera = o
    c.sensor_width = 36
    c.sensor_fit = "HORIZONTAL"
    c.lens = 36 * back / w
    s.render.resolution_x = px
    s.render.resolution_y = py
    s.render.resolution_percentage = 100
    c.shift_y = (h / 2 - h * 0.52) / w
    s.render.filepath = str(scratch / "image.exr")
    bpy.ops.render.render(write_still=True)


def room(w, h, d, wall, floor, ceil=None):
    t = 0.1
    box(-w / 2 - t, 0, -t, w / 2 + t, d + t, 0, floor)
    box(-w / 2 - t, 0, h, w / 2 + t, d + t, h + t, ceil or wall)
    box(-w / 2 - t, 0, 0, -w / 2, d + t, h, wall)
    box(w / 2, 0, 0, w / 2 + t, d + t, h, wall)
    box(-w / 2 - t, d, 0, w / 2 + t, d + t, h, wall)


GOODS = [
    (0.30, 0.05, 0.04),
    (0.05, 0.12, 0.22),
    (0.28, 0.18, 0.05),
    (0.05, 0.16, 0.09),
    (0.35, 0.33, 0.28),
    (0.12, 0.05, 0.16),
    (0.22, 0.10, 0.04),
    (0.02, 0.03, 0.04),
    (0.36, 0.26, 0.12),
]
TRIM = [
    (0.62, 0.58, 0.48),
    (0.55, 0.10, 0.07),
    (0.08, 0.24, 0.34),
    (0.60, 0.42, 0.08),
    (0.04, 0.05, 0.06),
    (0.10, 0.32, 0.20),
]


def flask(x, y, z, w, h, mat, cap, wrap, trim):
    rings = [
        (0, 0.35),
        (0.018, 0.414),
        (0.057, 0.45),
        (0.53, 0.45),
        (0.59, 0.44),
        (0.64, 0.38),
        (0.695, 0.247),
        (0.74, 0.168),
        (0.902, 0.159),
        (0.917, 0.187),
    ]
    facets = 14
    vs = [
        (x + w * rad * math.cos(math.tau * i / facets), y + w * rad * math.sin(math.tau * i / facets), z + h * at)
        for at, rad in rings
        for i in range(facets)
    ]
    faces = []
    for j in range(len(rings) - 1):
        for i in range(facets):
            a = j * facets + i
            b = j * facets + (i + 1) % facets
            faces.append((a, b, b + facets, a + facets))
    add(mat, vs, faces, True)
    fcyl(x, y, z + h * 0.917, w * 0.202, h * 0.072, cap, 14)
    fcyl(x, y, z + h * 0.87, w * 0.182, h * 0.024, trim, 14)
    fcyl(x, y, z + h * 0.125, w * 0.456, h * 0.355, wrap, 14)
    for at in (0.136, 0.434):
        fcyl(x, y, z + h * at, w * 0.461, h * 0.025, trim, 14)
    fbox(x - w * 0.089, y - w * 0.469, z + h * 0.239, x + w * 0.089, y - w * 0.45, z + h * 0.362, cap)


def carton(x, y, z, w, h, m, l, c, r):
    a = x + 0.006
    b = x + w - 0.006
    fbox(a, y, z, b, y + w * 0.93, z + h, m)
    fbox(a + 0.002, y - 0.002, z + h * 0.10, b - 0.002, y, z + h * 0.78, l)
    fbox(a + 0.002, y - 0.003, z + h * 0.71, b - 0.002, y - 0.001, z + h * 0.748, r)
    fbox(a + 0.002, y - 0.003, z + h * 0.17, b - 0.002, y - 0.001, z + h * 0.195, r)
    fbox(a + w * 0.09, y - 0.004, z + h * 0.34, b - w * 0.09, y - 0.003, z + h * 0.59, c)
    fbox(a, y - 0.001, z + h * 0.94, b, y + w * 0.93, z + h * 0.98, c)
    fbox(a + w * 0.13, y - 0.005, z + h * 0.395, b - w * 0.13, y - 0.004, z + h * 0.43, r)


def can(x, y, z, w, h, m, l, c, trim):
    fcyl(x, y, z, w * 0.452, h, m, 16)
    fcyl(x, y, z + h * 0.20, w * 0.457, h * 0.56, l, 16)
    for at in (0.006, 0.937):
        fcyl(x, y, z + at * h, w * 0.47, h * 0.055, trim, 16)
    for at in (0.25, 0.62):
        fcyl(x, y, z + at * h, w * 0.461, h * 0.065, c, 16)


def stock(x0, x1, y, z, h, R, gm, tm):
    x = x0
    while x < x1 - 0.06:
        k = R.random()
        if k < 0.10:
            x += R.uniform(0.05, 0.18)
            continue
        m = R.choice(gm)
        l = R.choice(tm)
        c = R.choice(tm)
        w = R.uniform(0.058, 0.118)
        t = min(h * 0.94, R.uniform(0.157, 0.34))
        n = R.randint(1, 6)
        dy = R.uniform(0, 0.06)
        form = R.random()
        for i in range(n):
            if x + w > x1:
                break
            q = x + w / 2
            yy = y + dy + R.uniform(-0.008, 0.008)
            if R.random() < 0.07:
                x += w * 1.05
                continue
            if form < 0.38:
                flask(q, yy + w / 2, z, w, t, m, c, l, tm[0])
            elif form < 0.60:
                for j in range(2 if t > 0.2 else 1):
                    can(q, yy + w / 2, z + j * w * 1.15, w, w * 1.1, m, l, c, tm[0])
            elif form < 0.86:
                carton(x + R.uniform(-0.005, 0.005), yy, z, w, t, m, l, c, tm[0])
            else:
                carton(x, yy, z, w, t * 0.9, m, c, l, tm[4])
            x += w * 1.05
        x += R.uniform(0.0, 0.025)


def rack(x0, x1, y, z0, z1, n, R, gm, tm, m, deep=0.34, back=None, edge=None):
    s = (z1 - z0) / n
    for x in (x0 - 0.03, x1):
        fbox(x, y, z0, x + 0.03, y + deep, z1, m)
    if back:
        fbox(x0, y + deep - 0.01, z0, x1, y + deep, z1, back)
    for i in range(n + 1):
        if i > 0:
            fbox(x0 + 0.012, y + 0.007, z0 + i * s - 0.022, x1 - 0.012, y + 0.059, z0 + i * s - 0.015, strip)
            fbox(x0, y - 0.003, z0 + i * s - 0.009, x1, y, z0 + i * s - 0.003, lip)
        fbox(x0, y, z0 + i * s - 0.014, x1, y + deep, z0 + i * s + 0.014, m)
        if edge and i < n:
            q = x0 + 0.04
            while q < x1 - 0.1:
                k = R.uniform(0.05, 0.10)
                fbox(q, y - 0.006, z0 + i * s - 0.012, q + k, y, z0 + i * s + 0.026, R.choice(edge))
                q += k + R.uniform(0.06, 0.28)
    for i in range(n):
        stock(x0 + 0.02, x1 - 0.02, y + 0.03, z0 + i * s + 0.016, s - 0.06, R, gm, tm)


def shop():
    R = random.Random(5)
    reset()
    w, h, d = 5.0, 3.1, 4.2
    gm = [
        mat(c, 0.22, 0, 14, 0.3)
        for c in GOODS + [(0.4, 0.05, 0.05), (0.04, 0.2, 0.26), (0.02, 0.08, 0.05), (0.26, 0.27, 0.28)]
    ]
    tm = [mat(c, 0.35, 0, 20, 0.3) for c in TRIM]
    wa = mat((0.20, 0.19, 0.17), 0.9, 0, 3, 0.5)
    fl = mat((0.13, 0.13, 0.13), 0.22, 0, 2.5, 0.6)
    met = mat((0.10, 0.10, 0.11), 0.35, 0.7)
    wood = mat((0.11, 0.07, 0.045), 0.6)
    tag = [mat((0.62, 0.60, 0.52), 0.6), mat((0.60, 0.44, 0.08), 0.6)]
    pale = mat((0.24, 0.25, 0.25), 0.6)
    global strip, lip
    strip = mat((0, 0, 0), emit=(1, 0.84, 0.65), power=0.73)
    lip = mat((0.22, 0.23, 0.25), 0.26, 0.58)
    area(0.55, 2.88, 2.35, 2.9, 0.19, (0.74, 0.86, 1), 5.1, (-1.18, 0, 0))
    area(-1.82, 0.42, 2.62, 0.12, 1.63, (0.98, 0.88, 0.69), 6.0)
    room(w + 0.4, h, d, wa, fl, mat((0.08, 0.08, 0.085), 0.9))
    rack(-2.0, 1.6, 3.75, 0.12, 2.55, 6, R, gm, tm, met, 0.38, pale, tag)
    TURN[0] = (math.pi / 2, -2.32, 0.55)
    rack(0, 3.1, -0.02, 0.12, 2.45, 6, R, gm, tm, met, 0.34, pale, tag)
    TURN[0] = None
    TURN[0] = (-math.pi / 2, 2.14, 3.35)
    for k in range(3):
        x = k * 0.92
        fbox(x, 0.0, 0.10, x + 0.04, 0.5, 2.3, met)
        fbox(x + 0.86, 0.0, 0.10, x + 0.90, 0.5, 2.3, met)
        fbox(x, 0.0, 2.12, x + 0.9, 0.5, 2.42, mat((0.10, 0.20, 0.24), 0.4))
        fbox(x, 0.0, 0, x + 0.9, 0.5, 0.12, met)
        rack(x + 0.05, x + 0.85, 0.10, 0.14, 2.10, 5, R, gm, tm, pale, 0.36, mat((0.45, 0.48, 0.50), 0.5))
        fbox(x + 0.80, -0.05, 0.9, x + 0.82, -0.02, 1.5, mat((0.5, 0.5, 0.5), 0.2, 1))
        fbox(x + 0.05, 0.04, 2.06, x + 0.85, 0.07, 2.10, mat((0, 0, 0), emit=(0.75, 0.92, 1), power=7))
    TURN[0] = None
    for y in (0.0 + 2.9, 1.98, 1.06):
        area(2.0, y, 2.02, 0.05, 0.8, (0.70, 0.88, 1), 4.6, (0, -0.5, 0))
    box(-1.75, 1.35, 0, -0.35, 1.85, 0.95, wood, 0.01)
    box(-1.8, 1.3, 0.95, -0.3, 1.9, 1.0, mat((0.20, 0.20, 0.21), 0.25, 0.4), 0.008)
    stock(-1.7, -0.95, 1.42, 1.0, 0.30, R, gm, tm)
    box(-0.85, 1.45, 1.0, -0.47, 1.75, 1.24, met, 0.02)
    box(-0.80, 1.43, 1.10, -0.52, 1.45, 1.21, mat((0, 0, 0), emit=(0.2, 0.8, 0.7), power=1.2))
    for i in range(4):
        fbox(-1.6 + i * 0.3, 1.34, 0.2, -1.36 + i * 0.3, 1.35, 0.8, tm[i % 6])
    fr = [mat(c, 0.35) for c in ((0.35, 0.06, 0.03), (0.34, 0.18, 0.03), (0.14, 0.22, 0.04))]
    for r in range(3):
        box(0.25, 0.45 + r * 0.28, 0.35 + r * 0.22, 1.65, 0.75 + r * 0.28, 0.42 + r * 0.22, wood)
        for k in range(12):
            for q in (0, 1):
                ball(
                    0.33 + k * 0.107 + q * 0.05 + R.uniform(-0.012, 0.012),
                    0.53 + q * 0.11 + r * 0.28 + R.uniform(-0.02, 0.02),
                    0.48 + r * 0.22 + R.uniform(-0.01, 0.03),
                    0.05 + R.uniform(-0.006, 0.006),
                    fr[(k // 4 + r) % 3],
                )
        for k in range(3):
            box(
                0.30 + k * 0.44,
                0.44 + r * 0.28,
                0.36 + r * 0.22,
                0.44 + k * 0.44,
                0.45 + r * 0.28,
                0.45 + r * 0.22,
                tag[k % 2],
            )
    box(0.2, 0.4, 0, 1.7, 1.4, 0.36, wood, 0.01)
    for x, z in ((-2.2, 0.0), (-1.75, 0.0), (-2.05, 0.34)):
        c = mat((0.10 + 0.1 * R.random(), 0.13, 0.10), 0.5)
        for q in range(4):
            fbox(x, 0.12, z + q * 0.085, x + 0.42, 0.16, z + q * 0.085 + 0.06, c)
            fbox(x, 0.46, z + q * 0.085, x + 0.42, 0.50, z + q * 0.085 + 0.06, c)
        stock(x + 0.03, x + 0.40, 0.2, z + 0.02, 0.36, R, gm, tm)
    for x in (-1.4, 1.0):
        for y in (1.0, 2.8):
            box(x - 0.6, y - 0.05, h - 0.12, x + 0.6, y + 0.05, h - 0.07, mat((0, 0, 0), emit=(1, 0.86, 0.62), power=8))
            area(x, y, h - 0.14, 1.2, 0.1, (1, 0.80, 0.52), 15)
    for k in range(9):
        x = -2.1 + k * 0.42 + R.uniform(-0.06, 0.06)
        y = 2.6
        fbox(x - 0.002, y, h - 0.5, x + 0.002, y + 0.004, h, met)
        fbox(x - 0.09, y, h - 0.82 + R.uniform(-0.05, 0.05), x + 0.09, y + 0.02, h - 0.5, R.choice(gm))
        fbox(x - 0.07, y - 0.004, h - 0.68, x + 0.07, y, h - 0.58, R.choice(tm))
    pipe = mat((0.10, 0.10, 0.10), 0.5, 0.5)
    for y in (2.0, 2.25):
        o = cyl(0, y, h - 0.2, 0.05, 5.2, pipe)
        o.rotation_euler = (0, math.pi / 2, 0)
    cam(w, h, 2048, 1280, 4.5, "shop")


def bake(scratch):
    shop()

    def run(*args):
        subprocess.run(args, cwd=scratch, check=True)

    passes = [("beauty", "Combined"), ("alb", "Denoising Albedo"), ("nrm", "Denoising Normal")]
    for output, layer in passes:
        run(
            "oiiotool",
            "--threads",
            "2",
            "image.exr",
            "--subimage",
            "ViewLayer." + layer,
            "--ch",
            "0,1,2",
            "--chnames",
            "R,G,B",
            "-d",
            "float",
            "-o",
            output + ".pfm",
        )
    run(
        "oidnDenoise",
        "-d",
        "cpu",
        "--threads",
        "2",
        "--maxmem",
        "256",
        "--hdr",
        "beauty.pfm",
        "--alb",
        "alb.pfm",
        "--nrm",
        "nrm.pfm",
        "-o",
        "final.pfm",
    )
    run(
        "oiiotool",
        "--threads",
        "2",
        "final.pfm",
        "--mulc",
        "1.23",
        "--colorconvert",
        "linear",
        "sRGB",
        "--ch",
        "R,G,B",
        "-d",
        "uint8",
        "--quality",
        "93",
        "-o",
        O + "store.hd.jpg",
    )


with tempfile.TemporaryDirectory(dir=os.environ["TMPDIR"]) as work:
    scratch = Path(work)
    bake(scratch)
