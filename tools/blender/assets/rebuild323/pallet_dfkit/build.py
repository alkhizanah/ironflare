"""DFKit pallet. Run from repo root via run.sh 066 066-medium 066-high."""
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
spec = json.loads((ROOT/'spec.json').read_text())['066']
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
            axis=max(range(3),key=lambda k:abs(normal[k]))
            if mat.startswith("long"):axis=1
            if mat.startswith("fold"):axis=0
            a,b=[j for j in range(3) if j!=axis]
            for i in ids:
                u,v = (.003+.994*(pts[i][j]-lo[j])/max(hi[j]-lo[j],1e-7) for j in (a,b))
                uvs.append((u,v))
    bpy.data.objects.remove(stock,do_unlink=True)
    bpy.data.meshes.remove(data)


def box(c,d,coat,taper=(1,1)):
    q = V(c)-Z*d[2]*.5
    component(k.box('Folded plate',d,taper=taper),lambda p:q+p,coat)


def pallet():
    # One DFKit profile per runner, including its three bearing blocks.
    outline=[(-.6,0),(.6,0),(.6,.113),(.465,.113),(.465,.029),(.071,.029),
             (.071,.113),(-.071,.113),(-.071,.029),(-.465,.029),(-.465,.113),(-.6,.113)]
    for i in (-1,0,1):
        component(k.sweep('Fork pockets',outline,.137),lambda p:p+Y*(.430*i),
                  lambda f:'cut' if abs(f.normal.x)>.98 else ('heel' if i==1 else 'shoe'))
    if not tier:
        # Low unifies the under-deck and five boards in one stepped profile.
        # Its continuous bottom rests on all nine bearing blocks.
        shape=[(-.600,.111),(.600,.111)]
        for j in range(2,-3,-1):
            right=.243*j+.114
            left=.243*j-.114
            if j<2:shape.append((right,.126))
            shape.extend([(right,.150),(left,.150)])
            if j>-2:shape.append((left,.126))
        component(k.sweep('Deck and cross bearers',shape,1.),lambda p:p,
                  lambda f:'edge' if abs(f.normal.y)>.99 else 'deck1')
    else:
        for i in (-1,0,1):
            box((0,.430*i,.118),(1.197,.136,.017),'edge')
        for i in range(5):
            def face(f):
                if abs(f.normal.y)>.99:return 'end'
                if abs(f.normal.x)>.99:return 'edge'
                return 'deck'+str(i%2)
            box(((i-2)*.243,0,.137),(.228,1,.026),face)


def wrapped(row,col):
    import bmesh
    rng=Random(847+3*row+col)
    cross=row%2==0
    L=.557 if cross else .455
    W=.1521 if cross else .18615
    H=.1166
    offset=V((0,col*.304, .265+row*.232)) if cross else V((col*.372,0,.265+row*.232))
    # Keep bearing surfaces in contact. One nearly hidden bundle in each
    # of the low courses has a simple end rather than a second folded ring.
    basic=tier==0 and col==0 and row!=3
    def section(x,w,h,chamfer):
        for a,b in [(1,1),(-1,1),(-1,-1),(1,-1)]:
            if chamfer:
                yield x,a*(w-chamfer),b*h
                yield x,a*w,b*(h-chamfer)
            else:
                yield x,a*w,b*h
    vs=[]
    for sign in (-1,1):
        if basic:
            vs.extend(section(sign*L,W,H,0))
        else:
            fold=.019+rng.random()*.006
            vs.extend(section(sign*L,W-.015,H-.016,.009 if tier==2 else 0))
            vs.extend(section(sign*(L-fold),W,H,.020 if tier else 0))
    if tier==2 and row==3:
        vs.extend(section(0,W+.0018,H+.002,.023))
    # Form a convex bundle, then project each paper fold in its local frame.
    bm=bmesh.new()
    bmesh.ops.convex_hull(bm,input=[bm.verts.new(p) for p in vs])
    bm.normal_update()
    mesh=bpy.data.meshes.new('Wrapped stack')
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    stock=bpy.data.objects.new('Kraft wrapper',mesh)
    var=(row+2*col+3)%3
    def face(f):
        a,b,c=map(abs,f.normal)
        if a>=.82*max(b,c):
            idx=(0 if f.normal.x<0 else 2) if cross else (1 if f.normal.x<0 else 2)
            return 'fold'+str(idx)
        if b>=.75*c:
            idx=(1 if f.normal.y<0 else 2) if cross else (0 if f.normal.y>0 else 2)
            return 'long'+str(idx)
        return 'top'+str(var%2)
    def transform(p):
        # Paper depressed by a taut band. The longitudinal top crease
        # follows the strap across each of the outer bundles.
        if row==3 and col and p.z>.07:
            p=p.copy()
            p.z-=.004 if p.y*col<0 else .0008
        return offset+(p if cross else V((-p.y,p.x,p.z)))
    start=len(polys)
    first=len(uvs)
    component(stock,transform,face,.31 if basic else .54)
    # Vary the folded flaps while maintaining a continuous wrap at the edge.
    if (row+col)%2:
        for j in range(first,len(uvs)):
            u,v=uvs[j]
            uvs[j]=(1-u,v)
    for j in range(start,len(polys)):
        smooths[j]=.235 if basic else .45


def tie(x):
    # The folded return is embedded into the deck board at both ends.
    z=1.079
    outline=[(-.463,.129),(-.463,z-.021),(-.437,z+.007),(.437,z+.007),(.463,z-.021),(.463,.129),
             (.452,.129),(.452,z-.024),(.434,z-.004),(-.434,z-.004),(-.452,z-.024),(-.452,.129)]
    start=len(polys)
    component(k.sweep('Tensioned webbing',outline,.058),lambda p:V((x-p.y,p.x,p.z)),'weave',.14)
    cursor=sum(len(p) for p in polys[:start])
    for j in range(start,len(polys)):
        face=polys[j]
        pts=[coords[i] for i in face]
        if len(face)==4 and max(p[2] for p in pts)>.130:
            for q,(u,v,w) in enumerate(pts):
                # Arc length from the front anchorage around the top to the rear.
                t=w-.129 if v<-.44 else (v+1.39 if v<.44 else 2.911-w)
                uvs[cursor+q]=(.5+(u-x)/.059,.008+t/2.86)
        else:colors[j]='weave_edge'
        cursor+=len(face)
    if tier:
        box((x,-.320,1.085),(.069,.049,.010),'buckle')
        if tier==2:
            for j in (-1,1):
                box((x,-.320+j*.019,1.091),(.070,.006,.006),'buckle')


def construct():
    global split
    split={}
    pallet()
    for row in range(4):
        for col in (-1,0,1):
            wrapped(row,col)
    tie(-.302)
    tie(.302)


def build(tag):
    global coords, polys, uvs, colors, smooths, tier
    coords = []
    polys = []
    uvs = []
    colors = []
    smooths = []
    tier = ['066', '066-medium', '066-high'].index(tag)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.preferences.filepaths.temporary_directory = '/home/siduck/ssd/tmp'
    construct()
    limit = [584,876,1168][tier]
    count = sum(len(p)-2 for p in polys)
    print('BUDGET', tag, count, limit, flush=True)
    if '--measure' in sys.argv:
        return
    assert count <= limit
    mesh = bpy.data.meshes.new('Pallet')
    # Normalize the actual envelope only. No proxy vertices or hidden dimensions.
    lo = list(map(min, zip(*coords)))
    hi = list(map(max, zip(*coords)))
    print('ENVELOPE', lo, hi, flush=True)
    fixed = [tuple(spec['lo'][i]+(p[i]-lo[i])*(spec['hi'][i]-spec['lo'][i])/(hi[i]-lo[i]) for i in range(3)) for p in coords]
    mesh.from_pydata(fixed, [], polys)
    mesh.update()
    obj = bpy.data.objects.new('Pallet '+tag, mesh)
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
    bpy.context.scene['recipe'] = 'construction/pallet'
    bpy.context.scene['triangles'] = count
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(tag+'.blend')), compress=True)
    # Cycles resolves the shadow below the deck. In the GLB the three
    # overlapping runners otherwise read like solid timber across both slots.
    shade=mesh.color_attributes.new(name='Fork pocket shade',type='BYTE_COLOR',domain='CORNER')
    for f in mesh.polygons:
        for j in f.loop_indices:
            x,y,z=coords[mesh.loops[j].vertex_index]
            access=max(abs(x)/.60,abs(y)/.50)
            light=1.
            if z<.129:
                if f.normal.z<-.8:
                    light=.16
                elif z<.032 and f.normal.z>.8:
                    light=.13+.18*access
                else:
                    light=.13+.87*access**5
            shade.data[j].color=(light,light,light,1.)
    mesh.color_attributes.active_color=shade
    bpy.ops.export_scene.gltf(export_vertex_color='ACTIVE',filepath=str(OUT/(tag+'.glb')), export_format='GLB', export_yup=True,
        export_image_format='JPEG', export_jpeg_quality=91, export_animations=False)


if __name__ == '__main__':
    for tag in sys.argv[sys.argv.index('--')+1:]:
        if tag != '--measure':
            build(tag)
