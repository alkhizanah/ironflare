"""Alpine hearth 016. From project root run Blender with -- low medium high."""
import sys,json,struct
from pathlib import Path
from random import Random
from math import pi,sin,cos,radians
from mathutils import Vector as V
import bpy
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent),str(HERE.parents[2]/'kit')]
import dfkit as kit
import bake
from hearth_flame import flame

ROOT=Path.home()/'ssd/ironflare/rebuild323'
OUT=ROOT/'dfkit'
TMP=Path.home()/'ssd/tmp/firepit_dfkit'
SPEC=json.loads((ROOT/'spec.json').read_text())['016']
Z=V((0,0,1))

def ray(a):return V((cos(a),sin(a),0))
def rounded(t,f):return abs(t)**f*(1 if t>=0 else -1)

# Mid-bearings, outer tangent lengths and section heights follow the individual
# stones around the reference, starting on the veined front-left slab.
RIM=[
 (-114,.828,.253,.129,.227,-.044),(-82,.837,.238,.115,.159,.022),
 (-54,.827,.206,.125,.210,-.029),(-24,.851,.238,.117,.192,.042),
 (7,.820,.223,.134,.168,-.021),(36,.835,.227,.115,.246,-.083),
 (66,.827,.229,.125,.181,.016),(96,.846,.228,.112,.164,-.024),
 (126,.814,.214,.137,.206,.027),(155,.838,.221,.122,.181,-.014),
 (184,.832,.209,.118,.170,.022),(214,.828,.242,.129,.189,.012)]
# Stacked in bearing order from the high split front billet down to the
# partially buried back one. Crossings offset the end grain from the flame.
LOGS=[(-125,.451,.124,.068,.502,.076),(-26,.480,.107,.081,.377,.072),
      (72,.467,.115,.021,.334,.064),(157,.462,.102,.035,.261,.064)]

class Hearth:
    def __init__(self,t):
        self.t=t
        self.verts=[];self.faces=[];self.tex=[];self.uv={}
        self.rng=Random(13728)
    def vertex(self,v,kind,u,t):
        self.verts.append(v)
        self.tex.append(bake.uv(kind,u,t))
        return len(self.verts)-1
    def face(self,inds,coords=None):
        self.faces.append(tuple(inds))
        mapping=coords if coords else [self.tex[i] for i in inds]
        self.uv[tuple(sorted(inds))]=dict(zip(inds,mapping))
    def span(self,a,b):
        n=len(a)
        for j in range(n):
            k=(j+1)%n
            self.face([a[j],a[k],b[k],b[j]])
    def rock(self,i,info):
        theta,r,xr,yr,height,tilt=info
        # Thicker on the inside, preserving the surveyed outer shoulder.
        height*=1.31 if i in (1,4,7,10) else 1.24
        r-=yr*.232
        yr*=1.232
        xr*=1.022
        d=ray(radians(theta));e=Z.cross(d)
        u=Random(432+i*137).uniform
        n=[8,10,12][self.t]
        profiles=[[(0,.89),(.58,1),(.892,.764)],
                  [(0,.82),(.26,.983),(.69,.950),(.902,.764)],
                  [(0,.81),(.26,.983),(.61,.970),(.796,.865),(.936,.651)]][self.t]
        if i==5:profiles=[(z,w*(1-.52*z)) for z,w in profiles]
        prev=None
        shape=u(.47,.75);phase=u(.32,.63)
        lean=u(-.120,.115)
        for k,(h,size) in enumerate(profiles):
            row=[]
            for j in range(n):
                a=(j+phase)*2*pi/n+u(-.079,.079)
                width=size*(1+.053*cos(3*a+i)+u(-.060,.057))
                ax=rounded(cos(a),shape)*width
                ay=rounded(sin(a),shape+.07)*width
                z=0 if k==0 else max(.008,height*(h+u(-.060,.053))+tilt*ax*h+.018*ay)
                p=d*(r+yr*(ay+lean*h))+e*(xr*(ax*(1+.121*ay)+.107*h*sin(i+1)))+Z*z
                # Continuous stone UVs turn down at the shoulder, where the
                # granite becomes damp and the vein continues onto the face.
                u0=.5+.474*cos(a)*(1-.575*h)
                v0=.5+.474*sin(a)*(1-.575*h)
                row.append(self.vertex(p,i,u0,v0))
            if prev:self.span(prev,row)
            prev=row
        summit=d*(r+.018*cos(i))+e*(.034*sin(i+1))+Z*height
        apex=self.vertex(summit,i,.50,.50)
        for j in range(n):self.face([row[j],row[(j+1)%n],apex])
    def tuff(self,p,rx,ry,height,n,kind,turn,seed):
        u=Random(seed).uniform
        d=ray(turn);e=Z.cross(d)
        a=[];b=[]
        for j in range(n):
            th=(j+u(-.15,.15))*2*pi/n
            x=cos(th);y=sin(th)
            offset=(d*(x*rx)+e*(y*ry))*u(.88,1.072)
            a.append(self.vertex(p+offset,kind,.50+.46*x,.50+.46*y))
            b.append(self.vertex(p+offset*u(.52,.88)+Z*(height*u(.53,.82)),kind,.5+.27*x,.5+.27*y))
        self.span(a,b)
        q=self.vertex(p+d*(rx*u(-.34,.34))+Z*height,kind,.51,.49)
        for j in range(n):self.face([b[j],b[(j+1)%n],q])
    def coals(self):
        u=self.rng.uniform
        for j in range(11):
            a=2*pi*j/11+.12+u(-.11,.11)
            d=u(.358,.561)
            self.tuff(ray(a)*d+Z*.009,u(.096,.147),u(.086,.131),u(.110,.177),
                      5+self.t,'char',a+u(-1,1),730+j)
    def drift(self):
        # Wind-driven accumulations only at isolated seams on the cold outside.
        for j,(a,r,rx,ry,h) in enumerate([(-131,.917,.129,.068,.049),(-97,.894,.057,.063,.028),
                (-39,.900,.103,.059,.029),(20,.936,.075,.039,.059),
                (142,.896,.113,.052,.058),(199,.927,.085,.044,.046)]):
            self.tuff(ray(radians(a))*r,rx,ry,h,6+self.t,'snow',radians(a+90),901+j)
    def bed(self):
        n=[16,22,28][self.t]
        center=self.vertex(V((0,0,.037)),'ash',.5,.5)
        prev=None
        for j,(r,z) in enumerate([(.358,.021),(.748,.017)]):
            row=[]
            for k in range(n):
                a=2*pi*k/n
                v=ray(a)*(r+.014*cos(7*a)) + Z*(z+.009*sin(5*a+j)+.005*cos(9*a-1.3*j))
                row.append(self.vertex(v,'ash',.5+v.x*.61,.5+v.y*.61))
            if prev:self.span(prev,row)
            else:
                for k in range(n):self.face([center,row[k],row[(k+1)%n]])
            prev=row
    def wood(self,i,info):
        angle,r,z,reach,tip,radius=info
        d=ray(radians(angle));side=Z.cross(d)
        a=d*r+Z*z+side*.013
        b=-d*reach+Z*tip+side*(.057 if i%2 else -.021)
        axis=(b-a).normalized()
        up=side.cross(axis).normalized()
        n=[7,8,9][self.t]
        prev=None
        kind='bark'+str(i)
        fractions=[0,.64,1] if not self.t else [0,.38,.772,1]
        u=Random(905+i).uniform
        uv=[]
        for k,t in enumerate(fractions):
            row=[];end=[]
            for j in range(n):
                angle=j*2*pi/n
                x=cos(angle);y=sin(angle)
                # Split surface and projecting slivers where the bark breaks off.
                off=side*x+up*min(.77,y)
                p=a.lerp(b,t)+radius*off*u(.87,1.082)*(1-.117*t)
                p+=axis*(u(-.017,.014) if t==1 else u(-.005,.005))
                row.append(self.vertex(p,kind,t,j/n))
                end.append(bake.uv('end',.5+x*.499,.5+y*.499))
            if k==0:self.face(row,end)
            if prev:
                for j in range(n):
                    k2=(j+1)%n
                    f=[prev[j],prev[k2],row[k2],row[j]]
                    vals=[(fractions[k-1],j/n),(fractions[k-1],(j+1)/n),(t,(j+1)/n),(t,j/n)]
                    self.face(f,[bake.uv(kind,*v) for v in vals])
            prev=row
        self.face(row,end)
        # A thin fractured shard of bark catching reflected firelight.
        for j in range([1,2,2][self.t]):
            orient=side*(1 if j else -1)
            base=a.lerp(b,.36+.12*j)+orient*radius*.815
            end=a.lerp(b,.92-.09*j)+orient*radius*.94+up*.008
            step=up*.014
            p=[]
            for k,c in enumerate((base,end)):
                p.append([self.vertex(c+v,kind,.38+.51*k,.57+.16*ix) for ix,v in enumerate(
                    (-step,step,orient*.014))])
            self.span(*p)
            self.face(p[-1],[bake.uv(kind,s,t) for s,t in ((.81,.63),(.81,.75),(.89,.69))])
    def embers(self):
        u=self.rng.uniform
        # Low broken coals. Only the recessed grain on one face is incandescent.
        for j in range([9,13,12][self.t]):
            a=2*pi*j/13+u(-.18,.18);v=ray(a);side=Z.cross(v)
            p=v*u(.076,.366)+Z*.018
            d=v*u(.032,.081);w=side*u(.017,.044)
            pts=[p-d-w,p+d-w,p+d+w,p-d+w,p+Z*u(.025,.054)+d*.29+w*.31]
            ids=[self.vertex(q,'char',s,t) for q,(s,t) in zip(pts,[(.1,.1),(.9,.1),(.9,.9),(.1,.9),(.5,.5)])]
            for k in range(4):
                f=[ids[k],ids[(k+1)%4],ids[-1]]
                self.face(f,[bake.uv('ember',s,t) for s,t in [(.03,.03),(.95,.03),(.48,.92)]] if k==2 else None)
    def finish(self,fire_uv,paint,incandescent):
        for i,p in enumerate(RIM):self.rock(i,p)
        self.coals();self.bed();self.drift()
        for i,p in enumerate(LOGS):self.wood(i,p)
        self.embers()
        tier=['','-medium','-high'][self.t]
        name='016'+tier
        cap=[1115,1672,2230][self.t]
        count=sum(len(f)-2 for f in self.faces)+90
        print('BUILD',name,count,cap,flush=True)
        assert count<=cap
        # Set the ground footprint, without ever transforming a moving point.
        for k in range(2):
            lo=min(v[k] for v in self.verts);hi=max(v[k] for v in self.verts)
            for v in self.verts:v[k]=SPEC['lo'][k]+(v[k]-lo)/(hi-lo)*(SPEC['hi'][k]-SPEC['lo'][k])
        ob=kit.lpm._object('Granite ring',kit.lpm._bm_from(self.verts,self.faces),kit.c('white'))
        body=ob.data
        order=body.attributes.new('Original','INT','POINT')
        for j in range(len(body.vertices)):order.data[j].value=j
        ob=kit.finish('Winter hearth '+name,[ob],budget=cap,ground=False,center=False)
        verts=[v.co.copy() for v in body.vertices]
        faces=[];coords=[]
        for poly in body.polygons:
            ids=[body.attributes['Original'].data[q].value for q in poly.vertices]
            mapping=self.uv[tuple(sorted(ids))]
            faces.append(tuple(poly.vertices));coords.append([mapping[q] for q in ids])
        count_body=len(faces)
        # Append directly, after dfkit's normal/weld pass. This preserves the exact
        # order, winding, and corner coordinates that the animated material expects.
        lookup={}
        for index,face in enumerate(flame()):
            tri=[]
            for point,color in face:
                if point not in lookup:
                    lookup[point]=len(verts);verts.append(V(point))
                tri.append(lookup[point])
            faces.append(tuple(tri));coords.append(fire_uv[index])
        mesh=bpy.data.meshes.new('Winter hearth '+name)
        mesh.from_pydata(verts,[],faces)
        mesh.update()
        ob.data=mesh
        mesh.materials.append(material('Alpine granite • ash and split larch',paint))
        mesh.materials.append(material('Live fire • original three tongues',incandescent,True))
        bpy.data.meshes.remove(body)
        uv=mesh.uv_layers.new(name='Hearth')
        for idx,poly in enumerate(mesh.polygons):
            poly.material_index=int(idx>=count_body)
            poly.use_smooth=True
            for li,pair in zip(poly.loop_indices,coords[idx]):uv.data[li].uv=pair
        mesh.set_sharp_from_angle(angle=.84)
        ob['lpm_tris']=count
        bpy.context.view_layer.update()
        print('STATS',kit.stats(ob),flush=True)
        assert kit.stats(ob)['tris']==count
        bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(name+'.blend')),compress=True)
        # The browser applies filmic tone mapping on top of its daylight rig.
        # Keep the amber hue of the saved Cycles material under that lighting.
        tree=mesh.materials[1].node_tree
        live=tree.nodes.get('Principled BSDF')
        tree.links.new(live.inputs['Base Color'].links[0].from_socket,live.inputs['Emission Color'])
        live.inputs['Emission Strength'].default_value=.53
        bpy.ops.export_scene.gltf(filepath=str(OUT/(name+'.glb')),export_format='GLB',export_image_format='AUTO',
                                  export_animations=False,export_yup=True)

def material(name,path,live=False):
    mat=bpy.data.materials.new(name);mat.use_nodes=True
    nodes=mat.node_tree.nodes;link=mat.node_tree.links.new
    bs=nodes.get('Principled BSDF');bs.inputs['Roughness'].default_value=.84
    bs.inputs['Specular IOR Level'].default_value=.16
    tex=nodes.new('ShaderNodeTexImage');tex.location=(-600,270)
    tex.image=bpy.data.images.load(str(path));tex.image.pack()
    link(tex.outputs['Color'],bs.inputs['Base Color'])
    if live:
        mat.surface_render_method='BLENDED'
        link(tex.outputs['Alpha'],bs.inputs['Alpha'])
        # Balance the hot core for AgX. glTF uses the unmodified sRGB
        # image for both channels, with its own linear emission factor.
        amber=nodes.new('ShaderNodeVectorMath')
        amber.operation='MULTIPLY'
        amber.location=(-330,-230)
        amber.inputs[1].default_value=(1.,2.15,1.)
        link(tex.outputs['Color'],amber.inputs[0])
        link(amber.outputs[0],bs.inputs['Emission Color'])
        bs.inputs['Emission Strength'].default_value=1.25
    return mat

if __name__=='__main__':
    TMP.mkdir(exist_ok=True)
    paint=TMP/'hearth016.jpg';fire=TMP/'tongues016.png'
    bake.hearth(paint);uv=bake.flame_chart(fire,flame())
    try:
        for arg in sys.argv[sys.argv.index('--')+1:]:
            bpy.ops.wm.read_factory_settings(use_empty=True)
            bpy.context.preferences.filepaths.save_version=0
            bpy.context.preferences.filepaths.temporary_directory=str(TMP)
            Hearth(['low','medium','high'].index(arg)).finish(uv,paint,fire)
    finally:
        paint.unlink(missing_ok=True);fire.unlink(missing_ok=True)
