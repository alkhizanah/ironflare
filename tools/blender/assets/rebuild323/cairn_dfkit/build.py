"""Alpine trail cairn. Run from the repo via run.sh 009 009-medium 009-high."""
import sys
sys.dont_write_bytecode = True
from math import pi, sin, cos
from random import Random
from pathlib import Path
import json
import bpy
import numpy as np
from mathutils import Vector as V
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[2]/'kit')]
import dfkit as k
from finish import material

ROOT = Path.home()/'ssd/ironflare/rebuild323'
OUT = ROOT/'dfkit'
spec = json.loads((ROOT/'spec.json').read_text())['009']
X, Y, Z = [V(a) for a in ((1, 0, 0), (0, 1, 0), (0, 0, 1))]
from finish import STRATA, v_band, WIDTH, HEIGHT

# Surveyed in centimetres, counterclockwise, from the windward (-Y) side.
# The six courses include a substantial shoulder stone wedged under the fifth.
SLABS = [
    [(-48,-18),(-31,-43),(5,-48),(37,-37),(50,-14),(47,24),(14,48),(-26,43),(-52,19)],
    [(-41,-19),(-23,-38),(3,-41),(27,-29),(42,2),(28,34),(4,40),(-28,31),(-46,8)],
    [(-36,-24),(-19,-37),(13,-30),(34,-14),(30,18),(8,32),(-25,30),(-39,1)],
    [(9,-13),(23,-23),(36,-10),(34,11),(18,23),(9,13)],
    [(-28,-9),(-19,-29),(5,-26),(22,-16),(29,8),(15,27),(-14,26),(-28,14)],
    [(-23,-6),(-11,-19),(13,-19),(22,-6),(16,15),(-3,20),(-22,10)],
    [(-22,-9),(-9,-20),(6,-18),(23,-8),(24,3),(12,17),(-5,19),(-20,10)],
]
# Shared bearing planes avoid daylight between the weight-bearing surfaces.
JOINTS = [(0,0,0),(.231,.036,-.026),(.512,.047,.095),(.650,-.060,-.033),
          (.893,-.051,.077),(1.016,-.078,.174),(1.142,.052,.259)]
COURSE = [0,1,2,3,3,4,5]


def bed(i, x, y):
    h, a, b = JOINTS[i]
    return h+a*x+b*y


def edge(i, x, y, top):
    j = COURSE[i]
    if i == 3 and top:
        return bed(j, x, y)+(.021+.38*x)
    if i == 4 and not top:
        return bed(j, x, y)+max(0, .48*(x-.045))
    return bed(j+int(top), x, y)


# The top two stones lean upslope together. The neck counters the weight of
# the displaced crown, keeping their shared bearing plane registered.
CROWN = (.041, .023)
NECK = (-.022, -.021)


def slab(i):
    outline = [V((.01*x, .01*y, 0)) for x, y in SLABS[i]]
    if i in (5,6):
        dx, dy = CROWN if i==6 else NECK
        outline = [p+V((dx,dy,0)) for p in outline]
    centre = sum(outline, V())/len(outline)
    perimeter = [0.]
    for p, q in zip(outline, outline[1:]+outline[:1]):
        perimeter.append(perimeter[-1]+(q-p).length)
    # Each fractured corner has its own toe, undercut, shoulder and weathered lip.
    def corner(p, j):
        rng = Random(i*120+j+1803)
        u = rng.uniform
        radial = p-centre
        tangent = V((-radial.y, radial.x, 0)).normalized()
        bevel = u(.57,.85) if i else u(.77,.96)
        ring = []
        for r, t in [(bevel,0), (u(.896,1.035),u(.10,.38)),
                     (u(.865,1.018),u(.53,.91)), (u(.61,.87),1)]:
            d = centre+r*radial+tangent*u(-.021,.021)
            h = edge(i, d.x, d.y, False)
            z = h+(edge(i, d.x, d.y, True)-h)*t
            if t == 0 and i:
                z -= .004
            ring.append((V((d.x, d.y, z)), t))
        return ring

    base = [corner(p, j) for j,p in enumerate(outline)]
    ring, distances = [], []
    for j, p in enumerate(base):
        ring.append(p)
        distances.append(perimeter[j]/perimeter[-1])
        if tier == 0 or (tier == 1 and (j%2 or (i<4 and j==0))):
            continue
        rng = Random(i*51+j+643)
        q = base[(j+1)%len(base)]
        f = rng.uniform(.29, .70)
        dent = rng.uniform(-.024,.017)
        bevel = []
        for a, ((r,t),(s,u)) in enumerate(zip(p,q)):
            d = r.lerp(s, f+rng.uniform(-.065,.065))
            direction = V((d.x-centre.x, d.y-centre.y, 0)).normalized()
            d += direction*(dent+rng.uniform(-.012, .012))
            v = t+(u-t)*f
            if a in (1,2):
                dz = rng.uniform(-.015,.015)
                d.z += dz
                v += dz*3
            if a == 0 and i == 0:
                d.z = 0.
            bevel.append((d,v))
        ring.append(bevel)
        distances.append((perimeter[j]*(1-f)+perimeter[j+1]*f)/perimeter[-1])
    # Deform dfkit's ring topology, retaining its winding and cap connectivity.
    n = len(ring)
    stock = k.lathe('Cleavage', [(.7,0),(1,1),(.95,2),(.7,3)], segments=n)
    offset = len(coords)
    for vertex in stock.data.vertices:
        a, j = divmod(vertex.index,n)
        assert abs(vertex.co.z-a)<1e-5
        coords.append(tuple(ring[j][a][0]))
    for f in stock.data.polygons:
        ids = list(f.vertices)
        polys.append([offset+j for j in ids])
        colors.append('granite')
        smooths.append(.44)
        seam = {0,n-1} <= {j%n for j in ids}
        for j in ids:
            a,b = divmod(j,n)
            p,t = ring[b][a]
            if i == 6 and len(ids) == n and a == 3:
                uv = (.5+(p.x-CROWN[0])*.78, v_band(7,.5+(p.y-CROWN[1])*2.18))
            elif len(ids) == n:
                density = 608 if i == 2 else 486
                u0 = .751 if i == 2 else .25
                uv = (u0+p.x*density/WIDTH, v_band(8,.5+p.y*density/(STRATA[8][0]-8)))
            else:
                u = 1 if seam and b == 0 else distances[b]
                uv = (u*STRATA[i][-1]+.157*i, v_band(i,t))
            uvs.append(uv)
    data = stock.data
    bpy.data.objects.remove(stock,do_unlink=True)
    bpy.data.meshes.remove(data)


def piece(points, faces, snow=True):
    offset = len(coords)
    coords.extend(tuple(p) for p in points)
    for indices in faces:
        polys.append([offset+j for j in indices])
        colors.append('powder' if snow else 'granite')
        smooths.append(.89 if snow else .29)
        p,q,r = (V(points[j]) for j in indices[:3])
        normal = (q-p).cross(r-p).normalized()
        u = (X if abs(normal.x) < .7 else Y).cross(normal).normalized()
        v = u.cross(normal)
        middle = sum((V(points[j]) for j in indices),V())/len(indices)
        for j in indices:
            p = V(points[j])
            uvs.append((p.dot(u)*3,p.dot(v)*3) if snow else
                       (.32+.78*p.dot(u),v_band(0,.50+3.4*(p-middle).dot(v))))


def foot(center, radii, turn, sides, seed, snow=True):
    """Closed drifts and low rock splinters with broad, seated, offset crowns."""
    x,y,z = center
    w,d,h = radii
    rng = Random(seed)
    points = []
    for upper in (0,1):
        for j in range(sides):
            a = 2*pi*(j+.32)/sides+rng.uniform(-.092,.092)
            pinch = rng.uniform(.42,.76) if upper else rng.uniform(.93,1.12)
            dx = (cos(a)*pinch+.09*upper)*w
            dy = (sin(a)*pinch+.18*upper)*d
            px = x+dx*cos(turn)-dy*sin(turn)
            py = y+dx*sin(turn)+dy*cos(turn)
            if snow:
                # Keep the weighted foundation in the same spot through LOD changes.
                px, py = max(-.526,px), max(-.468,py)
                elevation = h*rng.uniform(.52,.96)
            else:
                elevation = h*(.74+.21*cos(a-.7)+rng.uniform(-.1,.1))
            points.append((px,py,z+elevation*upper))
    faces = [[j,(j+1)%sides,(j+1)%sides+sides,j+sides] for j in range(sides)]
    faces += [list(reversed(range(sides))),list(range(sides,2*sides))]
    piece(points,faces,snow)


def cap():
    # Receding snow tongues on the leeward half leave most of the right rim bare.
    plan = [(-.226,-.080),(-.14,-.169),(-.076,-.194),(-.009,-.182),(.036,-.14),
            (.012,-.062),(.043,-.018),(.113,.006),(.178,.058),(.112,.116),
            (-.003,.164),(-.133,.139),(-.201,.071)]
    outline = []
    rng = Random(831)
    for j, (x,y) in enumerate(plan):
        outline.append((x,y))
        if tier:
            a,b = plan[(j+1)%len(plan)]
            outline.append(((x+a)*.5+rng.uniform(-.015,.015),(y+b)*.5+rng.uniform(-.015,.015)))
    points = []
    n = len(outline)
    for scale in [.788,.61]:
        for x, y in outline:
            x,y = (x+.06)*scale-.06, y*scale
            r = ((x/.219)**2+(y/.182)**2)**.5
            if scale > .7:
                height = -.009-max(0,r-.59)*.067
            else:
                height = rng.uniform(.019,.035)-max(0,r-.61)*.064
            x += CROWN[0]
            y += CROWN[1]
            points.append((x,y,bed(6,x,y)+height))
    x,y = -.059+CROWN[0],.015+CROWN[1]
    points.append((x,y,bed(6,x,y)+.046))
    faces = []
    for a in range(n):
        b = (a+1)%n
        faces += [[a,b,b+n,a+n],[a+n,b+n,2*n]]
    faces.append(list(reversed(range(n))))
    piece(points,faces)


def stack():
    for i in range(7):
        slab(i)
    cap()
    # Broken patches resting beside the foot. Snow along the higher ledges
    # follows the fracture UV in the albedo, keeping the crystalline boundary.
    drifts = [(-.346,-.308,.204,.124,.085,-.52),(.363,.231,.138,.133,.085,.92),
              (-.156,.399,.176,.078,.061,.27),(.185,-.382,.146,.083,.046,.36)]
    for j,(x,y,w,d,h,angle) in enumerate(drifts):
        foot((x,y,0),(w,d,h),angle,4+tier,156+j)
    chips = [(.319,-.192,.216,.092,.079,.114,.19),(-.206,.268,.195,.088,.089,.103,.45),
             (.349,-.278,0,.101,.099,.115,.24),(-.392,-.239,0,.089,.100,.090,-.71)]
    for j,(x,y,z,w,d,h,angle) in enumerate(chips):
        foot((x,y,z),(w,d,h),angle,(3+tier//2 if j>1 else 5+min(1,tier)),881+j,False)


def reproject(mesh, normals):
    """Unfold compressed granite shoulders in metres around their authored anchors.

    Keep the longitudinal paint direction and the local snow line. Only
    compress or expand the axes that are outside the useful density range.
    Work on the exact tessellation that the glTF exporter would send, since
    the two sides of a fractured quad often have very different slopes.
    """
    triangles, uv, ns, roles = [], [], [], []
    dims = np.array((WIDTH, HEIGHT))
    ends = np.cumsum([h for h,*_ in STRATA])
    for tri in mesh.loop_triangles:
        triangles.append(list(tri.vertices))
        roles.append(mesh.polygons[tri.polygon_index].material_index)
        ns.extend(normals[j] for j in tri.loops)
        paint = np.array([uvs[j] for j in tri.loops], dtype=float)
        if colors[tri.polygon_index] == 'granite':
            xyz = np.array([mesh.vertices[j].co[:] for j in tri.vertices])
            points = xyz - xyz.mean(axis=0)
            pixels = paint*dims
            pivot = pixels.mean(axis=0)
            row = np.searchsorted(ends, pivot[1])
            # Polar decomposition preserves the painted direction while
            # bounding the sampling anisotropy, including near-flat bevels.
            a, sigma, b = np.linalg.svd(np.linalg.pinv(points,rcond=1e-8)@(pixels-pivot),full_matrices=False)
            limits = np.clip(sigma, (473 if row == 8 else 562), 891)
            delta = (points@a*limits)@b
            height = STRATA[row][0]
            if np.ptp(delta[:,1]) > height-9:
                delta *= (height-9)/np.ptp(delta[:,1])
            pivot[1] = np.clip(pivot[1],ends[row]-height+4-delta[:,1].min(),
                               ends[row]-4-delta[:,1].max())
            paint = (delta+pivot)/dims
        uv.extend(paint)
    return triangles, uv, ns, roles


def build(tag):
    global coords, polys, uvs, colors, smooths, tier
    coords = []
    polys = []
    uvs = []
    colors = []
    smooths = []
    tier = ['009', '009-medium', '009-high'].index(tag)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.preferences.filepaths.temporary_directory = '/home/siduck/ssd/tmp'
    stack()
    limit = int(spec['cap']*(1+tier*.5))
    count = sum(len(p)-2 for p in polys)
    print('BUDGET', tag, count, limit, flush=True)
    if '--measure' in sys.argv:
        return
    assert count <= limit
    mesh = bpy.data.meshes.new('Trail marker')
    # Normalize the actual envelope only. No proxy vertices or hidden dimensions.
    lo = list(map(min, zip(*coords)))
    hi = list(map(max, zip(*coords)))
    print('ENVELOPE', lo, hi, flush=True)
    fixed = [tuple(spec['lo'][i]+(p[i]-lo[i])*(spec['hi'][i]-spec['lo'][i])/(hi[i]-lo[i]) for i in range(3)) for p in coords]
    mesh.from_pydata(fixed, [], polys)
    mesh.update()
    obj = bpy.data.objects.new('Cairn '+tag, mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    matnames = sorted(set(colors))

    for name in matnames:
        mesh.materials.append(material(name))
    for i, f in enumerate(mesh.polygons):
        f.material_index = matnames.index(colors[i])
        f.use_smooth = True
    mesh.uv_layers.new(name='Grain').data.foreach_set('uv', [x for pair in uvs for x in pair])
    mesh.update()
    normals = [f.normal.lerp(mesh.vertices[mesh.loops[j].vertex_index].normal,smooths[i]).normalized() for i,f in enumerate(mesh.polygons) for j in f.loop_indices]
    triangles, mapped, normals, roles = reproject(mesh, normals)
    mesh.clear_geometry()
    mesh.from_pydata(fixed, [], triangles)
    mesh.update()
    for face, role in zip(mesh.polygons, roles):
        face.material_index = role
        face.use_smooth = True
    layer = mesh.uv_layers.active or mesh.uv_layers.new(name='Grain')
    layer.data.foreach_set('uv', [x for pair in mapped for x in pair])
    mesh.normals_split_custom_set(normals)
    assert not mesh.validate(verbose=True)
    assert len(mesh.loop_triangles) == count
    bpy.context.scene['recipe'] = 'alpine/cairn'
    bpy.context.scene['triangles'] = count
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(tag+'.blend')), compress=True)
    bpy.ops.export_scene.gltf(filepath=str(OUT/(tag+'.glb')), export_format='GLB', export_yup=True,
        export_image_format='JPEG', export_jpeg_quality=91, export_animations=False)


if __name__ == '__main__':
    for tag in sys.argv[sys.argv.index('--')+1:]:
        if tag != '--measure':
            build(tag)
