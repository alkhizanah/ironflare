"""DFKit crane. Run from repo root via run.sh 053 053-medium 053-high."""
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
spec = json.loads((ROOT/'spec.json').read_text())['053']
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



def foot(x,y):
    # The struts push directly into the anchor plates, in the diagonal
    # planes through the four corner legs and the centre of the slewing ring.
    a,b=x*3,y*3
    box((a,b,.45),(1.8,1.8,.9),'footing',(.96,.96))
    box((a,b,.937),(1.29,1.29,.154),'shoe')
    rod((a,b,1),(1.28*x,1.28*y,1.19),.246,'coat',4+tier*2)
    rod((a,b,1),(1.28*x,1.28*y,5.37),.252,'coat',(5,7,8)[tier])
    if tier:
        box((a,b,1.055),(.88,.9,.128),'gusset')
        for q in [-1,1]:
            rod((a+.47*q,b-.47*q,.97),(a+.47*q,b-.47*q,1.166),.087,'shoe',4+tier)


def tower():
    corners=[(-1,-1),(1,-1),(1,1),(-1,1)]
    def leg(i,j):
        x,y=corners[i%4]
        return (x*1.28,y*1.28,1.2+j*(41.3/15))
    for i,(x,y) in enumerate(corners):
        foot(x,y)
        box((1.28*x,1.28*y,21.76),(.405,.405,41.49),'post')
        for j in range(16):
            a,b=leg(i,j),leg(i+1,j)
            rod(a,b,.151,'tie',(3,4,5)[tier],.45)
            box(a,(.542,.542,.464),'gusset')
            if tier==2 and j%3==0:
                # Studs at the section splices project past the gusset faces.
                for h in [-.085,.085]:
                    rod((a[0],a[1]+y*.216,a[2]+h),(a[0],a[1]+y*.317,a[2]+h),.063,'zinc',5)
            if j<15:
                # Same winding around the tower. The far face reads as the
                # opposing diagonal from either orthographic elevation.
                m,n=(i,i+1) if j%2==0 else (i+1,i)
                rod(leg(m,j),leg(n,j+1),.139,'brace',(4,5,6)[tier],.61)
    for x in [.55,1.0]:
        box((x,0,21.8),(.074,.074,41.31),'shoe')
    for j in range(1+45*(1+tier)):
        h=1.60+.90*j/(1+tier)
        rod((.55,0,h),(1,0,h),.036,'zinc',3)
    for h in [1.15,14.64,28.54,42.43]:
        box((.63,0,h),(.98,2.61,.094),'shoe')
        if tier==2:
            for y in [-.58,.58]:box((.63,y,h+.059),(.85,.07,.068),'zinc')


def rig():
    # Straight triangular lattice in the long centre span, with end bays
    # tapering toward separate pinned clevises at each end.
    def base(j,s):
        t=j/15
        w=min(.865,.268+.36*j,.224+.312*(15-j))
        return V((-1.48-38.055*t,w*s,44.02+13.54*t))
    def top(j):
        t=(j+.5)/15
        return V((-1.48-38.055*t+.28,0,44.02+13.54*t+min(1.61,.794+.63*j,.195+.527*(14-j))))
    n=(4,6,8)[tier]
    for s in (-1,1):
        for j,k2 in [(0,2),(2,13),(13,15)]:
            rod(base(j,s),base(k2,s),.194,'coat',n)
        for j in range(15):
            for q in (j,j+1):rod(base(q,s),top(j),.141,'brace',(4,5,6)[tier])
        shape=[(-2.825,44.62),(-1.87,43.70),(-1.034,43.68),(-.984,44.21),(-1.48,44.91)]
        component(k.sweep('Jib cheek',shape,.201),lambda v:v+s*.386*Y,'gusset')
        if tier:
            for a,h in [(-1.37,44.49),(-2.01,44.31)]:
                rod((a,.442*s,h),(a,.57*s,h),.106,'zinc',5+tier)
    if tier==2:
        for j in [2,5,8,11,13]:
            p=top(j)
            along=(top(j+1)-top(j-1)).normalized()
            rod(p-.113*along,p+.113*along,.193,'gusset',6)
    for i in range(1,15):
        rod(base(i,-1),base(i,1),.09,'tie',3+tier)
        if tier:rod(base(i,-1 if i%2 else 1),base(i+1,1 if i%2 else -1),.079,'tie',3)
    for a,b in [(0,1),(1,2),(2,11),(11,12),(12,13),(13,14)]:
        rod(top(a),top(b),.194,'coat',n)
    rod(top(14),(-39.535,0,57.685),.174,'coat',n)
    rod((-1.48,-.86,44.08),(-1.48,.86,44.08),.241,'shoe',n+2)
    for s in [-1,1]:
        box((-1.47,.686*s,43.93),(.68,.288,.792),'gusset')
        rod((-1.48,.805*s,44.08),(-1.48,.935*s,44.08),.148,'zinc',n+1)
    # Sheave, stays, load block, swivel and curled steel hook.
    profile((-39.535,0,57.685),Y,[(.568,-.242),(.568,.242)],8+tier*4,'shoe')
    for s in (-1,1):
        rod((-39.535,.218*s,57.685),(-39.535,.346*s,57.685),.456,'gusset',n+2)
        rod((-39.535,.333*s,57.685),(-39.535,.427*s,57.685),.159,'shoe',n)
        rod((3.25,.33*s,50.832),(-39.535,.209*s,57.685+.45*s),.071,'cable',4)
    rod((-40.055,0,57.709),(-40.055,0,35.25),.078,'cable',4)
    box((-40.055,0,34.85),(.88,.626,1.3),'gusset',(.94,.91))
    box((-40.055,0,34.611),(.88,.622,.164),'shoe')
    rod((-40.055,-.34,35.115),(-40.055,.34,35.115),.135,'shoe',n)
    hook=[(-40.055,34.3),(-40.055,33.71),(-40.36,33.39),(-40.383,33.065),(-40.11,32.855),(-39.832,32.939),(-39.714,33.267)]
    for (a,z),(b,w) in zip(hook,hook[1:]):
        d=V((b-a,0,w-z)).normalized()
        rod(V((a,0,z))-.052*d,V((b,0,w))+.048*d,.116,'shoe',n)


def deck():
    box((0,0,42.61),(3.11,3.11,.438),'gusset')
    rod((0,0,42.795),(0,0,43.307),1.317,'shoe',12+tier*4)
    box((4.4,0,43.47),(12.3,2.6,.475),'post')
    box((5.85,0,43.212),(8.1,2.307,.138),'shoe')
    for x in [8.33,9.29,10.25]:
        box((x,0,42.318),(.86,2.9,1.869),'ballast',(.98,.96))
        box((x,0,43.224),(.352,2.88,.18),'shoe')
        if tier:
            box((x,0,41.432),(.864,2.914,.094),'shoe')
            for y in [-1.435,1.435]:box((x,y,43.187),(.274,.115,.494),'zinc')
    # Cab at the original negative-Y station underneath the front of the
    # counterdeck. The cream machinery house sits behind the support legs.
    box((-.575,-2.075,40.975),(2.25,1.45,.25),'post')
    box((-.575,-2.075,41.475),(2.05,1.25,.78),'coat')
    box((-.575,-2.075,42.425),(1.976,1.18,1.176),'glass')
    box((-.575,-2.08,43.128),(2.29,1.44,.278),'cream')
    for x in [-1.56,-.62,.41]:
        for y in [-1.49,-2.66]:box((x,y,42.415),(.105,.104,1.19),'cream')
    box((5.3,0,44.812),(4.2,2.36,2.242),'cream')
    box((5.3,0,45.85),(4.36,2.445,.194),'cream')
    for sign in [-1,1]:
        box((6.15,1.189*sign,44.721),(1.36,.057,1.351),'vent')
        box((4.325,1.189*sign,44.677),(1.41,.053,1.519),'glass')
        for a,b in [(-.34,3.19),(7.37,10.445)]:
            for x in [a,(a+b)*.5,b]:box((x,1.236*sign,44.226),(.082,.082,1.109),'coat')
            for h in [44.226,44.761]:box(((a+b)*.5,1.236*sign,h),(b-a,.08,.091),'tie')
        if tier:
            for h in (44.02,45.36):box((4.325,1.23*sign,h),(1.642,.089,.081),'shoe')
            for x in (3.552,5.098):box((x,1.23*sign,44.681),(.097,.092,1.42),'cream')
            for x in [8.33,9.29,10.25]:
                rod((x,sign*1.48,43.046),(x,sign*1.556,43.046),.079,'shoe',4+tier)
        peak=(3.25,.327*sign,50.85)
        rod((.155,1.018*sign,43.651),peak,.229,'coat',4+2*tier)
        rod((6.844,1.011*sign,45.87),peak,.165,'coat',4+2*tier)
        rod((10.28,1.019*sign,43.67),peak,.068,'cable',4)
    for h in [44.226,44.761]:box((10.445,0,h),(.065,2.50,.078),'tie')
    box((3.25,0,50.85),(.825,.953,.573),'gusset')
    rod((3.25,-.623,50.85),(3.25,.623,50.85),.179,'shoe',6+tier*2)
    for t in [.355,.685]:
        box((.155+3.095*t,0,43.651+7.199*t),(.154,2.036-1.382*t,.14),'tie')


def construct():
    tower()
    deck()
    rig()


def build(tag):
    global coords, polys, uvs, colors, smooths, tier
    coords = []
    polys = []
    uvs = []
    colors = []
    smooths = []
    tier = ['053', '053-medium', '053-high'].index(tag)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.preferences.filepaths.temporary_directory = '/home/siduck/ssd/tmp'
    construct()
    limit = [4880,7320,9760][tier]
    count = sum(len(p)-2 for p in polys)
    print('BUDGET', tag, count, limit, flush=True)
    if '--measure' in sys.argv:
        return
    assert count <= limit
    mesh = bpy.data.meshes.new('Crane')
    # Normalize the actual envelope only. No proxy vertices or hidden dimensions.
    lo = list(map(min, zip(*coords)))
    hi = list(map(max, zip(*coords)))
    print('ENVELOPE', lo, hi, flush=True)
    fixed = [tuple(spec['lo'][i]+(p[i]-lo[i])*(spec['hi'][i]-spec['lo'][i])/(hi[i]-lo[i]) for i in range(3)) for p in coords]
    mesh.from_pydata(fixed, [], polys)
    mesh.update()
    obj = bpy.data.objects.new('Crane '+tag, mesh)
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
    bpy.context.scene['recipe'] = 'construction/crane'
    bpy.context.scene['triangles'] = count
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(tag+'.blend')), compress=True)
    bpy.ops.export_scene.gltf(filepath=str(OUT/(tag+'.glb')), export_format='GLB', export_yup=True,
        export_image_format='JPEG', export_jpeg_quality=91, export_animations=False)


if __name__ == '__main__':
    for tag in sys.argv[sys.argv.index('--')+1:]:
        if tag != '--measure':
            build(tag)
