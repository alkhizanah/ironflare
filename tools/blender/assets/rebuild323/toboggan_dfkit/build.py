"""Bent chestnut runners and a hemp tow line. All dimensions in metres."""
import sys,json
from pathlib import Path
from random import Random
from math import cos,sin,tau,pi
import bpy
from mathutils import Vector as V
sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE),str(HERE.parents[2]/'kit')]
import dfkit as k
import paint

BASE = Path.home()/'ssd/ironflare/rebuild323'
SPEC = json.loads((BASE/'spec.json').read_text())['038']
OUT = BASE/'dfkit'
TAGS = ['038','038-medium','038-high']
X,Y,Z = V((1,0,0)),V((0,1,0)),V((0,0,1))


class Toboggan:
    def __init__(self,r):
        self.tier = r
        self.verts,self.faces,self.uvs,self.roles,self.smooth = [],[],[],[],[]
        self.weld = {}
        self.rng = Random(1277)

    def count(self):
        return sum(len(f)-2 for f in self.faces)

    def face(self,m,pts,n,uv=None,group=None):
        pts = list(map(V,pts))
        if m=='Snow':
            uv = [(.5+p.x/.08,.5+p.y/.08) for p in pts]
        if uv is None:
            uv = [(p.x*3.7+p.z*.21,p.y*3.2+p.z*.17) for p in pts]
        if (pts[1]-pts[0]).cross(pts[2]-pts[0]).dot(n)<0:
            pts.reverse()
            uv = uv[::-1]
        face = []
        for p in pts:
            key = group,tuple(p)
            if group is None or key not in self.weld:
                self.weld[key] = len(self.verts)
                self.verts.append(tuple(p))
            face.append(self.weld[key])
        self.faces.append(face)
        self.uvs.extend(uv)
        self.roles.append(m)
        self.smooth.append(group is not None)

    def powder(self,p,rx,ry,h,count):
        rng = self.rng
        ring = []
        for j in range(count):
            a = tau*j/count
            ring.append(p+V((rx*cos(a)*rng.uniform(.58,1.15),ry*sin(a)*rng.uniform(.62,1.14),0)))
        group = ('drift',tuple(p))
        high = p+Z*h+V((.002 if p.x>0 else -.002,-.004 if p.y>0 else .004,0))
        for j in range(count):
            self.face('Snow',[ring[j-1],ring[j],high],Z,group=group)

    def save(self,key):
        me = bpy.data.meshes.new('Chestnut toboggan')
        me.from_pydata(self.verts,[],self.faces)
        me.update()
        ob = bpy.data.objects.new('Alpine • ash toboggan',me)
        bpy.context.collection.objects.link(ob)
        bpy.context.view_layer.objects.active = ob
        ob.select_set(True)
        me.uv_layers.new(name='Bentwood and snow').data.foreach_set('uv',[p for q in self.uvs for p in q])
        for m in sorted(set(self.roles)):
            me.materials.append(paint.material(m))
        for f,m,s in zip(me.polygons,self.roles,self.smooth):
            f.material_index = me.materials.find(m)
            f.use_smooth = s
        assert not me.validate()
        me.calc_loop_triangles()
        assert len(me.loop_triangles)==self.count() and min(f.area for f in me.loop_triangles)>1e-10
        for axis in range(3):
            lo,hi = min(p[axis] for p in self.verts),max(p[axis] for p in self.verts)
            assert abs(lo-SPEC['lo'][axis])<.002 and abs(hi-SPEC['hi'][axis])<.002,(axis,lo,hi)
        bpy.context.scene['recipe'] = SPEC['asset']
        bpy.context.scene['triangles'] = self.count()
        bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(key+'.blend')),compress=True)
        bpy.ops.export_scene.gltf(filepath=str(OUT/(key+'.glb')),export_format='GLB',
                                  export_image_format='JPEG',export_jpeg_quality=86,
                                  export_animations=False,export_yup=True)


def stock(c,m,a,b,w,h,chamfer=0.,up=Z,ends=True,mirror=False):
    a,b=V(a),V(b)
    d=(b-a).normalized()
    lat=d.cross(up).normalized()
    up=lat.cross(d)
    u,v,t=w*.5,h*.5,chamfer
    profile = [(-u,-v),(u,-v),(u,v),(-u,v)]
    if t:
        profile=[(-u+t,-v),(u-t,-v),(u,t-v),(u,v-t),(u-t,v),(t-u,v),(-u,v-t),(-u,t-v)]
    stock=k.sweep(m,profile,(b-a).length,axis='y')
    shape=[(p.co.x,p.co.z) for p in stock.data.vertices[:len(profile)]]
    bpy.data.objects.remove(stock,do_unlink=True)
    offset=c.rng.random()*.78 if m=='Slats' else 0
    rows=[[p+lat*x+up*y for x,y in shape] for p in (a,b)]
    l,r=rows
    for j,(x,y) in enumerate(shape):
        px,py=shape[j-1]
        n=(lat*(y-py)-up*(x-px)).normalized()
        pts=[l[j-1],l[j],r[j],r[j-1]]
        uv=[]
        for q in pts:
            length=(q-a).dot(d)/(b-a).length
            across=(q-a).dot(lat)/w if abs(n.dot(up))>.74 else (q-a).dot(up)/h
            if m=='Slats':
                uv.append((length*.987+.006,offset+(.5+across)*.193))
            else:
                uv.append((.003+.994*(1-length if mirror else length),.5+across*.99))
        role=m
        if m=='Rail' and n.z<.89:
            role='Side rail'
            if mirror: uv=[(1-a,b) for a,b in uv]
        if m=='Cleat' and n.z<.89:
            role='Cleat'
            uv=[(a,.071+b*.263) for a,b in uv]
        c.face(role,pts,n,uv)
    if ends:
        for sign,row in zip([-1,1],rows):
            c.face('Cut' if m in ('Slats','Cleat') else 'Heartwood',row,d*sign,[(.5+x/w*.994,.5+y/h*.994) for x,y in shape])

def frame(c):
    for i in range(5):
        x=(i-2)*.074
        stock(c,'Slats',(x,-.32,.185),(x,.46,.185),.0635,.03,.004 if c.tier else 0)
    for sign in (-1,1):
        x=sign*.2
        stock(c,'Rail',(x,-.383,.185),(x,.455,.185),.041,.036,.003 if c.tier else 0,mirror=sign<0)
        for y in (-.25,.31):
            stock(c,'Post',(x,y,.026),(x,y,.178),.04,.066,.0037 if c.tier==2 else 0,up=Y,ends=False)
    for y in (-.25,.31):
        stock(c,'Cleat',(-.22,y,.209),(.22,y,.209),.04,.018,.002 if c.tier==2 else 0)

def curve(c):
    # Paired continuous sweeps. Each station has an inner and outer radius.
    # Sharing normals along each length avoids faceting across the bent wood.
    stations=[(.4787,.0172),(-.248,.0172),(-.314,.021),(-.382,.041),
              (-.434,.079),(-.463,.131),(-.465,.185),(-.446,.231),
              (-.416,.25849),(-.390,.248),(-.346,.188)]
    if c.tier:
        stations[3:3]=[(-.352,.029)]
        stations[5:5]=[(-.411,.058)]
        stations[7:7]=[(-.451,.104)]
        stations[9:9]=[(-.467,.157)]
    if c.tier==2:
        stations[11:11]=[(-.458,.211)]
        stations[-3:-3]=[(-.432,.249)]
        stations[-2:-2]=[(-.403,.257)]
    n=len(stations)
    for sign in (-1,1):
        spine=[V((sign*.2,y,z)) for y,z in stations]
        contour=[(-.025,-.019),(.025,-.019),(.025,.019),(-.025,.019)]
        length=0
        for i,o in enumerate(spine):
            tangent=(spine[min(n-1,i+1)]-spine[max(0,i-1)]).normalized()
            if i<=1 or o.z==max(p.z for p in spine): tangent=Y if i>1 else -Y
            inward=tangent.cross(X)
            row=[o+X*a+inward*b for a,b in contour]
            if i:
                distance=length+(o-spine[i-1]).length
                for j,(a,b) in enumerate(contour):
                    l,r=contour[j-1]
                    normal=(X*(b-r)-inward*(a-l)).normalized()
                    role='Steel' if j==1 and o.z<.031 else 'Runner'
                    side=abs(b-r)>abs(a-l)
                    if not side and j==1 and o.z>=.031: role='Spindle'
                    lo,hi=(.5+r/.038,.5+b/.038) if side else (.5+l/.05,.5+a/.05)
                    uv=[(length/1.44,.004+.992*lo),(length/1.44,.004+.992*hi),(distance/1.44,.004+.992*hi),(distance/1.44,.004+.992*lo)]
                    c.face(role,[prev[j-1],prev[j],row[j],row[j-1]],normal,uv,('bend',j,sign))
                length=distance
            if i in (0,n-1):
                c.face('Heartwood',row,-tangent if not i else tangent,[(.5+a/.051,.5+b/.039) for a,b in contour])
            prev=row

def tube(c,m,path,r,n,name,guide):
    length=0
    for i,p in enumerate(path):
        d=(path[min(len(path)-1,i+1)]-path[max(0,i-1)]).normalized()
        if (path[0]-path[-1]).length<.00001:
            d=(path[(i+1)%(len(path)-1)]-path[(i-1)%(len(path)-1)]).normalized()
        l=d.cross(guide).normalized()
        h=d.cross(l)
        row=[p+r*(l*cos(tau*j/n)+h*sin(tau*j/n)) for j in range(n)]
        if i:
            end=length+(p-path[i-1]).length
            for j in range(n):
                norm=(row[j]+row[j-1])*.5-p
                uv=[(t/(.087 if m=='Cord' else .42),u) for t,u in [(length,(j-1)/n),(length,j/n),(end,j/n),(end,(j-1)/n)]]
                c.face(m,[prev[j-1],prev[j],row[j],row[j-1]],norm,uv,('tube',name))
            length=end
        prev=row

def tow(c):
    tube(c,'Spindle',[V((-.189,-.448,.212)),V((.189,-.448,.212))],.014,(6,8,10)[c.tier],0,Y)
    # The rope's centre drops by 15 cm. Its two ends tuck into the collar wraps.
    path=[]
    n=(8,10,11)[c.tier]
    for j in range(n+1):
        t=2*j/n-1
        path.append(V((t*.174,-.462-.037*sin(pi*abs(t)*.814),.064+.152*t*t)))
    offset=len(c.verts)
    tube(c,'Cord',path,.006,(3,4,4)[c.tier],1,Y)
    # Keep the extremum of the swinging cord on the original front plane.
    correction=-.50278-min(v[1] for v in c.verts[offset:])
    c.verts[offset:]=[(x,y+correction,z) for x,y,z in c.verts[offset:]]
    for s in [-1,1]:
        p=V((s*.194,-.462,.217))
        k=(5,6,7)[c.tier]
        ring=[p+V((.0238*cos(tau*j/k),.024*sin(tau*j/k),.011*sin(tau*j/k)+s*.005*cos(tau*j/k))) for j in range(k+1)]
        tube(c,'Cord',ring,.007,3,s*2,Z)
        if c.tier==2:
            loop=[p-X*s*.016+V((.011*sin(tau*j/6),-.021+.012*cos(tau*j/6),.015*sin(tau*j/6))) for j in range(7)]
            tube(c,'Cord',loop,.0064,3,s*3,V((.015,0,-.011)).normalized())

def powder(c):
    for i,(x,y,w,l,h) in enumerate([(.199,.428,.018,.023,.008),(.203,.416,.013,.02,.0056),(-.196,.211,.014,.026,.0044),(.197,-.144,.011,.021,.004),(-.199,.261,.012,.013,.0045)]):
        if i>2+c.tier: continue
        c.powder(V((x,y,.2027)),w,l,h,(6,8,9)[c.tier])

def build(key):
    k.lpm.reset()
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.preferences.filepaths.temporary_directory = '/home/siduck/ssd/tmp'
    paint.cache.clear()
    c = Toboggan(TAGS.index(key))
    stats = {}
    for fn in (frame,curve,tow,powder):
        start = c.count()
        fn(c)
        stats[fn.__name__] = c.count()-start
    cap = int(SPEC['cap']*(1+.5*c.tier))
    print('COUNT',key,c.count(),cap,stats,flush=True)
    assert c.count()<=cap
    c.save(key)


for key in sys.argv[sys.argv.index('--')+1:]:
    build(key)
