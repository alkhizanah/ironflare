"""Build the staged rescue akja in Blender. Run with -- 002 002-medium 002-high."""
import sys
sys.dont_write_bytecode = True
from pathlib import Path
from math import sin, cos, pi
import json
from random import Random

import bpy
from mathutils import Vector as V, Matrix

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE),str(HERE.parents[2]/'kit')]
import dfkit as k
from akja_paint import paint

ROOT = Path('/home/siduck/ssd/ironflare/rebuild323')
OUT = ROOT/'dfkit'
SPEC = json.loads((ROOT/'spec.json').read_text())['002']
CENTRE = .0935
LOWER = -.0016
SHELL, PAD, SKI = 'Vermilion gelcoat','Rust twill','Ski steel'
CLOTH, BUCKLE, FIXING = 'Seat belt','Cam buckle','Clevis plate'
FROST, GRIP = 'Wind crust','Tow grip'


class Sled:
    """Join oriented kit members and formed sheets, retaining their own UVs and hard edges."""
    def __init__(self,tier):
        self.tier = tier
        self.verts = []
        self.faces = []
        self.uvs = []
        self.materials = []
        self.smooth = []
        self.weld = {}
        self.parts = {}

    def face(self,mat,pts,normal,uv=None,group=None):
        pts = list(map(V,pts))
        n = (pts[1]-pts[0]).cross(pts[2]-pts[0])
        if uv is None:
            # Orthogonal projections for exposed, milled hardware.
            axes = [i for i in range(3) if i!=max(range(3),key=lambda a:abs(n[a]))]
            uv = [(p[axes[0]],p[axes[1]]) for p in pts]
            bounds = [(min(q[i] for q in uv),max(q[i] for q in uv)) for i in range(2)]
            uv = [tuple(.012+.976*(q[i]-a)/max(b-a,1e-8) for i,(a,b) in enumerate(bounds)) for q in uv]
        if n.dot(V(normal))<0:
            pts.reverse()
            uv = uv[::-1]
        face = []
        for p in pts:
            key = (group,tuple(p))
            if group is None or key not in self.weld:
                self.weld[key] = len(self.verts)
                self.verts.append(tuple(p))
            face.append(self.weld[key])
        self.faces.append(face)
        self.uvs.extend(uv)
        self.materials.append(mat)
        self.smooth.append(group is not None)

    def kit(self,ob,mat,skip=lambda normal:False,uv=None,group=None):
        ob.data.update()
        for f in ob.data.polygons:
            if skip(f.normal):
                continue
            pts = [ob.data.vertices[i].co for i in f.vertices]
            self.face(mat,pts,f.normal,[uv(v) for v in pts] if uv else None,group)
        bpy.data.objects.remove(ob,do_unlink=True)

    def count(self):
        return sum(len(f)-2 for f in self.faces)

    def finish(self,label):
        mesh = bpy.data.meshes.new('Akja')
        mesh.from_pydata(self.verts,[],self.faces)
        mesh.update()
        ob = bpy.data.objects.new('Alpine • rescue akja',mesh)
        bpy.context.collection.objects.link(ob)
        bpy.context.view_layer.objects.active = ob
        ob.select_set(True)
        uv = mesh.uv_layers.new(name='Tailored')
        uv.data.foreach_set('uv',[v for pair in self.uvs for v in pair])
        for key in sorted(set(self.materials)):
            mesh.materials.append(paint(key))
        for p,m,s in zip(mesh.polygons,self.materials,self.smooth):
            p.material_index = mesh.materials.find(m)
            p.use_smooth = s
        # Only the top perimeter snow is adjusted for the specified original height.
        for j in range(3):
            lo = min(v.co[j] for v in mesh.vertices)
            hi = max(v.co[j] for v in mesh.vertices)
            a,b = SPEC['lo'][j],SPEC['hi'][j]
            assert abs(lo-a)<.002 and abs(hi-b)<.002, (lo,hi,a,b)
        assert not mesh.validate()
        bpy.context.scene['recipe'] = SPEC['asset']
        bpy.context.scene['triangles'] = self.count()
        bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(label+'.blend')),compress=True)
        bpy.ops.export_scene.gltf(filepath=str(OUT/(label+'.glb')),export_format='GLB',
                                  export_image_format='JPEG',export_jpeg_quality=94,
                                  export_animations=False,export_yup=True)


def outline(w,l,r,z,n):
    # Arc-length stations make the long side UVs and strap anchors independent of tessellation.
    points,uv = [],[]
    for i,(sx,sy) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
        a0 = (.245,.445,.745,.945)[i]
        for j in range(n+1):
            a = (i+j/n)*pi*.5
            points.append((sx*(w-r)+r*cos(a),CENTRE+sy*(l-r)+r*sin(a),z))
            uv.append(a0+.055*j/n)
    return points,uv


def shell(s):
    n = (2,3,4)[s.tier]
    # The roll folds outward and back into the bowl. Upper and lower skins share the turn.
    path = [(.256,.686,.154,.123,.006),(.353,.798,.181,.174,.212),
            (.407,.886,.194,.354,.54),(.427,.910,.2,.358,.603),
            (.42838,.9135,.2,.383,.674),(.390,.876,.19,.386,.803),
            (.321,.758,.186,.197,.993)]
    if s.tier:
        path.insert(5,(.417,.904,.198,.39,.717))
    if s.tier==2:
        path.insert(1,(.32,.759,.176,.137,.132))
    prev = None
    for row,(w,l,r,z,v) in enumerate(path):
        pts,u = outline(w,l,r,z,n)
        if row==0:
            s.face(SHELL,pts,(0,0,-1),[(.5+x*.52,.042+.045*y) for x,y,h in pts])
        else:
            for i in range(len(pts)):
                j = (i+1)%len(pts)
                a,b = u[i],u[j] if j else u[0]+1
                face = [prev[i],prev[j],pts[j],pts[i]]
                outward = (V(prev[j])-V(prev[i])).cross(V(pts[i])-V(prev[i]))
                group = 'Hull' if v<=.54 else 'Under roll' if v<=.603 else 'Edge' if v<=.81 else 'Liner'
                uv = [(a,v0),(b,v0),(b,v),(a,v)]
                if i in (2*n+1,4*n+3) and v<=.54:
                    # Use physical Y on the tapered flank; a trapezoidal projection
                    # otherwise bends the tabs away from their rim slots.
                    uv = [((.1225 if x>0 else .6225)+(y-CENTRE)*(.245/1.384)*(1 if x>0 else -1),t)
                          for (x,y,z),(_,t) in zip(face,uv)]
                s.face(SHELL,face,outward,uv,group)
        prev,v0 = pts,v


def cushion(s):
    n = (2,2,3)[s.tier]
    rings = [(.36,.809,.185,.254),(.338,.764,.174,.329)]
    if s.tier:
        rings.insert(1,(.357,.781,.182,.298))
    if s.tier==2:
        rings.append((.295,.72,.137,.334))
    def uv(p):
        return (.5+p[0]/.724,.5+(p[1]-CENTRE)/1.584)
    prev = None
    for w,l,r,z in rings:
        pts,_ = outline(w,l,r,z,n)
        if prev:
            for i,p in enumerate(pts):
                j = (i+1)%len(pts)
                face = [prev[i],prev[j],pts[j],p]
                s.face(PAD,face,(p[0],p[1]-CENTRE,.4),list(map(uv,face)),'Quilt')
        prev = pts
    s.face(PAD,pts,(0,0,1),list(map(uv,pts)),'Quilt')


def runners(s):
    n = (3,4,5)[s.tier]
    # Half-elliptical kick at either end of the sprung stainless runners.
    for sign in (-1,1):
        x = sign*.286
        sections = []
        for side in (-1,1):
            for i in range(n+1):
                t = (1-i/n if side<0 else i/n)*1.445
                y = CENTRE+side*(.656+.224*sin(t))
                z = LOWER+.155*(1-cos(t))
                dy,dz = -.039*side*sin(t),.041*cos(t)
                sections.append([(x-.014,y,z),(x+.014,y,z),(x+.014,y+dy,z+dz),(x-.014,y+dy,z+dz)])
        for i,(p,q) in enumerate(zip(sections,sections[1:])):
            for j in range(4):
                if j==0 and (i==n or (not s.tier and abs(i-n)==1)):
                    continue
                a = (j+1)%4
                u,v = (p[0][1]+.81)/1.805,(q[0][1]+.81)/1.805
                face = [p[j],p[a],q[a],q[j]]
                if j in (1,3):
                    normal = (2-j,0,0)
                    b,c = (.025,.975) if j==1 else (.975,.025)
                else:
                    normal = (0,0,j-1)
                    b,c = .07,.94
                s.face(SKI,face,normal,[(u,b),(u,c),(v,c),(v,b)],('Spring',sign,j))
        for j in (0,-1):
            s.face(SKI,sections[j],(0,-1 if j==0 else 1,1))
        for y in (-.354,.541):
            ob = k.box('Ski support',(.041,.101,.139),at=(x,y,.022))
            s.kit(ob,FIXING,skip=lambda n:abs(n.z)>.9 or (s.tier==0 and n.x*sign<-.9))


def yoke(s):
    for sign in (-1,1):
        a,b = V((sign*.149,-.746,.276)),V((sign*.129,-.982,.226))
        d = b-a
        ob = k.box('Yoke arm',(.024,.042,d.length))
        ob.data.transform(Matrix.Translation(a) @ V((0,0,1)).rotation_difference(d.normalized()).to_matrix().to_4x4())
        s.kit(ob,SKI,skip=lambda n:abs(n.dot(d.normalized()))>.99)
    n = (4,7,9)[s.tier]
    ob = k.prism('Tow handle',n,.0258,.292,rotate=-90)
    ob.data.transform(Matrix.Translation((-.146,-.982,.226)) @ Matrix.Rotation(pi*.5,4,'Y'))
    ob.data.update()
    for f in ob.data.polygons:
        pts = [ob.data.vertices[i].co for i in f.vertices]
        if abs(f.normal.x)>.9:
            uv = [(.5+(p.y+.982)*5.7,.172+(p.z-.226)*5.7) for p in pts]
            s.face(GRIP,pts,f.normal,uv)
        else:
            uv = [(.5+p.x/.298,.663+(p.z-.226)*10.8) for p in pts]
            s.face(GRIP,pts,f.normal,uv,'Grip')
    bpy.data.objects.remove(ob,do_unlink=True)


def belts(s):
    for band,y in enumerate((CENTRE-.30,CENTRE+.30)):
        b = .336 if s.tier==2 else .33
        path = [(-.411,.382),(-.399,.394),(-.276,b),(.0,b+.0007),(.276,b),(.399,.394),(.411,.382)]
        if s.tier:
            path = [(-.416,.34),(-.428,.37)]+path+[(.428,.37),(.416,.34)]
        for (x,h),(u,v) in zip(path,path[1:]):
            face = [(x,y-.04,h),(u,y-.04,v),(u,y+.04,v),(x,y+.04,h)]
            s.face(CLOTH,face,(h-v,0,u-x),[(.002,.5+x*1.14),(.002,.5+u*1.14),
                                           (.998,.5+u*1.14),(.998,.5+x*1.14)],('Band',band))
        ob = k.box('Clasp',(.075,.107,.026),(.206,y,b+.001))
        for f in ob.data.polygons:
            if f.normal.z<-.9:
                continue
            pts = [ob.data.vertices[i].co for i in f.vertices]
            if f.normal.z>.9:
                uv = [(.5+(p.y-y)/.109,.5+(p.x-.206)/.077) for p in pts]
                s.face(BUCKLE,pts,f.normal,uv)
            else:
                # Dark cast shoulders bordering the bright release roller.
                s.face(SKI,pts,f.normal)
        bpy.data.objects.remove(ob,do_unlink=True)


def powder(s):
    # A scattering of snow trapped inside the rolled channel.
    rng = Random(78)
    # Leave orange exposed beside the webbing. Each mound dies back into the roll.
    for sign in (-1,1):
        for j,(a,b) in enumerate(((-.693,-.367),(-.228,.23))):
            n = (1,2,3)[s.tier]
            lo = CENTRE + a + rng.uniform(-.018,.016)
            hi = CENTRE + b + rng.uniform(-.022,.018)
            previous = [(sign*.403,lo,.381)]
            for i in range(n+1):
                y = lo+(hi-lo)*(i+1)/(n+1)
                if i==n:
                    points = [(sign*.403,hi,.381)]
                else:
                    z = .41198 if j==0 and i==0 else rng.uniform(.394,.409)
                    points = [(sign*rng.uniform(.385,.39),y,.381),
                              (sign*rng.uniform(.403,.409),y,z),
                              (sign*rng.uniform(.422,.427),y,.382)]
                for k in range(2):
                    face = previous[k:k+2] if len(previous)>1 else previous[:]
                    face += points[k:k+2][::-1] if len(points)>1 else points
                    s.face(FROST,face,(0,0,1),[(p[0]*6,p[1]*3) for p in face],('Drift',sign,j))
                previous = points


def run(label):
    tier = ['002','002-medium','002-high'].index(label)
    k.lpm.reset()
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.preferences.filepaths.temporary_directory = '/home/siduck/ssd/tmp'
    s = Sled(tier)
    for fn in (shell,cushion,runners,yoke,belts,powder):
        start = s.count()
        fn(s)
        s.parts[fn.__name__] = s.count()-start
    limit = int(SPEC['cap']*(1+tier*.5))
    print(label,s.count(),limit,s.parts,flush=True)
    assert s.count()<=limit
    s.finish(label)


for item in sys.argv[sys.argv.index('--')+1:]:
    run(item)
