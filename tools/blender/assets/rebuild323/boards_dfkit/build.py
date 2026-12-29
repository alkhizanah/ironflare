"""Three snowboards in a steel stand. Run from the repo via run.sh 006 006-medium 006-high."""
import sys
sys.dont_write_bytecode = True
from math import pi, sin, cos
from random import Random
from pathlib import Path
import json
import bpy
from mathutils import Vector as V
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[2]/'kit')]
import dfkit as k
from finish import material

ROOT = Path.home()/'ssd/ironflare/rebuild323'
OUT = ROOT/'dfkit'
spec = json.loads((ROOT/'spec.json').read_text())['006']
X, Y, Z = [V(a) for a in ((1, 0, 0), (0, 1, 0), (0, 0, 1))]
locations = (-.50, .02, .52)


def begin():
    group.clear()


def face(points, mat, axis=None, uv=None, smooth=False):
    pts = [V(p) for p in points]
    if uv is None:
        normal = (pts[1]-pts[0]).cross(pts[2]-pts[0]).normalized()
        a = V(axis) if axis is not None else Z
        if abs(a.dot(normal)) > .99:
            a = X if abs(normal.x) < .8 else Y
        b = a.cross(normal).normalized()
        a = normal.cross(b)
        raw = [(p.dot(b), p.dot(a)) for p in pts]
        lo = list(map(min, zip(*raw)))
        hi = list(map(max, zip(*raw)))
        du = max(hi[0]-lo[0], 1e-6)
        dv = max(hi[1]-lo[1], 1e-6)
        length = 1.056 if mat == 'steel' else .431
        uv = [(.008+.984*(u-lo[0])/du, (v-lo[1])/dv if mat == 'ratchet' else v/length) for u, v in raw]
    ids = []
    for p in pts:
        if tuple(p) not in group:
            group[tuple(p)] = len(coords)
            coords.append(tuple(p))
        ids.append(group[tuple(p)])
    polys.append(ids)
    uvs.extend(uv)
    colors.append(mat)
    smooths.append(smooth)


def adopt(ob, mat, transform=lambda p:p, axis=Z, omit=(), flip=False):
    begin()
    data = ob.data
    for f in data.polygons:
        if any(v.dot(f.normal) > .99 for v in omit):
            continue
        vs = [transform(data.vertices[i].co) for i in f.vertices]
        if ob.name == 'Highback' and f.normal.y > .99:
            uv = [(.5+data.vertices[i].co.x/.228, (data.vertices[i].co.z+.066)/.275)
                for i in f.vertices]
            face(vs[::-1], 'heel', uv=uv[::-1])
        else:
            face(vs[::-1] if flip else vs, mat, axis)
    bpy.data.objects.remove(ob, do_unlink=True)
    bpy.data.meshes.remove(data)


def box(p, d, mat='steel', omit=(), transform=None):
    ob = k.box('Tube', d, (p[0], p[1], p[2]-d[2]/2))
    a = (X, Y, Z)[max(range(3), key=d.__getitem__)]
    if transform is None:
        adopt(ob, mat, axis=a, omit=omit)
    else:
        adopt(ob, mat, transform, (transform(a)-transform(V((0, 0, 0)))).normalized(), omit, True)


def frost(p, w, d, h, n=3, axis='x'):
    # Vary the shoulders of the cap and set both ends down on their bearing.
    begin()
    spans = []
    for i in range(n+1):
        f = i/n
        q = V(p)+(X if axis == 'x' else Y)*((f-.5)*w)
        r = .34 if i in (0, n) else rng.uniform(.83, 1.12)
        section = [(-.53, -.05), (-.31, .88), (.33, 1), (.52, -.06)] if n >= 6 else [(-.51, -.04), (0, 1), (.53, -.05)]
        ring = []
        for a, b in section:
            ring.append(q+(Y if axis == 'x' else -X)*a*d+Z*(h*r*b))
        spans.append(ring)
    for left, right in zip(spans, spans[1:]):
        for i in range(len(left)-1):
            face([left[i], right[i], right[i+1], left[i+1]], 'powder', X if axis == 'x' else Y, smooth=True)
    face(spans[0], 'powder')
    face(spans[-1][::-1], 'powder')


def rack():
    for side in (-1, 1):
        x = .92*side
        box((x, .162, 1.116), (.111, .121, 2.046), omit=(Z, -Z))
        box((x, -.015, .055), (.12, .93, .11), omit=(-Z, ))
        if tier:
            for y in [-.429, .404]:
                box((x, y, .0555), (.126, .093, .111), 'rubber', omit=(-Z, ))
            frost((x, -.099, .108), .429, .105, .03, 4, 'y')
    box((0, .16, 2.18), (1.98, .202, .16))
    frost((0, .16, 2.258), 1.953, .215, .134, (9, 12, 20)[tier])
    for i in range(5):
        box((0, .168, .575+.3*i), (1.762, .052, .047), omit=(-X, X))
    for i in range(5):
        x = -.6+.3*i
        box((x, .208, 1.303), (.038, .039, 1.613), omit=(Z, ))
        if tier == 2:
            for j in (0, 4):
                a = V((x, .225, .575+.3*j))
                ob = k.prism('Rivet', 5, .014, .008, cap=True)
                adopt(ob, 'chrome', lambda v:a+X*v.x-Z*v.y+Y*v.z, Y, omit=(-Z, ))
    for i in range(6):
        x = -.72+i*.288
        box((x, -.028, 2.063), (.064, .283, .078), omit=(Y, ))
        frost((x, -.1, 2.101), .144, .064, .034, 2, 'y')
    box((0, -.285, .142), (1.9, .179, .09))
    for x in locations:
        # Formed U-channel, open on its top, supporting one tail.
        outline = [(-.362, .186), (-.362, .256), (-.34, .256), (-.34, .198),
                 (-.237, .198), (-.237, .258), (-.213, .258), (-.213, .186)]
        adopt(k.sweep('Steel tail cradle', outline, .306), 'steel',
              lambda v:V((-v.y+x, v.x, v.z)), X, omit=(-Z, ))
        frost((x, -.351, .255), .279, .035, .022, 3+tier)
        if tier:
            for s in (-1, 1):
                box((x+s*.147, -.287, .22), (.023, .14, .066), omit=(-Z, ))


def board(idx):
    x = locations[idx]
    length = (1.627, 1.657, 1.645)[idx]
    # Tangent body lean, progressively cambered nose and one rounded tail in its slot.
    def center(f):
        return V((x, -.267+.506*f-.029*max(0, 1-f/.108)**2-
                  (.178+.011*idx)*max(0, (f-.846)/.154)**2, .195+length*f))
    sections = [(0, .073), (.023, .118), (.061, .152), (.127, .163), (.483, .139),
              (.821, .161), (.889, .168), (.932, .155), (.97, .111), (.991, .064), (1, .026)]
    if tier:
        sections += [( .01, .101), (.286, .149), (.66, .148), (.859, .166), (.951, .139), (.983, .089)]
    if tier == 2:
        sections += [(.041, .138), (.098, .161), (.578, .142), (.911, .165), (.962, .126), (.997, .045)]
    begin()
    rings = []
    for f, w in sorted(sections):
        c = center(f)
        dy = center(min(1, f+.002))-center(max(0, f-.002))
        forward = X.cross(dy).normalized()
        rings.append((f, [c+X*(w*s)+forward*(.014*a) for s, a in [(-1, 1), (1, 1), (1, -1), (-1, -1)]]))
    for (f, lo), (g, hi) in zip(rings, rings[1:]):
        for i, mat in enumerate(('topside', 'maple', 'running', 'maple')):
            j = (i+1)%4
            a, b = (idx+.007)/3, (idx+.993)/3
            if mat == 'maple':
                a, b = .005, .995
            u0, u1 = (.003+.994*f, .003+.994*g)
            face([lo[i], lo[j], hi[j], hi[i]], mat, uv=[(a, u0), (b, u0), (b, u1), (a, u1)], smooth=True)
    face(rings[0][1][::-1], 'maple')
    face(rings[-1][1], 'maple')
    for f in (.26, .677):
        up = (center(f+.002)-center(f-.002)).normalized()
        forward = X.cross(up)
        angle = -.158 if f < .5 else -.229
        bx = X*cos(angle)+up*sin(angle)
        bz = up*cos(angle)-X*sin(angle)
        mid = center(f)+forward*.013
        def local(p):
            return mid+p[0]*bx+p[1]*forward+p[2]*bz
        binding(local, bx, bz)


def binding(local, bx, bz):
    # Back plate rises behind the toe bed. The strap arcs clear of it in profile.
    back = [(-.108, -.064), (.111, -.064), (.099, .077), (.083, .19), (.045, .205), (-.01, .198), (-.069, .136)]
    ob = k.sweep('Highback', back, .032, at=(0, .009, 0))
    def curve(v):
        return local((v.x, v.y+.033*((v.z+.06)/.26)**2+.014*(v.x/.11)**2, v.z))
    adopt(ob, 'rubber', curve, bz, flip=True, omit=(-Z, -Y, ))
    box((0, .087, -.052), (.237, .181, .041), 'rubber', (-Y, ), local)
    # Closed padded leather arch with genuine clearance under the middle.
    samples = [(-.117, .033), (-.124, .137), (-.084, .183), (.081, .183), (.122, .139), (.115, .036)]
    if tier:
        samples[3:3] = [(-.035, .191), (.026, .191)]
    begin()
    rows = []
    for i, (a, b) in enumerate(samples):
        p = V(samples[max(0, i-1)])
        q = V(samples[min(len(samples)-1, i+1)])
        delta = (q-p).normalized()
        rows.append([local((a-delta.y*d, b+delta.x*d, z+.023*(b/.19)-.018))
                     for d, z in ((-.011, -.032), (-.011, .043), (.011, .043), (.011, -.032))])
    for i, (l, r) in enumerate(zip(rows, rows[1:])):
        for j in range(4):
            k2 = (j+1)%4
            # UV runs along the length so stitch rows stay parallel to the leather piping.
            face([l[k2], r[k2], r[j], l[j]], 'leather', uv=[(.985, i/6), (.985, (i+1)/6), (.015, (i+1)/6), (.015, i/6)])
    box((-.028, .2, .012), (.093, .014, .033), 'ratchet', (-Y, ), local)
    box((.046, .202, .011), (.061, .026, .056), 'chrome', (-Y, ), local)
    if tier:
        box((.046, .217, .011), (.041, .009, .033), 'rubber', (-Y, ), local)
        box((.041, .223, .011), (.011, .009, .039), 'chrome', (-Y, ), local)
        for side in (-1, 1):
            box((side*.115, .054, -.009), (.026, .097, .098), 'rubber', (-Z, -Y), local)
    if tier == 2:
        for side in (-1, 1):
            ob = k.prism('Top rivet', 6, .011, .014)
            adopt(ob, 'chrome', lambda v:local((side*.126+side*v.z, .075+v.x, -.009+v.y)), bx, omit=(-Z, ), flip=side < 0)
        box((.012, .048, .141), (.062, .012, .029), 'steel', (-Y, ), local)


def build(tag):
    global coords, polys, uvs, colors, smooths, group, rng, tier
    coords = []
    polys = []
    uvs = []
    colors = []
    smooths = []
    group = {}
    tier = ['006', '006-medium', '006-high'].index(tag)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.preferences.filepaths.temporary_directory = '/home/siduck/ssd/tmp'
    for i, fn in enumerate((rack, lambda:[board(j) for j in range(3)])):
        rng = Random(i+101)
        fn()
        print('PASS', i, sum(len(p)-2 for p in polys), flush=True)
    limit = int(spec['cap']*(1+tier*.5))
    count = sum(len(p)-2 for p in polys)
    print('BUDGET', tag, count, limit, flush=True)
    if '--measure' in sys.argv:
        return
    assert count <= limit
    mesh = bpy.data.meshes.new('Shop rack')
    # Normalize the actual envelope only. No proxy vertices or hidden dimensions.
    lo = list(map(min, zip(*coords)))
    hi = list(map(max, zip(*coords)))
    print('ENVELOPE', lo, hi, flush=True)
    fixed = [tuple(spec['lo'][i]+(p[i]-lo[i])*(spec['hi'][i]-spec['lo'][i])/(hi[i]-lo[i]) for i in range(3)) for p in coords]
    mesh.from_pydata(fixed, [], polys)
    mesh.update()
    obj = bpy.data.objects.new('Boards '+tag, mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    matnames = sorted(set(colors))

    for name in matnames:
        mesh.materials.append(material(name))
    for i, f in enumerate(mesh.polygons):
        f.material_index = matnames.index(colors[i])
        f.use_smooth = smooths[i]
    mesh.uv_layers.new(name='Grain').data.foreach_set('uv', [x for pair in uvs for x in pair])
    mesh.update()
    assert not mesh.validate(verbose=True)
    assert len(mesh.loop_triangles) == count
    bpy.context.scene['recipe'] = 'alpine/boards'
    bpy.context.scene['triangles'] = count
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(tag+'.blend')), compress=True)
    bpy.ops.export_scene.gltf(filepath=str(OUT/(tag+'.glb')), export_format='GLB', export_yup=True,
        export_image_format='JPEG', export_jpeg_quality=91, export_animations=False)


if __name__ == '__main__':
    for tag in sys.argv[sys.argv.index('--')+1:]:
        if tag != '--measure':
            build(tag)
