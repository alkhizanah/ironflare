"""Alpine refuge 031. Run Blender from the project root with -- low medium high."""
import sys,json
from pathlib import Path
from math import sin,cos,tau,pi
from random import Random
import bpy
from mathutils import Vector as V
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parents[2]/'kit')]
import dfkit as kit
import patina

ROOT=Path.home()/'ssd/ironflare/rebuild323'
OUT=ROOT/'dfkit';TMP=Path.home()/'ssd/tmp/refuge_dfkit'
SPEC=json.loads((ROOT/'spec.json').read_text())['031']
L=SPEC['hi'][0]
AXES=[V(v) for v in ((1,0,0),(0,1,0),(0,0,1))]

class Hut:
    # Coordinates in each elevation are horizontal position, outward depth and height.
    def __init__(self,tier):
        self.t=tier
        self.vertices=[];self.faces=[];self.coords=[];self.roles=[];self.smooth=[]
        self.points={};self.side=0
    def transform(self,p):
        x,d,z=p
        return V(((x,-d,z),(d,x,z),(-x,d,z),(-d,-x,z))[self.side])
    def face(self,k,pts,n,tex=None,group=None):
        pts=[self.transform(p) for p in pts];n=self.transform(n)
        if tex is None:tex=[(0,0),(1,0),(1,1),(0,1)][:len(pts)]
        assert len(pts)==len(tex)
        if (pts[1]-pts[0]).cross(pts[2]-pts[0]).dot(n)<0:
            pts.reverse();tex=tex[::-1]
        f=[]
        for pt in pts:
            ref=(group,tuple(round(q,6) for q in pt))
            if ref not in self.points:
                self.points[ref]=len(self.vertices)
                self.vertices.append(tuple(pt))
            f.append(self.points[ref])
        self.faces.append(f);self.coords.extend(patina.uv(k,*pair) for pair in tex)
        self.smooth.append(group is not None)
        self.roles.append('Glass' if k=='glass' else 'Metal' if k in ('steel','silver','dark','hinge') else 'Ice' if k=='ice' else 'Timber and minerals')
    def box(self,k,x,X,d,D,z,Z,hide='',grain=None,ends=None,offset=0):
        # Extract the toolkit surfaces, keeping grain continuous along each timber.
        size=(X-x,D-d,Z-z);low=(x,d,z)
        ob=kit.box(str(k),size,((x+X)/2,(d+D)/2,z))
        ob.data.update()
        for poly in ob.data.polygons:
            normal=poly.normal
            j=max(range(3),key=lambda a:abs(normal[a]))
            tag=('lr','bf','ut')[j][int(normal[j]>0)]
            if tag in hide:continue
            axes=[a for a in range(3) if a!=j]
            s=grain if grain in axes else max(axes,key=lambda a:size[a])
            b=next(a for a in axes if a!=s)
            pts=[ob.data.vertices[index].co.copy() for index in poly.vertices]
            tex=[((p[s]-low[s])/size[s],(p[b]-low[b])/size[b]) for p in pts]
            if offset:
                tex=[(offset+u*(1-abs(offset)),v) if offset>0 else (1+offset-u*(1+offset),v) for u,v in tex]
            self.face(ends if ends and tag=='f' else k,pts,normal,tex)
        bpy.data.objects.remove(ob,do_unlink=True)
    def count(self):
        return sum(len(f)-2 for f in self.faces)
    def status(self,what):print(what,self.count(),flush=True)
    def rod(self,k,x,d,z,Z,r,R,n):
        p=[(x+cos(i*tau/n)*r,d+sin(i*tau/n)*r,z) for i in range(n)]
        q=[(x+cos(i*tau/n)*R,d+sin(i*tau/n)*R,Z) for i in range(n)]
        for j in range(n):
            a=(j+1)%n
            pts=[p[j],q[j],q[a]] if not r else [p[j],q[j],q[a],p[a]]
            self.face(k,pts,(cos((j+.5)*tau/n),sin((j+.5)*tau/n),0),
                      [(j/n,0),(j/n,1),((j+1)/n,1),((j+1)/n,0)][:len(pts)],('mast',x,d,z))
        if r:self.face(k,q,(0,0,1),[(.50+.42*cos(i*tau/n),.5+.42*sin(i*tau/n)) for i in range(n)])
    def foundation(self):
        self.box('stone3',-2.88,3.08,-3.08,2.88,SPEC['lo'][2],-.012,'tu')
        self.box('brown',-2.838,2.838,-2.838,2.838,-.028,3.223,'tu')
        for side in range(4):
            self.side=side
            u=Random(1601+side).uniform
            for j in range(2):
                # Alternating headers, short/long butt joints and slightly proud split faces.
                lengths=[(-2.943,2.943,6+j)] if side else [(-2.943,-.16,3),(1.196,2.943,2)]
                for a,b,n in lengths:
                    ends=[a]+[a+(b-a)*(i+u(-.24,.24))/n for i in range(1,n)]+[b]
                    for l,(x,X) in enumerate(zip(ends,ends[1:])):
                        z=.51*j+.009;Z=z+.485
                        d=u(2.932,2.969)
                        k='stone'+str((side*7+j*6+l)%12)
                        if not self.t:
                            self.box(k,x+.009,X-.009,2.808,d,z,Z,'btu')
                        else:
                            c=.041
                            pts=[(x+c,z),(X-c,z),(X-.008,z+c),(X-.008,Z-c),(X-c,Z),(x+c,Z),(x+.008,Z-c),(x+.008,z+c)]
                            f=[(xx,d+u(-.009,.009),zz+u(-.009,.009)) for xx,zz in pts]
                            self.face(k,f,(0,1,0),[((xx-x)/(X-x),(zz-z)/.485) for xx,zz in pts])
                            for i in ([1,5] if self.t==1 else [1,2,3,5]):
                                p,q=f[i],f[i+1]
                                self.face(k,[p,q,(q[0],2.809,q[2]),(p[0],2.809,p[2])],(q[2]-p[2],0,p[0]-q[0]))
            self.box('post',-2.945,-2.711,2.711,2.945,.966,3.209,'tu',offset=side*.07)
        self.side=0
        self.status('footing')
    def elevations(self):
        for side in range(4):
            self.side=side
            if side in (0,2):
                self.face('shadow',[(-2.85,2.82,2.895),(2.85,2.82,2.895),(0,2.82,4.831)],(0,1,0))
                for sign in (-1,1):
                    for i in range(12):
                        a=2.84*i/12;b=2.84*(i+1)/12
                        x=sign*a;X=sign*b
                        z=2.91 if side else 1.013
                        if not side and -.22<(x+X)*.5<1.392:z=3.235
                        p=4.84-.536*a;q=4.84-.536*b
                        k='pan'+str((i*7+sign+side)%5)
                        self.face(k,[(x,2.879,z),(X,2.879,z),(X,2.879,q),(x,2.879,p)],(0,1,0),
                                  [(.01,0),(.01,1),(.99,1),(.99,0)])
                if not side:
                    for x in (-2.2,-1.42,-.55,1.62,2.35):
                        self.box('truss',x-.066,x+.066,2.846,2.939,1.019,4.675-abs(x)*.536,'btu')
                    for i in range(10):
                        self.face((i*5)%12,[(-.248,2.869,.17+i*.31),(1.44,2.869,.17+i*.31),(1.44,2.869,.48+i*.31),(-.248,2.869,.48+i*.31)],(0,1,0))
                    continue
            c=-.9 if side==1 else .30
            for j in range(10):
                z=1.007+j*.195;Z=z+.195
                spans=[(-2.84,2.84)]
                if side!=2:
                    if j in (3,4,5,6,7,8):spans=[(-2.84,c-.486),(c+.486,2.84)]
                    if j==2:Z=1.64
                    if j==9:z=2.62
                for x,X in spans:
                    u=(x+2.84)/5.68;v=(X+2.84)/5.68
                    k=(j*7+side*3)%12
                    self.face(k,[(x,2.888,z),(X,2.888,z),(X,2.866,Z),(x,2.866,Z)],(0,1,0),[(u,0),(v,0),(v,1),(u,1)])
                    if self.t:self.face('shadow',[(x,2.865,z),(X,2.865,z),(X,2.888,z),(x,2.888,z)],(0,0,-1))
            if side!=2:
                x=c-.50;X=c+.50
                self.face('glass',[(x,2.872,1.7),(X,2.872,1.7),(X,2.872,2.56),(x,2.872,2.56)],(0,1,0))
                for q in [x,X]:self.box('strip',q-.055,q+.055,2.811,2.983,1.647,2.606,'btu')
                self.box('frame',x-.121,X+.121,2.815,3.018,2.506,2.664,'b')
                self.box('sill',x-.144,X+.144,2.823,3.039,1.597,1.724,'b')
                self.box('strip',c-.022,c+.022,2.855,2.924,1.71,2.558,'btu')
                self.box('strip',x,X,2.857,2.929,2.098,2.148,'brl')
                if self.t==2:
                    for q in (x+.081,X-.081):
                        self.box('post',q-.019,q+.019,2.859,2.916,1.71,2.54,'btu')
        self.side=0;self.status('walls')
    def doorway(self):
        for i in range(6):
            x=-.026+.182*i
            self.box('pan'+str((i+1)%5),x,x+.18,2.845,2.929,.213,2.564,'btu'+('rl' if not self.t else ''),offset=i*.023)
        for x in (-.16,1.06):self.box('upright',x,x+.14,2.829,3.016,.222,2.548,'btu')
        self.box('frame',-.203,1.243,2.82,3.052,2.54,2.707,'b')
        self.box('sill',-.2,1.24,2.852,2.966,2.846,3.139,'b')
        for z in (.609,1.94):self.box('cleat',.041,1.,2.924,2.978,z,z+.131,'b')
        self.box('dark',.812,.9,2.920,2.976,1.284,1.496,'b')
        self.box('dark',.848,.891,2.966,3.04,1.280,1.434,'b')
        self.box('stone5',-.161,1.197,2.814,3.371,.0,.147,'btu')
        self.box('stone1',-.176,1.218,2.813,3.397,.144,.246,'bu')
        self.box('sill',-2.3,-.85,2.842,2.957,.98,1.195,'b')
        self.box('sill',-2.327,-.813,2.961,3.319,.501,.619)
        for x in (-2.154,-.991):
            self.box('beam',x-.079,x+.079,3.078,3.253,0,.505,'tu')
        if self.t:
            self.box('upright',-2.203,-.961,3.109,3.193,.252,.327,'rl')
            for q in [.077,.863]:
                for z in [.646,1.988]:self.box('hinge',q,q+.05,2.974,2.995,z,z+.044,'b')
        self.status('shelter')
    def purlin(self,x,side):
        self.side=side
        r=.129;z=4.672-.54*abs(x)
        n=[6,8,10][self.t]
        def ring(y):return [(x+r*cos(tau*j/n),y,z+r*sin(tau*j/n)) for j in range(n)]
        a=ring(2.840);b=ring(SPEC['hi'][1])
        for j,p in enumerate(a):
            k=(j+1)%n
            self.face('beam',[p,a[k],b[k],b[j]],(p[0]+a[k][0]-2*x,0,p[2]+a[k][2]-2*z),[(0,j/n),(0,(j+1)/n),(1,(j+1)/n),(1,j/n)],('purlin',x,side))
        self.face('cut',b,(0,1,0),[(.5+.48*(q-x)/r,.5+.48*(h-z)/r) for q,y,h in b])
    def roof(self):
        # The fascia follows the old slope. Purlins project through the barge boards.
        for side in (0,2):
            for x in (-3.409,-2.097,-.823,0,.823,2.097,3.409):self.purlin(x,side)
        self.side=0
        for sign in (-1,1):
            x=sign*L;z=4.98-.54*L
            for side in (0,2):
                self.side=side
                self.face('fascia',[(0,3.697,4.793),(x,3.697,z-.193),(x,3.697,z+.041),(0,3.697,5.021)],(0,1,0))
                self.face('roof',[(x,3.50,z+.041),(x,3.697,z+.041),(x,3.697,z-.193),(x,3.50,z-.193)],(sign,0,0))
            self.side=0
            self.face('truss',[(0,-3.697,4.793),(x,-3.697,z-.193),(x,3.697,z-.193),(0,3.697,4.793)],(0,0,-1))
            self.face('fascia',[(x,-3.50,z-.193),(x,3.50,z-.193),(x,3.50,z+.041),(x,-3.50,z+.041)],(sign,0,0))
            self.face('fascia',[(0,-3.697,5.021),(x,-3.697,z+.041),(x,3.697,z+.041),(0,3.697,5.021)],(0,0,1))
        n=[4,7,10][self.t];r=[2,3,4][self.t]
        u=Random(3875).uniform
        prev=None
        for j in range(n+1):
            v=j/n
            y=(v-.5)*7.39
            row=[]
            for k in range(-r-1,r+2):
                a=abs(k)
                x=(-1 if k<0 else 1)*([3.991,3.839][r+1-a]+u(-.018,.017) if a>=r else 3.80*a/r)
                Z=5.262-.54*abs(x)+u(-.033,.035)
                if a==r+1:Z-=.176
                if a==r:Z-=.028
                if j==0 or j==n:Z-=.052
                row.append((x,y+u(-.019,.019),Z))
            if prev:
                for k in range(len(row)-1):
                    pts=[prev[k],prev[k+1],row[k+1],row[k]]
                    self.face('snow',pts,(0,0,1),[(.5+x*.122,.50+y*.13) for x,y,z in pts],'snow')
            if j in (0,n):
                for i,(a,b) in enumerate(zip(row,row[1:])):
                    pts=[(a[0],a[1],4.945-.54*abs(a[0])),(b[0],b[1],4.945-.54*abs(b[0])),b,a]
                    self.face('frost',pts,(0,-1 if not j else 1,0),[(.50+x*.122,t) for (x,y,z),t in zip(pts,[0,0,1,1])],'snow')
            prev=row
        self.status('roof')
    def flue(self):
        # Spun galvanized apron, folded edge and collar pitched to the right roof plane.
        n=[8,12,16][self.t]
        x=1.25;d=-.55
        prev=None
        for j,(r,h) in enumerate([(.428,4.31),(.414,4.711),(.427,4.743),(.181,4.771)]):
            row=[(x+r*cos(i*tau/n),d+r*sin(i*tau/n),h-.54*r*cos(i*tau/n)) for i in range(n)]
            if prev:
                for i,a in enumerate(prev):
                    k=(i+1)%n
                    self.face('steel' if j!=2 else 'dark',[a,prev[k],row[k],row[i]],(a[0]-x,a[1]-d,.9 if j==3 else .03))
            prev=row
        self.rod('dark',x,d,4.33,5.545,.152,.146,n)
        self.rod('dark',x,d,5.525,5.564,.171,.171,n)
        self.rod('dark',x,d,5.68,5.73,.246,.241,n)
        for j in range(3):
            a=j*tau/3;u=x+.112*cos(a);v=d+.112*sin(a)
            self.box('dark',u-.018,u+.018,v-.018,v+.018,5.55,5.693,'tu')
        if self.t:self.rod('steel',x,d,4.643,4.912,.193,.17,n)
        self.status('flue')
    def drift(self,side,x,X,inner,extent,h,seed,sole=.0):
        # Short convex shoulders descending into a broad apron, with the entire toe
        # below the snow line. No separate wall-mounted snow pieces.
        self.side=side
        u=Random(seed).uniform
        n=([6,9,13] if h>.3 else [3,4,6])[self.t]
        m=([3,4,6] if h>.3 else [2,3,4])[self.t]
        prev=None
        for j in range(n+1):
            a=j/n
            toe=max(0,sin(pi*a))**.65
            height=h*toe*(.96+.072*sin(7*a+seed)+u(-.036,.042))
            row=[]
            for k in range(m+1):
                b=k/m;xx=x+a*(X-x)+(u(-.042,.055)+b*.17*sin(seed+a*6))*toe
                dd=inner+b*extent*(.31+.69*toe)*u(.946,1.05)
                z=sole+height*(1-b**1.52)**2.17*(1+u(-.052,.051))
                if k==m or j==0 or j==n:z=sole-.013
                row.append((xx,dd,z))
            if prev:
                for k in range(m):
                    self.face('snow',[prev[k],row[k],row[k+1],prev[k+1]],(0,.18,1),[((j-1)/n,k/m),(a,k/m),(a,(k+1)/m),((j-1)/n,(k+1)/m)],seed)
            prev=row
        self.side=0
    def design(self):
        self.foundation();self.elevations();self.doorway();self.roof();self.flue()
        self.drift(1,-1.073,2.832,2.735,1.222,1.19,9)
        self.drift(2,-2.711,1.755,2.765,.902,.794,8)
        self.drift(0,-2.334,-1.571,2.999,.295,.136,61,.619)
        self.status('complete')
    def run(self,path):
        self.design()
        mesh=bpy.data.meshes.new('Alpine refuge')
        mesh.from_pydata(self.vertices,[],self.faces)
        mesh.update()
        ob=bpy.data.objects.new('Alpine refuge',mesh)
        bpy.context.collection.objects.link(ob)
        ob.select_set(True);bpy.context.view_layer.objects.active=ob
        uv=mesh.uv_layers.new(name='Alpine finishes')
        uv.data.foreach_set('uv',[a for p in self.coords for a in p])
        image=bpy.data.images.load(str(path));image.pack()
        roles=sorted(set(self.roles))
        for role in roles:
            mat=bpy.data.materials.new('refuge • '+role);mat.use_nodes=True
            tex=mat.node_tree.nodes.new('ShaderNodeTexImage')
            tex.location=(-590,270);tex.image=image
            bs=mat.node_tree.nodes['Principled BSDF']
            bs.inputs['Roughness'].default_value={'Metal':.55,'Glass':.23,'Ice':.31}.get(role,.84)
            bs.inputs['Specular IOR Level'].default_value={'Metal':.29,'Glass':.10,'Ice':.46}.get(role,.17)
            if role=='Metal':bs.inputs['Metallic'].default_value=.38
            mat.node_tree.links.new(tex.outputs['Color'],bs.inputs['Base Color'])
            mesh.materials.append(mat)
        for poly,role,smooth in zip(mesh.polygons,self.roles,self.smooth):
            poly.material_index=roles.index(role);poly.use_smooth=smooth
        assert not mesh.validate()
        for j in range(3):
            lo=min(v.co[j] for v in mesh.vertices);hi=max(v.co[j] for v in mesh.vertices)
            print('bounds',j,lo,hi)
            assert abs(lo-SPEC['lo'][j])<.0001 and abs(hi-SPEC['hi'][j])<.0001
        base=['031','031-medium','031-high'][self.t]
        cap=[1362,2043,2724][self.t]
        ob['lpm_budget']=cap
        bpy.context.view_layer.update()
        stats=kit.stats(ob)
        print('STATS',stats,flush=True)
        assert stats['tris']==self.count()<=cap
        bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(base+'.blend')),compress=True)
        bpy.ops.export_scene.gltf(filepath=str(OUT/(base+'.glb')),export_format='GLB',export_image_format='AUTO',export_animations=False,export_yup=True)

if __name__=='__main__':
    TMP.mkdir(exist_ok=True)
    chart=TMP/'refuge031.jpg'
    patina.write(chart)
    for arg in sys.argv[sys.argv.index('--')+1:]:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.context.preferences.filepaths.save_version=0
        bpy.context.preferences.filepaths.temporary_directory=str(TMP)
        Hut(['low','medium','high'].index(arg)).run(chart)

