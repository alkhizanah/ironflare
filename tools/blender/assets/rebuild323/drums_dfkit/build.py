"""DFKit drums. Run from repo root via run.sh 054 054-medium 054-high."""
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
spec = json.loads((ROOT/'spec.json').read_text())['054']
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



def pallet(y,width):
    # Three continuous shoes run across X. Each shoe has two open fork
    # pockets, leaving three integral bearing blocks and a thin bottom board.
    outline=[(-1.1,0),(1.1,0),(1.1,.112),(.946,.112),(.946,.033),(.07,.033),
             (.07,.112),(-.07,.112),(-.07,.033),(-.946,.033),(-.946,.112),(-1.1,.112)]
    for j in (-1,0,1):
        def face(f):
            return 'cut' if abs(f.normal.x)>.9 else 'runner'
        component(k.sweep('Fork pockets',outline,.12),lambda v:v+Y*(y+j*(width*.5-.07)),face)
    for i in range(7):
        def coat(f):
            if abs(f.normal.y)>.9:return 'end'
            if abs(f.normal.x)>.9:return 'side'
            return 'pine'+str((i+int(y>0))%3)
        box(((i-3)*2.2/7,y,.13),(.274,width,.040),coat)


def barrel(x,y,coat,angle):
    # Keep the bearing rim in contact with the deck. Low bakes the two
    # very shallow pressed ribs. Other tiers follow their cross section.
    n=(13,14,18)[tier]
    rings=[(.298,.1497),(.291,.165)]
    if tier:
        for h in [.434,.718]:
            rings.extend([(.291,h-.0155),(.302,h),(.291,h+.0155)])
    if tier!=1:rings.append((.291,.996))
    rings.extend([(.297,1.011),(.28,1.011),(.277,.994)])
    def coat_at(f):
        if abs(f.normal.z)>.999:return coat+'_lid'
        return coat
    offset=len(polys)
    centre=V((x,y,0))
    def turn(p):
        return centre+V((p.x*cos(angle)-p.y*sin(angle),p.x*sin(angle)+p.y*cos(angle),p.z))
    component(k.lathe('Rolled chimes',rings,n),turn,coat_at,.97,True)
    # A radial split normal keeps the upright wall evenly lit right down
    # to the rolled edge. The inclined faces retain their physical normals.
    for i in range(offset,len(polys)):
        section=(i-offset)//n
        if section>=len(rings)-1:continue
        dr=rings[section+1][0]-rings[section][0]
        dz=rings[section+1][1]-rings[section][1]
        if not dz:continue
        slant=-dr/dz if dz<.05 else 0
        for j,idx in enumerate(polys[i]):
            p=V(coords[idx])-centre
            radial=V((p.x,p.y,0)).normalized()
            split[i,j]=(radial+Z*slant*.68).normalized()*(1 if dz>0 else -1)
    for j,(dx,r,h) in enumerate([(.187,.044,1.02),(-.199,.027,1.01)]):
        pos=turn(V((dx,0,0)))
        outline=[(r*1.09,.991),(r,h)]
        if tier==2:outline=[(r*1.11,.991),(r*1.11,.998),(r,h)]
        profile(pos,Z,outline,6,'bung',.19)


def construct():
    global split
    split={}
    pallet(-.52,.96)
    pallet(.50,1)
    barrel(-.52,-.5,'red',1.69)
    barrel(.52,-.5,'yellow',.36)
    barrel(-.52,.5,'blue',-1.881)
    barrel(.52,.5,'grey',3.037)


def build(tag):
    global coords, polys, uvs, colors, smooths, tier
    coords = []
    polys = []
    uvs = []
    colors = []
    smooths = []
    tier = ['054', '054-medium', '054-high'].index(tag)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.preferences.filepaths.temporary_directory = '/home/siduck/ssd/tmp'
    construct()
    limit = [1208,1812,2416][tier]
    count = sum(len(p)-2 for p in polys)
    print('BUDGET', tag, count, limit, flush=True)
    if '--measure' in sys.argv:
        return
    assert count <= limit
    mesh = bpy.data.meshes.new('Drums')
    # Normalize the actual envelope only. No proxy vertices or hidden dimensions.
    lo = list(map(min, zip(*coords)))
    hi = list(map(max, zip(*coords)))
    print('ENVELOPE', lo, hi, flush=True)
    fixed = [tuple(spec['lo'][i]+(p[i]-lo[i])*(spec['hi'][i]-spec['lo'][i])/(hi[i]-lo[i]) for i in range(3)) for p in coords]
    mesh.from_pydata(fixed, [], polys)
    mesh.update()
    obj = bpy.data.objects.new('Drums '+tag, mesh)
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
    for (i,j),normal in split.items():normals[mesh.polygons[i].loop_start+j]=normal
    mesh.normals_split_custom_set(normals)
    assert not mesh.validate(verbose=True)
    assert len(mesh.loop_triangles) == count
    bpy.context.scene['recipe'] = 'construction/drums'
    bpy.context.scene['triangles'] = count
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(tag+'.blend')), compress=True)
    bpy.ops.export_scene.gltf(filepath=str(OUT/(tag+'.glb')), export_format='GLB', export_yup=True,
        export_image_format='JPEG', export_jpeg_quality=91, export_animations=False)


if __name__ == '__main__':
    for tag in sys.argv[sys.argv.index('--')+1:]:
        if tag != '--measure':
            build(tag)
