"""Three differently sidecut pairs of bent ash skis and six planted poles."""
import sys, json
from pathlib import Path
from math import cos,sin,tau,pi
from random import Random
import bpy
from mathutils import Vector as V, Matrix
sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE),str(HERE.parent/'alpine_dfkit'),str(HERE.parents[2]/'kit')]
import dfkit as k
import paint

ROOT = Path.home()/'ssd/ironflare/rebuild323'
OUT = ROOT/'dfkit'
SPEC = json.loads((ROOT/'spec.json').read_text())['034']
TAGS = ['034','034-medium','034-high']
X,Y,Z = V((1,0,0)),V((0,1,0)),V((0,0,1))
SIDES = [(X,-Y),(Y,X),(-X,Y),(-Y,-X)]
QUAD = [(.003,.003),(.997,.003),(.997,.997),(.003,.997)]


class Skis:
    def __init__(self,tier):
        self.tier = tier
        self.verts,self.faces,self.roles,self.uvs = [],[],[],[]
        self.rng = Random(101)

    def count(self):
        return sum(len(f)-2 for f in self.faces)

    def face(self,m,pts,n,grain=Z,uv=None,fit=False,seed=0):
        pts = list(map(V,pts))
        n = V(n).normalized()
        if uv is None:
            t = V(grain).normalized()
            if abs(t.dot(n))>.989:
                t = X if abs(n.x)<.86 else Y
            b = t.cross(n).normalized()
            t = n.cross(b).normalized()
            span = paint.palette[m][1]
            uv = [(p.dot(b)/span+seed,p.dot(t)/span+seed*.37) for p in pts]
            if fit:
                limits = [(min(q[j] for q in uv),max(q[j] for q in uv)) for j in (0,1)]
                uv = [tuple(.005+.99*(q[j]-lo)/(hi-lo) for j,(lo,hi) in enumerate(limits)) for q in uv]
        if (pts[1]-pts[0]).cross(pts[2]-pts[0]).dot(n)<0:
            pts.reverse()
            uv = uv[::-1]
        i = len(self.verts)
        self.verts.extend(tuple(p) for p in pts)
        self.faces.append(tuple(range(i,i+len(pts))))
        self.roles.append(m)
        self.uvs.extend(uv)

    def beam(self,m,start,end,w,h=None,ends=True,hide=(),guide=None,top=None):
        start,end = V(start),V(end)
        d = (end-start).normalized()
        guide = (Z if abs(d.z)<.96 else Y) if guide is None else guide
        side = V(guide).cross(d).normalized()
        up = d.cross(side).normalized()
        frame = Matrix((side,up,d)).transposed().to_4x4()
        ob = k.box(m,(w,h or w,(end-start).length))
        ob.data.transform(Matrix.Translation(start) @ frame)
        ob.data.update()
        seed = self.rng.random()
        for f in ob.data.polygons:
            n = f.normal
            is_end = abs(n.dot(d))>.99
            if (not ends and is_end) or any(n.dot(v)>.99 for v in hide):
                continue
            role = m
            if top and n.z>.92:
                role = top
            self.face(role,[ob.data.vertices[j].co for j in f.vertices],n,d,
                      fit=True,seed=seed)
        bpy.data.objects.remove(ob,do_unlink=True)

    def block(self,m,center,dims,**opts):
        self.beam(m,V(center)-Z*dims[2]*.5,V(center)+Z*dims[2]*.5,*dims[:2],**opts)

    def save(self,key):
        me = bpy.data.meshes.new('Skis')
        me.from_pydata(self.verts,[],self.faces)
        me.update()
        obj = bpy.data.objects.new('Alpine • ash skis & poles',me)
        bpy.context.collection.objects.link(obj)
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        me.uv_layers.new(name='Varnish').data.foreach_set('uv',[v for q in self.uvs for v in q])
        for m in sorted(set(self.roles)):
            me.materials.append(paint.material(m))
        for f,m in zip(me.polygons,self.roles):
            f.material_index = me.materials.find(m)
        assert not me.validate()
        me.calc_loop_triangles()
        assert len(me.loop_triangles)==self.count() and min(f.area for f in me.loop_triangles)>1e-9
        for axis in range(3):
            a,b = min(v[axis] for v in self.verts),max(v[axis] for v in self.verts)
            assert abs(a-SPEC['lo'][axis])<.002 and abs(b-SPEC['hi'][axis])<.002,(axis,a,b)
        bpy.context.scene['recipe'] = SPEC['asset']
        bpy.context.scene['triangles'] = self.count()
        bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(key+'.blend')),compress=True)
        bpy.ops.export_scene.gltf(filepath=str(OUT/(key+'.glb')),export_format='GLB',
                                  export_image_format='JPEG',export_jpeg_quality=89,
                                  export_animations=False,export_yup=True)


CENTER = [-.476,.024,.504]
LEAN = [-.117,.148,.069]
TOP = [1.674,1.676,1.6792]
GAP = [.116,.12,.114]
def axis(i,s,z):
    return V((CENTER[i]+s*GAP[i]*.5+LEAN[i]*z/TOP[i],.018-.014*z/TOP[i],z))

def blades(c):
    for i in range(3):
        for s in (-1,1):
            width = [.055,.057,.054][i]
            waist = [.041,.038,.043][i]
            height = TOP[i]
            # z, half-width, negative spine offset and half thickness.
            profile = [(.016,.051,0,.011),(.733,waist,.004,.012),
                       (1.362,width,.002,.009),(1.469,width*1.01,.011,.0085),
                       (1.552,width,.029,.0082),(1.618,width*.94,.065,.0074),
                       (1.655,width*.694,.103,.0076),(height-.005,width*.318,.134,.0074),
                       (height,.005,.143,.0066)]
            if c.tier:
                profile.extend([(1.135,(width+waist)*.5,.001,.01),
                              (1.586,width*.978,.044,.0078),(1.64,width*.829,.085,.007)])
            if c.tier==2:
                profile.extend([(.921,waist+.001,.002,.011),
                               (1.505,width*1.012,.018,.0084),(height-.01,width*.502,.12,.0064)])
            profile.sort()
            prev=None
            for z,w,bend,t in profile:
                point=axis(i,s,z)-Y*bend*(.924+.038*i)
                curl=min(.95,bend*7)
                point.z-=t*curl
                cross=Y*(1-curl*curl)**.5+Z*curl
                curr=[point+u*X*w+v*cross*t for u,v in [(-1,-1),(1,-1),(1,1),(-1,1)]]
                level=z/height
                if prev:
                    for j,n in enumerate((-Y,X,Y,-X)):
                        role = ('Ash','Cider','Honey')[i] if j==0 else 'Running surface' if j==2 else 'Lamination'
                        k=(j+1)%4
                        c.face(role,[prev[j],prev[k],curr[k],curr[j]],n,uv=[(.002,h),(.998,h),(.998,level),(.002,level)])
                prev,h=curr,level
            c.face('Lamination',curr,Z,uv=QUAD)

def bindings(c):
    for i in range(3):
        for s in (-1,1):
            a=lambda z: axis(i,s,z)
            for role,lo,hi,w,depth in [('Heel',.519,.589,.032,.029),('Toe',.70,.967,.026,.031)]:
                corner = .009
                front = [a(z)+x*X-Y*depth for x,z in [(-w,lo),(w,lo),(w,hi-corner),(w-corner,hi),(-w+corner,hi),(-w,hi-corner)]]
                c.face(role,front,-Y,fit=True)
                for j in ([2,5] if not c.tier else [2,3,5] if c.tier==1 else [1,2,4,5]):
                    l,r=front[j-1],front[j]
                    c.face('Hoop',[l,r,r+Y*.022,l+Y*.022],(r-l).cross(Y))
            # Arch the instep strap between steel cheeks. Backing faces on the two upper tiers.
            p=a(.824)
            count=(4,5,6)[c.tier]
            for j in range(count+1):
                u=j/count
                t=pi*u
                m=p-X*.048*cos(t)-Y*(.013+.061*sin(t))+Z*.009*sin(t)
                el,eh=m-Z*.026,m+Z*.026
                if j:
                    n=-Y*sin(t-pi/count*.5)-X*cos(t-pi/count*.5)
                    uv=[((j-1)/count,.003),(u,.003),(u,.997),((j-1)/count,.997)]
                    c.face('Strap',[pl,el,eh,ph],n,uv=uv)
                    if c.tier:
                        c.face('Hoop',[ph,eh,eh-n*.005,ph-n*.005],Z,uv=QUAD)
                    if c.tier==2:
                        c.face('Strap',[pl,el,el-n*.005,pl-n*.005],-Z,uv=QUAD)
                pl,ph=el,eh
            if c.tier:
                for v in [-1,1]:
                    mid=p+v*X*.045-Y*.034
                    c.face('Nickel',[mid+Y*.016-Z*.03,mid-Y*.016-Z*.03,mid-Y*.016+Z*.03,mid+Y*.016+Z*.03],X*v,uv=QUAD)
            # The riveted return folds around the sides of the leather arch.
            for sign in (-1,1):
                x=p+sign*.042*X-.047*Y
                e=Y*.009+sign*.005*X
                c.face('Heel',[x-e-Z*.022,x+e-Z*.022,x+e+Z*.022,x-e+Z*.022],sign*X-Y*.55,uv=QUAD)
            if c.tier==2:
                x=p+X*s*.037-Y*.052
                c.beam('Nickel',x-Z*.031,x+Z*.031,.009,.014,False)

def poles(c):
    for i in range(3):
        for s in (-1,1):
            base=V((CENTER[i]+s*.17,-.079,.014))
            apex=V(([(-.74419,-.298),(-.146,.231),(.369,.74849)][i][s==1],-.029,1.137))
            def p(t):
                return base.lerp(apex,t)
            def tube(m,a,b,r,steps,cap=False):
                face=[p(a)+r*(X*cos(tau*j/steps)+Y*sin(tau*j/steps)) for j in range(steps)]
                other=[q+p(b)-p(a) for q in face]
                tex=[(0,0),(.17,0),(.17,8),(0,8)] if m=="Nickel" else QUAD
                for j in range(steps):
                    c.face(m,[face[j-1],face[j],other[j],other[j-1]],face[j]-p(a),uv=tex)
                if cap:
                    c.face(m,other,Z,fit=True)
            tube('Nickel',0,.891,.0086,(4,5,6)[c.tier])
            tube('Grip',.884,1,.0195,(4,6,6)[c.tier],True)
            # Small radial baskets with visible holes, attached to the shaft by spokes.
            o=p(.11)
            n=(6,7,8)[c.tier]
            for j in range(n):
                a,b=tau*j/n,tau*(j+1)/n
                u,v=X*cos(a)+Y*sin(a),X*cos(b)+Y*sin(b)
                u+=Z*u.y*.143
                v+=Z*v.y*.143
                l,r=o+u*.052,o+v*.052
                c.face('Hoop',[l,r,r-Z*.011,l-Z*.011],u,uv=QUAD)
                if c.tier:
                    c.face('Hoop',[l,r,r-v*.009,l-u*.009],Z,uv=QUAD)
            for d in [X,Y]:
                n=d.cross(Z)*.005
                d=d+Z*d.y*.143
                c.face('Hoop',[o-d*.05-n,o-d*.05+n,o+d*.05+n,o+d*.05-n],Z,uv=QUAD)
            # Leather wrist loops curl to the outside on every grip.
            d=-s*X if (i,s) in [(0,-1),(2,1)] else s*X
            points=[p(.987)+d*.014,p(.856)+d*.05,p(.832)+d*.035,p(.842)+d*.022,p(.952)+d*.013]
            if c.tier:
                points.insert(1,p(.903)+d*.045)
                points.insert(3,p(.838)+d*.046)
            side=Y*.0036
            for j,(l,r) in enumerate(zip(points,points[1:])):
                delta=(r-l).normalized().cross(Y)*.0044
                c.face('Strap',[l+delta,r+delta,r-delta,l-delta],-Y,uv=QUAD)
                if c.tier==2:
                    c.face('Strap',[l+side,r+side,r-side,l-side],X,uv=QUAD)

def drifts(c):
    for i,center in enumerate(CENTER):
        n=(10,12,16)[c.tier]
        base=[]
        crest=[]
        for j in range(n):
            a=tau*j/n
            u,v=cos(a),sin(a)/sin(tau*(n//4)/n)
            y=.15865*v-.01003
            if abs(v)<.985: y*=c.rng.uniform(.84,1.05)
            base.append(V((center+c.rng.uniform(.208,.246)*u,y,0)))
            crest.append(V((center+u*c.rng.uniform(.122,.175),v*c.rng.uniform(.058,.109)-.01,c.rng.uniform(.032,.093))))
        for j in range(n):
            c.face('Snow',[base[j-1],base[j],crest[j],crest[j-1]],Z)
            c.face('Snow',[crest[j-1],crest[j],V((center,0,.092))],Z)
def build(key):
    k.lpm.reset()
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.preferences.filepaths.temporary_directory = '/home/siduck/ssd/tmp'
    paint.cache.clear()
    c = Skis(TAGS.index(key))
    stats = {}
    for fn in (blades,bindings,poles,drifts):
        a = c.count()
        fn(c)
        stats[fn.__name__] = c.count()-a
    limit = int(SPEC['cap']*(1+c.tier*.5))
    print('COUNT',key,c.count(),limit,stats,flush=True)
    assert c.count()<=limit
    c.save(key)


for name in sys.argv[sys.argv.index('--')+1:]:
    build(name)
