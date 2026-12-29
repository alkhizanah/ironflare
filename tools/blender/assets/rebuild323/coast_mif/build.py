"""Cycladic village architecture, Low. Run build.sh followed by one or more IDs."""
import bpy, json, random, sys
from pathlib import Path
from math import pi, cos, sin, tau
from mathutils import Vector
sys.path[:0]=[str(Path(__file__).resolve().parent),'/home/siduck/ssd/ironflare/mif-test/blender-user/scripts/addons']
from MifBlender.ops_create import op_create_mesh
from layout import *

def uv_rect(tex):
    if isinstance(tex,int):return (512*(tex%2),512*(tex//2),512)
    j=tiles.index(tex)
    if j<12:return (1024+256*(j%3),256*(j//3),256)
    return (1792+128*(j%2),128*((j-12)//2),128)

def polygon(pts,tex,uv=None):
    # +X right, +Y into the building, Z up. Local basis rotates per elevation.
    a,b,off=orient
    if uv is None:
        normal=(Vector(pts[1])-Vector(pts[0])).cross(Vector(pts[2])-Vector(pts[0]))
        omit=max(range(3),key=lambda i:abs(normal[i]))
        axes=[j for j in range(3) if j!=omit]
        def norm(axis):
            vals=[p[axis] for p in pts]
            d=max(vals)-min(vals)
            return [(x-min(vals))/max(d,.00001) for x in vals]
        uv=list(zip(*[norm(j) for j in axes]))
    ox,oy,w=uv_rect(tex)
    uvs.append([((ox+2.5+(w-5)*u)/2048,1-(oy+2.5+(w-5)*(1-v))/1024) for u,v in uv])
    face=[]
    for x,y,z in pts:
        p=(round(a*x-b*(y-off),6),round(b*x+a*(y-off),6),round(z,6))
        face.append(verts.setdefault(p,len(verts)))
    faces.append(face)

def front(x0,x1,y,z0,z1,m):
    polygon([(x0,y,z0),(x1,y,z0),(x1,y,z1),(x0,y,z1)],m)

def box(x0,x1,y0,y1,z0,z1,m,skip='',skin=None,top=1):
    pts=[(x,y,z) for z in (z0,z1) for x,y in ((x0,y0),(x1,y0),(x1,y1),(x0,y1))]
    if top!=1:
        for i in range(4,8):
            x,y,z=pts[i]
            pts[i]=(x*top+(x0+x1)*.5*(1-top),y*top+(y0+y1)*.5*(1-top),z)
    for side,ids in zip('frbltu',[(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7),(4,5,6,7),(3,2,1,0)]):
        if side not in skip:polygon([pts[j] for j in ids],skin if side=='f' and skin else m)

def shaft(start,end,r,m,n=6,r2=None,cap=False):
    a,b=Vector(start),Vector(end)
    axis=(b-a).normalized()
    v=axis.orthogonal().normalized()
    w=axis.cross(v)
    d=[v*cos(i*tau/n)+w*sin(i*tau/n) for i in range(n)]
    bottom=[a+p*r for p in d]
    top=[b+p*(r if r2 is None else r2) for p in d]
    for i in range(n):
        polygon([bottom[i-1],bottom[i],top[i],top[i-1]],m,[(0,0),(1,0),(1,1),(0,1)])
    if cap:polygon(top,m)
def rotate(i,dist=0):
    global orient
    orient=(*((1,0),(0,1),(-1,0),(0,-1))[i],dist)

def wall(i,span,h,ops):
    # A continuous UV layout crosses floors. Leave actual apertures for every return.
    def patch(pts):
        polygon([(u,0,v) for u,v in pts],i,[(u/(span*2)+.5,v/h) for u,v in pts])
    levels=sorted({0,h,*[e for _,_,z,_,b,r in ops for e in (z,z+b+r)]})
    for low,high in zip(levels,levels[1:]):
        left=-span
        for _,u,z,w,b,r in sorted(ops,key=lambda o:o[1]):
            if z<=low and high<=z+b+r+1e-6:
                patch([(left,low),(u-w/2,low),(u-w/2,high),(left,high)])
                left=u+w/2
        patch([(left,low),(span,low),(span,high),(left,high)])
    for kind,u,z,w,b,r in ops:
        left,right=u-w/2,u+w/2
        d=.275 if kind in ('d','u','b') else .225
        head=z+b
        reveal=[(left,head),(left,z),(right,z),(right,head)]
        if r:reveal.extend(archway(u,head,w/2,r,d,patch,kind))
        for j in range(len(reveal)):
            (x0,z0),(x1,z1)=reveal[j-1],reveal[j]
            polygon([(x0,0,z0),(x1,0,z1),(x1,d,z1),(x0,d,z0)],'recess')
        if kind in ('w','g','s'):
            window(kind,u,z,w,b,d)
        elif kind=='b':boat_gate(u,z,w,b,d)
        else:door(kind,u,z,w,b,d,r)
    for x in drains(k,i):
        box(x-.076,x+.076,-.12,.002,h-.22,h-.12,'sandstone','b')
        front(x-.048,x+.048,-.121,h-.20,h-.149,'tar')

def frame(x,z,w,h,d,t=.064):
    # Mortised casing, shadowed sides and a raised bottom rail.
    a=x-w*.5
    b=x+w*.5
    for u in (a,b-t):box(u,u+t,d-.059,d+.001,z,z+h,'paint','btu')
    for v in (z,z+h-t):box(a+t,b-t,d-.059,d+.001,v,v+t,'paint','blr')

def shutter(x,z,w,h,side,closed):
    # Projecting shutter leaf with two banks of angled louvers held by stiles.
    width=w*.485
    cx=x+side*(w*.5+width*.5+.072) if not closed else x+side*w*.245
    a=cx-width/2
    b=cx+width/2
    depth=-.041 if not closed else .029
    f=depth-.065
    box(a,b,depth-.018,depth+.016,z,z+h,'paint','f')
    front(a,b,depth-.018,z,z+h,'grille')
    for u in (a,b-.047):box(u,u+.047,f,depth-.018,z,z+h,'stile','b')
    for v in (z,z+h*.5-.034,z+h-.068):box(a+.047,b-.047,f,depth-.018,v,v+.068,'stile','blr')
    for bank in (0,1):
        l=z+.068+bank*(h*.5-.034)
        spacing=(h*.5-.102)/6
        for j in range(6):
            v=l+j*spacing
            polygon([(a+.047,f+.003,v),(b-.047,f+.003,v),(b-.047,depth-.021,v+spacing),(a+.047,depth-.021,v+spacing)],'slat')
    # Forged strap with rivets on the leaf and a separate pintle in the wall.
    sx=side if not closed else -side
    pin=cx-sx*(width/2+.021)
    for v in (z+.106,z+h-.121):
        box(pin-.018,pin+.018,f-.015,depth+.046,v-.052,v+.052,'iron','b')
        lo,hi=sorted((pin,pin+sx*.175))
        box(lo,hi,f-.009,f,v-.018,v+.018,'iron','blr','hinge')

def window(kind,x,z,w,h,d):
    a,b=x-w/2,x+w/2
    frame(x,z,w,h,d,.054)
    for u in (a,x):front(u,u+w*.5,d,z,z+h,'glass')
    box(x-.021,x+.021,d-.075,d,z+.054,z+h-.054,'stile','btu')
    box(a+.054,b-.054,d-.061,d-.024,z+h*.54,z+h*.54+.034,'paint','blr')
    box(a-.105,b+.105,-.154,.002,z-.089,z+.007,'sandstone','b')
    box(a-.073,b+.073,-.116,.001,z-.117,z-.089,'recess','bt')
    if kind in ('w','s'):
        for side in (-1,1):shutter(x,z+.014,w,h-.019,side,kind=='s')
def lamp(x,z):
    box(x-.037,x+.037,-.14,.005,z+.105,z+.145,'iron','b')
    box(x-.062,x+.062,-.202,-.078,z-.115,z+.068,'lamp','tu',top=1.23)
    box(x-.10,x+.10,-.24,-.04,z+.068,z+.15,'iron',top=.35)
    box(x-.075,x+.075,-.215,-.065,z-.15,z-.115,'iron','t')
    for u in (x-.064,x+.064):box(u-.008,u+.008,-.217,-.195,z-.115,z+.068,'iron','tu')
def door(kind,x,z,w,h,d,r):
    a,b=x-w*.5,x+w*.5
    frame(x,z,w,h,d)
    front(a,b,d,z,z+h,'door')
    # Raised moulding around six fielded panels.
    for left in (a+.135,x+.044):
        right=left+w*.5-.179
        for p,q in ((.075,.282),(.34,.51),(.57,.93)):
            low=z+p*h
            high=z+q*h
            box(left,right,d-.023,d,low,high,'stile','b','panel')
    handle=b-.148
    box(handle-.035,handle+.035,d-.048,d,z+.448*h,z+.52*h,'iron','b')
    shaft((handle,d-.048,z+.49*h),(handle,d-.12,z+.49*h),.023,'gold',7,.045,True)
    for v in (.19,.81):
        box(a+.042,a+.212,d-.066,d-.023,z+v*h-.024,z+v*h+.024,'iron','b','hinge')
    if kind=='d':
        box(a-.133,b+.133,-.154,.014,0,z+.006,'sandstone','bu')
        lamp(x+(.775 if x<0 else -.775),1.79 if not r else 1.59)
    else:
        landing(x,z,w)

def cornice(top):
    # Rounded outer lip, outward drip, low inner parapet and recessed roof terrace.
    for i in range(4):
        rotate(i)
        rings=[(2.14,top+.225),(2.19,top+.225),(2.2,top+.255),(2.193,top+.31),
               (2.165,top+.33),(1.955,top+.33),(1.936,top+.307),(1.936,top)]
        for j,((a,z),(b,v)) in enumerate(zip(rings,rings[1:])):
            polygon([(-a,-a,z),(a,-a,z),(b,-b,v),(-b,-b,v)],'recess' if j in (0,6) else 'trim')
    rotate(0)
    r=1.936
    polygon([(-r,-r,top),(r,-r,top),(r,r,top),(-r,r,top)],'roof')

def chimney(x,y,z):
    def course(size,a,b,m,t=1):
        box(x-size,x+size,y-size,y+size,z+a,z+b,m,'u',top=t)
    course(.36,0,.15,'sandstone',.88)
    course(.31,.14,1.008,'lime',.93)
    course(.351,1.,1.095,'trim',1.04)
    course(.19,1.095,1.257,'tar')
    for i in (-.233,.233):
        for j in (-.233,.233):
            box(x+i-.064,x+i+.064,y+j-.064,y+j+.064,z+1.095,z+1.255,'lime','tu')
    course(.38,1.245,1.307,'trim',.96)
    course(.365,1.307,1.4,'sandstone',.63)

def house():
    floors,spin,_=variants[k]
    for i in range(4):
        span,depth,h,ops=facade(k,i)
        rotate(i,depth)
        wall(i,span,h,ops)
    top=floors*3.3
    cornice(top)
    if k in (222,223):dome(top)
    else:chimney(1.3 if spin%2 else -1.3,1.5,top)
    if k in (216,219):garden(top)

def save():
    spec=json.loads((ROOT/'spec.json').read_text())[str(k)]
    lo=list(map(min,zip(*verts)))
    hi=list(map(max,zip(*verts)))
    pts=[[spec['lo'][j]+(p[j]-lo[j])/(hi[j]-lo[j])*(spec['hi'][j]-spec['lo'][j]) for j in range(3)] for p in verts]
    name=spec['asset'].split('/')[-1]
    m=bpy.data.materials.new(name+' | sunwashed limestone and joinery')
    m.use_nodes=True
    nt=m.node_tree
    tex=nt.nodes.new('ShaderNodeTexImage')
    im=bpy.data.images.load(str(TMP/f'{k}.png'));im.pack()
    tex.image=im
    tex.location=(-620,240)
    bs=nt.nodes.get('Principled BSDF')
    bs.inputs['Roughness'].default_value=.79
    bs.inputs['Specular IOR Level'].default_value=.21
    nt.links.new(tex.outputs[0],bs.inputs['Base Color'])
    bump=nt.nodes.new('ShaderNodeBump')
    bump.location=(-290,-180)
    bump.inputs['Distance'].default_value=.017
    bump.inputs['Strength'].default_value=.29
    nt.links.new(tex.outputs[0],bump.inputs['Height'])
    nt.links.new(bump.outputs[0],bs.inputs['Normal'])
    res=op_create_mesh(dict(name='Aegean | '+name,vertices=pts,faces=faces,uvs={'Limewash':uvs},
                            materials=[m.name],materialIndices=[0]*len(faces),smooth=False))
    assert not res.get('zeroAreaFaces'),res
    obj=bpy.data.objects[res['name']]
    mesh=obj.data
    mesh.calc_loop_triangles()
    n=len(mesh.loop_triangles)
    print('MIF',k,name,n,spec['cap'],lo,hi,flush=True)
    assert n<=spec['cap']
    path=ROOT/'mif'/f'{k}.blend'
    path.parent.mkdir(exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(path),compress=True)

for arg in sys.argv[sys.argv.index('--')+1:]:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    k=int(arg)
    assert k in variants
    verts={};faces=[];uvs=[]
    random.seed(k)
    if k in (206,210):barrel()
    else:house()
    save()
