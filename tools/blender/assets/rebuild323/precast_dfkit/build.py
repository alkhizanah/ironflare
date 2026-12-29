"""070. Six chamfered hollowcore planks with transverse dunnage and recessed bails."""
from pathlib import Path
import sys
sys.dont_write_bytecode=True
sys.path[:0]=[str(Path(__file__).resolve().parent.parent/p) for p in ('formwork_dfkit','pipes_dfkit')]
from sections import *
from concrete import *
from PIL import Image
from mathutils.geometry import tessellate_polygon
HOME=Path.home()/'ssd/tmp/precast_dfkit'
CAP=HOME/'sawcut.png'
MASK='Saw cut'
BORE=.057
class HollowCore(Atlas):
    def __init__(self):
        super().__init__(2048,{'Cast concrete':(.88,0.),MASK:(.89,0.),'Sawn pine':(.81,0.),'Galvanised loops':(.51,.52)},7082)
        for j,k in enumerate(('top','top2','underside')):
            self.add(k,0,j*351,2048,351,'Cast concrete')
        for j,k in enumerate(('fascia','fascia2','bevel','core')):
            self.add(k,0,1053+j*155,2048,155,'Cast concrete')
        self.add('rail',0,1673,1472,244,'Sawn pine')
        self.add('end',1472,1673,576,244,'Sawn pine')
        self.add('reveal',0,1917,1024,131,'Cast concrete')
        self.add('iron',1024,1917,1024,131,'Galvanised loops')
        self.roles['cut']=MASK
    def uv(self,k,u,v):
        if k=='cut':return ((4+u*1016)/1024,(4+v*248)/256)
        return super().uv(k,u,v)
    def paint(self,p):
        k,x,y=p.name,p.x,p.y
        if k=='rail':return wood(p,[143,102,63])
        if k=='end':return wood(p,[135,98,60],True)
        if k=='iron':return p.metal([71,62,53],.82)
        tone,chip=aggregate(p)
        if k=='core':
            depth=np.minimum(x,1-x)
            # Baked occlusion on the vertical inner walls keeps the edge-on openings dark.
            value=(133+54*np.exp(-depth*6.8))*(.48+.52*np.sin(tau*y)**2)
            return tint([15,7,0],value+tone*.52+4*p.noise(51,2))
        if k=='reveal':return tint([104,90,78],tone+14*p.b)
        rgb={'top':[201,190,177],'top2':[195,184,172],'underside':[157,148,138],
             'fascia':[177,164,149],'fascia2':[182,171,157],'bevel':[177,164,149]}[k]
        bleed=p.noise(65,4.6)*3.6+p.noise(120,27)*2.4
        wear=3.2*p.f-18*g(p.e,2)+14*g(p.e-3,2)
        # The two narrow bevels have different exposure to curing slurry.
        if k=='bevel':
            wear+=-10+17*g(y-.28,.2)-26*g(y-.83,.21)
        v=tint(rgb,tone*.86+bleed+wear)
        v=mix(v,tint([128,100,67],tone),sat((1.17*p.stain+.64*p.b-2.06)*.30))
        return mix(v,tint([87,73,58],tone),sat((p.stain+.67*p.m+2*g(p.e,3.9)-2.96)*2))
    def write(self,path):
        super().write(path)
        p=Material('face',1024,256,705)
        x,y=(p.x-.5)*.72,(.5-p.y)*.18
        r=np.hypot(np.minimum(abs(x),abs(abs(x)-.21)),y)
        tone,chip=aggregate(p,True)
        v=tint([146,132,115],tone*.78+5*p.d-12*p.m)
        v=mix(v,tint([113,81,48],tone*.81),chip*.86)
        v=mix(v,tint([222,213,201],tone*.31),sat((p.noise(3.6)-1.13)*2.86))
        v=mix(v,tint([104,99,91],tone*.57),sat((p.noise(4.1)-1.39)*3.2))
        bevel=sat((.064-r)/.0038)
        v=mix(v,tint([153,144,130],tone*.42-49*y/.06),bevel)
        v+=(-15*g(p.e,1.7)+16*g(p.e-4,1.6)-58*g(r-BORE,.0014))[:,:,None]
        alpha=sat((r-BORE)*1700+.5)
        Image.fromarray(np.dstack([np.clip(v,3,248),alpha*255]).astype('B')).save(CAP)

@bpy.app.handlers.persistent
def setup_endcaps(dummy):
    # Only the annulus around each cut is masked. All eighteen internal
    # passages have full-length, inward facing walls in every mesh.
    for m in bpy.context.active_object.data.materials:
        if not m.name.endswith(MASK):continue
        nodes=m.node_tree.nodes
        p=nodes.get('Principled BSDF')
        tex=p.inputs['Base Color'].links[0].from_node
        tex.image=bpy.data.images.load(str(CAP))
        tex.image.pack()
        alpha=nodes.new('ShaderNodeMath')
        alpha.operation='GREATER_THAN'
        alpha.inputs[1].default_value=.5
        alpha.location=(-247,-122)
        m.node_tree.links.new(tex.outputs['Alpha'],alpha.inputs[0])
        m.node_tree.links.new(alpha.outputs[0],p.inputs['Alpha'])
        m.use_backface_culling=False

def eye(m,x,y,z):
    amount=(3,4,6)[m.t]
    radius=.013
    crown=.846313715-radius
    path=[(-.093,z-.018,-1.,.32),(-.046,crown,-.59,1.),(.046,crown,.59,1.),(.093,z-.018,1.,.32)]
    if m.t:
        path=[(-.093,z-.018,-1.,.34),(-.059,crown-.014,-.74,.72),
              (-.042,crown,-.19,1.),(.042,crown,.19,1.),(.059,crown-.014,.74,.72),(.093,z-.018,1.,.34)]
    rings=[]
    for u,h,ox,oz in path:
        rings.append([V((x+u,y,h))+radius*(V((ox,0,oz))*cos(tau*j/amount)+Y*sin(tau*j/amount)) for j in range(amount)])
    for k,(a,b) in enumerate(zip(rings,rings[1:])):
        for j in range(amount):
            l=(j+1)%amount
            m.face('iron',[a[j],b[j],b[l],a[l]],None,
                   [(u/(len(path)-1),v/amount) for u,v in ((k,j),(k+1,j),(k+1,j+1),(k,j+1))],('eye',x,y))

def crown(m,k,a,b,y,z,w):
    loop=[V((x,y+dy,z)) for x,dy in ((a,-w),(b,-w),(b,w),(a,w))]
    holes=[]
    for c in (a+.5,b-.5):
        n=(4,8,12)[m.t]
        contour=[V((c+.153*cos(tau*j/n),y-.071*sin(tau*j/n),z)) for j in range(n)]
        holes.append(contour)
        center=V((c,y,z-.020))
        for j,p in enumerate(contour):
            q=contour[(j+1)%n]
            m.face('reveal',[p,q,center],Z,[(.5+(v.x-c)/.308,.5+(v.y-y)/.144) for v in (p,q,center)])
        eye(m,c,y,z)
    polys=[loop]+holes
    points=sum(polys,[])
    for tri in tessellate_polygon(polys):
        verts=[points[i] if isinstance(i,int) else i for i in tri]
        m.face(k,verts,Z,[((p.x-a)/(b-a),.5+(p.y-y)/(2*w)) for p in verts])

def plank(m,i,a,b,y,z):
    w=.36
    r=.017
    uv=[(-w+r,-.09),(w-r,-.09),(w,-.09+r),(w,.09-r),(w-r,.09),(-w+r,.09),(-w,.09-r),(-w,-.09+r)]
    for x,n in ((a,-X),(b,X)):
        m.face('cut',[(x,y+l,z+h) for l,h in uv],n,[(.5+l/.72,.5+h/.18) for l,h in uv])
    for j,((l,h),(ll,hh)) in enumerate(zip(uv,uv[1:]+uv[:1])):
        k={0:'underside',2:'fascia',4:'top',6:'fascia'}.get(j,'bevel')
        if i in (1,2,5) and k in ('fascia','top'):k+='2'
        if j==4 and i>=4:
            crown(m,k,a,b,y,z+.09,w-r)
            continue
        p=[(x,y+d,z+zz) for x,d,zz in ((a,l,h),(b,l,h),(b,ll,hh),(a,ll,hh))]
        m.face(k,p,V((0,hh-h,l-ll)),[(1-u if i%2 else u,1-v if j in (1,7) else v) for u,v in UV])
    n=(6,9,12)[m.t]
    rad=(BORE+.0004)/cos(pi/n)
    for d in (-.21,0,.21):
        pts=[V((0,rad*cos(tau*j/n),rad*sin(tau*j/n))) for j in range(n)]
        for j,u in enumerate(pts):
            v=pts[(j+1)%n]
            p=[V((x,y+d,z))+e for x,e in ((a,u),(b,u),(b,v),(a,v))]
            m.face('core',p,-u-v,[(0,j/n),(1,j/n),(1,(j+1)/n),(0,(j+1)/n)],('core',i,d))

def batten(m,x,h):
    if m.t<2:
        m.box('rail',x-.125,x+.125,-.72,.72,h,h+.08,'d' if h==0 or not m.t else '',{'f':'end','b':'end'},grain=1)
        return
    profile=[(-.118,0),(.118,0),(.125,.007),(.125,.073),(.118,.08),(-.118,.08),(-.125,.073),(-.125,.007)]
    for s in (-1,1):
        m.face('end',[(x+d,s*.72,h+z) for d,z in profile],s*Y,[(.5+d/.25,z/.08) for d,z in profile])
    for (d,z),(e,w) in zip(profile,profile[1:]+profile[:1]):
        m.face('rail',[(x+p,u,h+q) for p,u,q in ((d,-.72,z),(d,.72,z),(e,.72,w),(e,-.72,w))],V((w-z,0,d-e)))

def model(m):
    for level in range(3):
        h=level*.26
        for x in (-1.325,1.325):batten(m,x,h)
        a=(-2.004,-1.884,-2.004)[level]
        for side,y in enumerate((.38,-.38)):
            b=2.004 if level<2 else (1.904,1.004)[side]
            plank(m,2*level+side,a,b,y,h+.17)
    # The original short top plank ends 196 mm before the right bearer.
    # A packing block against its inner edge carries the shortened end.
    m.box('rail',.813,1.20,-.521,-.244,.52,.60,'dr',{'l':'end'},grain=0)

if __name__=='__main__':
    bpy.app.handlers.save_pre.append(setup_endcaps)
    try:build('070',(564,846,1128),model,HollowCore())
    finally:bpy.app.handlers.save_pre.remove(setup_endcaps)

