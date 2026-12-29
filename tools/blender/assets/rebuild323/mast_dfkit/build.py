"""DFKit weather mast. Run from repo root via run.sh 023 023-medium 023-high."""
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
spec = json.loads((ROOT/'spec.json').read_text())['023']
X, Y, Z = [V(a) for a in ((1, 0, 0), (0, 1, 0), (0, 0, 1))]

ANCHORS = [( .85744,.49496),(-.85744,.49496),(-.00042,-.98997)]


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
            a = 1 if abs(normal.x)>.75 else 0
            b = 1 if abs(normal.z)>.75 else 2
            for i in ids:
                u,v = (.003+.994*(pts[i][j]-lo[j])/max(hi[j]-lo[j],1e-7) for j in (a,b))
                if mat == 'white' and cap and normal.z < 0:
                    # Recess under each bell, where the glaze meets the rubber seal.
                    v = .04 + .025*v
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


def leg(i,z):
    a = i*2*pi/3+.52
    r = .27-.1*z/4.2
    return V((cos(a)*r,sin(a)*r,z))


def lattice():
    # In front projection the alternate diagonals on the three different faces
    # cross through five bays. Keep the actual triangular plan of the game mesh.
    for i in range(3):
        j = (i+1)%3
        rod(leg(i,.15),leg(i,4.2),.039,'graphite',(6,8,9)[tier])
        for level in range(6):
            z = .40+level*.62
            rod(leg(i,z),leg(j,z),.025,'tie',3,.27)
            if level<5:
                p,q = (i,j) if level%2 else (j,i)
                rod(leg(p,z),leg(q,z+.62),.0209,'brace',3+int(tier==2),.16)
        if tier:
            point = leg(i,.314)
            box(point,(.129,.119,.042),'graphite')
            if tier==2: rod(leg(i,.235),leg(i,.410),.054,'graphite',5+tier)


def drift(c,w,d,height,stake):
    n = (8,10,12)[tier]
    rng = Random(324+stake)
    stock = k.lathe('Drift',[(1,0),(.80,.60),(0,1)],n)
    footprint = max(abs(v.co.y) for v in stock.data.vertices)
    def shape(p):
        v = V((p.x*w,p.y*d/(footprint if stake else 1),p.z*height))
        if p.z>0 and p.z<1:
            v.x *= rng.uniform(.81,1.14)
            v.y *= rng.uniform(.82,1.13)
            v.z *= rng.uniform(.86,1.23)
        if stake:
            v.x -= .101*p.z
            v.y += .045*p.z
        else:
            # The thin cap follows the square timbers and the legs pass through.
            scale = max(abs(p.x),abs(p.y))
            if scale>.01:
                radius = .90 if p.z>0 else 1.02
                v.x *= radius/scale
                v.y *= radius/scale
        return V(c)+v
    component(stock,shape,'snow',.86)


def foot():
    box((0,0,.1),(.84,.84,.20),'sleeper',(.964,.96))
    drift((0,0,.184),.417,.414,.136,False)
    drift((-.6841,-.551,0),.62698,.57024,.4345,True)
    rod((-.680,-.5501,0),(-.680,-.5501,1.30),.038,'stake',6+2*tier)


def eye(p,tangent,r):
    """Swept, zinc-coated thimble, through which the cable end passes."""
    n = 6 if tier==1 else 8
    a = tangent.cross(Z).normalized()
    b = Z
    c = a.cross(b)
    offset = len(coords)
    m = 3 if tier==1 else 4
    for i in range(n):
        u = a*cos(i*2*pi/n)+b*sin(i*2*pi/n)
        for j in range(m):
            t = j*2*pi/m
            coords.append(tuple(p+u*(r+.013*cos(t))+c*(.013*sin(t))))
    for i in range(n):
        for j in range(m):
            ids = [(i,j),(i+1,j),(i+1,j+1),(i,j+1)]
            polys.append([offset+(k%n)*m+l%m for k,l in ids])
            uvs.extend([(k/n,l/m) for k,l in ids])
            smooths.append(.79)
            colors.append('tie')


def stays():
    for i,(x,y) in enumerate(ANCHORS):
        a = V((x,y,.189))
        b = leg(i,3.70)
        axis = (b-a).normalized()
        box((x,y,.0995),(.225,.22496,.199),lambda f:'snow' if f.normal.z>.9 else 'anchor')
        # Continuous dark wire and sleeve; the silver turnbuckle is swaged on.
        rod(a,b,.0165,'stay',3+tier)
        rod(leg(i,3.65),leg(i,3.75),.055,'tie',4+tier)
        rod(a+axis*.104,a+axis*.276,.033,'white',4+tier)
        if tier:
            eye(a+axis*.048,axis,.043)
            profile(a,axis,[(.019,.292),(.032,.320),(.029,.453),(.020,.479)],5+tier,'tie')
        else:
            rod(a+axis*.003,a+axis*.097,.045,'tie',4,.29)
            rod(a+axis*.303,a+axis*.477,.032,'tie',4,.45)


def instruments():
    # Two folded mounting straps, carried to the projecting face of the panel.
    for z in (1.686,1.903):
        rod(leg(2,z),(.463,-.262,z),.027,'tie',3+tier,.14)
    box((.44,-.290,1.8),(.44,.061,.6),lambda f:'panel' if abs(f.normal.y)>.9 else 'graphite')
    box((-.125,-.200,1.15),(.35,.20,.50),lambda f:'cabinet' if f.normal.y<-.9 else 'tie')
    for h in (.81,.68,.55):
        z = .9+h*.50
        # The louvres protrude over the dark recess baked into the cabinet.
        rod((-.27,-.308,z+.015),(.02,-.308,z+.015),.024,'tie',3+tier,.08)


def wind():
    # Skirts are separate porcelain bells on the same dark spindle.
    rod((0,0,4.16),(0,0,4.87),.033,'graphite',5+tier)
    for j in range(3):
        r = (.294,.284,.273)[j]
        rings = [(r,0),(r,.035),(.765*r,.081)]
        if tier==2:
            rings.insert(0,(r*.76,-.006))
        profile((0,0,4.158+.11*j),Z,rings,(8,10,11)[tier],'white',.56)
    rod((-.033,.016,4.6),(.372,-.176,4.62),.020,'tie',3+tier)
    # Two skins and a thin rolled edge keep the flag visible from either side.
    c = V((.2,-.095,4.6))
    travel = V((.16,-.075,0))
    up = V((.075,.16,0)).normalized()
    stock = k.box('Tail',(1,1,1))
    def vane(p):
        t = p.x+.5
        return c+travel*t+up*p.y*.017+Z*((-.021-.039*t)+p.z*(.112+.108*t))
    component(stock,vane,'vane')
    if tier:
        rod((0,0,4.571),(0,0,4.644),.056,'tie',6)
        rod((0,0,4.78),(0,0,4.886),.057,'graphite',6+tier)
    origin = V((0,0,4.820))
    for j in range(3):
        a = j*2*pi/3+.2
        radial = X*cos(a)+Y*sin(a)
        p = origin+.30*radial
        rod(origin,p,.0168,'tie',3+tier)
        # A real recessed bowl with a rounded back and dark return lip.
        rings = [(0,-.078),(.059,-.049),(.074,.009),(.060,.010),(0,-.055)]
        if tier:
            rings.insert(-1,(.047,-.033))
        profile(p,radial.cross(Z),rings,6+2*tier,'cup',.77)


def mast():
    for fn in (lattice,foot,stays,instruments,wind):
        fn()
        print(fn.__name__,sum(len(p)-2 for p in polys),flush=True)


def build(tag):
    global coords, polys, uvs, colors, smooths, tier
    coords = []
    polys = []
    uvs = []
    colors = []
    smooths = []
    tier = ['023', '023-medium', '023-high'].index(tag)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.preferences.filepaths.temporary_directory = '/home/siduck/ssd/tmp'
    mast()
    limit = int(spec['cap']*(1+tier*.5))
    count = sum(len(p)-2 for p in polys)
    print('BUDGET', tag, count, limit, flush=True)
    if '--measure' in sys.argv:
        return
    assert count <= limit
    mesh = bpy.data.meshes.new('Pass weather station')
    # Normalize the actual envelope only. No proxy vertices or hidden dimensions.
    lo = list(map(min, zip(*coords)))
    hi = list(map(max, zip(*coords)))
    print('ENVELOPE', lo, hi, flush=True)
    fixed = [tuple(spec['lo'][i]+(p[i]-lo[i])*(spec['hi'][i]-spec['lo'][i])/(hi[i]-lo[i]) for i in range(3)) for p in coords]
    mesh.from_pydata(fixed, [], polys)
    mesh.update()
    obj = bpy.data.objects.new('Mast '+tag, mesh)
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
    bpy.context.scene['recipe'] = 'alpine/mast'
    bpy.context.scene['triangles'] = count
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(tag+'.blend')), compress=True)
    bpy.ops.export_scene.gltf(filepath=str(OUT/(tag+'.glb')), export_format='GLB', export_yup=True,
        export_image_format='JPEG', export_jpeg_quality=91, export_animations=False)


if __name__ == '__main__':
    for tag in sys.argv[sys.argv.index('--')+1:]:
        if tag != '--measure':
            build(tag)
