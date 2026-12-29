"""DFKit mixer. Run from repo root via run.sh 065 065-medium 065-high."""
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
spec = json.loads((ROOT/'spec.json').read_text())['065']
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



def bar(a,b,w,d,paint):
    a,b=V(a),V(b)
    rot=Z.rotation_difference((b-a).normalized())
    component(k.box('Cradle',(w,d,(b-a).length)),lambda v:a+rot@v,paint,.145)


def vessel(origin):
    # The top roll, sloping cone, gear band, bowl and inside form a single shell.
    n=(16,20,24)[tier]
    tilt=Z.rotation_difference(V((0,-.648,.762)).normalized())
    rings=[(.169,-.399),(.338,-.298),(.403,-.145),(.410,-.048),
           (.431,-.041),(.431,.033),(.411,.042),
           (.252,.411),(.259,.422),(.237,.429),(.232,.411),
           (.376,.019),(.238,-.316)]
    if tier:
        rings[1:1]=[(.254,-.364)]
        rings[-4:-4]=[(.251,.434)]
        rings.insert(-1,(.364,-.161))
    if tier==2:
        rings.insert(-1,(.310,-.259))
        rings.insert(rings.index((.252,.411)),(.30,.327))
    edge=rings.index((.252,.411))
    band=rings.index((.431,-.041))
    bottom=rings.index((.232,.411))
    def color(f):
        i=f.index//n
        if i>=len(rings)-1:return 'plate' if f.normal.z<0 else 'inside'
        if band-1<=i<=band+1:return 'gear'
        if i>=bottom:return 'inside'
        return 'rim' if i>=edge else 'paint'
    offset=len(polys)
    uv=len(uvs)
    component(k.lathe('Spin-formed bowl',rings,n),lambda p:origin+tilt@p,color,.75,True)
    def slope(i):
        r,z=rings[i]
        s,t=rings[i+1]
        return V((t-z,0,r-s)).normalized()
    for i in range(len(rings)-1):
        for j in range(n):
            poly=offset+i*n+j
            for h,idx in enumerate(polys[poly]):
                p=tilt.inverted()@(V(coords[idx])-origin)
                m=i+int(h>=2)
                direction=slope(i)
                adjacent=i+1 if h>=2 else i-1
                if 0<=adjacent<len(rings)-1:
                    # Split the gear steps but let the lip catch a soft highlight.
                    if i>=edge and i<bottom and edge<=adjacent<bottom:
                        direction=(direction+slope(adjacent)).normalized()
                    elif i<band-1 and adjacent<band-1 or i>=bottom and adjacent>=bottom:
                        direction=direction.lerp(slope(adjacent),.45).normalized()
                    elif band+1<i<edge and band+1<adjacent<edge:
                        direction=direction.lerp(slope(adjacent),.5).normalized()
                radial=V((p.x,p.y,0)).normalized()
                split[poly,h]=tilt@(direction.x*radial+direction.z*Z)
                v=(p.z+.399)/.810
                if colors[poly]=='gear':v=(p.z+.048)/.090
                if colors[poly]=='rim':v=(m-edge)/(bottom-edge)
                if colors[poly]=='inside':v=(p.z+.316)/.727
                uvs[uv]=((j+int(h in (1,2)))/n,v)
                uv+=1
    # Internal lifting paddle anchored in the tapered inner wall.
    fin=[(.028,-.202),(.32,-.207),(.295,.263),(.051,.224)]
    component(k.sweep('Mixing blade',fin,.021),lambda p:origin+tilt@V((p.x,p.y+.046,p.z)),'blade')


def wheel(p):
    n=(12,14,16)[tier]
    m=(3,3,4)[tier]
    start=len(coords)
    for j in range(n):
        d=Y*cos(2*pi*j/n)+Z*sin(2*pi*j/n)
        for i in range(m):
            a=2*pi*i/m
            coords.append(tuple(p+d*(.165+.018*cos(a))+X*(.016*sin(a))))
    for j in range(n):
        for i in range(m):
            face=[]
            for a,b in [(j,i),(j+1,i),(j+1,i+1),(j,i+1)]:
                face.append(start+(a%n)*m+b%m)
                uvs.append((a/n,b/m))
            polys.append(face)
            colors.append('iron')
            smooths.append(.985)
    for i in range(5):
        a=2*pi*i/5+.19
        rod(p,p+(Y*cos(a)+Z*sin(a))*.165,.016,'iron',3+tier,.67)


def construct():
    global split
    split={}
    o=V((0,.009,.784))
    vessel(o)
    wheel(o-X*.48)
    profile(o,-X,[(.041,.398),(.041,.503)],6,lambda f:'hub' if abs(f.normal.z)>.9 else 'iron',.33)
    profile(o,X,[(.071,.395),(.071,.495)],8,lambda f:'bearing' if abs(f.normal.z)>.9 else 'paint',.48)
    for s in (-1,1):
        top=o+s*X*.421
        base=V((s*.391,-.437,.028))
        fork=V((s*.379,.324,.166))
        bar(base,top,.064,.066,'leg')
        bar(fork,top,.061,.062,'leg')
        box((base.x,-.437,.022),(.103,.124,.044),'rubber')
        # Sidewalls carry concentric pressed steel hubs and tire lettering ridges.
        rings=[(.142,.386),(.166,.403),(.166,.475),(.146,.492)]
        if tier:
            rings.extend([(.084,.486),(.080,.493)])
        start=len(polys)
        profile((0,.324,.166),s*X,rings,(12,12,16)[tier],
                lambda f:('hubcap' if tier else 'sidewall') if abs(f.normal.z)>.9999 else ('sidewall' if abs(f.normal.z)>.975 else 'tire'),.73)
        # Project the shoulder and the rim without stretching the center texture.
        for j in range(start,len(polys)):
            if colors[j] not in ('sidewall','hubcap'):continue
            first=sum(len(f) for f in polys[:j])
            radius=.160
            for t,idx in enumerate(polys[j]):
                dx,y,z=coords[idx]
                uvs[first+t]=(.5+(y-.324)/(2*radius),.5+(z-.166)/(2*radius))
                split[j,t]=X*s*(1 if abs(dx)>.430 else -1)
        if tier:
            bar(fork,base.lerp(top,.245),.031,.043,'leg')
    box((0,.324,.166),(.906,.044,.045),'iron')
    # An octagonal folded motor cover with louvres on the end and front.
    panel=[(-.134,-.154),(.136,-.154),(.164,-.12),(.164,.125),(.136,.15),
           (-.134,.15),(-.162,.125),(-.162,-.12)]
    c=V((.318,.058,.38))
    component(k.sweep('Pressed motor case',panel,.248),lambda p:c+V((-p.y,p.x,p.z)),
              lambda f:'vent' if f.normal.y<-.99 or f.normal.x<-.99 else 'case',.19)
    if tier==2:
        for i in range(5):
            box(c+V((.124,-.001,.086-i*.0365)),(.020,.187,.012),'case')


def build(tag):
    global coords, polys, uvs, colors, smooths, tier
    coords = []
    polys = []
    uvs = []
    colors = []
    smooths = []
    tier = ['065', '065-medium', '065-high'].index(tag)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.preferences.filepaths.temporary_directory = '/home/siduck/ssd/tmp'
    construct()
    limit = [884,1326,1768][tier]
    count = sum(len(p)-2 for p in polys)
    print('BUDGET', tag, count, limit, flush=True)
    if '--measure' in sys.argv:
        return
    assert count <= limit
    mesh = bpy.data.meshes.new('Mixer')
    # Normalize the actual envelope only. No proxy vertices or hidden dimensions.
    lo = list(map(min, zip(*coords)))
    hi = list(map(max, zip(*coords)))
    print('ENVELOPE', lo, hi, flush=True)
    fixed = [tuple(spec['lo'][i]+(p[i]-lo[i])*(spec['hi'][i]-spec['lo'][i])/(hi[i]-lo[i]) for i in range(3)) for p in coords]
    mesh.from_pydata(fixed, [], polys)
    mesh.update()
    obj = bpy.data.objects.new('Mixer '+tag, mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    # Store distance along the drum axis in the unscaled construction
    # coordinates. The rim and exterior are outside this occlusion bake.
    axis = V((0,-.648,.762)).normalized()
    cavity = {f.index for f in mesh.polygons if colors[f.index] in ('inside','blade')}
    out = max(axis.dot(V(coords[i])) for index in cavity for i in mesh.polygons[index].vertices)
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
    bpy.context.scene['recipe'] = 'construction/mixer'
    bpy.context.scene['triangles'] = count
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(tag+'.blend')), compress=True)
    # Browser lighting lacks the enclosure shadow that Cycles computes.
    ao=mesh.color_attributes.new(name='Bowl daylight',type='BYTE_COLOR',domain='CORNER')
    for f in mesh.polygons:
        for j in f.loop_indices:
            d = out - axis.dot(V(coords[mesh.loops[j].vertex_index]))
            light = .085+.39/(1+max(0.,d)*13)**1.8 if f.index in cavity else 1.
            ao.data[j].color = (light,light,light,1.)
    mesh.color_attributes.active_color=ao
    bpy.ops.export_scene.gltf(export_vertex_color='ACTIVE', filepath=str(OUT/(tag+'.glb')), export_format='GLB', export_yup=True,
        export_image_format='JPEG', export_jpeg_quality=91, export_animations=False)


if __name__ == '__main__':
    for tag in sys.argv[sys.argv.index('--')+1:]:
        if tag != '--measure':
            build(tag)
