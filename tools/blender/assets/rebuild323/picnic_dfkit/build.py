"""Ironflare 026. DFKit stock, profiled timbers and a common snow field."""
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
SPEC = json.loads((BASE/'spec.json').read_text())['026']
OUT = BASE/'dfkit'
TAGS = ['026','026-medium','026-high']
X,Y,Z = V((1,0,0)),V((0,1,0)),V((0,0,1))


class Picnic:
    def __init__(self,r):
        self.tier = r
        self.verts,self.faces,self.uvs,self.roles,self.smooth = [],[],[],[],[]
        self.weld = {}
        self.rng = Random(1277)

    def count(self):
        return sum(len(f)-2 for f in self.faces)

    def face(self,m,pts,n,uv=None,group=None):
        pts = list(map(V,pts))
        if m=='Thaw':
            uv = [(.5+p.x/2.18,.5+p.y/1.8) for p in pts]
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

    def timber(self,m,a,b,width,h,cut=.006,endwear=0,up=Z):
        # DFKit sweeps are extruded along their local Y axis. The outline is
        # carried into local coordinates before adding wear to the cross cuts.
        a,b = V(a),V(b)
        d = (b-a).normalized()
        axis = d.cross(up).normalized()
        vertical = axis.cross(d).normalized()
        w,q = width*.5,h*.5
        profile = [(-w+cut,-q),(w-cut,-q),(w,-q+cut),(w,q-cut),
                   (w-cut,q),(-w+cut,q),(-w,q-cut),(-w,-q+cut)]
        if cut==0:
            profile = [(-w,-q),(w,-q),(w,q),(-w,q)]
        stock = k.sweep(m,profile,(b-a).length,axis='y')
        # Preserve exact DFKit sections even for the tapered end bands.
        shape = [(stock.data.vertices[i].co.x,stock.data.vertices[i].co.z) for i in range(len(profile))]
        bpy.data.objects.remove(stock,do_unlink=True)
        offset = self.rng.uniform(.021,.177)
        v0 = self.rng.uniform(.02,.785)
        reverse = self.rng.random()>.5 and m!='Leg'
        def ring(p,shrink):
            return [p+axis*x*(1-shrink/w)+vertical*y*(1-shrink/q) for x,y in shape]
        lo,hi = ring(a,endwear),ring(b,endwear)
        bands = [lo,hi]
        if endwear:
            bands = [lo,ring(a+d*endwear,0),ring(b-d*endwear,0),hi]
        for l,r in zip(bands,bands[1:]):
            for i,(x,y) in enumerate(shape):
                j = i-1
                u,v = shape[j]
                norm = (axis*(y-v)-vertical*(x-u)).normalized()
                face = [l[j],l[i],r[i],r[j]]
                role = m
                if m=='Larch' and norm.z>.94:
                    role = 'Thaw'
                uv = []
                for p in face:
                    t = (p-a).dot(d)/(b-a).length
                    s = ((p-a).dot(vertical)/h+.5 if abs(norm.dot(vertical))<.7 else
                         (p-a).dot(axis)/width+.5)
                    uv.append(((t if not reverse else 1-t)*(.851 if m!='Leg' else 1)+(offset if m!='Leg' else 0),
                               v0+s*.18 if m!='Leg' else s))
                self.face(role,face,norm,uv)
        for row,sign in ((lo,-1),(hi,1)):
            flip = self.rng.choice([-1,1])
            uv = [(.5+flip*.97*x/width,.5+.97*y/h) for x,y in shape]
            self.face('Cut' if m=='Larch' else 'Heartwood',row,sign*d,uv)

    def fastener(self,p,n,rad):
        r = self.tier
        count = (7,7,8)[r]
        u = n.cross(Z).normalized()
        def disk(radius,t):
            return [p+n*t+radius*(u*cos(tau*j/count)+Z*sin(tau*j/count)) for j in range(count)]
        cap = disk(rad,.0012)
        if r:
            base = disk(rad,-.0017)
            cap = disk(rad*.84,.0064)
            for j in range(count):
                self.face('Zinc',[base[j-1],base[j],cap[j],cap[j-1]],base[j]-p,group=('washer',tuple(p)))
        self.face('Zinc',cap,n,[(.5+.49*cos(tau*j/count),.5+.49*sin(tau*j/count)) for j in range(count)])

    def powder(self,p,rx,ry,h,count):
        rng = self.rng
        ring = []
        for j in range(count):
            a = tau*j/count
            ring.append(p+V((rx*cos(a)*rng.uniform(.58,1.15),ry*sin(a)*rng.uniform(.62,1.14),0)))
        group = ('drift',tuple(p))
        high = p+Z*h+V((.009 if p.x>0 else -.009,-.014 if p.y>0 else .014,0))
        for j in range(count):
            self.face('Snow',[ring[j-1],ring[j],high],Z,group=group)

    def drift(self,board_ids,patch,steps,rows,height):
        # Wind has joined some adjacent deposits across the drainage slots.
        # Follow each board's changing deposit width, then roll the margins
        # into the surface, preserving the brushed granules outside the crest.
        rng = Random(2677+board_ids[0]+patch)
        work = [paint.BOARD[i] for i in board_ids]
        lo = work[0][0]-.39*work[0][1]
        hi = work[-1][0]+.39*work[-1][1]
        group = ('drift',board_ids[0],patch)
        rings = []
        maximum = 0
        z = work[0][2]
        for j in range(rows+1):
            v = j/rows
            t = max(0,min(len(work)-1.0001,len(work)*v-.5))
            segment = int(t)
            t -= segment
            c0,w0,h0 = work[segment][-1][patch]
            c1,w1,h1 = work[segment+1][-1][patch]
            center = c0+(c1-c0)*t
            width = (w0+(w1-w0)*t)*(.977-.343*abs(v*2-1)**3)*rng.uniform(.863,1.051)
            row = []
            for i in range(steps+1):
                u = 2*i/steps-1
                x = min(1.067,max(-1.067,center+width*(u+rng.uniform(-.04,.04))))
                y = lo+(hi-lo)*(v+rng.uniform(-.24,.24)/rows)
                k = (1-u*u)*(1-(2*v-1)**2)
                value = (h0+(h1-h0)*t)*max(0,k)**.39*rng.uniform(.69,1.12)
                if i==0 or j==0 or i==steps or j==rows:
                    value=0
                maximum = max(maximum,value)
                row.append(V((x,y,value)))
            rings.append(row)
        for row in rings:
            for v in row:
                v.z = z-.00124+v.z/maximum*(height+.00124)
        for a,b in zip(rings,rings[1:]):
            for i in range(steps):
                self.face('Thaw',[a[i],a[i+1],b[i+1],b[i]],Z,group=group)

    def save(self,key):
        me = bpy.data.meshes.new('Picnic table')
        me.from_pydata(self.verts,[],self.faces)
        me.update()
        ob = bpy.data.objects.new('Larch • brushed alpine table',me)
        bpy.context.collection.objects.link(ob)
        bpy.context.view_layer.objects.active = ob
        ob.select_set(True)
        me.uv_layers.new(name='Larch and powder').data.foreach_set('uv',[p for q in self.uvs for p in q])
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


def boards(c):
    for i,(y,width,height,patches) in enumerate(paint.BOARD):
        wear = .004 if c.tier==2 or (c.tier==1 and i in (0,5)) else 0
        c.timber('Larch',(-1.08,y,height-.04),(1.08,y,height-.04),width,.08,.0075,wear)


def frame(c):
    for s in (-1,1):
        x = s*.78
        c.timber('Cleats',(x,-.4,.725),(x,.4,.725),.12,.09,.006)
        c.timber('Cleats',(x,-.88,.374),(x,.88,.374),.09,.11,.006)
        c.timber('Stays',(x,0,.375),(0,0,.727),.08,.082,.004 if c.tier else 0)
        for sign in (-1,1):
            c.timber('Leg',(x,.572*sign,.00451),(x,.253*sign,.747),.105,.096,.006 if c.tier else 0,up=X)
            c.fastener(V((x+s*.06,.268*sign,.713)),X*s,.0184)
            c.fastener(V((x+s*.048,.414*sign,.375)),X*s,.02)


def powder(c):
    r = c.tier
    c.drift((0,1,2,3,4),0,(8,9,11)[r],(6,9,10)[r],.06126)
    c.drift((1,2,3,4),1,(5,6,6)[r],(4,5,6)[r],.041)
    c.drift((5,6),0,(5,6,7)[r],(3,4,5)[r],.041)
    for i in (0,1):
        c.drift((7,8),i,(4,4,5)[r],(2,3,4)[r],.025 if not i else .014)
    for s in (-1,1):
        for sign in (-1,1):
            p = V((.782*s,.597*sign,-.004))
            c.powder(p,.076,.055,.044,(6,8,11)[c.tier])
            c.powder(V((.78*s,.469*sign,.425)),.042,.067,.026,(4,5,7)[c.tier])


def build(key):
    k.lpm.reset()
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.preferences.filepaths.temporary_directory = '/home/siduck/ssd/tmp'
    paint.cache.clear()
    c = Picnic(TAGS.index(key))
    stats = {}
    for fn in (boards,frame,powder):
        start = c.count()
        fn(c)
        stats[fn.__name__] = c.count()-start
    cap = int(SPEC['cap']*(1+.5*c.tier))
    print('COUNT',key,c.count(),cap,stats,flush=True)
    assert c.count()<=cap
    c.save(key)


for key in sys.argv[sys.argv.index('--')+1:]:
    build(key)
