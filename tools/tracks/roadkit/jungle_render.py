import bpy, bmesh, glob, math, os, sys
from mathutils import Vector, Matrix

root = os.environ.get('JUNGLE_MODELS', os.path.expanduser('~/ssd/canopy2/ph'))
out = os.environ.get('JUNGLE_SPRITES', os.path.expanduser('~/ssd/canopy2/sprites'))
which = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []


def fresh(asset):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=glob.glob(f'{root}/{asset}/*.gltf')[0])
    alpha_all = glob.glob(f'{root}/{asset}/textures/*alpha_2k.png')

    for m in bpy.data.materials:
        nt = m.node_tree
        diff = [n for n in nt.nodes if n.type == 'TEX_IMAGE' and n.image and 'diff' in n.image.name]
        maths = [n for n in nt.nodes if n.type == 'MATH' and n.operation == 'LESS_THAN']

        for n in diff:
            if n.image.size[0] == 0:
                cands = sorted(glob.glob(f'{root}/{asset}/textures/{m.name}_diff_2k.jpg')) or sorted(glob.glob(f'{root}/{asset}/textures/*diff_2k.jpg'))
                n.image = bpy.data.images.load(cands[0])

        alpha = [p for p in alpha_all if os.path.basename(p).startswith(m.name)] or (alpha_all if len(bpy.data.materials) == 1 else [])

        if alpha and maths:
            img = nt.nodes.new('ShaderNodeTexImage')
            img.image = bpy.data.images.load(alpha[0])
            img.image.colorspace_settings.name = 'Non-Color'
            if diff and diff[0].inputs['Vector'].links:
                nt.links.new(diff[0].inputs['Vector'].links[0].from_socket, img.inputs['Vector'])
            nt.links.new(img.outputs[0], maths[0].inputs[0])

    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.samples = 48
    sc.cycles.use_denoising = True
    sc.render.film_transparent = True
    sc.view_settings.view_transform = 'Standard'
    sc.render.image_settings.file_format = 'PNG'
    sc.render.image_settings.color_mode = 'RGBA'
    world = bpy.data.worlds.new('w')
    sc.world = world
    world.use_nodes = True
    world.node_tree.nodes['Background'].inputs[0].default_value = (0.78, 0.84, 0.9, 1)
    world.node_tree.nodes['Background'].inputs[1].default_value = 0.9
    sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN'))
    sun.data.energy = 2.2
    sun.data.angle = 0.3
    sun.rotation_euler = (math.radians(35), 0, math.radians(30))
    sc.collection.objects.link(sun)

    return sc


def meshes():
    return [o for o in bpy.data.objects if o.type == 'MESH']


def keep(names):
    for o in meshes():
        if o.name not in names:
            bpy.data.objects.remove(o)


def bounds(objs):
    pts = [o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))

    return lo, hi


def shoot(sc, name, view, w, h, margin=1.03):
    bpy.context.view_layer.update()
    objs = meshes()
    lo, hi = bounds(objs)
    c = (lo + hi) / 2
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.data.type = 'ORTHO'
    size = hi - lo

    if view == 'side':
        cam.location = (c.x, lo.y - 20, c.z)
        cam.rotation_euler = (math.radians(90), 0, 0)
        span_x, span_y = size.x, size.z
    elif view == 'top':
        cam.location = (c.x, c.y, hi.z + 20)
        cam.rotation_euler = (0, 0, 0)
        span_x, span_y = size.x, size.y
    else:
        cam.location = (c.x, c.y, lo.z - 20)
        cam.rotation_euler = (math.radians(180), 0, 0)
        span_x, span_y = size.x, size.y

    if w >= h:
        scale = max(span_x, span_y * w / h) * margin
        view_h = scale * h / w
    else:
        scale = max(span_y, span_x * h / w) * margin
        view_h = scale

    cam.data.ortho_scale = scale
    cam.data.clip_end = 200

    if view == 'side':
        cam.location.z = lo.z + view_h / 2 - 0.005 * view_h

    sc.render.resolution_x = w
    sc.render.resolution_y = h
    sc.render.filepath = f'{out}/{name}.png'
    bpy.ops.render.render(write_still=True)
    print('SHOT', name, size)


def loose_longest(obj, count):
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.separate(type='LOOSE')
    bpy.ops.object.mode_set(mode='OBJECT')
    parts = [o for o in meshes()]
    parts.sort(key=lambda o: -max(o.dimensions))

    return parts[:count]


def frond():
    sc = fresh('fern_02')
    keep({'fern_02_b'})
    o = meshes()[0]
    best = loose_longest(o, 1)[0]
    keep({best.name})
    bpy.context.view_layer.objects.active = best
    bpy.ops.object.origin_set(type='ORIGIN_GEOMETRY')
    best.location = (0, 0, 0)
    me = best.data
    pts = [best.matrix_world @ v.co for v in me.vertices]
    far = max(pts, key=lambda p: Vector((p.x, p.y)).length)
    best.rotation_euler = (0, 0, -math.atan2(far.y, far.x))
    bpy.context.view_layer.update()
    shoot(sc, 'frond', 'top', 2048, 512, 1.02)


def side(asset, names, name, w, h):
    sc = fresh(asset)

    if names:
        keep(set(names))

    shoot(sc, name, 'side', w, h)


def tree(asset, name):
    sc = fresh(asset)
    shoot(sc, name + '_side', 'side', 1024, 1024)
    shoot(sc, name + '_below', 'below', 1024, 1024, 0.7)


def vine():
    sc = fresh('pachira_aquatica_01')
    keep({'pachira_aquatica_01_leaves_c'})
    o = meshes()[0]
    leaves = loose_longest(o, 400)
    leaves = [p for p in leaves if 0.04 < max(p.dimensions) < 0.4][:40]
    keep({p.name for p in leaves})
    import random
    random.seed(4)
    src = meshes()

    for p in src:
        bpy.context.view_layer.objects.active = p
        bpy.ops.object.origin_set(type='ORIGIN_GEOMETRY')

    strands = 7

    for s in range(strands):
        x = (s - strands / 2) * 0.32 + random.uniform(-0.05, 0.05)
        length = random.uniform(2.2, 4.0)
        y = 0
        z = 0
        k = 0

        while -z < length:
            leaf = random.choice(src)
            dup = leaf.copy()
            sc.collection.objects.link(dup)
            dup.location = (x + math.sin(z * 3 + s) * 0.05 + random.uniform(-0.07, 0.07), random.uniform(-0.05, 0.05), z)
            dup.rotation_euler = (random.uniform(0, 6.3), random.uniform(0, 6.3), random.uniform(0, 6.3))
            s_ = random.uniform(0.9, 1.4) * (1.0 - 0.3 * (-z / length))
            dup.scale = (s_, s_, s_)
            z -= random.uniform(0.05, 0.09)
            k += 1

    for p in src:
        bpy.data.objects.remove(p)

    shoot(sc, 'vine', 'side', 512, 1024, 1.02)


def crown(asset, name):
    sc = fresh(asset)
    o = meshes()[0]
    idx = [i for i, m in enumerate(o.data.materials) if 'leaves' in m.name]
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index not in idx], context='FACES')
    bm.to_mesh(o.data)
    bm.free()
    shoot(sc, name, 'below', 1024, 1024, 0.62)


def flowers():
    import random
    random.seed(9)
    sc = fresh('flower_gazania')
    src = meshes()
    lo, hi = bounds(src)
    span = max((hi - lo).x, (hi - lo).y)

    for k in range(14):
        for o in src:
            d = o.copy()
            sc.collection.objects.link(d)
            d.location = o.location + Vector((random.uniform(-2.2, 2.2) * span, random.uniform(-0.8, 0.8) * span, 0))
            d.rotation_euler = (0, 0, random.uniform(0, 6.3))
            s_ = random.uniform(0.8, 1.3)
            d.scale = (s_, s_, s_)

    shoot(sc, 'flowers', 'side', 1024, 512)


jobs = {
    'flowers': flowers,
    'crown': lambda: crown('jacaranda_tree', 'crown_below'),
    'frond': frond,
    'fern': lambda: side('fern_02', ['fern_02_b'], 'fern', 1024, 768),
    'anthurium': lambda: side('anthurium_botany_01', ['anthurium_botany_01_a'], 'anthurium', 768, 1024),
    'calathea': lambda: side('calathea_orbifolia_01', ['calathea_orbifolia_01_a'], 'calathea', 1024, 768),
    'pachira': lambda: side('pachira_aquatica_01', ['pachira_aquatica_01_bark_d', 'pachira_aquatica_01_leaves_d'], 'pachira', 512, 1024),
    'vine': vine,
    'jacaranda': lambda: tree('jacaranda_tree', 'jacaranda'),
    'small': lambda: tree('tree_small_02', 'small'),
    'island': lambda: tree('island_tree_02', 'island'),
}

for j in which or list(jobs):
    jobs[j]()
