"""Build a weathered, wind-scoured granite outcrop with a single descending snowy saddle."""
import json
import os
from math import sin,cos,pi,tau,floor
import sys
from pathlib import Path

import bpy
from mathutils import Vector as V

sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from stone007_art import RECT,SIZE

STORE=Path.home()/'ssd/ironflare/rebuild323'
D=Path(os.environ['TMPDIR'])/'boulders_asset323'
SPEC=json.loads((STORE/'spec.json').read_text())['007']
OUT=STORE/'asset'
CAPS=[777,1165,1554]

# Original ground centres, measured at the embedded feet of the IFM capture.
# x,y,rx,ry,peak, horizontal summit lean, top-plane slope, heading, angularity.
BLOCKS=[
    (.17,.299,.367,.387,1.579,.188,.034,-.086,.023,-.24,.63),
    (-.496,.185,.416,.371,1.25,-.046,.016,.029,.048,.32,.73),
    (.652,-.042,.355,.326,.909,.036,.092,.057,-.014,.18,.72),
    (-.076,-.278,.286,.265,.787,-.073,.031,.047,.055,-.42,.58),
    (.339,-.512,.363,.257,.516,-.043,-.011,.013,.039,.05,.59),
    (-.643,-.373,.259,.218,.503,-.049,.044,-.035,.017,-.28,.73),
    (-.318,-.593,.181,.186,.363,-.027,-.023,.016,.02,.62,.81),
    (-1.021,-.214,.112,.107,.194,-.016,.008,.011,-.002,.31,.78),
    (.983,.338,.12,.125,.245,-.017,.022,.011,.007,-.47,.72),
    (.849,-.533,.112,.095,.176,-.013,.003,-.015,-.009,.13,.84),
]
# Vertical stations (elevation, girth, UV drop from the summit). Tiers retain the
# same bedding and tip positions, subdividing ledges and revealing fissures.
COURSES=[
    (0,.91,1),(.155,1.025,.865),(.358,1.00,.705),(.53,1.005,.57),
    (.662,.975,.474),(.818,.951,.329),(.930,.793,.182),(.979,.46,.084)
]
LAYERS={3:[0,4,6],4:[0,2,5,6],5:[0,1,3,5,6],
        6:[0,1,3,5,6,7],7:[0,1,2,3,5,6,7],8:list(range(8))}
# A terrain cross-section is deliberately asymmetric. The wind comes from
# front-left. Snow is retained to the right and behind projecting ridges.
BANK=[
    [0]*13,
    [0,.04,.09,.12,.151,.153,.160,.145,.130,.104,.071,.036,0],
    [0,.06,.165,.266,.334,.347,.42,.441,.342,.225,.16,.075,0],
    [0,.08,.224,.405,.488,.515,.594,.572,.51,.403,.275,.136,0],
    [0,.1,.31,.43,.62,.829,.819,.737,.654,.537,.33,.124,0],
    [0,.11,.29,.475,.849,1.094,.994,.927,.757,.553,.37,.116,0],
    [0,.082,.247,.521,.997,1.145,1.143,.936,.695,.459,.267,.092,0],
    [0,.09,.214,.46,.753,1.04,.941,.733,.575,.316,.114,.055,0],
    [0,.038,.084,.167,.206,.328,.302,.272,.199,.174,.089,.047,0],
    [0]*13,
]

def spline(row,u):
    i=min(len(row)-2,int(floor(u)))
    t=u-i
    a,b,c,d=[row[max(0,min(k,len(row)-1))] for k in range(i-1,i+3)]
    return b+.5*t*(c-a+t*((2*a-5*b+4*c-d)+t*(-a+3*b-3*c+d)))

def material(name,rough):
    m=bpy.data.materials.new(name)
    m.use_nodes=True
    tree=m.node_tree
    shader=tree.nodes.get('Principled BSDF')
    shader.inputs['Roughness'].default_value=rough
    shader.inputs['Specular IOR Level'].default_value=.24
    tex=tree.nodes.new('ShaderNodeTexImage')
    tex.image=bpy.data.images.load(str(D/(name+'.jpg')))
    tex.image.pack()
    tex.location=(-580,230)
    tree.links.new(tex.outputs['Color'],shader.inputs['Base Color'])
    return m

def signed(a,p):
    return abs(a)**p if a>=0 else -abs(a)**p

class Outcrop:
    def __init__(self,tier):
        self.tier=tier
        self.verts=[]
        self.faces=[]
        self.uv=[]
        self.roles=[]

    def add(self,p):
        self.verts.append(V(p))
        return len(self.verts)-1

    def tri(self,ids,uv,mat):
        self.faces.append(ids)
        self.uv.extend(uv)
        self.roles.append(mat)

    def stone(self,k):
        x,y,rx,ry,peak,leanx,leany,sx,sy,az,power=BLOCKS[k]
        n=[9,9,8,7,8,7,7,5,5,5][k]+self.tier*(1 if k>=7 else 2)
        count=[6,6,5,4,4,4,4,3,3,3][k]+(self.tier if k<7 else self.tier//2)
        layers=LAYERS[count]
        tilex,tiley,w,h=RECT[k]
        def uv(j,drop):
            return ((tilex+6+j/n*(w-13))/SIZE,1-(tiley+6+drop*(h-13))/SIZE)
        seed=11.84*k+1.62
        rings=[]
        for row,idx in enumerate(layers):
            f,girth,drop=COURSES[idx]
            ring=[]
            for j in range(n):
                theta=j*tau/n
                a=theta+.08*sin(theta*3+seed)+.14*sin(3*f+seed)+.06*sin(theta*4+f*7)
                u,v=signed(cos(a),power),signed(sin(a),power)
                # Granite joints run across courses. This slight ridge offset breaks
                # up circumferential bands without turning the faces into a sphere.
                seam=sin(3.1*f+theta*4+seed)
                radius=girth*(1+.062*sin(theta*3+seed)+.038*seam+.047*sin(theta*7+f*12+seed))
                radius-=.072*max(0,cos(3*theta+1.8*f+seed))**10
                # Recess an inclined split that breaks through the massif at the top.
                # The adjacent lip weathers proud of the granular parent surface.
                if k<4:
                    channel=j/n-(.714+.031*sin(2.12*k)) + (.19 if k%2==0 else -.16)*(drop-.46)
                    radius-=.098*max(0,1-abs(channel)*15)*min(1,(1-f)*5)
                if k>=3:
                    radius*=1-max(0,f-.42)*(.19+.09*cos(theta*2+seed))
                cx,cy=u*radius,v*radius
                px=x+leanx*f+rx*(cx*cos(az)-cy*sin(az)+.051*sin(6*f+seed))
                py=y+leany*f+ry*(cx*sin(az)+cy*cos(az)+.056*sin(4*f+seed))
                ruffle=(.049*sin(theta*2+seed)+.032*sin(theta*5+seed*2+f*6))*min(1,4*f,5*(1-f))
                z=.0007+(peak-.0007)*(f+ruffle)+(sx*cx+sy*cy)*f
                ring.append(self.add((px,py,z)))
            if rings:
                prev=rings[-1]
                top=drop
                low=COURSES[layers[row-1]][2]
                for j in range(n):
                    j1=(j+1)%n
                    a,b,c,d=prev[j],prev[j1],ring[j1],ring[j]
                    ua,ub,uc,ud=uv(j,low),uv(j+1,low),uv(j+1,top),uv(j,top)
                    if (self.verts[a]-self.verts[c]).length<(self.verts[b]-self.verts[d]).length:
                        self.tri((a,b,c),(ua,ub,uc),0)
                        self.tri((a,c,d),(ua,uc,ud),0)
                    else:
                        self.tri((a,b,d),(ua,ub,ud),0)
                        self.tri((b,c,d),(ub,uc,ud),0)
            rings.append(ring)
        crest=self.add((x+leanx-rx*.061,y+leany+ry*.058,peak))
        for j in range(n):
            self.tri((ring[j],ring[(j+1)%n],crest),
                     (uv(j,drop),uv(j+1,drop),uv(j+.5,0)),0)

    def drift(self):
        nx,ny=[(12,9),(14,12),(16,11)][self.tier]
        rows=[]
        for iy in range(ny+1):
            row=[]
            for ix in range(nx+1):
                u,v=ix/nx,iy/ny
                a,b=2*u-1,2*v-1
                # Rounded, irregular plan, narrow scoured tongue at the front.
                x=1.173*a*(1-.18*b*b)+.014*sin(v*28+u*8)
                y=.85*b*(1-.235*a*a)+.019*sin(11*u+v*13)
                z=spline([spline(line,u*12) for line in BANK],v*9)
                if ix in (0,nx) or iy in (0,ny):
                    z=0
                else:
                    z=max(.009,z+.016*sin(18*x+8*y)+.012*sin(26*y-11*x))
                row.append(self.add((x,y,z)))
            if rows:
                last=rows[-1]
                for i in range(nx):
                    a,b,c,d=last[i],last[i+1],row[i+1],row[i]
                    tris=[(a,b,d),(b,c,d)] if (i+iy)%2 else [(a,b,c),(a,c,d)]
                    for tri in tris:
                        self.tri(tri,[(self.verts[j].x*.87,self.verts[j].y) for j in tri],1)
            rows.append(row)

    def save(self,key):
        for k in range(10):
            self.stone(k)
        self.drift()
        print('MEASURED',key,len(self.faces),'/',CAPS[self.tier],flush=True)
        assert len(self.faces)<=CAPS[self.tier]
        lo,hi=map(V,[SPEC['lo'],SPEC['hi']])
        a,b=V(map(min,zip(*self.verts))),V(map(max,zip(*self.verts)))
        points=[tuple(p[j]*(hi[j]/b[j] if p[j]>=0 else lo[j]/a[j]) for j in range(3)) for p in self.verts]
        me=bpy.data.meshes.new('Granite pass')
        me.from_pydata(points,[],self.faces)
        assert not me.validate(verbose=True)
        me.materials.append(material('Granite_007',.87))
        me.materials.append(material('Spindrift_007',.94))
        layer=me.uv_layers.new(name='Granite')
        layer.data.foreach_set('uv',[v for uv in self.uv for v in uv])
        for face,role in zip(me.polygons,self.roles):
            face.material_index=role
            face.use_smooth=True
        me.update()
        normals=[]
        for face,role in zip(me.polygons,self.roles):
            for v in face.vertices:
                normals.append(tuple(me.vertices[v].normal.lerp(face.normal,.48 if not role else .016).normalized()))
        me.normals_split_custom_set(normals)
        ob=bpy.data.objects.new('Granite pass',me)
        bpy.context.scene.collection.objects.link(ob)
        bpy.context.view_layer.objects.active=ob
        ob.select_set(True)
        bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(key+'.blend')),compress=True)
        bpy.ops.export_scene.gltf(filepath=str(OUT/(key+'.glb')),export_format='GLB',
                                  export_image_format='AUTO',use_selection=True,export_yup=True)

for key in sys.argv[sys.argv.index('--')+1:]:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    bpy.context.scene.unit_settings.system='METRIC'
    Outcrop(['007','007-medium','007-high'].index(key)).save(key)
