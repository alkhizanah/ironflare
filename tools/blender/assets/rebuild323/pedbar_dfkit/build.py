"""DFKit pedbar. Run from repo root via run.sh 067 067-medium 067-high."""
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
from finish import material, atlas_uv, group

ROOT = Path.home()/'ssd/ironflare/rebuild323'
OUT = ROOT/'dfkit'
spec = json.loads((ROOT/'spec.json').read_text())['067']
X, Y, Z = [V(a) for a in ((1, 0, 0), (0, 1, 0), (0, 0, 1))]

def component(stock, transform, coat, blend=.08, cylinder=False):
    """Transplant a dfkit primitive, assigning a face projection or cylindrical wrap."""
    data = stock.data
    pts = [v.co.copy() for v in data.vertices]
    lo = list(map(min,zip(*pts)))
    hi = list(map(max,zip(*pts)))
    offset = len(coords)
    coords.extend(tuple(transform(p)) for p in pts)
    for f in data.polygons:
        ids = list(f.vertices)
        mat = coat(f) if callable(coat) else coat
        normal = f.normal
        polys.append([offset+i for i in ids])
        colors.append(mat)
        cap = abs(normal.z)>.999
        smooths.append(.025 if cap else blend)
        if cylinder and not cap:
            from math import atan2
            rot = [(atan2(pts[i].y,pts[i].x)/(2*pi))%1 for i in ids]
            if max(rot)-min(rot)>.5:
                rot = [u+1 if u<.5 else u for u in rot]
            for i,u in zip(ids,rot):
                uvs.append((u,(pts[i].z-lo[2])/(hi[2]-lo[2])))
        else:
            # Orthogonal projections on the panel, crate, cabinet and end grain.
            a,b=[j for j in range(3) if j!=max(range(3),key=lambda k:abs(normal[k]))]
            for i in ids:
                u,v = (.003+.994*(pts[i][j]-lo[j])/max(hi[j]-lo[j],1e-7) for j in (a,b))
                uvs.append((u,v))
    bpy.data.objects.remove(stock,do_unlink=True)
    bpy.data.meshes.remove(data)


def box(c,d,coat,taper=(1,1)):
    q = V(c)-Z*d[2]*.5
    component(k.box('Folded plate',d,taper=taper),lambda p:q+p,coat)


def construct():
    global split
    split={}
    # A scant six centimetre clear slot between handrail and sign.
    box((0,0,1.074),(1.925,.046,.052),'rail')
    box((0,0,.20),(1.925,.051,.055),'bottom')
    box((0,0,.812),(1.905,.030,.361),lambda f:'stripes' if abs(f.normal.y)>.95 else 'hem')
    for sign in (-1,1):
        box((sign*.974,0,.6125),(.052,.054,.975),'post'+str(int(sign==1)))
        x=.80*sign
        if tier:
            outline=[(-.130,0),(.130,0),(.130,.047),(.115,.069),(-.115,.069),(-.130,.047)]
            component(k.sweep('Ballast',outline,.18),lambda p:V((x-p.y,p.x,p.z)),'pad'+str(int(sign==1)),.15)
            box((x,0,.14),(.053,.052,.168),'leg')
        else:
            box((x,0,.0345),(.189,.26,.069),'pad'+str(int(sign==1)),(.925,.937))
        for z in (.682,.944):
            # Four clamping saddles straddle the panel. They extend into
            # each end post and lap over both faces of the reflector.
            box((sign*.925,0,z),(.08,.069,.062),lambda f:'bolt' if abs(f.normal.y)>.95 else 'zinc')
            if tier==2:
                component(k.prism('Bolt through saddle',6,.019,.091,rotate=30),
                          lambda p:V((sign*.923+p.x,.0455-p.z,z+p.y)),
                          lambda f:'fastener' if abs(f.normal.z)>.9 else 'zinc',.088)
    for i in range(-5,6):
        x=i*.16
        if not tier and abs(i)<5:
            # Three-sided tube stock retains face width at distance.
            component(k.prism('Picket',3,.0147,.430,rotate=90),lambda p:p+V((x,0,.215)),'picket',.36)
        else:
            bottom=.054 if not tier else .215
            w=.031 if not tier else .026
            box((x,0,(.636+bottom)*.5),(w,.021,.636-bottom),'picket' if tier else 'through')
    if tier==2:
        for sign in (-1,1):
            for z in (1.073,.20):
                box((sign*.965,0,z),(.045,.061,.058),'zinc')


def build(tag):
    global coords, polys, uvs, colors, smooths, tier
    coords = []
    polys = []
    uvs = []
    colors = []
    smooths = []
    tier = ['067', '067-medium', '067-high'].index(tag)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.preferences.filepaths.temporary_directory = '/home/siduck/ssd/tmp'
    construct()
    limit = [228,342,456][tier]
    count = sum(len(p)-2 for p in polys)
    print('BUDGET', tag, count, limit, flush=True)
    if '--measure' in sys.argv:
        return
    assert count <= limit
    mesh = bpy.data.meshes.new('Pedbar')
    # Normalize the actual envelope only. No proxy vertices or hidden dimensions.
    lo = list(map(min, zip(*coords)))
    hi = list(map(max, zip(*coords)))
    print('ENVELOPE', lo, hi, flush=True)
    fixed = [tuple(spec['lo'][i]+(p[i]-lo[i])*(spec['hi'][i]-spec['lo'][i])/(hi[i]-lo[i]) for i in range(3)) for p in coords]
    mesh.from_pydata(fixed, [], polys)
    mesh.update()
    obj = bpy.data.objects.new('Pedbar '+tag, mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    for f in mesh.polygons:
        key=colors[f.index]
        for j in f.loop_indices:
            uvs[j]=atlas_uv(key,uvs[j])
        colors[f.index]=group[key]
    matnames = sorted(set(colors))

    for name in matnames:
        mesh.materials.append(material(name))
    for i, f in enumerate(mesh.polygons):
        f.material_index = matnames.index(colors[i])
        f.use_smooth = True
    mesh.uv_layers.new(name='Surface').data.foreach_set('uv', [x for pair in uvs for x in pair])
    mesh.update()
    normals = [f.normal.lerp(mesh.vertices[mesh.loops[j].vertex_index].normal,smooths[i]).normalized() for i,f in enumerate(mesh.polygons) for j in f.loop_indices]
    for (i,j),normal in split.items():normals[mesh.polygons[i].loop_start+j]=normal
    mesh.normals_split_custom_set(normals)
    assert not mesh.validate(verbose=True)
    assert len(mesh.loop_triangles) == count
    bpy.context.scene['recipe'] = 'construction/pedbar'
    bpy.context.scene['triangles'] = count
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(tag+'.blend')), compress=True)
    bpy.ops.export_scene.gltf(filepath=str(OUT/(tag+'.glb')), export_format='GLB', export_yup=True,
        export_image_format='JPEG', export_jpeg_quality=91, export_animations=False)


if __name__ == '__main__':
    for tag in sys.argv[sys.argv.index('--')+1:]:
        if tag != '--measure':
            build(tag)
