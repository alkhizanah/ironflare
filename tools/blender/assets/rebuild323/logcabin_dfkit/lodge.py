"""Single-room alpine log cabin. Run from the project root with Blender -- 020 020-medium 020-high."""
import sys
sys.dont_write_bytecode = True
from pathlib import Path
from random import Random
from math import pi, cos, sin, tau
import json

import bpy
from mathutils import Matrix, Vector as V

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE),str(HERE.parent/'alpine_dfkit'),str(HERE.parents[2]/'kit')]
import dfkit as k
import lodge_paint as paint

ROOT = Path('/home/siduck/ssd/ironflare/rebuild323')
OUT = ROOT/'dfkit'
SPEC = json.loads((ROOT/'spec.json').read_text())['020']
X,Y,Z = V((1,0,0)),V((0,1,0)),V((0,0,1))
SKY,EDGE = 'Rime','Frost lip'
STONE = "Granite"
FIR,DARK,TRIM = 'Fir','Heartwood','Sash'
IRON,LEAD = 'Iron','Galvanized lead'


class Cabin:
    def __init__(self,tier):
        self.tier = tier
        self.verts,self.faces,self.uvs,self.roles,self.smooth = [],[],[],[],[]
        self.weld = {}
        self.stats = {}

    def face(self,m,pts,n,grain=Z,uv=None,group=None,seed=0):
        pts = list(map(V,pts))
        n = V(n).normalized()
        if uv is None:
            t = V(grain).normalized()
            if abs(n.dot(t))>.98:
                t = X if abs(n.x)<.7 else Y
            b = n.cross(t).normalized()
            t = b.cross(n).normalized()
            scale = paint.swatch[m][2]
            uv = [(p.dot(b)/scale+seed,p.dot(t)/scale+seed*.617) for p in pts]
            if m=='Reflection':
                bounds = [(min(q[j] for q in uv),max(q[j] for q in uv)) for j in range(2)]
                uv = [tuple(.014+.972*(q[j]-a)/max(b-a,1e-7) for j,(a,b) in enumerate(bounds)) for q in uv]
        if (pts[1]-pts[0]).cross(pts[2]-pts[0]).dot(n)<0:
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
        self.roles.append(m)
        self.smooth.append(group is not None)

    def part(self,ob,m,grain,hide=(),seed=0):
        ob.data.update()
        for f in ob.data.polygons:
            if any(f.normal.dot(axis)>.997 for axis in hide):
                continue
            pts = [ob.data.vertices[i].co for i in f.vertices]
            self.face(m,pts,f.normal,grain,seed=seed)
        bpy.data.objects.remove(ob,do_unlink=True)

    def box(self,m,at,d,grain=None,hide=(),taper=(1,1),seed=0):
        ob = k.box(m,d,(at[0],at[1],at[2]-d[2]*.5),taper=taper)
        self.part(ob,m,grain if grain is not None else (X,Y,Z)[max(range(3),key=d.__getitem__)],hide,seed)

    def beam(self,m,a,b,w,d=None,ends=True,seed=0):
        v = V(b)-V(a)
        ob = k.box(m,(w,d or w,v.length))
        ob.data.transform(Matrix.Translation(a) @ Z.rotation_difference(v.normalized()).to_matrix().to_4x4())
        self.part(ob,m,v,() if ends else (v.normalized(),-v.normalized()),seed)

    def count(self):
        return sum(len(f)-2 for f in self.faces)

    def save(self,name):
        mesh = bpy.data.meshes.new('Cabin')
        mesh.from_pydata(self.verts,[],self.faces)
        mesh.update()
        ob = bpy.data.objects.new('Alpine • notched log cabin',mesh)
        bpy.context.collection.objects.link(ob)
        bpy.context.view_layer.objects.active = ob
        ob.select_set(True)
        layer = mesh.uv_layers.new(name='Baked')
        layer.data.foreach_set('uv',[p for uv in self.uvs for p in uv])
        for key in sorted(set(self.roles)):
            mesh.materials.append(paint.material(key))
        for poly,key,smooth in zip(mesh.polygons,self.roles,self.smooth):
            poly.material_index = mesh.materials.find(key)
            poly.use_smooth = smooth
        assert not mesh.validate()
        for j in range(3):
            lo,hi = min(v.co[j] for v in mesh.vertices),max(v.co[j] for v in mesh.vertices)
            assert abs(lo-SPEC['lo'][j])<.002 and abs(hi-SPEC['hi'][j])<.002,(lo,hi)
        bpy.context.scene['recipe'] = SPEC['asset']
        bpy.context.scene['triangles'] = self.count()
        bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(name+'.blend')),compress=True)
        bpy.ops.export_scene.gltf(filepath=str(OUT/(name+'.glb')),export_format='GLB',
                                  export_image_format='JPEG',export_jpeg_quality=93,
                                  export_animations=False,export_yup=True)


PAIR=(-1,1)


def foundation(c):
    c.box(STONE,(0,0,-.40845),(5.934,7.154,1.1829),Z,(-Z,))
    # A shallow bank of wind-deposited snow runs along the unbroken wall.
    n=(7,11,15)[c.tier]
    rows=[]
    for i in range(n+1):
        t=i/n
        y=-2.52+5.14*t
        edge=sin(pi*t)**.52
        h=(.526+.135*cos(t*11-.28)+.112*sin(t*6)+.048*cos(t*27))*edge+.026
        d=edge*(.615+.095*sin(t*14)+.047*cos(t*29))
        rows.append([V((-2.724,y,h*.94)),V((-2.976-d*.16,y,h)),
                     V((-2.995-d*.65,y,h*.47)),V((-3.018-d,y,-.025))])
    for a,b in zip(rows,rows[1:]):
        for j in range(3):
            c.face(SKY,[a[j],a[j+1],b[j+1],b[j]],-X+Z,group='drift')
    for row,sign in zip((rows[0],rows[-1]),PAIR):
        c.face(SKY,row,Y*sign)


def walls(c):
    # Continuously curved peeled trunks. Opposing walls interlock half a
    # course apart, with long and short saddle tails in alternating order.
    n=(7,9,12)[c.tier]
    for lateral in (False,True):
        U,VN=(Y,X) if lateral else (X,Y)
        for s in PAIR:
            N=VN*s
            origin=N*(2.705 if lateral else 3.305)
            half=3.305 if lateral else 2.705
            c.face(DARK,[origin+U*x+Z*z for x,z in [(-half,.11),(half,.11),(half,3.5),(-half,3.5)]],N,U)
            for i in range(7):
                seed=51+20*int(lateral)+s*8+i
                rng=Random(seed)
                z=(.213 if lateral else .424)+i*.463
                radius=rng.uniform(.244,.262)
                a=rng.uniform(-.16,.14)
                ends=[]
                for j in range(2):
                    extra=(.562 if (i+j+lateral)%2 else .321)+rng.uniform(-.047,.044)
                    if not lateral and i==6:
                        extra=.292
                    ends.append((half+extra)*PAIR[j])
                gap=None
                if not lateral and s<0 and i<5:
                    gap=(-.759,.759)
                if not lateral and s>0 and 2<=i<=4:
                    gap=(-.736,.736)
                if lateral and s>0 and 3<=i<=5:
                    gap=(-1.647,-.033)
                spans=[(ends[0],gap[0]),(gap[1],ends[1])] if gap else [tuple(ends)]
                trunk='Turned pine' if i%4!=1 else 'Aged pine'
                natural=rng.random()
                for start,stop in spans:
                    rings=[]
                    for t in (start,stop):
                        r=radius*rng.uniform(.951,1.058)
                        slope=rng.uniform(-.037,.037)
                        points=[]
                        for j in range(n):
                            angle=tau*j/n+a
                            f=r*(1+.018*sin(angle*3+seed))
                            points.append(origin+U*(t+slope*cos(angle))+Z*(z+f*sin(angle))+N*(f*cos(angle)+.045*sin(3.7*seed+t*.78)))
                        rings.append(points)
                    for j in range(n):
                        q=(j+1)%n
                        angle=(j+.5)*tau/n+a
                        uv=[(v/n+a/tau,t/paint.swatch[trunk][2]+natural) for v,t in
                            [(j,start),(j+1,start),(j+1,stop),(j,stop)]]
                        c.face(trunk,[rings[0][j],rings[0][q],rings[1][q],rings[1][j]],
                               cos(angle)*N+sin(angle)*Z,uv=uv,group=('tree',lateral,s,i,start))
                    for j0,ring in enumerate(rings):
                        if (start,stop)[j0]!=ends[j0]:
                            continue
                        long=abs(ends[j0])>half+.425
                        cell=(0 if long else 1)+(2 if (s+j0+i)%3 else 0)
                        phase=rng.random()*tau
                        uv=[((.5+.394*cos(phase+j*tau/n)+cell%2)/2,
                             (.5+.394*sin(phase+j*tau/n)+cell//2)/2) for j in range(n)]
                        if c.tier==2 and lateral and i in (1,4) and j0==0:
                            # Tool-worn bevel on exposed entry-side tails.
                            centre=sum(ring,V((0,0,0)))/n
                            inner=[centre+.893*(p-centre)+U*PAIR[j0]*.022 for p in ring]
                            for j in range(n):
                                q=(j+1)%n
                                c.face(trunk,[ring[j],ring[q],inner[q],inner[j]],U*PAIR[j0],
                                      uv=[(j/n,.45),(q/n if q else 1,.45),(q/n if q else 1,.467),(j/n,.467)])
                            ring=inner
                        c.face('Saw ends',ring,U*PAIR[j0],uv=uv)
    # Infill above the side window sits behind its deep header.
    c.face(FIR,[(2.921,y,z) for y,z in [(-1.695,2.53),(.006,2.53),(.006,2.865),(-1.695,2.865)]],X,Y)
    for s in PAIR:
        # Gable boarding set back from the face of the crossbeam.
        c.face('Siding',[(-3.08,s*3.316,3.263),(3.08,s*3.316,3.263),(0,s*3.316,6.485)],s*Y,
               uv=[(.005,.005),(.995,.005),(.5,.995)])
        c.box(DARK,(0,s*3.385,3.486),(5.919,.29,.231),X,(-s*Y,))
        if c.tier:
            for i in range(-9,10,2 if c.tier==1 else 1):
                x=.287*i
                h=6.328-abs(x)-3.569
                c.box(FIR,(x,s*3.32,3.57+h/2),(.042,.042,h),Z,(Z,-Z,-s*Y),seed=.221*i)


def openings(c):
    for N,U,at,w,bottom,h in [(Y,X,V((0,3.371,0)),1.30,1.36,1.10),
                              (X,Y,V((2.771,-.84,0)),1.40,1.30,1.12)]:
        def frame(m,x,z,offset,width,depth,height,grain,hide=(),seed=0):
            c.box(m,at+U*x+N*offset+Z*z,(abs(U.x)*width+abs(N.x)*depth,
                   abs(U.y)*width+abs(N.y)*depth,height),grain,(-N,)+hide,seed=seed)
        mid=bottom+h*.5
        # The glass sits behind the separate sash and the projecting jambs.
        c.face('Reflection',[at+U*x+Z*z+N*.046 for x,z in
               [(-w*.54,bottom-.045),(w*.54,bottom-.045),(w*.54,bottom+h+.045),(-w*.54,bottom+h+.045)]],N)
        for sign in PAIR:
            frame(TRIM,sign*(w*.5+.074),mid,.145,.175,.381,h+.142,Z,(Z,-Z),.12*sign)
            frame('Sill',0,mid+sign*(h*.5+.106),.167,w+.49,.42,.238,X if U==X else Y,seed=.45*sign)
            if c.tier:
                frame(DARK,sign*(w*.5-.018),mid,.12,.049,.162,h,Z,(Z,-Z))
        frame(TRIM,0,mid,.121,.066,.135,h,Z,(Z,-Z))
        frame(TRIM,0,mid,.124,w,.129,.071,U,(U,-U))
        if c.tier:
            frame(SKY,0,bottom+.016,.212,w-.072,.163,.03,U,(-Z,))
    # Entrance. Cut the wall away at the jambs so the door sits inside it.
    c.face('Door planks',[(-.707,-3.429,.159),(.707,-3.429,.159),(.707,-3.429,2.46),(-.707,-3.429,2.46)],-Y)
    for sign in PAIR:
        c.box(TRIM,(sign*.766,-3.479,1.328),(.211,.336,2.357),Z,(Y,Z,-Z),seed=.233*sign)
    c.box('Lintel',(0,-3.497,2.514),(2.028,.399,.263),X,(Y,))
    for z in (.673,1.956):
        c.box('Lintel',(0,-3.485,z),(1.319,.119,.125),X,(Y,))
        c.box(IRON,(-.581,-3.578,z),(.451,.106,.093),X,(Y,))
        c.box(IRON,(-.708,-3.589,z),(.085,.145,.238),Z,(Y,))
        if c.tier:
            for x in (-.538,-.412,.076,.56):
                p=k.prism('Peg',6,.026,.028)
                p.data.transform(Matrix.Translation((x,-3.62 if x<0 else -3.538,z)) @
                                 Matrix.Rotation(pi/2,4,'X'))
                c.part(p,IRON,Z,(Y,))
    c.box(IRON,(.532,-3.479,1.247),(.135,.094,.332),Z,(Y,))
    c.box(IRON,(.433,-3.556,1.275),(.267,.108,.057),X,(Y,))


def rafter_ends(c):
    n=(5,6,8)[c.tier]
    for s in PAIR:
        for x in (-2.015,-.735,0,.735,2.015):
            z=6.193-.982*abs(x)
            r=.149 if x else .167
            y0=s*3.29
            y1=s*(4.217 if x else 4.237)
            rings=[[V((x+r*cos(i*tau/n),y,z+r*sin(i*tau/n))) for i in range(n)] for y in (y0,y1)]
            for ring in rings:
                apex=max(ring,key=lambda p:p.z+.993*abs(p.x))
                apex.z=max(apex.z,6.419-.992*abs(apex.x))
            for i in range(n):
                j=(i+1)%n
                a=(i+.5)*tau/n
                c.face(DARK,[rings[0][i],rings[0][j],rings[1][j],rings[1][i]],V((cos(a),0,sin(a))),Y,
                       group=('pole',s,x))
            uv=[(.25+.195*cos(i*tau/n+x),.25+.195*sin(i*tau/n+x)) for i in range(n)]
            c.face('Saw ends',rings[1],s*Y,uv=uv)


def roof(c):
    for side in PAIR:
        # Thick roof deck and fascia, visible from the underside of both gables.
        section=[(0,6.397),(side*3.574,2.849),(side*3.574,3.075),(0,6.623)]
        deck=k.sweep('Soffit',section,8.37)
        c.part(deck,DARK,Y,(-side*X,))
        for s in PAIR:
            c.beam(FIR,(0,s*4.176,6.464),(side*3.587,s*4.176,2.913),.17,.201,seed=side*.258)
            c.beam(LEAD,(0,s*4.238,6.588),(side*3.625,s*4.238,2.989),.066,.063,ends=False)
        c.box(LEAD,(3.567*side,0,2.986),(.133,8.484,.115),Y,(-side*X,))
        if c.tier:
            c.box(DARK,(3.493*side,0,2.855),(.171,8.412,.144),Y,(-side*X,))
        nx,ny=[(3,4),(4,6),(5,8)][c.tier]
        rows=[]
        for j in range(ny+1):
            b=2*j/ny-1
            row=[]
            for i in range(nx+1):
                t=i/nx
                x=(.0, .185, 3.537,3.7216) if nx==3 else None
                dx=x[i] if x else ([0,.175,1.92,3.535,3.7216] if nx==4 else [0,.175,1.31,2.45,3.535,3.7216])[i]
                h=6.95272-.985*dx
                if i==1:
                    h+=.069
                if i==nx:
                    h-=.156+.022*sin(11*b+side)
                if i:
                    h+=.042*sin(7.44*dx+9*b)+.022*cos(7*b+3.4*dx)
                else:
                    h-=.013*(1-cos(12*b))
                y=b*(4.30993-.019*(1-cos(11*t)))
                if i==nx:
                    dx-=.036*(1-cos(b*11))
                row.append(V((side*dx,y,h)))
            rows.append(row)
        for j in range(ny):
            for i in range(nx):
                c.face(SKY,[rows[j][i],rows[j][i+1],rows[j+1][i+1],rows[j+1][i]],Z,
                       group='mantle')
        for s,row in zip(PAIR,(rows[0],rows[-1])):
            def limit(p):
                x=min(abs(p.x),3.584)
                return V((side*x,s*4.19,6.57-.995*x))
            for i in range(nx):
                a,b=row[i:i+2]
                c.face(SKY,[a,b,limit(b),limit(a)],s*Y,group='mantle')
        for j in range(ny):
            a,b=rows[j][-1],rows[j+1][-1]
            def edge(p):
                return V((side*3.584,p.y*4.19/abs(rows[-1][-1].y),3.00392))
            c.face(SKY,[a,b,edge(b),edge(a)],side*X,group='mantle')
        for i,y in enumerate([-.83,-.44,.58, .91] if not c.tier else [-.91,-.765,-.43,-.2,.071,.29,.64,.88]):
            base=V((3.618*side,y*4.15,3.025))
            tip=base-Z*(.185+.198*(.5+.5*sin(i*5.712)))+X*side*.025
            ring=[base+V((cos(u*tau/3)*.033,sin(u*tau/3)*.033,0)) for u in range(3)]
            for j,p in enumerate(ring):
                c.face(EDGE,[p,ring[(j+1)%3],tip],p-base,group=('icicle',side,i))
    c.box(FIR,(0,0,6.541),(.405,8.614,.184),Y,(-Z,))


def build(label):
    tier = ['020','020-medium','020-high'].index(label)
    k.lpm.reset()
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.preferences.filepaths.temporary_directory = '/home/siduck/ssd/tmp'
    paint.cache.clear()
    c = Cabin(tier)
    for fn in (foundation,walls,openings,rafter_ends,roof):
        start = c.count()
        fn(c)
        c.stats[fn.__name__] = c.count()-start
    cap = int(SPEC['cap']*(1+tier*.5))
    print(label,c.count(),cap,c.stats,flush=True)
    assert c.count()<=cap
    c.save(label)


for item in sys.argv[sys.argv.index('--')+1:]:
    build(item)
