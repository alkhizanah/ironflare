"""Alpine barn / 003. Run Blender in factory background with -- 003 003-medium 003-high."""
import sys, json
sys.dont_write_bytecode = True
from pathlib import Path
from random import Random
from math import cos, sin, pi, atan2, tau
import bpy
from mathutils import Vector as V
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[2]/'kit')]
import dfkit as k
from patina import material
ROOT = Path.home()/'ssd/ironflare/rebuild323'
OUT = ROOT/'dfkit'
spec = json.loads((ROOT/'spec.json').read_text())['003']
X, Y, Z = V((1, 0, 0)), V((0, 1, 0)), V((0, 0, 1))
sides = [-Y, Y, -X, X]
door_x = -.855
half_x, half_y = 2.705, 3.875


def face(vertices, mat, axis=None, uv=None, smooth=False):
    pts = list(map(V, vertices))
    normal = (pts[1]-pts[0]).cross(pts[2]-pts[0]).normalized()
    if uv is None:
        a = V(axis if axis is not None else Z).normalized()
        if abs(a.dot(normal)) > .98:
            a = X if abs(normal.x) < .8 else Y
        b = a.cross(normal).normalized()
        a = normal.cross(b)
        d = {'pine':1.52, 'oak':1.65, 'masonry':3.51, 'snow':2.79, 'step':1.07}.get(mat, 1)
        uv = [(v.dot(b)/d, v.dot(a)/d) for v in pts]
        if mat == 'window':
            lo = list(map(min, zip(*uv)))
            hi = list(map(max, zip(*uv)))
            uv = [((u-lo[0])/(hi[0]-lo[0]), (v-lo[1])/(hi[1]-lo[1])) for u, v in uv]
    indices = []
    for p in pts:
        key = tuple(p)+(group, )
        if key not in lookup:
            lookup[key] = len(coords)
            coords.append(tuple(p))
        indices.append(lookup[key])
    polys.append(tuple(indices))
    uvs.extend(uv)
    colors.append(mat)
    smooths.append(smooth)


def start():
    global group
    group += 1


def dispose(ob):
    data = ob.data
    bpy.data.objects.remove(ob, do_unlink=True)
    bpy.data.meshes.remove(data)


def extract(ob, mat, axis=None, orient=lambda v:v, hide=()):
    start()
    for f in ob.data.polygons:
        vs = [orient(ob.data.vertices[i].co) for i in f.vertices]
        n = (vs[1]-vs[0]).cross(vs[2]-vs[0]).normalized()
        if any(n.dot(a) > .999 for a in hide):
            continue
        face(vs, mat, axis)
    dispose(ob)


def box(label, mat, p, d, axis=None, hide=()):
    ob = k.box(label, d, (p[0], p[1], p[2]-d[2]/2))
    extract(ob, mat, axis or (X, Y, Z)[max(range(3), key=d.__getitem__)], hide=hide)


def log(n, c, z, l, r, radius, course, ends=(True, True), segments=None):
    # Cylinders follow each wall. Only buried back faces and hidden crosscuts are culled.
    t = Z.cross(n)
    ns = segments or (8, 10, 12)[tier]
    obj = k.prism('Notched pine', ns, radius, r-l)
    start()
    mid = n*c+Z*z
    roll = rng.uniform(-.11, .11)
    skew = rng.uniform(-.039, .039)
    offset = rng.random()
    cut = rng.random()*tau
    for f in obj.data.polygons:
        local = [obj.data.vertices[i].co for i in f.vertices]
        cap = abs(f.normal.z) > .5
        if cap and not ends[int(f.normal.z > 0)]:
            continue
        if not cap and f.normal.x < -.5 and ends == (False, False):
            continue
        verts = []
        uv = []
        for v in local:
            a = atan2(v.y, v.x)+roll
            x, y = cos(a), sin(a)
            length = l+v.z+skew*y
            # Saw each gable log to the pitched deck. Leave a small buried joint.
            if ends == (False, False):
                limit = max(.046, (5.218-z-y*radius)/.591)
                length = limit if length > 0 else -limit
            verts.append(mid+n*x*radius+Z*y*radius+t*length)
            if cap:
                uv.append((.5+.48*cos(a+cut), .5+.48*sin(a+cut)))
            else:
                theta = atan2(v.y, v.x)
                if f.normal.y < 0 and theta > pi-.001:
                    theta -= tau
                uv.append(((v.z+l)/4.84+offset, ((course%8)+.5+theta/pi*.437)/8))
        face(verts, 'cut' if cap else 'bark', uv=uv, smooth=not cap)
    dispose(obj)


def walls():
    for j, n in enumerate(sides):
        c, span = (half_y, half_x) if j < 2 else (half_x, half_y)
        for i in range(7):
            center = .865+.368*(i+.5)
            height = center+(.045 if j >= 2 else 0)
            r = rng.uniform(.196, .207)
            lo = -span-rng.uniform(.46, .60)
            hi = span+rng.uniform(.46, .60)
            opening = None
            if j == 0 and i < 6:
                opening = (door_x-.852, door_x+.852)
            if j != 0 and 2 <= i <= 4:
                opening = (-.605, .605)
            if opening:
                log(n, c, height, lo, opening[0], r, i+2*j, (True, False))
                log(n, c, height, opening[1], hi, r, i+2*j, (False, True))
            else:
                log(n, c, height, lo, hi, r, i+2*j)
        if j < 2:
            for i in range(5):
                h = 3.441+(i+.5)*.359
                w = (5.225-h+.174)/.589
                log(n, c, h, -w, w, .211, 7+i+j, (False, False))
        else:
            # A dark eave header fills the joint between the log wall and roof.
            box('Wall plate', 'oak', n*c+Z*3.51, (.32, 8.09, .223), Y)


def fitting(n):
    c = half_y if abs(n.y) > .5 else half_x
    t = Z.cross(n)
    def timber(x, y, z, w, d, h, mat='pine', hidden=True):
        dims = (w, d, h) if n.y else (d, w, h)
        axis = Z if h > w else t
        hide = [-n] if hidden else []
        if mat == 'window':
            hide = [-n, t, -t, Z, -Z]
        elif w < .2 and h > .6:
            hide += [Z, -Z]
        box('Joinery', mat, n*(c+y)+x*t+z*Z, dims, axis, hide)
    if n == -Y:
        x = door_x
        timber(x, .063, 1.968, 1.738, .097, 2.231, 'oak')
        for i in range(6):
            timber(x+(i-2.5)*.253, .124, 1.965, .247, .082, 2.205, 'pine')
        for s in (-1, 1):
            timber(x+s*.83, .17, 1.978, .171, .30, 2.252)
        timber(x, .21, 3.154, 2.084, .372, .207)
        for h in (1.354, 2.604):
            timber(x-.364, .193, h, .907, .058, .103, 'iron')
            timber(x-.796, .233, h, .085, .071, .171, 'iron')
            if tier:
                for o in (-.715, -.45, .007):
                    ob = k.prism('Through bolt', 6, .031, .037)
                    extract(ob, 'iron', n, lambda a:n*(c+.212+a.z)+t*(x+o+a.x)+Z*(h+a.y), hide=[-n])
        timber(x+.547, .204, 1.976, .234, .072, .086, 'iron')
        timber(x+.59, .249, 1.909, .059, .064, .187, 'iron')
        if tier:
            for a in range(5):
                timber(x+(a-2)*.253, .171, 1.975, .013, .017, 2.18, 'oak')
    else:
        z = 2.173
        timber(0, .045, z, 1.187, .089, 1.187, 'window')
        for s in (-1, 1):
            timber(.597*s, .124, z, .116, .333, 1.225)
            timber(0, .141, z+.623*s, 1.466, .396 if s < 0 else .351, .135)
        timber(0, .129, z, .043, .071, 1.108)
        timber(0, .132, z, 1.092, .073, .042)
        if tier:
            for s in [-1, 1]:
                timber(.515*s, .099, z, .052, .05, 1.11, 'oak')
                timber(0, .101, z+.525*s, 1.035, .054, .05, 'oak')
        ridge(n*(c+.273)+Z*(z-.623+.067), t, n, .647, .108, .059, 5+tier*3)


def ridge(center, t, n, width, depth, height, steps):
    start()
    rows = []
    for i in range(steps+1):
        f = i/steps
        p = center+t*((2*f-1)*width)
        h = height*(0 if i in (0, steps) else rng.uniform(.52, 1.15))
        if height > .19 and (i == 0 or i == steps):
            p -= Z*.064
        rows.append([p-n*depth*.93-Z*.009, p+Z*h, p+n*depth*rng.uniform(.59, 1.14)-Z*.043])
    for a, b in zip(rows, rows[1:]):
        for i in range(len(a)-1):
            vs = [a[i], a[i+1], b[i+1], b[i]]
            if (vs[1]-vs[0]).cross(vs[2]-vs[0]).z < 0:
                vs.reverse()
            face(vs, 'snow', smooth=True)


def foundation():
    box('Embedded foot', 'masonry', (0, 0, -.06504), (6.37, 8.691, 1.87008), Z)
    for i in range(3):
        x = 1.07-i*.032
        y = -5.22+i*.394
        z = .294+i*.287
        radius = .046
        profile = [(-x, 0), (-x, .245), (-x+radius, .294), (x-radius, .294), (x, .245), (x, 0)]
        extract(k.sweep('Granite stair', profile, -3.984-y, at=(door_x, (y-3.984)*.5, z-.294)), 'step', Z, hide=[-Z, Y])
        if i < 2:
            ridge(V((door_x-.075, y+.37, z+.006)), X, -Y, x, .114, .058, 4+tier)
    for j, n in enumerate(sides):
        t = Z.cross(n)
        w, c = (3.185, 4.345) if j < 2 else (4.346, 3.185)
        for lo, hi in ([(-w, -1.895), (.18, w)] if not j else [(-w, w)]):
            ridge(n*(c-.074)+Z*.008+t*((lo+hi)*.5), t, n, (hi-lo)*.545, .54, .293, (8, 15, 21)[tier] if j else 5+tier*2)


def roof():
    rise = 5.194
    def h(x):
        return rise-.591*abs(x)
    outline = [(-3.947, h(3.947)), (0, rise), (3.947, h(3.947)), (3.947, h(3.947)+.135), (0, rise+.135), (-3.947, h(3.947)+.135)]
    extract(k.sweep('Lapped roof deck', outline, 10.18, at=(0, .03, 0)), 'oak', Y)
    for s in (-1, 1):
        # Rafters are cut plumb at the deep overhang.
        def rafter(lo, hi, y, width, depth, mat='pine', face_trim=False):
            p = [(s*lo, h(lo)-depth), (s*hi, h(hi)-depth), (s*hi, h(hi)+.013), (s*lo, h(lo)+.013)]
            extract(k.sweep('Rafter', p, width, (0, y, 0)), mat, V((s, 0, -.591)), hide=[-s*X, V((s*.591, 0, 1)).normalized()])
        for y in [-4.965, 5.025]:
            rafter(0, 3.956, y, .217, .197)
            if tier:
                rafter(.07, 3.938, y+(.13 if y > 0 else -.13), .064, .109, 'oak')
        count = (9, 12, 14)[tier]
        for i in range(count):
            y = -4.43+i*8.92/(count-1)
            rafter(2.474, 3.953, y, .177, .221)
        box('Gutter board', 'oak', (s*3.925, .03, 2.90), (.102, 10.206, .19), Y)
        start()
        rows = []
        count = (12, 18, 27)[tier]
        for i in range(count+1):
            f = i/count
            y = -5.084+f*10.228
            r = Random(f'drift {i} {s}')
            d = .084+.043*cos(18*f+s)+.036*sin(37*f+s)+r.uniform(.018, .069)
            edge = 3.95+r.uniform(-.016, .023)
            if not i or i == count:
                edge = 3.975
            lip = r.uniform(-.067, .083)
            profile = [V((0, y, 5.445)), V((s*2.98, y, h(2.98)+.231+.52*d)),
                     V((s*(edge-.153), y, h(edge-.153)+.15+d)),
                     V((s*edge, y, h(edge)+.136+.6*d)),
                     V((s*min(4.00169, edge+.048), y, h(edge)+lip))]
            if tier:
                profile.insert(1, V((s*1.596, y, h(1.596)+.236+.36*d)))
            if i in (0, count):
                sign = 1 if i else -1
                extra = [V((a.x, y+sign*.023, h(a.x)+.122)) for a in profile[:-1]]
                rows.append(extra+[V((profile[-1].x, y+sign*.02, h(edge)+.042))]) if not i else None
            rows.append(profile)
            if i == count:
                rows.append(extra+[V((profile[-1].x, y+sign*.02, h(edge)+.042))])
        for a, b in zip(rows, rows[1:]):
            for i in range(len(a)-1):
                p = [a[i], a[i+1], b[i+1], b[i]]
                face(p if s > 0 else p[::-1], 'snow', Y, smooth=True)
        for y in [-4.78, -2.46, .67, 3.63]:
            for j in range((3, 4, 7)[tier]):
                drop = rng.uniform(.206, .49)
                if not j:
                    drop += .16
                p = (s*3.978, y+j*.095+rng.uniform(-.033, .033), 3.062-drop)
                ob = k.prism('Thaw', (3, 4, 4)[tier], .002, drop, p, radius_top=rng.uniform(.028, .054), cap=False)
                extract(ob, 'ice', Z)
    log(X, 0, 5.358, -5.22, 5.28, .139, 2, segments=(8, 10, 12)[tier])
    ridge(V((0, .03, 5.488)), Y, X, 5.244, .184, .086, (9, 16, 24)[tier])
    if tier:
        for s in (-1, 1):
            for x in ([-1.72, 0, 1.72] if tier == 1 else [-2.186, -1.089, 0, 1.089, 2.186]):
                log(X, x, h(x)-.107, s*3.85, s*5.108, .119, 2, segments=7) if s > 0 else log(X, x, h(x)-.107, -5.076, -3.85, .119, 2, segments=7)
    if tier == 2:
        for s in [-1, 1]:
            for x in [-1.615, 1.615]:
                for j in range(4):
                    bx = x+j*.087
                    z = h(bx)+.137
                    d = rng.uniform(.204, .479)
                    extract(k.prism('Verge thaw', 4, .003, d, (bx, .03+s*5.127, z-d), radius_top=.023, cap=False), 'ice', Z)


def build(tag):
    global coords, polys, uvs, colors, smooths, group, lookup, rng, tier
    coords = []
    polys = []
    uvs = []
    colors = []
    smooths = []
    group = 0
    lookup = {}
    tier = ['003', '003-medium', '003-high'].index(tag)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.preferences.filepaths.temporary_directory = '/home/siduck/ssd/tmp'
    for i, fn in enumerate((walls, foundation, lambda:[fitting(n) for n in sides], roof)):
        rng = Random(i+847)
        fn()
        print('PASS', i, sum(len(p)-2 for p in polys), flush=True)
    limit = int(spec['cap']*(1+tier*.5))
    count = sum(len(p)-2 for p in polys)
    print('BUDGET', tag, count, limit, flush=True)
    if '--measure' in sys.argv:
        return
    assert count <= limit
    mesh = bpy.data.meshes.new('Log barn')
    # Normalize the actual envelope only. No proxy vertices or hidden dimensions.
    lo = list(map(min, zip(*coords)))
    hi = list(map(max, zip(*coords)))
    print('ENVELOPE', lo, hi, flush=True)
    fixed = [tuple(spec['lo'][i]+(p[i]-lo[i])*(spec['hi'][i]-spec['lo'][i])/(hi[i]-lo[i]) for i in range(3)) for p in coords]
    mesh.from_pydata(fixed, [], polys)
    mesh.update()
    obj = bpy.data.objects.new('Alpine barn '+tag, mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    matnames = sorted(set(colors))
    cache = {}
    for name in matnames:
        mesh.materials.append(material(name, cache))
    for i, f in enumerate(mesh.polygons):
        f.material_index = matnames.index(colors[i])
        f.use_smooth = smooths[i]
    mesh.uv_layers.new(name='Grain').data.foreach_set('uv', [x for pair in uvs for x in pair])
    mesh.update()
    assert not mesh.validate(verbose=True)
    assert len(mesh.loop_triangles) == count
    bpy.context.scene['recipe'] = 'alpine/barn'
    bpy.context.scene['triangles'] = count
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(tag+'.blend')), compress=True)
    bpy.ops.export_scene.gltf(filepath=str(OUT/(tag+'.glb')), export_format='GLB', export_yup=True,
        export_image_format='JPEG', export_jpeg_quality=91, export_animations=False)


if __name__ == '__main__':
    for tag in sys.argv[sys.argv.index('--')+1:]:
        if tag != '--measure':
            build(tag)
