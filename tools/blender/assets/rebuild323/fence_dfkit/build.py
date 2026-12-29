"""Alpine slat fence. Build with run.sh 014 014-medium 014-high from the repository."""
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
spec = json.loads((ROOT/'spec.json').read_text())['014']
X, Y, Z = [V(a) for a in ((1, 0, 0), (0, 1, 0), (0, 0, 1))]
from finish import uv, CENTRES, END, RAIL, PICKET_TOPS

ANGLE = 13*pi/180
C,S = cos(ANGLE),sin(ANGLE)
L = V((0,S,C))
B = V((0,C,-S))
RAILS = (.62,1.14)
DEPTH = -.094


def axis(x,h):
    return V((x,-.02+h*S/C,h))


def prop(x,h):
    return V((x,.65091-h*.249,h))


def add(indices,uvs_here,mat,soft):
    polys.append(indices)
    uvs.extend(uvs_here)
    colors.append(mat)
    smooths.append(soft)


def remove_stock(ob):
    mesh = ob.data
    bpy.data.objects.remove(ob,do_unlink=True)
    bpy.data.meshes.remove(mesh)


def timber(strip, w, d, corners, place):
    # Re-form the stock dfkit prism into a square section with eased arrises.
    stock = k.prism('Split pine',corners,1,1)
    rng = Random(8611+strip)
    cut = .0036 if strip<11 else .0065
    section = []
    for j,(a,b) in enumerate([(-1,-1),(1,-1),(1,1),(-1,1)]):
        x,y = a*w/2,b*d/2
        if corners==8 or (corners==6 and j in (0,1)):
            bevel = cut*rng.uniform(.78,1.23)
            pts = [(x-a*bevel,y),(x,y-b*bevel)]
            section.extend(pts[::-1] if j%2==0 else pts)
        else:
            section.append((x,y))
    offset = len(coords)
    for v in stock.data.vertices:
        end, j = divmod(v.index,corners)
        assert abs(v.co.z-end)<1e-6
        x,y = section[j]
        if strip<11:
            x += (.0017 if end else -.0012)*sin(strip*4+.3)
        p = place(x,y,end)
        if end and strip<11:
            p += L*rng.uniform(-.003,.003)
        coords.append(tuple(p))
    for f in stock.data.polygons:
        ids = list(f.vertices)
        ends = len({i//corners for i in ids})==1
        fillet = False
        if not ends:
            a,b = sorted({i%corners for i in ids})
            dx,dy = (abs(s-t) for s,t in zip(section[a],section[b]))
            fillet = max(dx,dy)<.015
        tex = []
        for i in ids:
            end, j = divmod(i,corners)
            x,y = section[j]
            if ends:
                tex.append(uv(17,.5+x/w,(strip%10+.5+y/d)/11))
            else:
                u = (.5+x/w) if dx>=dy else (.5+y/d)
                if fillet:
                    u = .02 if x<0 else .98
                tex.append(uv(strip,u,end))
        add([offset+j for j in ids],tex,'timber',.41 if fillet else .035)
    remove_stock(stock)


def stakes():
    for i,x in enumerate(CENTRES):
        timber(i,.092,.043,4+2*tier,lambda a,b,t:
               axis(x+a,PICKET_TOPS[i] if t else .111)+B*(-.0395+b))
    for j,x in enumerate((-END,END)):
        def post(a,b,t):
            p = axis(x+a,1.590 if t else -.01241)+B*b
            if not t:
                p += L*((-.01241-p.z)/C)
            return p
        timber(11+j,.14,.128,8,post)
        timber(13+j,.09,.088,6 if tier==0 else 8,
               lambda a,b,t: prop(x+a,1.235 if t else -.01241)+Y*b)
    for j,z in enumerate(RAILS):
        timber(15+j,.126,.072,8,lambda a,b,t:
               axis((2*t-1)*RAIL,z)+B*(DEPTH-b)+L*a)


def bolt(centre,normal,small=False):
    if small:
        n = 4+tier
        profile = [(.011,-.001), (0,.007)]
    else:
        n = (6,6,7)[tier]
        profile = [(.024,-.003),(.021,.006),(0,.017)]
        if tier==2:
            profile.insert(2,(.014,.014))
    stock = k.lathe('Rivet',profile,n)
    offset = len(coords)
    a = X if abs(normal.x)<.2 else Y
    b = normal.cross(a)
    for v in stock.data.vertices:
        p = v.co
        coords.append(tuple(centre+a*p.x+b*p.y+normal*p.z))
    for f in stock.data.polygons:
        tex = [(.5+p.x*19,.5+p.y*19) for p in [stock.data.vertices[i].co for i in f.vertices]]
        add([offset+i for i in f.vertices],tex,'iron',.76 if f.normal.z>.25 else .23)
    remove_stock(stock)


def fittings():
    for z in RAILS:
        for x in (-END,END):
            bolt(axis(x,z)+B*(DEPTH-.036),-B)
        if tier:
            for x in CENTRES:
                bolt(axis(x,z)+B*(DEPTH-.036),-B,True)
    for side in (-1,1):
        p = prop(side*END,1.157)
        bolt(p+Y*.044,Y)
        bolt(p+X*(side*.045),X*side)


def powder(points,faces):
    offset = len(coords)
    coords.extend(tuple(p) for p in points)
    for ids in faces:
        a,b,c = (points[i] for i in ids[:3])
        normal = (b-a).cross(c-a).normalized()
        u = X if abs(normal.x)<.83 else Y
        v = normal.cross(u).normalized()
        tex = [(points[i].dot(u)*2.4,points[i].dot(v)*2.4) for i in ids]
        add([offset+j for j in ids],tex,'snow',.93)


def sweep(rings):
    n = len(rings[0])
    faces = [list(range(n-1,-1,-1))]
    for i in range(len(rings)-1):
        for j in range(n):
            a,b = i*n+j,i*n+(j+1)%n
            faces.append([a,b,b+n,a+n])
    faces.append(list(range((len(rings)-1)*n,len(rings)*n)))
    powder([v for ring in rings for v in ring],faces)


def ridges():
    for j,z in enumerate(RAILS):
        rng = Random(302+j)
        spans = (9,13,16)[tier]
        rings = []
        for i in range(spans+1):
            f = i/spans
            x = (2*f-1)*.994
            if i not in (0,spans):
                x += rng.uniform(-.033,.033)
            h = rng.uniform(.024,.045)
            if i in (0,spans):
                h *= .32
            p = axis(x,z)+B*DEPTH+L*.063
            w = rng.uniform(.032,.04)
            crest = [(-.022,rng.uniform(.81,1.07)*h),(.012,h)]
            rings.append([p+B*d+L*t for d,t in [(w,-.006),*crest[::-1],(-w,rng.uniform(-.011,-.003))]])
        sweep(rings)
    for j,x in enumerate((-END,END)):
        n = (4,5,5+j)[tier]
        rings = []
        for top in range(2):
            ring = []
            for i in range(n):
                a = (i+.5)*2*pi/n
                d = (.046 if top else .078)*(.98+.068*sin(i*33+j))
                h = 1.590+(.023+.003*sin(i+4*j) if top else -.007)
                dx = max(-.066,min(.066,d*cos(a)))
                dy = max(-.060,min(.060,d*sin(a)))
                ring.append(axis(x,h)+dx*X+dy*B)
            rings.append(ring)
        shift = 1.62342-.002*j-max(p.z for p in rings[-1])
        rings[-1] = [p+shift*Z for p in rings[-1]]
        sweep(rings)


def drift():
    # A low skewed cornice rises on the windward face and wraps the pickets.
    n = (9,10,14)[tier]
    rng = Random(903)
    rings = []
    for i in range(n+1):
        f = i/n
        x = (f*2-1)*.946
        ridge = max(0,1-abs(x+.156)/(.79 if x<-.156 else 1.10))
        h = .076+ridge**1.46*.237+rng.uniform(-.024,.017)
        h += .016*sin(f*23+.1)+.021*sin(f*10-2.25)
        tongue = -.076-.44*ridge+rng.uniform(-.063,.021)
        if i==round(.4*n):
            tongue = -.59288
        if i in (0,n):
            h = .012
            tongue = -.098
        y = -.052+.17*h+rng.uniform(-.023,.011)
        profile = [(tongue,-.01241),(.132+.076*ridge+rng.uniform(-.018,.019),-.01241),
                   (y+.121,h*.69),(y-.009,h)]
        profile.append((.38*tongue+.62*y,h*rng.uniform(.42,.73)))
        rings.append([V((x,d,t)) for d,t in profile])
    sweep(rings)


def fence():
    for fn in (stakes,fittings,ridges,drift):
        fn()
        print(fn.__name__,sum(len(p)-2 for p in polys),flush=True)


def build(tag):
    global coords, polys, uvs, colors, smooths, tier
    coords = []
    polys = []
    uvs = []
    colors = []
    smooths = []
    tier = ['014', '014-medium', '014-high'].index(tag)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.preferences.filepaths.temporary_directory = '/home/siduck/ssd/tmp'
    fence()
    limit = int(spec['cap']*(1+tier*.5))
    count = sum(len(p)-2 for p in polys)
    print('BUDGET', tag, count, limit, flush=True)
    if '--measure' in sys.argv:
        return
    assert count <= limit
    mesh = bpy.data.meshes.new('Alpine snow fence')
    # Normalize the actual envelope only. No proxy vertices or hidden dimensions.
    lo = list(map(min, zip(*coords)))
    hi = list(map(max, zip(*coords)))
    print('ENVELOPE', lo, hi, flush=True)
    fixed = [tuple(spec['lo'][i]+(p[i]-lo[i])*(spec['hi'][i]-spec['lo'][i])/(hi[i]-lo[i]) for i in range(3)) for p in coords]
    mesh.from_pydata(fixed, [], polys)
    mesh.update()
    obj = bpy.data.objects.new('Fence '+tag, mesh)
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
    mesh.normals_split_custom_set(normals)
    assert not mesh.validate(verbose=True)
    assert len(mesh.loop_triangles) == count
    bpy.context.scene['recipe'] = 'alpine/fence'
    bpy.context.scene['triangles'] = count
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(tag+'.blend')), compress=True)
    bpy.ops.export_scene.gltf(filepath=str(OUT/(tag+'.glb')), export_format='GLB', export_yup=True,
        export_image_format='JPEG', export_jpeg_quality=91, export_animations=False)


if __name__ == '__main__':
    for tag in sys.argv[sys.argv.index('--')+1:]:
        if tag != '--measure':
            build(tag)
