"""Alpine slab 035. Blender -- low medium high. One UV atlas across the LODs."""
import sys,json,hashlib,struct
from math import sin,cos,pi,sqrt
from random import Random
from pathlib import Path
import bpy
from mathutils import Vector as V
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parents[2]/'kit')]
import dfkit as kit
import granite

ROOT=Path.home()/'ssd/ironflare/rebuild323'
TMP=Path.home()/'ssd/tmp/slab_dfkit'
OUT=ROOT/'dfkit'
SPEC=json.loads((ROOT/'spec.json').read_text())['035']
LIMITS=[334,501,668]
# Contour vertices run along the long front face first. The first point projects
# in a thin lip, and the high shoulder is offset backwards at the far right.
OUTLINE=[(-1.20,-.226),(-.821,-.489),(-.423,-.585),(-.105,-.614),(.269,-.592),(.617,-.505),(.934,-.279),
         (1.039,.044),(.851,.393),(.479,.584),(.218,.609),(-.294,.602),(-.670,.533),(-.946,.330),(-1.029,.101)]
class Outcrop:
    def __init__(self,tier):
        self.tier=tier
        self.verts=[];self.faces=[];self.maps={}
    def vertex(self,p):
        self.verts.append(V(p));return len(self.verts)-1
    def face(self,chart,face,values):
        key=tuple(sorted(face))
        self.faces.append(tuple(face))
        self.maps[key]=(chart,{j:granite.uv(chart,*tex) for j,tex in zip(face,values)})
    def connect(self,key,rows,heights,snow=False):
        n=len(rows[0])
        pts=[self.verts[p] for p in rows[1]]
        lens=[(pts[(k+1)%n]-pt).length for k,pt in enumerate(pts)]
        us=[sum(lens[:k])/sum(lens) for k in range(n+1)]
        for i,(a,b) in enumerate(zip(rows,rows[1:])):
            for j in range(n):
                k=(j+1)%n;s=us[j];S=us[j+1]
                v=heights[i];V=heights[i+1]
                self.face(key,[a[j],a[k],b[k],b[j]],[(s,v),(S,v),(S,V),(s,V)])
    def cap(self,loop,center,key,rx,ry):
        q=self.vertex(center)
        for j,a in enumerate(loop):
            ids=[a,loop[(j+1)%len(loop)],q]
            self.face(key,ids,[(.5+.447*(self.verts[v].x-center[0])/rx,.5+.447*(self.verts[v].y-center[1])/ry) for v in ids])
    def slab(self):
        n=[15,19,22][self.tier]
        outline=[]
        extra=([],[1,3,7,11],[1,3,5,7,9,11,13])[self.tier]
        for j,(x,y) in enumerate(OUTLINE):
            outline.append((x,y))
            if j in extra:
                a,b=OUTLINE[(j+1)%15];outline.append((.48*x+.52*a+.025*cos(j*3),.48*y+.52*b+.022*sin(j*4)))
        # Irregular ledges, a deep rift, then a broad cap with a melted margin.
        levels=[(.0,.91),(.295,1.01),(.428,.938),(.528,1.0),(.78,.884),(.872,.825),(.998,.735)]
        if self.tier:levels.insert(2,(.369,.973))
        if self.tier==2:levels.insert(-2,(.835,.87))
        rows=[]
        for v,scale in levels:
            loop=[]
            for x,y in outline:
                u=Random(int((x+2)*4893+v*13141)).uniform
                tilt=.416+.101*x+.023*y+.018*sin(7*x-1.1*y)+.011*cos(11*y)
                fault=.224+.142*x+.054*y+.028*sin(11*x+4*y)
                fault=max(.078,min(tilt-.078,fault))
                shape=scale+u(-.026,.025)
                cleave=.48+.52*sin(6*x+3*y)
                if v==.428:shape+=.055*cleave
                if v==.528:shape-=.044*cleave
                if v==.295:shape+=.055*cos(5*x+4*y)
                if v==.0:shape+=.057*sin(4*x+3*y)
                if v==0:z=-.011
                elif v==.295:z=max(.026,fault-.056)+u(-.014,.012)
                elif v==.369:z=fault-.015+u(-.008,.008)
                elif v==.428:z=fault+u(-.010,.010)
                elif v==.528:z=fault+.034+u(-.014,.011)
                elif v==.78:z=tilt-.024+u(-.012,.017)
                elif v==.835:z=tilt-.004+u(-.012,.012)
                elif v==.872:z=tilt+.009+u(-.010,.016)
                else:z=tilt+.071+u(-.018,.015)-.03*max(0,x-.69)
                if x< -1.10:
                    shape={.0:.791,.295:1.047,.369:1.016,.428:.831,.528:.815,.78:.750,.835:.739,.872:.721,.998:.680}[v]
                    if .295<=v<=.528:z+=.081
                if v>=.78:
                    shape-=.068*max(0,sin(10*x+4*y))+.033*max(0,cos(13*y+x*4))
                    if x>.52:shape+=.043
                xx=x*shape+(.019 if v>.56 else 0)
                yy=y*shape+u(-.019,.019)
                if v==.428:xx-=.016
                loop.append(self.vertex((xx,yy,z)))
            rows.append(loop)
        self.connect(0,rows,[v for v,s in levels])
        self.cap(rows[-1],(.018,-.032,.523),1,1.19,.608)
        # Loose granite, a thin dark chip, and one fragment tipped against the right joint.
        for i,(x,y,rx,ry,h,bottom,coat,key) in enumerate([
            (-.811,-.450,.243,.191,.244,0,True,2),(.798,.491,.275,.221,.352,0,True,3),
            (.493,-.552,.290,.158,.316,0,False,4),(-.500,-.561,.197,.102,.123,-.0373,False,6),
            (.942,-.145,.171,.158,.269,0,False,7)]):
            side=([6,7,9] if i<2 else [6,8,9] if i==2 else [4,5,6])[self.tier]
            layers=[(0,.79),(.55,1.),(.92,.64)]
            if coat:
                layers=[(0,.83),(.51,1),(.812,.705),(.997,.503)]
                if self.tier:layers.insert(2,(.673,.849))
            if i>2 and not self.tier:layers=[(0,.75),(.72,1)]
            if i==2 and self.tier==2:layers.insert(1,(.273,.905))
            loops=[]
            for v,sc in layers:
                loop=[]
                for k in range(side):
                    u=Random(314+i*101+int(v*133)+k*53).uniform
                    theta=(k+u(-.116,.12))*2*pi/side+i*.448
                    a=cos(theta)*rx*sc*u(.86,1.09);b=sin(theta)*ry*sc*u(.88,1.063)
                    z=bottom if v==0 else h*v*(1+u(-.096,.051))+.235*a*v+.15*b*v
                    loop.append(self.vertex((x+a+.032*v*cos(i),y+b+.025*v*sin(i),z)))
                loops.append(loop)
            self.connect(key,loops,[v for v,s in layers])
            self.cap(loops[-1],(x+.012,y,h*1.053),1 if coat else key,rx*1.45,ry*1.45)

    def finish(self,texture):
        t=self.tier
        name='035'+['','-medium','-high'][t]
        limit=LIMITS[t]
        n=sum(len(f)-2 for f in self.faces)
        print('TOPOLOGY',name,n,limit,flush=True)
        assert n<=limit
        for k in range(3):
            a=min(p[k] for p in self.verts);b=max(p[k] for p in self.verts)
            for p in self.verts:
                p[k]=SPEC['lo'][k]+(p[k]-a)/(b-a)*(SPEC['hi'][k]-SPEC['lo'][k])
        ob=kit.lpm._object('Wind-scoured granite',kit.lpm._bm_from(self.verts,self.faces),kit.c('white'))
        mesh=ob.data
        tags=mesh.attributes.new('Index','INT','POINT')
        for i,v in enumerate(mesh.vertices):tags.data[i].value=i
        ob=kit.finish('Alpine granite '+name,[ob],budget=limit,ground=False,center=False)
        uv=mesh.uv_layers.new(name='Strike and drift')
        for p in mesh.polygons:
            ids=[mesh.attributes['Index'].data[vi].value for vi in p.vertices]
            chart,values=self.maps[tuple(sorted(ids))]
            for li,vi in zip(p.loop_indices,ids):
                uv.data[li].uv=values[vi]
            p.use_smooth=True
        mesh.attributes.remove(mesh.attributes['Index'])
        mesh.color_attributes.remove(mesh.color_attributes['Col'])
        mesh.set_sharp_from_angle(angle=.883)
        mat=mesh.materials[0];mat.name='Slab • mica, lichen and frost'
        nodes=mat.node_tree.nodes;link=mat.node_tree.links.new
        p=nodes.get('Principled BSDF')
        p.inputs['Roughness'].default_value=.84
        p.inputs['Specular IOR Level'].default_value=.21
        tex=nodes.new('ShaderNodeTexImage');tex.location=(-775,330)
        tex.image=bpy.data.images.load(str(texture));tex.image.pack()
        link(tex.outputs['Color'],p.inputs['Base Color'])
        relief=nodes.new('ShaderNodeTexImage');relief.location=(-780,-175)
        relief.image=bpy.data.images.load(str(texture.with_name('cleavage035.jpg')))
        relief.image.colorspace_settings.name='Non-Color'
        relief.image.pack()
        bump=nodes.new('ShaderNodeNormalMap');bump.location=(-325,-180)
        bump.inputs['Strength'].default_value=.77
        link(relief.outputs['Color'],bump.inputs['Color']);link(bump.outputs['Normal'],p.inputs['Normal'])
        bpy.context.view_layer.update()
        print('STATS',kit.stats(ob),flush=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(name+'.blend')),compress=True)
        bpy.ops.export_scene.gltf(filepath=str(OUT/(name+'.glb')),export_format='GLB',export_image_format='AUTO',
                                  export_animations=False,export_yup=True)
        b=(OUT/(name+'.glb')).read_bytes()
        length=struct.unpack_from('<I',b,12)[0]
        doc=json.loads(b[20:20+length])
        mat=doc['materials'][0]
        colorid=doc['textures'][mat['pbrMetallicRoughness']['baseColorTexture']['index']]['source']
        assert colorid!=doc['textures'][mat['normalTexture']['index']]['source']
        view=doc['bufferViews'][doc['images'][colorid]['bufferView']]
        offset=28+length+view.get('byteOffset',0)
        print('ALBEDO',hashlib.sha256(b[offset:offset+view['byteLength']]).hexdigest())

if __name__=='__main__':
    TMP.mkdir(exist_ok=True)
    path=TMP/'granite035.jpg'
    granite.atlas(path)
    for arg in sys.argv[sys.argv.index('--')+1:]:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.context.preferences.filepaths.save_version=0
        bpy.context.preferences.filepaths.temporary_directory=str(TMP)
        model=Outcrop(['low','medium','high'].index(arg))
        model.slab()
        model.finish(path)
