"""DFKit fence. Run from repo root via run.sh 055 055-medium 055-high."""
import sys
sys.dont_write_bytecode = True
from math import pi, sin, cos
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
spec = json.loads((ROOT/'spec.json').read_text())['055']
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


def rod(a,b,r,coat,n=3,smooth=.71):
    a,b = V(a),V(b)
    delta = b-a
    rot = Z.rotation_difference(delta.normalized())
    component(k.prism('Member',n,r,delta.length,rotate=180/n),lambda p:a+rot@p,coat,smooth,True)


def profile(p,axis,rings,n,mat,blend=.8):
    q = V(p)
    rot = Z.rotation_difference(V(axis).normalized())
    component(k.lathe('Fitting',rings,n),lambda u:q+rot@u,mat,blend,True)



def rail(center,height,horizontal):
    # Welded square tubing. The outer caps stop at the original limits.
    w=.0296 if not horizontal else .0286
    b=.0048
    if tier==2:
        outline=[(-w+b,-w),(w-b,-w),(w,-w+b),(w,w-b),
                 (w-b,w),(-w+b,w),(-w,w-b),(-w,-w+b)]
    else:outline=[(-w,-w),(w,-w),(w,w),(-w,w)]
    def shape(v):
        q=v-Z*(height*.5)
        return V(center)+(V((q.z,q.y,-q.x)) if horizontal else q)
    def face(f):
        if abs(f.normal.z)>.95:return 'cap'
        return ('rail' if center[2]<1 else 'top') if horizontal else 'post'
    component(k.sweep('Galvanized tube',outline,height,axis='z'),shape,face,.11)


def panel(s):
    for u in [.05,1.95]:
        rail((u*s,0,1.064),1.888,False)
        dx=.067 if u<1 else .062
        x=u if u<1 else 1.98-dx*.5
        box((s*x,0,2.0005),(dx,.068,.037),'cap')
    for z in [.24,1.99]:
        rail((s,0,z),1.852,True)
    # Keep the fine welded wires tangent within the mesh. Lower tier
    # cross sections and a lighter wire finish limit subpixel coverage.
    sides=3 if not tier else 4
    r=.00398 if not tier else .00415
    for i in range(1,10):
        x=s*(.08+.184*i)
        rod((x,0,.258),(x,0,1.973),r,'wire',sides,.94)
    for h in [.62,1.12,1.62]:
        rod((s*.068,-.0043,h),(s*1.932,-.0043,h),r+.00024,'wire',sides,.94)


def support(s):
    # Original inset rubber foot. A separate bridge socket bears directly
    # into the base and captures the underside of the continuous lower rail.
    x=1.72*s
    outline=[(-.54,0),(.54,0),(.54,.074),(.405,.15),(-.405,.15),(-.54,.074)]
    def face(f):
        return 'reflectors' if abs(f.normal.y)>.97 else 'rubber'
    component(k.sweep('Ballast',outline,.26),lambda p:V((x-p.y,p.x,p.z)),face,.085)
    box((x,0,.18),(.22,.13,.095),'socket',(.89,.84))
    if tier:
        box((x,0,.151),(.238,.181,.021),'cap')
        if tier==2:
            for h in [-.045,.045]:
                box((x,h,.217),(.175,.025,.068),'socket')


def construct():
    for side in [-1,1]:
        panel(side)
        support(side)
    for z in [.645,1.545]:
        box((0,0,z),(.188,.087,.085),'clamp')
        if tier:
            for x in [-.05,.05]:
                rod((x,-.056,z),(x,.056,z),.018,'cap',6,.13)
        if tier==2:
            for x in [-.05,.05]:
                rod((x,-.047,z),(x,-.041,z),.023,'socket',5,.14)


def build(tag):
    global coords, polys, uvs, colors, smooths, tier
    coords = []
    polys = []
    uvs = []
    colors = []
    smooths = []
    tier = ['055', '055-medium', '055-high'].index(tag)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.preferences.filepaths.temporary_directory = '/home/siduck/ssd/tmp'
    construct()
    limit = [432,648,864][tier]
    count = sum(len(p)-2 for p in polys)
    print('BUDGET', tag, count, limit, flush=True)
    if '--measure' in sys.argv:
        return
    assert count <= limit
    mesh = bpy.data.meshes.new('Fence')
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
    mesh.uv_layers.new(name='Surface').data.foreach_set('uv', [x for pair in uvs for x in pair])
    mesh.update()
    normals = [f.normal.lerp(mesh.vertices[mesh.loops[j].vertex_index].normal,smooths[i]).normalized() for i,f in enumerate(mesh.polygons) for j in f.loop_indices]
    mesh.normals_split_custom_set(normals)
    assert not mesh.validate(verbose=True)
    assert len(mesh.loop_triangles) == count
    bpy.context.scene['recipe'] = 'construction/fence'
    bpy.context.scene['triangles'] = count
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(tag+'.blend')), compress=True)
    bpy.ops.export_scene.gltf(filepath=str(OUT/(tag+'.glb')), export_format='GLB', export_yup=True,
        export_image_format='JPEG', export_jpeg_quality=91, export_animations=False)


if __name__ == '__main__':
    for tag in sys.argv[sys.argv.index('--')+1:]:
        if tag != '--measure':
            build(tag)
