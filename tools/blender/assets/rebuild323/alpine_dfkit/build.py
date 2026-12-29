"""Staged A-frame study. Blender --python build.py -- 001 001-medium 001-high"""
import sys
sys.dont_write_bytecode = True
import json
from pathlib import Path
from math import pi, sin, cos
from random import Random

import bpy
import bmesh
from mathutils import Vector as V, Matrix

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[2] / 'kit')]
import dfkit as k
import surface

ROOT = Path('/home/siduck/ssd/ironflare/rebuild323')
SPECS = json.loads((ROOT / 'spec.json').read_text())
OUT = ROOT / 'dfkit'
OUT.mkdir(exist_ok=True)
X,Y,Z = V((1,0,0)),V((0,1,0)),V((0,0,1))


def coat(ob, mat, axis=None, period=None):
    """Project grain along each member and fit custom bakes to glazed and metal panels."""
    me = ob.data
    me.update()
    keys = [mat] if isinstance(mat,str) else list(mat)
    for key in dict.fromkeys(keys):
        me.materials.append(surface.material(key))
    layer = me.uv_layers.new(name='Grain')
    grain = Random(ob.name)
    offset = grain.random(),grain.random()
    if ob.name in ('Fir boards','Porch boards'):
        offset = 0.,0.
    for f in me.polygons:
        key = keys[f.index] if len(keys)>1 else keys[0]
        f.material_index = me.materials.find(key)
        length = period or surface.paints[key][1]
        n = f.normal
        a = V(axis).normalized() if axis is not None else (Z if abs(n.z)<.8 else Y)
        if abs(a.dot(n))>.97:
            a = X if abs(n.x)<.8 else Y
        b = n.cross(a).normalized()
        a = b.cross(n).normalized()
        uv = [(b.dot(me.vertices[j].co),a.dot(me.vertices[j].co)) for j in f.vertices]
        fit = key in ('window','curtains','roof')
        lo = [min(p[j] for p in uv) for j in (0,1)]
        span = [max(p[j] for p in uv)-lo[j] for j in (0,1)]
        for li, p in zip(f.loop_indices,uv):
            if fit:
                q = tuple((p[j]-lo[j])/max(span[j],1e-6) for j in (0,1))
            else:
                q = tuple(p[j]/length+(0 if key=='roof' else offset[j]) for j in (0,1))
            layer.data[li].uv = q
    return ob


def box(name,m,p,d,axis=None,taper=(1,1)):
    ob = k.box(name,d,(p[0],p[1],p[2]-d[2]*.5),taper=taper)
    # Skip only faces inside the recess or covered by a crossing beam.
    front_parts = {'Inset door','Planked leaf','Casing','Pintle strap','Door head','Handle',
                   'Glazing rail','Quarter light post','Clerestory jamb','King post','Inner lining'}
    back_parts = {'Jamb','Sill','Lintel','Rebate','Cold reflection','Glazing bar','Transom'}
    if name in front_parts|back_parts:
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        behind = 1 if name in front_parts else -1
        remove = []
        for f in bm.faces:
            if (f.normal.y*behind>.9 or
                (name in ('Cold reflection','Planked leaf') and abs(f.normal.y)<.1) or
                (name in ('Jamb','Glazing bar','Quarter light post','Clerestory jamb','King post','Casing','Inner lining') and abs(f.normal.z)>.9) or
                (name in ('Transom','Glazing rail') and abs(f.normal.x)>.9)):
                remove.append(f)
        bmesh.ops.delete(bm,geom=remove,context='FACES')
        bm.to_mesh(ob.data)
        bm.free()
    return coat(ob,m,
                axis if axis is not None else (X,Y,Z)[max(range(3),key=d.__getitem__)])


def beam(name,m,a,b,w,d=None,sides=0):
    vec = V(b)-V(a)
    if sides:
        ob = k.prism(name,sides,w,vec.length,rotate=180/sides)
    else:
        ob = k.box(name,(w,d or w,vec.length))
    ob.data.transform(Matrix.Translation(a) @ Z.rotation_difference(vec.normalized()).to_matrix().to_4x4())
    return coat(ob,m,vec)


def mesh(name,m,vertices,faces,axis=None,smooth=False):
    me = bpy.data.meshes.new(name)
    me.from_pydata(vertices,[],faces)
    me.update()
    ob = bpy.data.objects.new(name,me)
    bpy.context.collection.objects.link(ob)
    if smooth:
        for f in me.polygons:
            f.use_smooth = True
    return coat(ob,m,axis)


def loft(name,m,rings,axis=None,caps=(True,True),smooth=False,reverse=False):
    n = len(rings[0])
    faces = []
    for j in range(len(rings)-1):
        for i in range(n):
            a,b = j*n+i,j*n+(i+1)%n
            faces.append((a,b,b+n,a+n))
    if caps[0]:
        faces.append(tuple(reversed(range(n))))
    if caps[1]:
        faces.append(tuple(range((len(rings)-1)*n,len(rings)*n)))
    if reverse:
        faces = [tuple(reversed(f)) for f in faces]
    return mesh(name,m,sum(rings,[]),faces,axis,smooth)


def drift(x,y,z,rx,ry,h,n=9):
    rings = []
    phase = rng.random()*pi
    radii = [rng.uniform(.82,1.13) for i in range(n)]
    for r,d in ([(1,-.055),(.49,.9)] if tier<2 or h<.21 else [(1,-.055),(.72,.68),(.36,1)]):
        ring = []
        for i in range(n):
            a = (i/n)*2*pi+phase
            ring.append((x+rx*(cos(a)*r*radii[i]+.06*d),y+ry*(sin(a)*r*radii[i]+.08*d),
                         z+h*d*rng.uniform(.9,1.1)))
        rings.append(ring)
    loft('Settled powder','snow',rings,caps=(False,True),smooth=True)


def window(x,y,z,w,h,s):
    # A deep rebated pane, a projected sill, and putty bars.
    box('Rebate','soot',(x,y+s*.021,z),(w+.14,.065,h+.14))
    box('Cold reflection','curtains',(x,y+s*.058,z),(w,.023,h),Z)
    for i in (-1,1):
        box('Jamb','pine',(x+i*(w+.065)*.5,y+s*.083,z),(.087,.17,h+.12))
        box('Lintel' if i>0 else 'Sill','pine',(x,y+s*.115,z+i*(h+.08)*.5),
            (w+.28,.25 if i<0 else .19,.11))
    box('Glazing bar','pine',(x,y+s*.088,z),(.047,.08,h))
    box('Transom','pine',(x,y+s*.09,z),(w,.082,.055))


def door(x,y,z,w,h,s):
    box('Inset door','soot',(x,y,z+h/2),(w+.11,.17,h+.09))
    box('Planked leaf','cladding',(x,y+.095*s,z+h/2),(w,.036,h),Z)
    for i in (-1,1):
        box('Casing','pine',(x+i*(w+.11)*.5,y+s*.123,z+h/2),(.137,.235,h+.08))
        box('Pintle strap','iron',(x,y+s*.135,z+h*(.5+i*.28)),(w*.94,.05,.112))
    box('Door head','pine',(x,y+s*.105,z+h+.068),(w+.43,.26,.153))
    box('Handle','iron',(x+w*.35,y+.178*s,z+h*.48),(.065,.12,.19))



def band(name,m,profiles,axis,norm,smooth=False):
    """Open strip with its buried edges shared by the receiving surface."""
    n = len(profiles[0])
    verts = sum(profiles,[])
    faces = []
    for j in range(len(profiles)-1):
        for i in range(n-1):
            a = n*j+i
            f = (a,a+1,a+1+n,a+n)
            if name=='Wind-packed ridge':
                flip = False
            elif name in ('Rolled hem','Eave scatter'):
                flip = norm.x<0
            else:
                flip = (V(verts[a+1])-V(verts[a])).cross(V(verts[a+n])-V(verts[a])).dot(norm)<0
            if flip:
                f = f[::-1]
            faces.append(f)
    return mesh(name,m,verts,faces,axis,smooth)


def roof():
    y0,y1 = -3.15,5.04
    peak,eave,w = 6.53,.08,2.568
    for s in (-1,1):
        run = V((s*w,0,eave-peak))
        normal = V((s*(peak-eave),0,w)).normalized()
        def pt(t,y,h=0):
            return V((0,y,peak))+run*t+normal*h
        # The two inner faces close at the mitre, their soffits extending past the glass.
        profile = [(0,peak),(w*s,eave),(s*(w-.238),eave),(0,peak-.462)]
        slab = k.sweep('Standing seam pans',profile,y1-y0,at=(0,(y0+y1)/2,0))
        coat(slab,['roof' if f.normal.dot(normal)>.99 else 'soot' for f in slab.data.polygons],-run)
        for i in range(1,9):
            y = y0+(y1-y0)*i/9
            seam = [(-.023,-.002),(.002,.041),(.025,-.002)]
            if tier>0:
                seam = [(-.023,-.002),(-.011,.045),(.012,.045),(.023,-.002)]
            band('Double lock','iron',[[pt(t,y+off,h) for off,h in seam] for t in (.009,.987)],run,normal)
        band('Rolled hem','steel',[[pt(.988,y,-.002),pt(.99,y,.046),pt(1.003,y,.029),
                                   pt(1.003,y,-.021)] for y in (y0,y1)],Y,normal)
        # Mitred verge, cut vertically at the ridge and horizontally at the foot.
        for y,o in ((y0,-1),(y1,1)):
            for j,(a,b,depth,offset) in enumerate([(2.265,2.538,.23,.012),(2.316,2.486,.039,.141)]):
                if j and not tier and o>0:
                    continue
                outline = [(s*a,.02),(s*b,.02),(0,peak*b/w),(0,peak*a/w)]
                coat(k.sweep('Bargeboard' if not j else 'Rebated face',outline,depth,
                             at=(0,y+o*offset,0)),'pine' if not j else 'oak',run)
            # Snow coats the verge in a slim line with broken shoulders.
            sections = []
            for i in range((6,9,12)[tier]+1):
                t = .009+.995*i/(6,9,12)[tier]
                depth = rng.uniform(.082,.144)
                sections.append([pt(t,y+o*a,h) for a,h in ((-.101,-.004),(.065,depth),(.16,-.018))])
            band('Snow on verge','snow',sections,run,normal,True)
        # Compacted toe has gaps that show the folded eave.
        sections = []
        n = (8,15,17)[tier]
        for i in range(n+1):
            y = y0+(y1-y0)*i/n
            rise = rng.uniform(-.001,.029)
            sections.append([pt(1-rise,y,-.009),pt(1.005,y,rng.uniform(.05,.113)),
                             (s*2.699,y,-.024)])
        band('Eave scatter','snow',sections,Y,normal,True)
    # Continuous ridge cap, asymmetric lobes embedded into the pans.
    cap = []
    n = (10,21,21)[tier]
    for i in range(n+1):
        y = y0-.08+(y1-y0+.16)*i/n
        h = peak+rng.uniform(.07,.15)
        z1,z2 = peak-rng.uniform(.12,.257),peak-rng.uniform(.12,.243)
        points = [(.012-(peak-z1)*.39,z1),(-.141,h-.108),(0,h),(.146,h-.115),
                  ((peak-z2)*.39-.012,z2)]
        if tier==2:
            points.insert(1,(points[0][0]-.046,z1+.068))
            points.insert(-1,(points[-1][0]+.04,z2+.065))
        cap.append([(x,y,z) for x,z in points])
    band('Wind-packed ridge','snow',cap,Y,Z,True)
    for i in (0,n):
        mesh('Snow end','snow',cap[i],[tuple(range(len(cap[i])))[::(-1 if i==0 else 1)]],Z)


def front():
    # Glazed plane stays recessed behind the principal rafters.
    mesh('Reflected valley','window',[(-2.392,-2.56,.35),(2.392,-2.56,.35),(0,-2.56,6.26)],[(0,1,2)],Z)
    door(0,-2.603,.469,1.136,2.38,-1)
    for s in (-1,1):
        box('Quarter light post','oak',(s*1.422,-2.625,1.491),(.117,.167,2.155))
        box('Clerestory jamb','oak',(s*.661,-2.619,3.585),(.107,.15,1.184))
        if tier:
            box('Inner lining','pine',(s*.684,-2.65,1.731),(.102,.183,2.56))
            for z in (1.0,2.325):
                beam('Hammered nail','steel',(s*.431,-2.756,z),(s*.431,-2.782,z),.022,sides=5)
    for z,w in ((.496,4.514),(3.018,2.594),(4.165,1.65)):
        box('Glazing rail','pine',(0,-2.636,z),(w,.196,.142))
    box('King post','oak',(0,-2.616,4.5),(.108,.15,2.93))
    if tier==2:
        for s in (-1,1):
            beam('Interior rake','oak',(s*2.246,-2.655,.41),(0,-2.655,6.015),.089,.16)
            box('Plant-on door moulding','pine',(s*.562,-2.743,1.664),(.043,.049,2.38))
        for z in (.51,2.83):
            box('Door moulding return','pine',(0,-2.743,z),(1.121,.049,.045))
        for z in (1.514,1.704):
            box('Grip standoff','iron',(.4,-2.839,z),(.061,.121,.041))


def rear():
    mesh('Fir boards','cladding',[(2.45,4.62,.272),(-2.45,4.62,.272),(0,4.62,6.33)],[(0,1,2)],Z)
    window(0,4.62,2.59,.962,1.09,1)
    drift(0,4.799,2.047,.535,.088,.083,6+tier)
    if tier:
        for s in (-1,1):
            beam('Inner barge lining','oak',(s*2.246,4.68,.41),(0,4.68,6.015),.113,.16)
        for z in (2.027,3.188):
            box('Sash trim','oak',(0,4.812,z),(1.195,.053,.055))
    if tier==2:
        for i in range(-11,12,2):
            x = .192*i
            h = 6.1-abs(x)*2.508
            if abs(x)<.613:
                spans = [(.347,1.976),(3.202,h)]
            else:
                spans = [(.347,h)]
            for a,b in spans:
                if b>a:
                    band('Board joint','oak',[[(x-.009,4.619,z),(x,4.643,z),(x+.008,4.619,z)]
                                              for z in (a,b)],Z,Y)


def footings():
    box('Buried foundation','masonry',(0,-.024,-.334),(4.99,9.946,1.332),Z,taper=(.97,1))
    box('Stone step','masonry',(2.68994,-4.84,-.507),(.58,1.28,.986),Z)
    box('Porch end block','cladding',(2.721,-4.24,.23),(.462,1.48,.5),Z)
    # Splay both edges before the front rake so the deck cannot protrude through the metal.
    for name,mat,w,z,d,axis in [('Porch fascia','oak',2.493,.2895,.133,X),
                                ('Porch boards','deck',2.475,.391,.078,Y)]:
        nose = -5.002 if mat=="oak" else -5.011
        profile = [(-w,nose),(w,nose),(w,-4.555),(2.303,-2.552),
                   (-2.303,-2.552),(-w,-4.555)]
        coat(k.sweep(name,profile,d,at=(0,0,z),axis='z'),mat,axis)
    if tier==2:
        for i in range(1,22,2):
            x = -2.475+i*.225
            band('Board edge','soot',[[(x-.005,y,.468),(x,y,.472),(x+.007,y,.468)]
                                      for y in (-5.011,-2.562)],Y,Z)
    drift(-1.844,-4.66,.467,.545,.288,.134,6+tier)
    drift(1.864,-4.664,.467,.496,.314,.136,6+tier)
    drift(2.72,-4.318,.477,.211,.62,.108,6+tier)
    drift(.046,4.99,.015,2.322,.415,.418,8+tier)


def flue():
    # Gameplay anchorage. The chimney penetrates the uphill side of a chased apron.
    x,y = .82,3.05
    n = (8,10,12)[tier]
    profile = [(.13,3.761),(.13,7.454),(.085,7.467),(.085,7.568),
               (.198,7.579),(.058,7.70)]
    if tier:
        profile[2:2] = [(.148,7.454),(.148,7.483)]
        profile[4] = (.087,7.486)
    coat(k.lathe('Flue and rain hat',profile,n,(x,y,0)),'iron',Z)
    coat(k.prism('Conical boot',n,.204,.841,(x,y,4.121),radius_top=.143),'iron',Z)
    apron = [(a,6.53-6.45*a/2.568+o) for a,o in ((.619,-.024),(1.027,-.024),
                                                       (1.027,.145),(.619,.145))]
    coat(k.sweep('Chased apron',apron,.528,at=(0,y,0)),'iron',Z)
    if tier==2:
        for z in (4.96,6.23):
            coat(k.prism('Flue slip joint',8,.141,.045,(x,y,z)),'iron',Z)


def run(idx):
    global rng,tier
    tier = ['001','001-medium','001-high'].index(idx)
    k.lpm.reset()
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.preferences.filepaths.temporary_directory = '/home/siduck/ssd/tmp'
    surface.reset()
    spec = SPECS['001']
    limit = int(spec['cap']*(1+.5*tier)) if tier else 887
    for i,fn in enumerate((footings,front,rear,roof,flue)):
        rng = Random(4018+i)
        fn()
    obs = list(bpy.context.scene.objects)
    verts = [v.co for ob in obs for v in ob.data.vertices]
    lo = V(tuple(min(v[i] for v in verts) for i in range(3)))
    hi = V(tuple(max(v[i] for v in verts) for i in range(3)))
    # Keep the original pivot, deck, ridge and flue coordinates invariant at every tier.
    for ob in obs:
        for v in ob.data.vertices:
            for i in range(3):
                if v.co[i]==lo[i]:
                    v.co[i] = spec['lo'][i]
                elif v.co[i]==hi[i]:
                    v.co[i] = spec['hi'][i]
    tris = sum(sum(len(p.vertices)-2 for p in ob.data.polygons) for ob in obs)
    print('CANDIDATE',idx,tris,'/',limit,'bounds',lo,hi,flush=True)
    assert tris<=limit, (idx,tris,limit)
    bpy.context.scene['recipe'] = spec['asset']
    bpy.context.scene['triangles'] = tris
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(idx+'.blend')),compress=True)
    bpy.ops.object.select_all(action='SELECT')
    bpy.context.view_layer.objects.active = obs[0]
    bpy.ops.object.join()
    bpy.context.view_layer.objects.active.name = 'Alpine A-frame '+idx
    bpy.ops.export_scene.gltf(filepath=str(OUT/(idx+'.glb')),export_format='GLB',
                             export_image_format='JPEG',export_jpeg_quality=93,
                             export_animations=False,export_yup=True)


if __name__=='__main__':
    for arg in sys.argv[sys.argv.index('--')+1:]:
        run(arg)
