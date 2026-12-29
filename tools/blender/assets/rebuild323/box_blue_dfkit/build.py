"""DFKit freight containers 047–049. Run from the repository root, e.g.
blender -b -t 1 --factory-startup -P tools/blender/assets/rebuild323/box_blue_dfkit/build.py -- 047 048 049
Pass --low after the numbers for a single tier.
"""
import json
import runpy
import sys
from pathlib import Path
from math import cos, sin, pi, tau
import bpy
from mathutils import Vector as V
sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[2] / 'kit')]
import dfkit as kit
import enamel

ROOT = Path.home()/'ssd/ironflare/rebuild323'
OUT = ROOT/'dfkit'
SPEC = json.loads((ROOT/'spec.json').read_text())
CAP = [902, 1353, 1804]
CORNERS = ((-1,-1),(1,-1),(1,1),(-1,1))
UV = [(0,0),(1,0),(1,1),(0,1)]
X,Y,Z = (V(v) for v in ((1,0,0),(0,1,0),(0,0,1)))

class Container:
    def __init__(self, num, tier):
        self.num, self.t, self.side = num, tier, 0
        self.vertices, self.faces, self.maps, self.roles, self.groups = [],[],[],[],[]
        self.points = {}

    # In each elevation the second coordinate increases towards the viewer.
    def transform(self,p):
        x,d,z=p
        return V(((x,-d,z),(d,x,z),(-x,d,z),(-d,-x,z))[self.side])

    def face(self,paint,points,normal,uv=None,group=None):
        pts=[self.transform(p) for p in points]
        if uv is None:uv=UV[:len(pts)]
        assert len(pts)==len(uv)
        if (pts[1]-pts[0]).cross(pts[2]-pts[0]).dot(self.transform(normal))<0:
            pts.reverse()
            uv=uv[::-1]
        idx=[]
        for p in pts:
            key=(group,tuple(round(v,6) for v in p))
            if key not in self.points:
                self.points[key]=len(self.vertices)
                self.vertices.append(tuple(p))
            idx.append(self.points[key])
        self.faces.append(idx)
        self.maps.extend(enamel.uv(paint,*p) for p in uv)
        self.roles.append('Oxidized zinc' if paint in enamel.ZINC else 'Enamel')
        self.groups.append(group)

    def box(self,k,x,X,d,D,z,Z,hide='',front=None,grain=None,top=None):
        """Obtain real box surfaces from DFKit. Keep only the exposed lands."""
        size=(X-x,D-d,Z-z)
        low=(x,d,z)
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
            self.face(front if front and tag=='f' else top if top and tag=='t' else k,pts,normal,tex)
        bpy.data.objects.remove(ob,do_unlink=True)

    def count(self):
        return sum(len(p)-2 for p in self.faces)

    def walls(self):
        for side,k,n,w,d in ((0,'front',13,2.871,1.196),(2,'rear',13,2.871,1.196),(3,'fixed',5,1.071,3.005)):
            self.side=side
            # One continuous trapezoidal sheet. The flats have no artificial
            # alternating lighting. Welds sit under the rails at each end.
            pts=[(0,d)]
            depth=.073 if side!=3 else .058
            for i in range(n):
                for t,h in ((.178,0),(.322,1),(.678,1),(.822,0)):
                    pts.append(((i+t)/n,d-depth*h))
            pts.append((1,d))
            for (u,a),(v,b) in zip(pts,pts[1:]):
                x=(2*u-1)*w
                xx=(2*v-1)*w
                self.face(k,[(x,a,.144),(xx,b,.144),(xx,b,2.465),(x,a,2.465)],(0,1,0),[(u,0),(v,0),(v,1),(u,1)])
            if side in (0,2) and self.t:
                for s in (-1,1):
                    x=s*2.573
                    self.box('void',x-.128,x+.128,1.138,1.207,2.048,2.225,'b',front='vent',grain=0)
                    if self.t==2:
                        for j in range(3):
                            z=2.072+j*.05
                            self.face('rail',[(x-.117,1.229,z),(x+.117,1.229,z),(x+.117,1.204,z+.029),(x-.117,1.204,z+.029)],(0,1,1))
        # The short identification plate bridges the folds at the blind end.
        self.box('void',-.985,-.755,2.954,3.021,.743,1.015,'b',front='plate',grain=0)
        self.side=0
        self.face('void',[(-2.934,-1.121,.078),(2.934,-1.121,.078),(2.934,1.121,.078),(-2.934,1.121,.078)],(0,0,-1))

    def roof(self):
        pts=[(0,2.518)]
        for j in range(7):
            for v,z in ((.16,2.518),(.227,2.563),(.773,2.563),(.84,2.518)):
                pts.append(((j+v)/7,z))
        pts.append((1,2.518))
        for (u,z),(v,h) in zip(pts,pts[1:]):
            x=(2*u-1)*2.934
            xx=(2*v-1)*2.934
            self.face('roof',[(x,-1.123,z),(xx,-1.123,h),(xx,1.123,h),(x,1.123,z)],(0,0,1),[(u,0),(v,0),(v,1),(u,1)])

    def bore(self,c,a,b,n,top):
        """Recessed elongated twistlock socket with solid dark inner walls."""
        c=V(c)
        def pt(u,v,depth=0):
            return c+a*u+b*v-n*depth
        r,s=(.777,.709) if top else (.437,.668)
        outline=[(-1,-1),(1,-1),(1,1),(-1,1)]
        ring=[(-r,0),(-.57*r,-s),(.57*r,-s),(r,0),(.57*r,s),(-.57*r,s)]
        def flange(q):
            self.face('socket' if top else 'slot',[pt(*p) for p in q],n,[(.5+u*.5,.5+v*.5) for u,v in q])
        for i,j in enumerate([1,2,4,5]):
            k=(i+1)%4
            flange([outline[i],outline[k],ring[(j+1)%6],ring[j]])
            if i in (1,3):flange([outline[k],ring[(j+2)%6],ring[(j+1)%6]])
        outer=[pt(*p) for p in ring]
        inner=[pt(u*.92,v*.94,.036) for u,v in ring]
        for j,p in enumerate(outer):
            self.face('inner',[outer[j-1],p,inner[j],inner[j-1]],c-p)
        self.face('void',inner,n,[(.5+u*.5,.5+v*.5) for u,v in ring])

    def frame(self):
        B=self.box
        for side in range(4):
            self.side=side
            broad=side in (0,2)
            w,d=(2.866,1.217) if broad else (1.067,3.004 if side==1 else 3.016)
            B('rail',-w,w,d-.124,d,.008,.173,'blr',front='sill' if broad else 'endrail')
            B('rail',-w,w,d-.124,d,2.438,2.569,'blr',front='head' if broad else 'endrail',top='toprail')
            if self.t and broad:
                for cx in (-1.36,1.36):
                    # Box-section shoes surrounding the fork clearances.
                    B('inner',cx-.194,cx+.194,d-.006,1.231,.025,.148,'b',front='pocket',grain=0)
        self.side=0
        for sx,sy in CORNERS:
            x=sx*2.935
            d=sy*1.132
            B('post',x-.087,x+.087,d-.091,d+.091,.124,2.466,'tu')
            for top,z in ((False,0),(True,2.45)):
                # Outboard faces are flush with the four lifting corners.
                hide=('r' if sx>0 else 'l')+('f' if sy>0 else 'b')+'tu'
                B('casting',x-.1,x+.1,d-.1,d+.1,z,z+.14,hide)
                for c,a,n,drill in [((x,d+sy*.1,z+.07),X*.1,Y*sy,self.t==2),
                                    ((x+sx*.1,d,z+.07),Y*.1,X*sx,self.t>=1)]:
                    if drill:
                        self.bore(c,a,Z*.07,n,False)
                    else:
                        self.face('slot',[V(c)+a*u+Z*(v*.07) for u,v in CORNERS],n)
                if top:self.bore((x,d,2.59),X*.1,Y*.1,Z,True)
                else:self.face('casting',[(x+u*.1,d+v*.1,0) for u,v in CORNERS],(0,0,-1))

    def shaft(self,k,x,d,z,Z,r,n):
        def sample(j,h):
            a=tau*(j+.5)/n
            return x+cos(a)*r,d+sin(a)*r,h
        for j in range(n):
            a=tau*(j+1)/n
            self.face(k,[sample(j,z),sample(j+1,z),sample(j+1,Z),sample(j,Z)],
                      (cos(a),sin(a),0),[(0,j/n),(0,(j+1)/n),(1,(j+1)/n),(1,j/n)],(k,x,d,z))

    def doors(self):
        self.side=1
        B=self.box
        B('seal',-1.09,1.09,2.878,2.928,.149,2.455,'blrtu',grain=0)
        for s in (-1,1):
            x,X=sorted([s*.042,s*1.027])
            B('lip',x,X,2.926,2.953,.198,2.397,'b',front='left' if s<0 else 'right',grain=0)
            for z in (.593,1.73):
                B('bar',x+.04,X-.04,2.948,2.976,z,z+.091,'blr' if not self.t else 'b')
            B('post',s*.049-.016,s*.049+.016,2.938,2.98,.198,2.396,'btu')
            for z in (.442,1.307,2.17):
                a,b=sorted([s*.971,s*1.163])
                B('casting',a,b,2.942,3.038,z-.066,z+.066,('bu'+('l' if s<0 else 'r')) if not self.t else 'b',front='hinge',grain=0)
                if self.t:
                    self.shaft('pin',s*1.103,3.031,z-.082,z+.082,.026,6)
        B('seal',-.023,.023,2.926,2.954,.177,2.431,'btu')
        B('inner',-.967,-.758,2.95,2.975,.728,.966,'b',front='plate',grain=0)
        for i,x in enumerate((-.73,-.242,.242,.73)):
            self.shaft('shaft',x,3.014,.085,2.511,.032,(6,8,10)[self.t])
            for z in (.088,2.505):
                B('iron',x-.069,x+.069,3.001,3.058,z-.04,z+.04,'btu' if self.t<2 else 'b',front='cam',grain=0)
            for z in (.294,2.305):
                B('iron',x-.086,x+.086,2.947,3.056,z-.073,z+.073,'btu' if self.t<2 else 'b',front='guide',grain=0)
            a,b=sorted([x+.028,x-.265] if i<2 else [x-.028,x+.265])
            h=1.09
            B('iron',a,b,3.021,3.059,h-.026,h+.026,('bl' if i>1 else 'br'),front='handle',grain=0)
            B('iron',x-.06,x+.06,2.987,3.06,h-.069,h+.069,'btu' if not self.t else 'b',front='palm',grain=0)
            sign=-1 if i<2 else 1
            y=x+sign*.177
            if not self.t:
                self.face('catch',[(y-.035,3.0597,h-.086),(y+.035,3.0597,h-.086),
                                   (y+.035,3.0597,h+.086),(y-.035,3.0597,h+.086)],(0,1,0))
            if self.t:
                B('iron',y-.031,y+.031,2.948,3.06,h-.079,h+.079,'b',front='catch',grain=0)
            if self.t==2:
                for z in (.291,2.3):
                    self.shaft('pin',x,3.012,z-.08,z+.08,.046,8)

    def build(self,image):
        for make in (self.walls,self.roof,self.frame,self.doors):
            make()
            print(make.__name__,self.count(),flush=True)
        key=self.num+('','-medium','-high')[self.t]
        if '--measure' in sys.argv:return
        mesh=bpy.data.meshes.new('Freight unit '+self.num)
        mesh.from_pydata(self.vertices,[],self.faces)
        mesh.update()
        ob=bpy.data.objects.new('Twenty foot cargo container',mesh)
        bpy.context.collection.objects.link(ob)
        ob.select_set(True)
        bpy.context.view_layer.objects.active=ob
        mesh.uv_layers.new(name='Shipyard finishes').data.foreach_set('uv',[v for pair in self.maps for v in pair])
        tex=bpy.data.images.load(str(image))
        tex.pack()
        roles=sorted(set(self.roles))
        for role in roles:
            m=bpy.data.materials.new('Freight '+self.num+' | '+role)
            m.use_nodes=True
            metal=role=='Oxidized zinc'
            bs=m.node_tree.nodes.get('Principled BSDF')
            bs.inputs['Roughness'].default_value=.68 if metal else .78
            bs.inputs['Metallic'].default_value=.31 if metal else .08
            bs.inputs['Specular IOR Level'].default_value=.21 if metal else .16
            node=m.node_tree.nodes.new('ShaderNodeTexImage')
            node.image=tex
            node.location=(-480,270)
            m.node_tree.links.new(node.outputs[0],bs.inputs['Base Color'])
            mesh.materials.append(m)
        for f,role,g in zip(mesh.polygons,self.roles,self.groups):
            f.material_index=roles.index(role)
            f.use_smooth=g is not None
        assert not mesh.validate()
        stats=kit.stats(ob)
        print(key,stats)
        assert stats['tris']==self.count()<=CAP[self.t]
        for j in range(3):
            assert abs(min(p[j] for p in self.vertices)-SPEC[self.num]['lo'][j])<.0001
            assert abs(max(p[j] for p in self.vertices)-SPEC[self.num]['hi'][j])<.0001
        bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(key+'.blend')),compress=True)
        bpy.ops.export_scene.gltf(filepath=str(OUT/(key+'.glb')),export_format='GLB',export_image_format='AUTO',
                                  export_animations=False,export_yup=True)

def build(num):
    name=SPEC[num]['asset'].split('/')[-1]+'_dfkit'
    tmp=Path.home()/'ssd/tmp'/name
    tmp.mkdir(exist_ok=True)
    p=tmp/(num+'.jpg')
    if '--measure' not in sys.argv:
        enamel.write(p,runpy.run_path(str(HERE.parent/name/'finish.py')))
    for t in range(1 if '--low' in sys.argv else 3):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.context.preferences.filepaths.save_version=0
        bpy.context.preferences.filepaths.temporary_directory=str(tmp)
        Container(num,t).build(p)

if __name__=='__main__':
    for num in sys.argv[sys.argv.index('--')+1:]:
        if num in ('047','048','049'):build(num)
