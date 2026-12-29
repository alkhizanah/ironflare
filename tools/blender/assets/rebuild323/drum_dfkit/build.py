"""013 alpine drum. Run inside Blender from project root, -- low medium high."""
import bpy,sys,json
from math import sin,cos,pi,sqrt
from random import Random
from pathlib import Path
from mathutils import Vector as V
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parents[2]/'kit')]
import dfkit as kit
import field

ROOT=Path.home()/'ssd/ironflare/rebuild323'
TMP=Path.home()/'ssd/tmp/drum_dfkit'
OUT=ROOT/'dfkit'
SPEC=json.loads((ROOT/'spec.json').read_text())['013']
X,Y,Z=V((1,0,0)),V((0,1,0)),V((0,0,1))
FULL=((0,0),(1,0),(1,1),(0,1))

class Drum:
    def __init__(self,tier):
        self.t=tier
        self.v=[];self.faces=[];self.tags={}
        self.n=[20,22,28][tier]
        self.limit=[699,1048,1398][tier]

    def point(self,v):
        self.v.append(V(v))
        return len(self.v)-1
    def face(self,f,kind,uv=FULL,smooth=False):
        self.faces.append(f)
        self.tags[tuple(sorted(f))]=(smooth,{j:field.uv(kind,*p) for j,p in zip(f,uv)})
    def box(self,center,dimensions,kind,omit=(),front=None):
        origin=V(center)-V(dimensions)*.5
        pts=[self.point(origin+V((x*dimensions[0],y*dimensions[1],z*dimensions[2])))
             for z in (0,1) for x,y in ((0,0),(1,0),(1,1),(0,1))]
        for j,q in enumerate(((0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7),(4,5,6,7),(3,2,1,0))):
            if j in omit:continue
            k=front[1] if front and j==front[0] else kind
            uv=FULL
            self.face([pts[i] for i in q],k,uv)
    def circle(self,o,normal,r,n,phase=0):
        a=Y if abs(normal.x)>.9 else X
        b=normal.cross(a).normalized()
        a=b.cross(normal).normalized()
        return [self.point(o+r*(a*cos(2*pi*j/n+phase)+b*sin(2*pi*j/n+phase))) for j in range(n)]
    def belt(self,a,b,kind,smooth=True,across=False):
        n=len(a)
        for j in range(n):
            k=(j+1)%n
            uv=[(j/n,0),((j+1)/n,0),((j+1)/n,1),(j/n,1)]
            if across:uv=[(v,u) for u,v in uv]
            self.face([a[j],a[k],b[k],b[j]],kind,uv,smooth)
    def end(self,ring,kind,phase=0):
        n=len(ring)
        uv=[(.5+.5*cos(2*pi*i/n+phase),.5+.5*sin(2*pi*i/n+phase)) for i in range(n)]
        self.face(ring,kind,uv)
    def shaft(self,start,end,r,n,kind,cap=True,phase=0,smooth=True):
        a=V(start);b=V(end);normal=(b-a).normalized()
        q=self.circle(a,normal,r,n,phase);p=self.circle(b,normal,r,n,phase)
        self.belt(q,p,kind,smooth)
        if cap:self.end(p,kind,phase)
    def tank(self):
        n=self.n
        def ring(x,r):
            return [self.point((x,-r*cos(2*pi*j/n-pi/2),.60+r*sin(2*pi*j/n-pi/2))) for j in range(n)]
        left=ring(-.461,.33);right=ring(.461,.33)
        self.belt(left,right,'shell',True,True)
        for s,edge in [(-1,left),(1,right)]:
            # Tight folded seam, knuckle, pressed spherical head. Smooth the dish
            # separately from the seam to preserve the rolled silhouette.
            rim=ring(s*.476,.34)
            self.belt(edge,rim,'band',True,True)
            arc=[rim]
            if self.t:arc.append(ring(s*.487,.322))
            arc.append(ring(s*.509,.271))
            pole=self.point((s*.534,0,.6))
            for j in range(n):
                k=(j+1)%n
                def head(indices):
                    self.face(indices,'head',[(.5+self.v[q].y/.68,.5+(self.v[q].z-.60)/.68)
                                               for q in indices],True)
                for a,b in zip(arc,arc[1:]):head([a[j],a[k],b[k],b[j]])
                head([arc[-1][j],arc[-1][k],pole])
        for x in (-.182,.182):
            r=.3328
            a=ring(x-.021,r);b=ring(x+.021,r)
            self.belt(a,b,'band',True,True)
            for s in (-1,1):
                self.box((x,s*.341,.547),(.066,.036,.068),'zinc',omit=[2 if s<0 else 0,5],front=(0 if s<0 else 2,'nut'))
                if self.t:
                    self.shaft((x,s*.356,.547),(x,s*.370,.547),.013,6,'zinc',smooth=False)
        # Octagonal bolted drain on the right only, flush pressed left head.
        n=8
        a=self.circle(V((.524,0,.6)),X,.109,n,pi/8)
        b=self.circle(V((.551,0,.6)),X,.103,n,pi/8)
        self.belt(a,b,'zinc',False);self.end(b,'boss',pi/8)
        if self.t==2:
            for i in range(8):
                a=i*pi/4+pi/8
                p=V((.550,.0849*cos(a),.60+.0849*sin(a)))
                self.shaft(p,p+.00775*X,.009,6,'zinc',smooth=False)

    def frame(self):
        for s in [-1,1]:
            x=.390*s
            self.box((x,0,.221),(.125,.831,.095),'beam',omit=(0,2))
            for k in [-1,1]:
                y=k*.413-.005
                z=.441 if k<0 else .463
                j=int(s>0)*2+int(k>0)
                self.box((x,y,z/2),(.153,.153,z),'post'+str(j),omit=(4,5))
                # The hypotenuse of each crib bears against the tangent of the shell.
                corners=[(.094,.268),(.351,.268),(.351,.459),(.244,.377)]
                crib=[]
                for xx in [x-.069,x+.069]:
                    crib.append([self.point((xx,t*k,h)) for t,h in corners])
                for end in crib:
                    self.face(end,'beam',[((self.v[q].y*k-.094)/.257,(self.v[q].z-.268)/.191) for q in end])
                for a in (1,2,3):
                    b=(a+1)%4
                    self.face([crib[0][a],crib[0][b],crib[1][b],crib[1][a]],'beam')
                self.snow_foot(V((x,y,z)),j)
                if self.t==2:
                    self.shaft((x,y+k*.074,z*.495),(x,y+k*.09,z*.495),.016,6,'zinc',smooth=False)
        self.box((0,.409,.217),(.78,.097,.092),'beam',omit=(1,3))
        # Low timber bed connects both hooped seats.
        self.box((0,0,.231),(.792,.13,.073),'beam',omit=(1,3,4))
        self.box((.481,-.387,.376),(.057,.098,.116),'zinc',omit=(3,),front=(1,'nut'))
    def snow_foot(self,center,j):
        seed=Random(1071+j)
        # A wind-broken ridge crosses the post rather than a point at its centre.
        coords=[(-.077,-.077),(.077,-.077),(.077,.077),(-.077,.077)]
        base=[self.point(center+V((x,y,-.001))) for x,y in coords]
        if not self.t:
            p=self.point(center+V((-.032,.011,seed.uniform(.027,.042))))
            q=self.point(center+V((.027,.017,seed.uniform(.024,.038))))
            for f in [(base[0],base[1],q,p),(base[1],base[2],q),(base[2],base[3],p,q),(base[3],base[0],p)]:
                self.face(f,'snow',[((self.v[v].x-center.x)/.157+.5,(self.v[v].y-center.y)/.157+.5) for v in f],True)
            return
        # A thin skirt overhangs all four corners and a scalloped centre softens the crown.
        outer=base
        for scale,lo,hi in [(1.025,.006,.012),(.75,.019,.031)]:
            inner=[self.point(center+V((x*scale,y*scale,seed.uniform(lo,hi)))) for x,y in coords]
            self.belt(outer,inner,'snow');outer=inner
        top=self.point(center+V((seed.uniform(-.023,.027),.009,.045)))
        for i in range(4):self.face([outer[i],outer[(i+1)%4],top],'snow',[(0,0),(1,0),(.5,1)],True)
    def pan(self):
        rows=[]
        for x,y,z in [( .245,.145,.001),(.254,.154,.099),(.242,.142,.099),(.234,.134,.017)]:
            row=[self.point((a*x,-.351+b*y,z)) for a,b in [(-1,-1),(1,-1),(1,1),(-1,1)]]
            if rows:
                for i in range(4):
                    k=(i+1)%4;before=rows[-1]
                    self.face([before[i],before[k],row[k],row[i]],['tray','band','dark'][len(rows)-1])
            rows.append(row)
        self.face(rows[-1],'dark')
    def plumbing(self):
        n=[8,10,12][self.t]
        base=V((.094,0,0))
        levels=[(.912,.073),(.972,.073),(.980,.060),(1.029,.059)]
        if self.t:levels[2:2]=[(.975,.078),(.982,.071)]
        rows=[]
        for i,(z,r) in enumerate(levels):
            row=self.circle(base+z*Z,Z,r,n)
            if i:self.belt(rows[-1],row,'knurl' if i==len(levels)-1 else 'zinc',i!=len(levels)-1)
            rows.append(row)
        self.end(rows[-1],'dark')
        self.shaft((.102,0,1.022),(.102,0,1.072),.049,[5,6,8][self.t],'zinc',phase=pi/6,smooth=False)
        # A continuous five-sided hose is anchored at the upper ferrule and
        # terminates inside the right-hand post fixture.
        path=[(.14,0,1.053),(.278,-.032,1.047),(.365,-.087,1.019),
              (.407,-.216,.947),(.441,-.329,.852),(.464,-.378,.752),
              (.475,-.385,.585),(.481,-.388,.417)]
        if self.t:
            path.insert(3,(.391,-.145,.994))
        path=list(map(V,path))
        prev=None;n=[5,6,6][self.t]
        up=Z
        for i,p in enumerate(path):
            tangent=(path[min(i+1,len(path)-1)]-path[max(i-1,0)]).normalized()
            side=tangent.cross(up).normalized()
            up=side.cross(tangent).normalized()
            row=[self.point(p+(up*cos(2*pi*j/n)+side*sin(2*pi*j/n))*.016) for j in range(n)]
            if prev:self.belt(prev,row,'zinc' if i<=max(2,len(path)//4) else 'hose')
            prev=row
        if self.t==2:
            self.shaft((.181,-.010,1.051),(.203,-.015,1.050),.020,6,'zinc',cap=False)
        if self.t:self.shaft((.474,-.384,.61),(.474,-.384,.636),.022,7,'zinc',cap=False)
    def snow(self):
        n=[8,10,12][self.t]
        R=Random(5147)
        rows=[]
        for t,h in [(1,-.01),(.65,.022)]:
            ring=[]
            for j in range(n):
                a=2*pi*j/n
                x=.005+t*(.178*cos(a)+.015*cos(2*a))
                y=.050+t*.112*sin(a)
                z=.60+sqrt(.33**2-y*y)+h+R.uniform(-.005,.006)
                ring.append(self.point((x,y,z)))
            if rows:self.belt(rows[-1],ring,'snow')
            rows.append(ring)
        crest=self.point((.025,.049,.977))
        for j in range(n):
            self.face([ring[j],ring[(j+1)%n],crest],'snow',[(0,0),(1,0),(.5,1)],True)
    def build(self,path):
        for stage in [self.tank,self.frame,self.pan,self.plumbing,self.snow]:
            stage()
            print(stage.__name__,sum(len(f)-2 for f in self.faces))
        count=sum(len(f)-2 for f in self.faces)
        assert count<=self.limit
        name='013'+['','-medium','-high'][self.t]
        for k,(lo,hi) in enumerate(zip(SPEC['lo'],SPEC['hi'])):
            a,b=min(p[k] for p in self.v),max(p[k] for p in self.v)
            for p in self.v:p[k]=lo+(p[k]-a)/(b-a)*(hi-lo)
        ob=kit.lpm._object('Pine enamel',kit.lpm._bm_from(self.v,self.faces),kit.c('white'))
        mesh=ob.data
        tags=mesh.attributes.new('Index','INT','POINT')
        for i in range(len(mesh.vertices)):tags.data[i].value=i
        ob=kit.finish('Winter tank '+name,[ob],budget=self.limit,ground=False,center=False)
        uv=mesh.uv_layers.new(name='Developed steel')
        for p in mesh.polygons:
            ids=[mesh.attributes['Index'].data[vi].value for vi in p.vertices]
            smooth,values=self.tags[tuple(sorted(ids))]
            for li,vi in zip(p.loop_indices,ids):uv.data[li].uv=values[vi]
            p.use_smooth=smooth
        mesh.attributes.remove(mesh.attributes['Index'])
        mesh.color_attributes.remove(mesh.color_attributes['Col'])
        mesh.set_sharp_from_angle(angle=1.06)
        mat=mesh.materials[0];mat.name='Pine enamel • galvanized steel and larch'
        nodes=mat.node_tree.nodes;link=mat.node_tree.links.new
        p=nodes.get('Principled BSDF')
        p.inputs['Roughness'].default_value=.67
        p.inputs['Metallic'].default_value=.14
        p.inputs['Specular IOR Level'].default_value=.17
        tex=nodes.new('ShaderNodeTexImage');tex.location=(-680,250)
        tex.image=bpy.data.images.load(str(path));tex.image.pack()
        link(tex.outputs['Color'],p.inputs['Base Color'])
        bpy.context.view_layer.update()
        print('STATS',kit.stats(ob),flush=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(name+'.blend')),compress=True)
        bpy.ops.export_scene.gltf(filepath=str(OUT/(name+'.glb')),export_format='GLB',export_image_format='AUTO',
                                  export_animations=False,export_yup=True)

if __name__=='__main__':
    TMP.mkdir(exist_ok=True)
    path=TMP/'enamel013.jpg'
    field.atlas(path)
    try:
        for arg in sys.argv[sys.argv.index('--')+1:]:
            bpy.ops.wm.read_factory_settings(use_empty=True)
            bpy.context.preferences.filepaths.save_version=0
            bpy.context.preferences.filepaths.temporary_directory=str(TMP)
            Drum(['low','medium','high'].index(arg)).build(path)
    finally:path.unlink(missing_ok=True)
