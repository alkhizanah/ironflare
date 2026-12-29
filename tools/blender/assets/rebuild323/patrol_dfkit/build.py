"""Piste rescue hut 025. Run Blender from the project root with -- low medium high."""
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
OUT=ROOT/'dfkit';TMP=Path.home()/'ssd/tmp/patrol_dfkit'
SPEC=json.loads((ROOT/'spec.json').read_text())['025']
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
        if tex is None:tex=[(0,0),(1,0),(1,1),(0,1)]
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
        self.roles.append('Glass' if k=='glass' else 'Metal' if k in ('steel','silver','dark','hinge') else 'Ice' if k=='ice' else 'Painted pine')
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
    def wall(self):
        side=self.side
        # Continuous 17 cm boards. All exposed overlaps have an actual lower lip.
        for j in range(18):
            z=.17+j*.174;Z=z+.174
            spans=[(-1.91,1.91)]
            if side==0:
                spans=[(-1.91,.442),(1.618,1.91)]
                if z>=1.55 and z<2.9:spans=[(-1.91,-1.447),(-.213,.442),(1.618,1.91)]
            if side in (1,3) and z>=1.21 and z<2.77:spans=[(-1.91,-.739),(.739,1.91)]
            for x,X in spans:
                u=(x+1.91)/3.82;U=(X+1.91)/3.82
                if (j+side)%3==0:u,U=1-u,1-U
                k=(j*7+side*5)%18
                B=1.970+.0025*sin(j*7+side)
                high=1.935
                if self.t==2 or self.t==1 and side in (0,2):
                    self.face(k,[(x,B-.006,z),(X,B-.006,z),(X,B,z+.011),(x,B,z+.011)],(0,1,-.5),[(u,0),(U,0),(U,.07),(u,.07)])
                    self.face(k,[(x,B,z+.011),(X,B,z+.011),(X,high,Z),(x,high,Z)],(0,1,0),[(u,.07),(U,.07),(U,1),(u,1)])
                    B-=.006
                else:
                    self.face(k,[(x,B,z),(X,B,z),(X,high,Z),(x,high,Z)],(0,1,0),[(u,0),(U,0),(U,1),(u,1)])
                self.face('shadow',[(x,1.933,z),(X,1.933,z),(X,B,z),(x,B,z)],(0,0,-1))
    def structure(self):
        # Buried slope skirt and the low visible sill timbers at the original grade.
        self.box('base',-2.36,2.10,-2.10,2.36,SPEC['lo'][2],-.010,hide='u')
        self.box('base',-1.995,1.995,-1.995,1.995,-.025,.177,hide='u')
        self.box('shadow',-1.74,1.74,-1.74,1.74,.145,3.30,hide='tu')
        for s in range(4):
            self.side=s
            self.wall()
            self.box('post' if s%2 else 'upright',-2.007,-1.807,1.807,2.007,.153,3.294,hide='ut',offset=.086*s)
            if self.t:
                self.box('post',-1.829,-1.786,1.924,1.985,.174,3.285,hide='ublt',offset=.042*s)
                self.box('upright',1.784,1.829,1.924,1.985,.174,3.285,hide='ubrt',offset=.025*s)
        self.side=0
        self.status('shell')
    def snowbank(self,x,X,d,D,z,h,seed,base=False):
        # Half-buried rolled edge at the sill or a short wind drift at grade.
        u=Random(521+seed).uniform
        n=([4,6,9] if base else [4,7,11])[self.t]
        prev=None
        for j in range(n+1):
            t=j/n
            f=(max(0,sin(t*pi))**1.35 if base else .66+.34*max(0,sin(t*pi))**.24)
            q=x+t*(X-x)
            height=h*f*u(.74,1.18)
            front=d+(D-d)*(.14+.86*f)*u(.87,1.03)
            if seed in (32,33):
                front=d+(front-d)*(.73+.24*cos(5*t+seed))
                height*=.86+.34*cos(17*t+seed)
            row=[(q,d,z+height),(q,d+.59*(front-d),z+height*u(.55,.91)),(q,front,z-.003)]
            if self.t==2:row.insert(2,(q,d+.87*(front-d),z+height*.41))
            if j in (0,n) and not base:
                end=row+[(q,d,z-.003)]
                self.face('snow',end,(-1 if j==0 else 1,0,0),
                          [((b-d)/(D-d),(c-z+.004)/(h*1.3)) for a,b,c in end])
            if prev:
                for k in range(len(row)-1):
                    self.face('snow',[prev[k],row[k],row[k+1],prev[k+1]],(0,.4,1),
                       [((j-1)/n,k/3),(t,k/3),(t,(k+1)/3),((j-1)/n,(k+1)/3)],('bank',seed))
            prev=row
    def window(self,side):
        self.side=side
        front=side==0
        x,X,z,Z=(-1.45,-.21,1.58,2.88) if front else (-.75,.75,1.34,2.78)
        c=(x+X)/2
        # The blind is composed of five separate galvanized leaves.
        self.face('glass',[(x,1.93,z),(X,1.93,z),(X,1.93,Z),(x,1.93,Z)],(0,1,0))
        for j,q in enumerate((x,X)):
            self.box('frame',q-.052,q+.052,1.902,2.045,z-.034,Z+.027,hide='utb',offset=.115*j)
            if self.t or front:
                a=q+(.045 if not j else -.074)
                self.box('lice',a,a+.029,1.935,2.021,z,Z,hide='utb',offset=.085*j)
        self.box('frame',x-.12,X+.12,1.912,2.089,Z-.045,Z+.070,hide='b')
        self.box('sill',x-.14,X+.14,1.90,2.152,z-.132,z+.011,hide='b')
        if self.t==2:
            self.box('lice',x+.017,X-.017,1.931,1.969,Z-.083,Z-.037,hide='tbrl')
            self.box('strip',x+.017,X-.017,1.931,1.969,z,z+.036,hide='ubrl')
            for q in [x+.090,X-.090]:
                self.box('strip',q-.034,q+.034,1.928,1.951,z+.012,Z-.054,hide='tbu')
                self.box('lice',q-.014,q+.014,1.947,1.964,z+.012,Z-.054,hide='tbu')
        self.box('strip',c-.034,c+.034,1.909,1.983,z,Z,hide='utb')
        if front:
            for j in range(5):
                bottom=2.113+.143*j
                self.box('louver',x+.033,X-.033,1.975,2.043,bottom,bottom+.122,hide='lrb',offset=.051*j)
        else:
            self.box('strip',x+.037,X-.037,1.918,1.989,2.02,2.093,hide='lrb')
        if self.t:
            self.box('dark',x-.115,X+.115,1.985,2.092,Z+.065,Z+.085,hide='ub')
            self.box('step',x-.13,X+.13,2.020,2.159,z-.117,z-.084,hide='tb')
        self.snowbank(x-.107,X+.107,1.979,2.185,z+.011,.104,17+side)
    def entrance(self):
        self.side=0
        # Green return boards project beyond a red jamb. Door boards and
        # transom stand farther back, inside the opening.
        self.box('shadow',.390,1.670,1.754,1.807,.144,3.281,hide='btu')
        for j,q in enumerate((.419,1.628)):
            self.box('upright',q-.035,q+.035,1.786,1.995,.166,3.293,hide='btu',offset=.22*j)
        for j in range(5):
            x=.451+j*.232
            self.box('leaf'+str(j%3),x,x+.228,1.782,1.865,2.63,3.303,hide='btulr',offset=j*.045)
        for j in range(5):
            x=.575+j*.182
            self.box('leaf'+str((j+2)%3),x,x+.175,1.799,1.853,.178,2.571,hide='btu',offset=j*.041)
        for j,x in enumerate((.455,1.478)):
            self.box('red',x,x+.122,1.805,1.949,.174,2.56,hide='tbu',offset=j*.18)
        self.box('verm',.411,1.647,1.808,1.968,2.536,2.695,hide='b')
        for j,z in enumerate((.547,1.923)):
            self.box('cleat',.618,1.443,1.844,1.894,z,z+.122,hide='b',offset=.13*j)
        self.box('steel',1.331,1.410,1.845,1.903,1.188,1.479,hide='b')
        self.box('silver',1.350,1.393,1.880,1.989,1.346,1.390,hide='b')
        self.box('silver',1.189,1.395,1.963,2.007,1.343,1.387,hide='r')
        self.box('base',.419,1.643,1.863,2.430,-.005,.141,hide='tbu')
        for j in range(3):
            d=1.87452+.192*j
            self.box('step',.398,1.663,d,d+.190,.131,.192,hide='u',offset=.13*j)
        for j,x in enumerate((.397,1.48)):
            self.snowbank(x,x+.187,1.978,2.428,.192,.040,32+j,True)
        if self.t:
            for x in (.459,1.572):
                self.box('verm',x,x+.022,1.942,1.966,.194,2.533,hide='tub')
            self.box('red',.406,1.651,1.932,1.982,2.649,2.692,hide='b')
            self.box('dark',1.354,1.386,1.896,1.916,1.239,1.282,hide='b')
        if self.t==2:
            for j in range(2):
                for x in [.632,1.388]:
                    z=.587+j*1.376
                    self.box('hinge',x,x+.038,1.883,1.904,z,z+.033,hide='b')
                for x in [.677,1.364]:
                    self.box('hinge',x,x+.023,2.329-j*.373,2.356-j*.373,.185,.197,hide='u')
                z=.556+1.382*j
                self.box('hinge',.577,.705,1.883,1.906,z,z+.089,hide='b')
                self.box('dark',.576,.602,1.894,1.932,z-.025,z+.117,hide='b')
        self.status('entry')
    def crown(self):
        self.side=0
        self.box('fascia',-2.357,2.357,-2.357,2.357,3.283,3.425,hide='t')
        self.box('dark',-L,L,-L,L,3.424,3.465)
        self.box('shadow',-2.334,2.334,-2.334,2.334,3.465,3.488,hide='tu')
        for s in range(4):
            self.side=s
            count=7 if s%2==0 else 6
            for j in range(count):
                x=(-2.15+4.30*j/(count-1)) if count==7 else (-1.96+3.92*j/(count-1))
                self.box('beam',x-.070,x+.070,1.945,2.354,3.15,3.285,hide='bt',ends='cut',grain=1,offset=.046*j)
            if self.t:
                self.box('frame',-2.363,2.363,2.321,2.366,3.276,3.312,hide='b')
                self.box('steel',-2.373,2.373,2.345,2.378,3.441,3.457,hide='b')
        self.side=0
        self.status('rafters')
        n=[7,8,12][self.t]
        corners=[(-1.,1.),(1.,1.),(1.,-1.),(-1.,-1.)]
        u=Random(6290).uniform
        rings=[]
        # A sharp drip break, a wind-carved lip, then the shallow snow field.
        levels=[(2.310,3.473,.005),(2.302,3.574,.039),(2.178,3.670,.024)]
        if self.t:levels.insert(2,(2.255,3.628,.021))
        if self.t==2:levels.append((1.707,3.703,.022))
        for m,(scale,z,amp) in enumerate(levels):
            row=[]
            for j,(x,y) in enumerate(corners):
                X,Y=corners[(j+1)%4]
                for l in range(n):
                    t=l/n
                    a=x+(X-x)*t;b=y+(Y-y)*t
                    r=scale+u(-.026,.026)-(.049 if l==0 else 0)
                    row.append((a*r,b*r,z+amp*(.57*sin(l*17+j)+u(-.54,.54))-(.005 if m==0 else .022)*b))
            rings.append(row)
        for m,(prev,row) in enumerate(zip(rings,rings[1:])):
            for j in range(n*4):
                k=(j+1)%(4*n)
                a=(j%n)/n;b=a+1/n
                self.face('frost',[prev[j],prev[k],row[k],row[j]],(*prev[j][:2],1),
                          [(a,m/(len(rings)-1)),(b,m/(len(rings)-1)),(b,(m+1)/(len(rings)-1)),(a,(m+1)/(len(rings)-1))],'eaves')
        row=rings[-1]
        for j in range(n*4):
            k=(j+1)%(4*n)
            pts=[row[j],row[k],(.013,.097,3.742)]
            self.face('snow',pts,(0,0,1),[(.50+.20*a,.50+.20*b) for a,b,z in pts],'eaves')
        self.status('snow')
    def rod(self,k,x,d,z,Z,r,R,n):
        p=[(x+cos(i*tau/n)*r,d+sin(i*tau/n)*r,z) for i in range(n)]
        q=[(x+cos(i*tau/n)*R,d+sin(i*tau/n)*R,Z) for i in range(n)]
        for j in range(n):
            a=(j+1)%n
            pts=[p[j],q[j],q[a]] if not r else [p[j],q[j],q[a],p[a]]
            self.face(k,pts,(cos((j+.5)*tau/n),sin((j+.5)*tau/n),0),
                      [(j/n,0),(j/n,1),((j+1)/n,1),((j+1)/n,0)][:len(pts)],('mast',x,d,z))
        if r:self.face(k,q,(0,0,1),[(.50+.42*cos(i*tau/n),.5+.42*sin(i*tau/n)) for i in range(n)])
    def details(self):
        self.side=0
        for j,(x,h) in enumerate([(-1.96,.18),(-1.812,.29),(-1.669,.19),(-1.337,.14),(-1.218,.245),
                                    (-1.071,.174),(-.872,.19),(-.691,.268),(-.467,.165)]):
            self.rod('ice',x,2.346,3.29-h,3.296,0,.016+.004*(j%3),[3,4,6][self.t])
        self.rod('steel',1.35,-1.55,3.54,SPEC['hi'][2],.035,.030,[6,8,10][self.t])
        self.box('dark',1.215,1.351,-1.58,-1.52,4.85,4.90,hide='lr')
        self.box('silver',1.19,1.25,-1.60,-1.50,4.74,4.98)
        if self.t:
            self.rod('dark',1.35,-1.55,3.629,3.88,.089,.065,8)
            self.rod('steel',1.35,-1.55,3.838,3.942,.061,.051,8)
            for z in [4.828,4.902]:
                self.rod('dark',1.35,-1.55,z,z+.021,.054,.054,7)
        self.snowbank(-1.727,-.031,1.905,2.284,.001,.289,55,True)
        self.side=1
        self.snowbank(-1.479,1.047,1.926,2.293,.001,.332,53,True)
        self.side=0
        self.status('complete')
    def run(self,path):
        self.structure()
        for side in [0,1,3]:self.window(side)
        self.status('windows')
        self.entrance()
        self.crown()
        self.details()
        mesh=bpy.data.meshes.new('Weathered patrol hut')
        mesh.from_pydata(self.vertices,[],self.faces)
        mesh.update()
        ob=bpy.data.objects.new('Piste patrol',mesh)
        bpy.context.collection.objects.link(ob)
        ob.select_set(True);bpy.context.view_layer.objects.active=ob
        uv=mesh.uv_layers.new(name='Alpine finishes')
        uv.data.foreach_set('uv',[a for p in self.coords for a in p])
        image=bpy.data.images.load(str(path));image.pack()
        roles=sorted(set(self.roles))
        for role in roles:
            mat=bpy.data.materials.new('Patrol • '+role);mat.use_nodes=True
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
        base=['025','025-medium','025-high'][self.t]
        cap=[1439,2158,2878][self.t]
        ob['lpm_budget']=cap
        bpy.context.view_layer.update()
        stats=kit.stats(ob)
        print('STATS',stats,flush=True)
        assert stats['tris']==self.count()<=cap
        bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(base+'.blend')),compress=True)
        bpy.ops.export_scene.gltf(filepath=str(OUT/(base+'.glb')),export_format='GLB',export_image_format='AUTO',export_animations=False,export_yup=True)

if __name__=='__main__':
    TMP.mkdir(exist_ok=True)
    chart=TMP/'patrol025.jpg'
    try:
        patina.write(chart)
        for arg in sys.argv[sys.argv.index('--')+1:]:
            bpy.ops.wm.read_factory_settings(use_empty=True)
            bpy.context.preferences.filepaths.save_version=0
            bpy.context.preferences.filepaths.temporary_directory=str(TMP)
            Hut(['low','medium','high'].index(arg)).run(chart)
    finally:chart.unlink(missing_ok=True)
