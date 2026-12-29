"""Alpine boulders 007. Blender -- low medium high. One UV atlas across the LODs."""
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
TMP=Path.home()/'ssd/tmp/boulders_dfkit'
OUT=ROOT/'dfkit'
SPEC=json.loads((ROOT/'spec.json').read_text())['007']
# anchor, horizontal radii, maximum elevation, displacement to the crown,
# planar strike, tilt of the fractured top, section resolution and shoulder.
STONES=[
 (.224,.303,.383,.380,1.574, .140,.014,-.23,-.123,.067, 10,.786),
 (-.525,.220,.442,.433,1.238,.003,.113,.24,-.039,.022,10,.693),
 (.690,-.060,.336,.327,.899,.033,.081,-.25,.093,.051,8,.721),
 (-.117,-.250,.263,.266,.743,-.029,.044,.25,.068,.049,7,.684),
 (.317,-.529,.385,.259,.461,-.035,.036,.15,.025,.012,8,.703),
 (-.702,-.346,.233,.211,.455,.017,.063,-.26,-.023,.034,7,.599),
 (-.423,-.604,.178,.170,.323,.009,.018,.42,.019,.018,6,.680),
 (-1.032,-.361,.109,.102,.155,.006,.013,.04,.016,.012,5,.590),
 (.895,.464,.129,.120,.190,-.014,.004,.34,-.010,.014,5,.610),
 (.844,-.598,.126,.112,.178,-.015,.013,-.23,-.015,.007,5,.593)]
# Transverse cuts across one continuous pack. Heights (cm) crest in the notch,
# divide into two tongues behind the wedge, and feather down to ground in the lee.
# row y, left and right edges followed by the 13 interior heights.
DRIFT=[
 (-.849,-.47,.59, 0,0,0,0,0,0,0,0,0,0,0,0,0),
 (-.714,-.87,.90, 3,5,8,6,7,6,7,10,9,8,6,5,2),
 (-.553,-1.03,1.08, 5,9,11,13,18,16,22,24,24,21,12,5,3),
 (-.371,-1.08,1.14, 7,11,19,33,32,25,32,35,38,26,21,11,5),
 (-.207,-1.16,1.17, 6,18,27,43,46,57,48,47,49,44,32,20,9),
 (-.053,-1.12,1.16, 7,14,31,45,58,69,63,45,52,40,32,20,9),
 (.121,-1.08,1.13, 6,21,41,60,90,90,80,69,61,52,32,17,7),
 (.291,-1.05,1.13, 6,14,31,58,119,106,109,113,85,37,23,10,6),
 (.469,-1.01,1.11, 5,11,24,37,69,89,78,56,40,28,16,9,4),
 (.674,-.883,.957, 4,8,11,16,22,30,22,14,11,9,7,5,3),
 (.832,-.434,.532, 0,0,0,0,0,0,0,0,0,0,0,0,0)]
LIMITS=[777,1165,1554]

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
    def stone(self,i,profile):
        x,y,rx,ry,h,lx,ly,strike,dx,dy,n,shoulder=profile
        rng=Random(4045+i)
        u=rng.uniform
        # Each section shares a joint family, with a few chipped, recessed arrises.
        phase=u(-.10,.10)
        lean=u(-.07,.07)
        joints=[(j/n+phase+u(-.16,.16)/n,u(.865,1.086),u(-.028,.029)) for j in range(n)]
        extra=min(n, (self.tier*3 if i<5 else self.tier))
        if extra:
            chosen=[round(j*n/extra) for j in range(extra)]
            for j in chosen:
                a,b,c=joints[j];A,B,C=joints[(j+1)%n]
                joints.append(((a+A+(j==n-1))*.5,(b+B)*.5+u(-.094,.111),(c+C)*.5))
            joints.sort()
        n=len(joints)
        rings=[(0,1.026),(.29,1.013),(shoulder,.883),(.888,.719),(.953,.433)]
        if i in (2,3,4,5):rings=[(0,.984),(shoulder*.79,1.023),(.826,.844),(.944,.515)]
        if i>=6:rings=[(0,1),(.597,.934),(.926,.579)]
        if self.tier>=1 and i<5:rings.insert(-1,(.925 if i<2 else .880,.595 if i<2 else .702))
        if self.tier==2 and i<2:rings.insert(1,(.145,1.028))
        rings=sorted(rings)
        loops=[]
        for k,(v,scale) in enumerate(rings):
            row=[]
            for j,(az,r,dz) in enumerate(joints):
                rand=Random(round(az*10000)+int(v*1000)*1007+i)
                a=az*pi*2+lean*sin(v*pi)+rand.uniform(-.059,.059)
                # Broad cleavage planes interleaved with narrow chipped edges.
                def bevel(q):return abs(q)**.75*(1 if q>0 else -1)
                rad=scale*(r+rand.uniform(-.065,.065))
                localx=bevel(cos(a))*rad
                localy=bevel(sin(a))*rad
                xp=rx*localx*cos(strike)-ry*localy*sin(strike)
                yp=rx*localx*sin(strike)+ry*localy*cos(strike)
                z=0 if v==0 else h*(v+dz+rand.uniform(-.050,.040)*(1-.62*v))+v*(localx*dx+localy*dy) + .025*h*sin(3*a+i)*v
                z=min(h*.988,z)
                # Weathered diagonal joint planes cut away the shoulders. Preserve
                # broad planes with sparse outward ledges and recessed corners.
                if i<=6:
                    depth=max(0,(-xp/rx*.38-yp/ry*.93)+v*.61-1.31)
                    yp+=depth*ry*.60
                    xp+=depth*rx*.18
                    if i==0 and v>.82:
                        z-=h*(v-.82)*max(0,localx+.19)*.58
                    if i==1:
                        xp-=.038*sin(3.4*v)*min(1,v*3)
                p=(x+xp+lx*v+lean*rx*sin(v*pi),y+yp+ly*v,z)
                row.append(self.vertex(p))
            loops.append(row)
        # UVs span the actual circumferential lengths, including the wrap seam.
        lengths=[(self.verts[loops[1][j]]-self.verts[loops[1][(j+1)%n]]).length for j in range(n)]
        us=[sum(lengths[:j])/sum(lengths) for j in range(n+1)]
        summit=self.vertex((x+lx+dx*.34,y+ly+dy*.45,h))
        for j in range(n):
            b=(j+1)%n; a0,a1=us[j],us[j+1]
            for k in range(len(rings)-1):
                v0=rings[k][0]*.932;v1=rings[k+1][0]*.932
                self.face(i,[loops[k][j],loops[k][b],loops[k+1][b],loops[k+1][j]],
                          [(a0,v0),(a1,v0),(a1,v1),(a0,v1)])
            v=rings[-1][0]*.932
            self.face(i,[loops[-1][j],loops[-1][b],summit],[(a0,v),(a1,v),((a0+a1)*.5,1)])

    def drift(self):
        cols=[14,17,20][self.tier];rows=[10,12,14][self.tier]
        rng=Random(1712)
        sheet=[]
        def height(row,t):
            x1,x2,*z=DRIFT[row][1:]
            zs=[0]+z+[0]
            idx=min(13,int(t*14));a=t*14-idx
            return V((x1+(x2-x1)*t,DRIFT[row][0],(zs[idx]*(1-a)+zs[idx+1]*a)*.01))
        for j in range(rows+1):
            line=[]
            for k in range(cols+1):
                v=j/rows;u=k/cols
                if j not in (0,rows):v+=rng.uniform(-.125,.125)/rows
                if k not in (0,cols):u+=rng.uniform(-.133,.133)/cols
                i=min(9,int(10*v))
                p=height(i,u).lerp(height(i+1,u),v*10-i)
                if j in (0,rows):
                    p.y+=rng.uniform(-.02,.02)
                elif k in (0,cols):
                    p.x+=rng.uniform(-.031,.031)
                else:p.z+=rng.uniform(-.012,.013)
                line.append(self.vertex(p))
            sheet.append(line)
        for j in range(rows):
            for k in range(cols):
                q=[sheet[j][k],sheet[j][k+1],sheet[j+1][k+1],sheet[j+1][k]]
                self.face(10,q,[(self.verts[id].x*.39+.5,self.verts[id].y*.54+.5) for id in q])

    def finish(self,texture):
        t=self.tier
        name='007'+['','-medium','-high'][t]
        limit=LIMITS[t]
        n=sum(len(f)-2 for f in self.faces)
        print('TOPOLOGY',name,n,limit,flush=True)
        assert n<=limit
        for k in range(3):
            a=min(p[k] for p in self.verts);b=max(p[k] for p in self.verts)
            for p in self.verts:
                p[k]=SPEC['lo'][k]+(p[k]-a)/(b-a)*(SPEC['hi'][k]-SPEC['lo'][k])
        ob=kit.lpm._object('Frost heave',kit.lpm._bm_from(self.verts,self.faces),kit.c('white'))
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
        mesh.set_sharp_from_angle(angle=.735)
        mat=mesh.materials[0];mat.name='Alpine • fractured granite and windpack'
        nodes=mat.node_tree.nodes;link=mat.node_tree.links.new
        p=nodes.get('Principled BSDF')
        p.inputs['Roughness'].default_value=.84
        p.inputs['Specular IOR Level'].default_value=.21
        tex=nodes.new('ShaderNodeTexImage');tex.location=(-775,330)
        tex.image=bpy.data.images.load(str(texture));tex.image.pack()
        link(tex.outputs['Color'],p.inputs['Base Color'])
        relief=nodes.new('ShaderNodeTexImage');relief.location=(-780,-175)
        relief.image=bpy.data.images.load(str(texture.with_name('cleavage007.jpg')))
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
    path=TMP/'granite007.jpg'
    granite.atlas(path,STONES,DRIFT)
    try:
        for arg in sys.argv[sys.argv.index('--')+1:]:
            bpy.ops.wm.read_factory_settings(use_empty=True)
            bpy.context.preferences.filepaths.save_version=0
            bpy.context.preferences.filepaths.temporary_directory=str(TMP)
            model=Outcrop(['low','medium','high'].index(arg))
            for i,profile in enumerate(STONES):model.stone(i,profile)
            model.drift()
            model.finish(path)
    finally:
        path.unlink(missing_ok=True)
        path.with_name('cleavage007.jpg').unlink(missing_ok=True)
