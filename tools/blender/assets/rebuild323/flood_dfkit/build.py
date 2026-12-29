"""Three dfkit-built tiers for alpine/flood. Front is -Y. Origin at the original ground anchor."""
import bpy, sys, json
from math import sin, cos, tau, pi
from mathutils import Vector as V, Matrix
from pathlib import Path
from random import Random

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE),str(HERE.parents[2]/'kit')]
import dfkit as k
import paint

ROOT = Path.home()/'ssd/ironflare/rebuild323'
SPEC = json.loads((ROOT/'spec.json').read_text())['017']
X,Y,Z = V((1,0,0)),V((0,1,0)),V((0,0,1))
OUT = ROOT/'dfkit'
TAGS = ['017','017-medium','017-high']


class Flood:
    def __init__(self,tier):
        self.tier = tier
        self.verts,self.refs,self.faces,self.uvs,self.roles,self.smooth = [],{},[],[],[],[]
        self.rng = Random(721)

    def count(self):
        return sum(len(f)-2 for f in self.faces)

    def face(self,m,pts,n,uv=None,smooth=None,fit=False):
        pts = [V(q) for q in pts]
        geom = (pts[1]-pts[0]).cross(pts[2]-pts[0])
        if uv is None:
            norm = geom.normalized()
            a = Z.cross(norm).normalized() if abs(norm.z)<.97 else X
            b = norm.cross(a).normalized()
            scale = paint.surfaces[m][-1]
            uv = [(p.dot(a)/scale,p.dot(b)/scale) for p in pts]
            if fit:
                limits = [(min(u[i] for u in uv),max(u[i] for u in uv)) for i in (0,1)]
                uv = [tuple(.004+.992*(u[i]-l)/(h-l) for i,(l,h) in enumerate(limits)) for u in uv]
        if geom.dot(n)<0:
            pts.reverse()
            uv = uv[::-1]
        face = []
        for p in pts:
            key = smooth,tuple(p)
            if smooth is None or key not in self.refs:
                self.refs[key] = len(self.verts)
                self.verts.append(tuple(p))
            face.append(self.refs[key])
        self.faces.append(face)
        self.roles.append(m)
        self.uvs.extend(uv)
        self.smooth.append(smooth is not None)

    def beam(self,m,a,b,w,h=None,ends=True,hide=(),facings=None):
        v = V(b)-V(a)
        ob = k.box(m,(w,h or w,v.length))
        ob.data.transform(Matrix.Translation(a) @ Z.rotation_difference(v.normalized()).to_matrix().to_4x4())
        ob.data.update()
        for f in ob.data.polygons:
            if (not ends and abs(f.normal.dot(v.normalized()))>.997) or any(f.normal.dot(q)>.997 for q in hide):
                continue
            role = m
            if facings:
                role = next((slot for axis,slot in facings if axis.dot(f.normal)>.997),m)
            self.face(role,[ob.data.vertices[i].co for i in f.vertices],f.normal,fit=role in ('Panel','Door','Shield'))
        bpy.data.objects.remove(ob,do_unlink=True)

    def box(self,m,center,size,**options):
        p = V(center)
        self.beam(m,p-Z*size[2]*.5,p+Z*size[2]*.5,*size[:2],**options)

    def tube(self,m,points,radius,n,ends=(),wrap=False,collar=False):
        points = list(map(V,points))
        direction = (points[-1]-points[0]).normalized()
        radius = radius if isinstance(radius,tuple) else [radius]*len(points)
        v = X if abs(direction.x)<.86 else Y
        rings = []
        for i,p in enumerate(points):
            d = (points[min(i+1,len(points)-1)]-points[max(i-1,0)]).normalized()
            u = d.cross(v).normalized()
            v = u.cross(d).normalized()
            rings.append([p+radius[i]*(v*cos(tau*j/n)+u*sin(tau*j/n)) for j in range(n)])
        group = object()
        for i,(a,b) in enumerate(zip(rings,rings[1:])):
            for j in range(n):
                k0 = (j+1)%n
                uv = None
                if wrap:
                    h = 1 if collar else (points[i+1]-points[i]).length/.97
                    uv = [(j/n,0),((j+1)/n,0),((j+1)/n,h),(j/n,h)]
                self.face(m,[a[j],a[k0],b[k0],b[j]],a[j]-points[i],uv,group)
        for side in ends:
            uv = [(.5+.495*cos(tau*j/n),.5+.495*sin(tau*j/n)) for j in range(n)]
            self.face('Pivot' if m=='Zinc' else m,rings[side],direction*(1 if side else -1),uv)

    def bank(self,center,size,h,n):
        p = V(center)
        outer,top = [],[]
        for j in range(n):
            a = tau*j/n+pi/n
            c,s = cos(a),sin(a)
            t = self.rng.uniform(.89,1.057)/max(abs(c),abs(s))**.71
            offset = X*size[0]*.5*c*t+Y*size[1]*.5*s*t
            outer.append(p+offset)
            top.append(p+offset*.76+Z*h*self.rng.uniform(.51,.83))
        group = object()
        for j in range(n):
            self.face('Snow',[outer[j-1],outer[j],top[j],top[j-1]],outer[j]-p,smooth=group)
            self.face('Snow',[top[j-1],top[j],p+Z*h],Z,smooth=group)

    def save(self,label):
        me = bpy.data.meshes.new('Piste lamps')
        me.from_pydata(self.verts,[],self.faces)
        me.update()
        obj = bpy.data.objects.new('Alpine • twin floodlight',me)
        bpy.context.collection.objects.link(obj)
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        me.uv_layers.new(name='Wrapped albedos').data.foreach_set('uv',[s for uv in self.uvs for s in uv])
        for m in sorted(set(self.roles)):
            me.materials.append(paint.material(m))
        for p,m,s in zip(me.polygons,self.roles,self.smooth):
            p.material_index = me.materials.find(m)
            p.use_smooth = s
        assert not me.validate()
        me.calc_loop_triangles()
        assert len(me.loop_triangles)==self.count() and min(f.area for f in me.loop_triangles)>1e-9
        for i in range(3):
            lo,hi = min(p[i] for p in self.verts),max(p[i] for p in self.verts)
            assert abs(lo-SPEC['lo'][i])<.002 and abs(hi-SPEC['hi'][i])<.002,(i,lo,hi)
        assert all(im.packed_file for im in bpy.data.images if im.source=='FILE')
        bpy.context.scene['recipe'] = SPEC['asset']
        bpy.context.scene['triangles'] = self.count()
        bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(label+'.blend')),compress=True)
        bpy.ops.export_scene.gltf(filepath=str(OUT/(label+'.glb')),export_format='GLB',
                                  export_image_format='JPEG',export_jpeg_quality=90,
                                  export_animations=False,export_yup=True)


def foundation(c):
    r = c.tier
    c.box('Concrete',(-.02,.235,.09),(1.24,1.21,.18),hide=(-Z,))
    c.bank((-.254,.037,.171),(.757,.813),.127,(7,10,11)[r])
    c.box('Panel',(.315,.585,.407),(.525,.462,.46),hide=(-Z,),facings=[(X,'Door'),(-Y,'Door')])
    c.box('Zinc',(.315,.585,.641),(.554,.491,.039),hide=(-Z,))
    c.bank((.314,.588,.654),(.546,.482),.117,(6,9,12)[r])
    if r==2:
        c.box('Zinc',(.477,.352,.414),(.087,.029,.035),hide=(Y,))
    if r:
        c.box('Zinc',(.574,.659,.409),(.054,.115,.037),hide=(-X,))
        c.box('Cable',(.604,.69,.405),(.019,.033,.113),hide=(-X,))



def mast(c):
    # The original capture has a mildly offset shaft. Preserve both sockets.
    r = c.tier
    def pole(z):
        return V((-.26+.014*(z-.2),.05,z))
    c.tube('Mast',[pole(.18),pole(5.15)],(.15,.089),(9,12,16)[r],wrap=True)
    c.tube('Casting',[pole(.179),pole(.368)],.198,(8,10,12)[r],(-1,),wrap=True,collar=True)
    for z in (2.402,4.34):
        rad = .178-.01225*(z-.2)
        c.tube('Strap',[pole(z-.058),pole(z+.058)],rad,(7,8,10)[r],(-1,),True,True)
    if r==2:
        # Second raised anchor flange only on High.
        c.tube('Strap',[pole(.349),pole(.398)],.197,10,(-1,),True,True)
    if r==2:
        for a in (pi/4,3*pi/4,5*pi/4,7*pi/4):
            p = pole(.394)+.172*(cos(a)*X+sin(a)*Y)
            c.tube('Zinc',[p,p+.027*Z],.022,5,(-1,))
    cable = [(.178,.464,.609),(.151,.391,.817),(-.041,.175,1.197),(-.084,.104,2.401),(-.087,.066,5.127)]
    if r:
        cable.insert(2,(.044,.288,.965))
        cable.insert(4,(-.067,.142,1.47))
    c.tube('Cable',cable,.019,(3,4,5)[r])


def bracket(c):
    c.box('Face',(0,-.027,5.102),(1.662,.234,.094))
    for x in (-.668,.35):
        c.beam('Zinc',(-.191,.037,4.755),(x,-.074,5.091),.057,.049,False)
    for center in (-.421,.421):
        for side in (-1,1):
            x = center+side*.387
            c.beam('Zinc',(x,-.099,5.108),(x,-.099,5.551),.037,.096,False)
            a,b = center+side*.314,center+side*(.440605 if center*side>0 else .41)-.001015
            c.tube('Zinc',[(a,-.099,5.519),(b,-.099,5.519)],.063,(6,7,8)[c.tier],(-1,))


def lamp(c,x):
    r = c.tier
    # Local Y points towards the back. Aim six degrees below level.
    angle = .104
    forward = -cos(angle)*Y-sin(angle)*Z
    up = -sin(angle)*Y+cos(angle)*Z
    center = V((x,-.099,5.533))
    def p(a,b,d):
        return center+X*a-forward*b+up*d
    outline = [(-.282,-.295),(.282,-.295),(.336,-.241),(.336,.241),
               (.282,.295),(-.282,.295),(-.336,.241),(-.336,-.241)]
    def housing(depth,f):
        return [p(a*f,depth,b*f) for a,b in outline]
    front,back = housing(-.224,1),housing(.219,.946)
    def rim(a,b):
        for j in range(8):
            c.face('Casting',[a[j-1],a[j],b[j],b[j-1]],(a[j]+a[j-1])*.5-center)
    if r:
        shoulder = housing(.167,1)
        rim(front,shoulder)
        rim(shoulder,back)
    else:
        rim(front,back)
    uv = [(.5+.49*a/.336,.5+.49*b/.295) for a,b in outline]
    c.face('Face',front,forward,uv)
    c.face('Back',back,-forward,uv)
    n = (12,16,20)[r]
    def circle(radius,depth):
        return [p(radius*cos(tau*j/n),depth,radius*sin(tau*j/n)) for j in range(n)]
    def polar(j,s=.495):
        return (.5+s*cos(tau*j/n),.5+s*sin(tau*j/n))
    root = circle(.272,-.221)
    bezel = circle(.265,-.335)
    inner = circle(.214,-.335)
    glass = circle(.214,-.289)
    for j in range(n):
        c.face('Strap',[root[j-1],root[j],bezel[j],bezel[j-1]],bezel[j]-p(0,-.335,0),
               [((j-1)/n,0),(j/n,0),(j/n,1),((j-1)/n,1)],smooth=('barrel',x))
        c.face('Ring',[bezel[j-1],bezel[j],inner[j],inner[j-1]],forward,
               [polar(j-1),polar(j),polar(j,.403),polar(j-1,.403)])
        c.face('Cable',[inner[j-1],inner[j],glass[j],glass[j-1]],p(0,-.335,0)-inner[j],smooth=('inner',x))
    c.face('Optic',glass,forward,[polar(j) for j in range(n)])
    # Separate folded louvres. The turned edges are visible from each side.
    front_y = -.63024
    for s in (-1,1):
        a,b = p(s*.335,-.174,.29),V((x+s*.36,front_y,5.775))
        d,e = p(s*.335,-.174,.199),V((x+s*.36,front_y+.053,5.708))
        c.face('Shield',[a,b,e,d],X*s,fit=True)
        c.face('Shield',[a-X*.008*s,b-X*.008*s,e-X*.008*s,d-X*.008*s],-X*s,fit=True)
    lip = [p(-.335,-.174,.29),p(.335,-.174,.29),V((x+.36,front_y,5.775)),V((x-.36,front_y,5.775))]
    c.face('Shield',lip,Z,fit=True)
    c.face('Shield',[q-.014*Z for q in lip],-Z,fit=True)
    c.face('Casting',[lip[2],lip[3],lip[3]-Z*.014,lip[2]-Z*.014],-Y)
    if r:
        # Power gland and loop out of the rear of each casting to the shared rail.
        c.tube('Zinc',[p(0,.213,-.184),p(0,.273,-.184)],.049,6,(-1,))
        c.tube('Cable',[p(0,.271,-.184),p(0,.289,-.274),p(-.058,.254,-.358),p(-.173,.118,-.415)],.016,4)
    if r==2:
        for i in (-3,-2,-1,0,1,2,3):
            a,b = -.207 if abs(i)>1 else -.103,.219
            offset = i*.0605
            l,m,t = [p(offset+u,d,a) for u,d in ((-.014,.218),(0,.248),(.014,.218))]
            for q0,q1,sign in ((l,m,-1),(m,t,1)):
                c.face('Strap' if sign==1 else 'Zinc',[q0,q1,q1+up*(b-a),q0+up*(b-a)],-forward+X*sign)


def cap(c):
    # One wind-carved mantle, with a low saddle between the two casings.
    n = (6,8,12)[c.tier]
    rows = []
    for i in range(n+1):
        u = 2*i/n-1
        x = -.001015+u*.802
        h = .044*cos(2*pi*(abs(u)-.5))+.025
        s = c.rng.uniform(-.021,.012)
        crest = min(5.97592,5.924+h+s)
        if i==n//4:
            crest = 5.97592
        row = [V((x,-.331,5.795+s*.39)),V((x,-.254,5.866+h*.62+s)),
               V((x,-.04,crest)),V((x,.108,5.883+h*.57+s)),V((x,.131,5.814+s*.42))]
        if i in (0,n):
            for q in row:
                q.y = -.102+.87*(q.y+.102)
                q.z = 5.8+.61*(q.z-5.8)
        if not c.tier:
            row.pop(3)
        rows.append(row)
    for l,r in zip(rows,rows[1:]):
        for i in range(len(l)-1):
            c.face('Snow',[l[i],r[i],r[i+1],l[i+1]],Z,smooth='cap')
    # The small bridge between housings needs an underside from below.
    c.face('Snow',[rows[0][0],rows[-1][0],rows[-1][-1],rows[0][-1]],-Z)
    for row,s in [(rows[0],-1),(rows[-1],1)]:
        c.face('Snow',row,X*s,smooth='cap')


def heads(c):
    for x in (-.421,.421):
        lamp(c,x)


def build(key):
    k.lpm.reset()
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.preferences.filepaths.temporary_directory = '/home/siduck/ssd/tmp'
    paint.cache.clear()
    c = Flood(TAGS.index(key))
    stats = {}
    for op in (foundation,mast,bracket,heads,cap):
        start = c.count()
        op(c)
        stats[op.__name__] = c.count()-start
    limit = int(SPEC['cap']*(1+c.tier*.5))
    print('COUNT',key,c.count(),limit,stats,flush=True)
    assert c.count()<=limit
    c.save(key)


for key in sys.argv[sys.argv.index('--')+1:]:
    build(key)
