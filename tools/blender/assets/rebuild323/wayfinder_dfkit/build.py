"""DFKit Alpine wayfinder. Run from repo root via run.sh 042 042-medium 042-high."""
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
spec = json.loads((ROOT/'spec.json').read_text())['042']
X, Y, Z = [V(a) for a in ((1, 0, 0), (0, 1, 0), (0, 0, 1))]

def stock(ob, xf, project, blend=.03, shape=None):
    mesh=ob.data
    pts=[xf(v.co) for v in mesh.vertices] if shape is None else [V(v) for v in shape]
    assert len(pts)==len(mesh.vertices)
    start=len(coords)
    coords.extend(tuple(p) for p in pts)
    for f in mesh.polygons:
        ids=list(f.vertices)
        vecs=[pts[i] for i in ids]
        normal=(vecs[1]-vecs[0]).cross(vecs[2]-vecs[0]).normalized()
        coat,uv=project(normal,vecs)
        uvs.extend(uv)
        colors.append(coat)
        smooths.append(blend)
        polys.append([start+i for i in ids])
    bpy.data.objects.remove(ob,do_unlink=True)
    bpy.data.meshes.remove(mesh)


def plane(key):
    def proj(normal,pts):
        i,j=[q for q in range(3) if q!=max(range(3), key=lambda k:abs(normal[k]))]
        return key,[(.5+v[i]*1.32,.5+v[j]*1.32) for v in pts]
    return proj


def rectangle(x,z,dx,dz,y,thick,proj):
    points=[(-dx/2,-dz/2),(dx/2,-dz/2),(dx/2,dz/2),(-dx/2,dz/2)]
    stock(k.sweep('Mount',points,thick),lambda v:v+V((x,y,z)),proj)


def timber():
    # The shaft and socket retain the game's unequal front and side widths.
    def beam(w,d,bevel,a,b,key):
        outline=[(-w,-d),(w,-d),(w,d),(-w,d)]
        if bevel:
            outline=[(-w+bevel,-d),(w-bevel,-d),(w,-d+bevel),(w,d-bevel),
                     (w-bevel,d),(-w+bevel,d),(-w,d-bevel),(-w,-d+bevel)]
        def proj(n,pts):
            if abs(n.z)>.99:
                return plane('end' if key=='shaft' else 'iron')(n,pts)
            def unwrap(p):
                t=(p.x/w if abs(n.y)>.68 else (p.y-.01)/d)*.5+.5
                if key=='shaft':
                    q=0 if n.y<-.7 else 1 if n.y>.7 else 2 if n.x<0 else 3
                    return ((q+.015+.97*t)/4,(p.z-a)/(b-a))
                return (.011+.978*t,.01+.98*(p.z-a)/(b-a))
            return key,[unwrap(p) for p in pts]
        stock(k.sweep('Foot' if key=='boot' else 'Heartwood',outline,b-a,axis='z'),
              lambda v:v+V((0,.01,a)),proj)
    beam(.09,.08,.008,.13,2.541,'shaft')
    beam(.116,.11,[0,.009,.011][tier],.063,.405,'boot')
    if tier==2:
        beam(.119,.112,.013,.388,.412,'iron')


def blade(i,l,r,base,cut):
    top=base+.222
    outline=[(l,base),(r,base),(r,top-.052),(r-.060,top),(l,top)]
    if cut<0:
        outline=[(l,base),(r,base),(r,top),(l+.060,top),(l,top-.052)]
    def proj(n,pts):
        if abs(n.y)>.995:
            strip=i+(3 if n.y>0 else 0)
            return 'faces',[(.006+.988*(p.x-l)/(r-l),(strip+.025+.95*(p.z-base)/.222)/6) for p in pts]
        if abs(n.x)>.50:
            return 'end',[(.36+(p.y+.12)*3.5,.025+(p.z-base)*4.2) for p in pts]
        return 'faces',[(.006+.988*(p.x-l)/(r-l),(i+.52+2.43*(p.y+.12))/6) for p in pts]
    stock(k.sweep('Clipped plank',outline,.051),lambda v:v+V((0,-.12,0)),proj,.045)
    z=base+.109
    # The rear saddle crosses the face of the post, with a bright fixing at
    # either end. Separate square washers contain a recessed head on Low.
    def saddle(n,pts):
        if n.y>.95:
            return 'saddle',[(.5+p.x/.343,.5+(p.z-z)/.091) for p in pts]
        return plane('nickel' if n.z>.9 else 'iron')(n,pts)
    rectangle(0,z,.343,.091,-.076,.044,saddle)
    for sign in [-1,1]:
        x=sign*.124
        def washer(n,pts):
            if n.y<-.95:
                return 'washer',[(.5+(p.x-x)/.068,.5+(p.z-z)/.069) for p in pts]
            return plane('nickel' if n.z>.9 else 'iron')(n,pts)
        rectangle(x,z,.068,.069,-.15,.018,washer)
        if tier:
            n=6 if tier==1 else 8
            stock(k.prism('Through stud',n,.018,.125,rotate=180/n),
                  lambda p:V((x+p.x,-.173+p.z,z-p.y)),plane('nickel'),.34)
    lid(i,l+.058*(cut<0),r-.058*(cut>0),top)


def lid(i,l,r,z):
    # A closed, tapering, three-sided drift extruded along the top edge.
    n=(4,5,7)[tier]
    rng=Random(2819+i)
    rings=[]
    for j in range(n):
        t=j/(n-1)
        x=l+(r-l)*t
        h=.035+rng.uniform(-.010,.009)
        if j in (0,n-1): h*=.69
        rings.append([(x,-.156+rng.uniform(-.005,.005),z-rng.uniform(.002,.009)),
                      (x,-.085+rng.uniform(-.005,.004),z-.004),
                      (x+.013*(1-2*t),-.117+rng.uniform(-.008,.005),z+h)])
    ob=k.lathe('Snow ledge',[(1,j) for j in range(n)],3)
    stock(ob,None,plane('snow'),.39,shape=sum(rings,[]))


def pile(cap=False):
    n=((5,7,11) if cap else (7,10,13))[tier]
    rings=3 if tier==2 and not cap else 2
    rng=Random(123+int(cap))
    points=[]
    for band in range(rings):
        for i in range(n):
            a=i*2*pi/n+band*.023
            r=([1,.84,.57] if rings==3 else [1,.63])[band]
            if cap:
                x=.142*cos(a)*r
                y=.01+.127*sin(a)*r
                z=[2.525,2.579 if rings==3 else 2.604,2.618][band]
                if band: z+=rng.uniform(-.014,.013)
            else:
                x=.543*cos(a)*r*rng.uniform(.96,1.0)
                y=.45*sin(a)*r*rng.uniform(.89,1.04)
                z=[0,.083 if rings==3 else .12,.155][band]
                if band: z+=rng.uniform(-.029,.021)
            points.append((x,y,z))
    if not cap:
        low=min(p[1] for p in points)
        high=max(p[1] for p in points)
        points=[(x,-.4606+(y-low)*.91828/(high-low),z) for x,y,z in points]
    points.append((-.013,.013,2.6543 if cap else .229))
    ob=k.lathe('Wind pack',[(1,j) for j in range(rings)]+[(0,rings)],n)
    stock(ob,None,plane('snow'),.71,shape=points)


def construct():
    timber()
    blade(0,-.415,.54322,2.186,1)
    blade(1,-.62998,.51002,1.826,-1)
    blade(2,-.36,.48,1.466,1)
    pile()
    pile(True)


def build(tag):
    global coords, polys, uvs, colors, smooths, tier
    coords = []
    polys = []
    uvs = []
    colors = []
    smooths = []
    tier = ['042', '042-medium', '042-high'].index(tag)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.preferences.filepaths.temporary_directory = '/home/siduck/ssd/tmp'
    construct()
    limit = [300, 486, 648][tier]
    count = sum(len(p)-2 for p in polys)
    print('BUDGET', tag, count, limit, flush=True)
    if '--measure' in sys.argv:
        return
    assert count <= limit
    mesh = bpy.data.meshes.new('Wayfinder')
    # Normalize the actual envelope only. No proxy vertices or hidden dimensions.
    lo = list(map(min, zip(*coords)))
    hi = list(map(max, zip(*coords)))
    print('ENVELOPE', lo, hi, flush=True)
    fixed = [tuple(spec['lo'][i]+(p[i]-lo[i])*(spec['hi'][i]-spec['lo'][i])/(hi[i]-lo[i]) for i in range(3)) for p in coords]
    mesh.from_pydata(fixed, [], polys)
    mesh.update()
    obj = bpy.data.objects.new('Wayfinder '+tag, mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    matnames = sorted(set(colors))

    for name in matnames:
        mesh.materials.append(material(name))
    for i, f in enumerate(mesh.polygons):
        f.material_index = matnames.index(colors[i])
        f.use_smooth = True
    mesh.uv_layers.new(name='Surface').data.foreach_set('uv', [x for pair in uvs for x in pair])
    mesh.update()
    normals = [f.normal.lerp(mesh.vertices[mesh.loops[j].vertex_index].normal,smooths[i]).normalized() for i,f in enumerate(mesh.polygons) for j in f.loop_indices]
    mesh.normals_split_custom_set(normals)
    assert not mesh.validate(verbose=True)
    assert len(mesh.loop_triangles) == count
    bpy.context.scene['recipe'] = 'alpine/wayfinder'
    bpy.context.scene['triangles'] = count
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(tag+'.blend')), compress=True)
    bpy.ops.export_scene.gltf(filepath=str(OUT/(tag+'.glb')), export_format='GLB', export_yup=True,
        export_image_format='JPEG', export_jpeg_quality=91, export_animations=False)


if __name__ == '__main__':
    for tag in sys.argv[sys.argv.index('--')+1:]:
        if tag != '--measure':
            build(tag)
