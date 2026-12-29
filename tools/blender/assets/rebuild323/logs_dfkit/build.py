"""021. Stacked alpine roundwood. Run with Blender from repo root and -- low medium high."""
import sys,json
from pathlib import Path
from math import pi,tau,cos,sin,hypot,sqrt
from random import Random
import bpy
from mathutils import Vector
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parents[2]/'kit')]
import dfkit as kit
import wood

ROOT=Path.home()/'ssd/ironflare/rebuild323'
OUT=ROOT/'dfkit'
TMP=Path.home()/'ssd/tmp/logs_dfkit'
SPEC=json.loads((ROOT/'spec.json').read_text())['021']
LO,HI=SPEC['lo'],SPEC['hi']
SIZES=[[.162,.168,.158,.169,.161,.169],[.167,.158,.168,.165,.166],[.171,.163,.164,.171]]
# Crosscuts deliberately do not follow one another. The two supports remain at
# their measured centres even where only a short portion of bark is exposed.
DEPTHS=[(-.705,.758),(-.785,.635),(-.681,.735),(-.757,.648),(-.618,.776),(-.731,.678),
        (-.773,.622),(-.648,.763),(-.721,.663),(-.626,.776),(-.765,.687),
        (-.667,.773),(-.757,.659),(-.655,.724),(-.706,.665)]
SLEEVES=[0,1,3,0,2,1,2,3,6,0,3,4,5,6,5]

def seat(a,b,r):
    # Upper logs settle into both lower shoulders.
    x,z,s=a;X,Z,S=b
    d=hypot(X-x,Z-z)
    l=s+r-.002;h=S+r-.002
    t=(l*l-h*h+d*d)/(2*d)
    k=sqrt(l*l-t*t)
    centre=x+((X-x)*t-(Z-z)*k)/d
    bearing=(x+X)*.5
    # Compression at the bearing and small changes in ellipticity accommodate
    # the differing radii without opening vertical gaps through the stack.
    return (.10*centre+.90*bearing,z+((Z-z)*t+(X-x)*k)/d-.003,r)

def stack():
    x=-sum(SIZES[0])+.009
    base=[]
    for r in SIZES[0]:
        base.append((x+r,.171+r,r))
        x+=2*r-.0036
    levels=[base]
    for radii in SIZES[1:]:
        below=levels[-1]
        levels.append([seat(below[k],below[k+1],r) for k,r in enumerate(radii)])
    return levels

class Timber:
    def __init__(self,t):
        self.t=t
        self.verts=[];self.faces=[];self.maps={}
    def v(self,p):
        self.verts.append(Vector(p))
        return len(self.verts)-1
    def face(self,ids,tile,st):
        self.faces.append(ids)
        self.maps[tuple(sorted(ids))]=dict(zip(ids,[wood.uv(tile,*uv) for uv in st]))
    def log(self,i,profile,depth,skid=False):
        rng=Random(650+i*203);u=rng.uniform
        x,z,r=profile
        n=[10,14,18][self.t]+([1,2,2][self.t] if i in (0,5,6,10,11,14) else 0)
        if skid:n=[8,10,12][self.t]
        key=7 if skid else SLEEVES[i]
        taper=0 if skid else u(-.027,.027)
        lean=0 if skid else u(-.005,.005)
        twist=u(0,tau)
        rings=[]
        for end,dist in enumerate(depth):
            ring=[];tex=[]
            sy=end*2-1
            tilt=0 if skid else u(-.079,.079)
            chop=0 if skid else u(-.060,.060)
            for j in range(n):
                a=-pi/2+j*tau/n
                if not skid:a+=.023*sin(3*a+i*6.3)+u(-.019,.019)
                scale=r*(1+taper*sy+.019*sin(2*a+twist)+.009*sin(5*a+i)+u(-.008,.008))
                dx=cos(a)*scale*(1 if skid else (1.038,1.022,1.013)[self.t]);dz=sin(a)*scale
                if skid:
                    dz=sin(a)*r
                    p=(dist,x-dx,z+dz)
                else:
                    p=(x+dx+sy*lean,dist+tilt*dx+chop*dz,z+dz)
                ring.append(self.v(p))
                tex.append((.50+.50*cos(a),.50+.50*sin(a)))
            rings.append(ring)
            self.face(ring,8+2*i+end,tex)
        for j in range(n):
            k=(j+1)%n
            near,far=rings
            uv=[(0,j/n),(1,j/n),(1,(j+1)/n),(0,(j+1)/n)]
            if i%2:uv=[(1-s,t) for s,t in uv]
            self.face([near[j],far[j],far[k],near[k]],key,uv)
    def drift(self,seed,x,mid,extent,half,base,crest,outer=False):
        # Longitudinal ridges collapse into the log contact at both tips.
        # Outside the upper row shorter patches sit at the shoulder of each step.
        u=Random(35257+seed*13).uniform
        n=[5,8,10][self.t];m=[4,4,5][self.t]
        if outer:n=[3,4,5][self.t];m=[2,3,3][self.t]
        tile=42+seed%2
        first=self.v((x,mid-extent,base))
        last=self.v((x,mid+extent,base))
        prev=None
        for k in range(n):
            t=(k+.55)/(n+.10)
            y=mid+extent*(2*t-1)
            fade=sin(t*pi)**.45
            cx=x+.162*half*sin(13*t+seed)+u(-.021,.021)
            width=half*(.20+.80*fade)*u(.79,1.15)
            top=crest-u(0,.024 if not outer else .023)
            top-=.024*(.5+.5*cos(seed+12*t)) if outer else .015*(.5+.5*sin(seed+t*15))
            row=[]
            for j in range(m+1):
                f=j/m;dx=2*f-1
                offset=dx*width+u(-.009,.009)
                edge=abs(dx)**2.42
                sag=(1-fade)*(.087 if not outer else .058)
                z=top-(top-base)*edge-sag+u(-.012,.012)
                if j==0 or j==m:z=base+u(-.014,.006)
                row.append(self.v((cx+offset,y+u(-.041,.041)*extent,z)))
            for j in range(m):
                a=j/m;b=(j+1)/m
                if k==0:self.face([first,row[j+1],row[j]],tile,[(0,.5),(t,b),(t,a)])
                else:self.face([prev[j],prev[j+1],row[j+1],row[j]],tile,[(old,a),(old,b),(t,b),(t,a)])
                if k==n-1:self.face([row[j],row[j+1],last],tile,[(t,a),(t,b),(1,.5)])
            prev=row;old=t
    def assemble(self):
        rows=stack()
        for i,profile in enumerate(sum(rows,[])):self.log(i,profile,DEPTHS[i])
        for i,y in enumerate([-.49615,.50385]):
            self.log(15+i,(y,LO[2]+.083,.083),(-1,1),True)
        before_snow=len(self.verts)
        for j,(mid,extent,width,top) in enumerate([(-.051,.616,.174,1.090),(.043,.581,.163,1.083),(-.019,.577,.162,1.086)]):
            left,right=rows[-1][j:j+2]
            x=(left[0]+left[2]+right[0]-right[2])*.5
            self.drift(j,x,mid,extent,width,min(left[1],right[1])+.038,top)
        for i,(layer,hand,mid,extent,half) in enumerate([(0,-1,-.126,.403,.105),(1,-1,.192,.275,.092),
                                                         (0,1,.179,.329,.103),(1,1,-.156,.348,.096)]):
            x,z,r=rows[layer][0 if hand<0 else -1]
            self.drift(3+i,x-hand*.032,mid,extent,half,z+r*.68,z+r+.065,True)
        # Use the original pivot. The horizontal skids are not moved or scaled.
        logs=self.verts[:before_snow-4*[8,10,12][self.t]]
        a=min(v.y for v in logs);b=max(v.y for v in logs)
        for v in logs:v.y=LO[1]+(HI[1]-LO[1])*(v.y-a)/(b-a)
        drifts=self.verts[before_snow:]
        hi=max(v.z for v in drifts)
        for v in drifts:v.z+=max(0,(v.z-.99)/(hi-.99))*(HI[2]-hi)
        for k in range(3):
            assert abs(min(v[k] for v in self.verts)-LO[k])<.0001
            assert abs(max(v[k] for v in self.verts)-HI[k])<.0001
    def write(self,image):
        self.assemble()
        base=['021','021-medium','021-high'][self.t]
        cap=[796,1194,1592][self.t]
        obj=kit.lpm._object('Roundwood',kit.lpm._bm_from(self.verts,self.faces),kit.c('white'))
        order=obj.data.attributes.new('PointID','INT','POINT')
        for j,slot in enumerate(order.data):slot.value=j
        obj=kit.finish('Pine logs '+base,[obj],budget=cap,ground=False,center=False)
        mesh=obj.data
        for col in list(mesh.color_attributes):mesh.color_attributes.remove(col)
        mesh.materials.clear()
        mesh.uv_layers.new(name='Winter pine')
        for poly in mesh.polygons:
            ids=[mesh.attributes['PointID'].data[j].value for j in poly.vertices]
            uv=self.maps[tuple(sorted(ids))]
            for li,j in zip(poly.loop_indices,ids):
                mesh.uv_layers.active.data[li].uv=uv[j]
            poly.use_smooth=True
        mesh.attributes.remove(mesh.attributes['PointID'])
        mesh.set_sharp_from_angle(angle=1.07)
        mat=bpy.data.materials.new('Alpine pine • winter roundwood');mat.use_nodes=True
        tex=mat.node_tree.nodes.new('ShaderNodeTexImage')
        tex.location=(-630,360)
        tex.image=bpy.data.images.load(str(image));tex.image.pack()
        bs=mat.node_tree.nodes['Principled BSDF']
        bs.inputs['Roughness'].default_value=.89
        bs.inputs['Specular IOR Level'].default_value=.18
        mat.node_tree.links.new(tex.outputs['Color'],bs.inputs['Base Color'])
        mesh.materials.append(mat)
        bpy.context.view_layer.update()
        print('STATS',kit.stats(obj),flush=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(base+'.blend')),compress=True)
        bpy.ops.export_scene.gltf(filepath=str(OUT/(base+'.glb')),export_format='GLB',export_image_format='AUTO',
                                  export_animations=False,export_yup=True)

if __name__=='__main__':
    TMP.mkdir(exist_ok=True)
    chart=TMP/'roundwood021.jpg'
    try:
        wood.atlas(chart)
        for arg in sys.argv[sys.argv.index('--')+1:]:
            bpy.ops.wm.read_factory_settings(use_empty=True)
            bpy.context.preferences.filepaths.save_version=0
            bpy.context.preferences.filepaths.temporary_directory=str(TMP)
            Timber(['low','medium','high'].index(arg)).write(chart)
    finally:
        chart.unlink(missing_ok=True)
