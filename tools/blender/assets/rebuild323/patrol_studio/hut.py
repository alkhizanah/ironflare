"""Construct 025 with Blender Studio. All wall coordinates are measured
along the elevation, outward from the center, and upward from local grade.
"""
from pathlib import Path
from math import sin,cos,pi,tau
from mathutils import Vector
from studio.ops import materials
from swatches import uv

vertices=[]
polys=[]
texcoords=[]
soft=[]
def place(p,side=0):
    u,d,z=p
    return ((u,-d,z),(d,u,z),(-u,d,z),(-d,-u,z))[side]

def vertex(p):
    vertices.append(Vector(p))
    return len(vertices)-1

def face(p,kind,st=None,side=0,blend=0):
    if st is None: st=((0,0),(1,0),(1,1),(0,1))
    polys.append([vertex(place(v,side)) for v in p])
    texcoords.extend(uv(kind,*tc) for tc in st)
    soft.append(blend)

def count():
    return sum(len(p)-2 for p in polys)

# A bevel-free cut end can use a different island from the longitudinal grain.
def block(side,x0,x1,d0,d1,z0,z1,kind='green',show='fblrtu',axis=None,cap=None,seed=0):
    assert x0<x1 and d0<d1 and z0<z1
    dims=(x1-x0,d1-d0,z1-z0)
    if axis is None:
        axis=dims.index(max(dims))
    corners=[(x,d,z) for z in (z0,z1) for d in (d0,d1) for x in (x0,x1)]
    coords=((0,0,0),(1,0,0),(0,1,0),(1,1,0),(0,0,1),(1,0,1),(0,1,1),(1,1,1))
    for tag,loop,normal in (('f',(2,3,7,6),1),('b',(1,0,4,5),1),('l',(0,2,6,4),0),
                            ('r',(3,1,5,7),0),('t',(6,7,5,4),2),('u',(0,1,3,2),2)):
        if tag not in show: continue
        text=cap if cap and normal==axis else kind
        axes=[i for i in range(3) if i!=normal]
        if axis==axes[1]:
            axes.reverse()
        row_count={'green':3,'door':3,'brown':3,'step':3}.get(text,1)
        row=seed%row_count
        frac=min(1.,max(.17,dims[axes[0]]/3.45)) if text!='step' and text!='end' else 1.
        start=(.5+.48*sin(seed*7.7+normal*2.3))*(1-frac)
        st=[(start+frac*coords[k][axes[0]],(row+.025+.95*coords[k][axes[1]])/row_count) for k in loop]
        face([corners[k] for k in loop],text,st,side)

def plate(side,x0,x1,d,z0,z1,name,st=None):
    face(((x0,d,z0),(x1,d,z0),(x1,d,z1),(x0,d,z1)),name,st,side)

def cyl(x,y,z0,z1,r,n,tex,r2=None):
    if r2 is None: r2=r
    def p(i,z,r):
        return (x+r*cos(tau*i/n),-y-r*sin(tau*i/n),z)
    for i in range(n):
        j=i+1
        if r2:
            face((p(i,z0,r),p(j,z0,r),p(j,z1,r2),p(i,z1,r2)),tex,
                 ((0,i/n),(0,j/n),(1,j/n),(1,i/n)))
        else:
            face((p(j,z0,r),p(i,z0,r),(x,-y,z1)),tex,((i/n,1),(j/n,1),((i+.5)/n,0)))
    if r2:
        a=range(n) if z1>z0 else reversed(range(n))
        angles=list(a)
        face([p(i,z1,r2) for i in angles],tex,[(.5+.48*cos(tau*i/n),.5+.48*sin(tau*i/n)) for i in angles])

# Recesses cut through the weatherboards, with actual returns and closed glazing.
# Narrow crop margins lie underneath the surrounds and corner posts.
def wall(side):
    door=side==0
    has_window=side!=2
    left,right=(-1.454,-.206) if door else (-.753,.753)
    bottom,top=(1.58,2.88) if door else (1.34,2.78)
    low,high=.162,3.311
    for j in range(17):
        z0=low+(high-low)*j/17
        z1=low+(high-low)*(j+1)/17
        spans=[(-1.91,.419),(1.641,1.91)] if door else [(-1.91,1.91)]
        if has_window and z0<top-.014 and z1>bottom+.018:
            spans=[(-1.91,left),(right,spans[0][1])]+spans[1:]
        lip=1.974+.004*sin(6.9*j+side*5)
        base=1.945
        path=[(base,z0,.001),(lip,z0,.035),(base,z1,1)]
        if tier:
            path.insert(1,(lip-.007,z0,.028))
            path[2]=(lip,z0+.011,.085)
        if tier==2:
            path.insert(-1,(base+.006,z1-.009,.948))
        for a,b in spans:
            u0,u1=(a+1.91)/3.82,(b+1.91)/3.82
            if side in (1,2): u0,u1=1-u0,1-u1
            k=(j+side*6)%17
            for (d,z,f),(e,t,g) in zip(path,path[1:]):
                face(((a,d,z),(b,d,z),(b,e,t),(a,e,t)),'wall',
                     [(u0,(k+f)/17),(u1,(k+f)/17),(u1,(k+g)/17),(u0,(k+g)/17)],side)
    # The insulated dark lining also closes the edges of the reveals.
    plate(side,-1.94,1.94,1.794,.11,3.329,'dark')
    if has_window:
        plate(side,left,right,1.941,top+.009,top+.185,'green')
        plate(side,left,right,1.941,bottom-.185,bottom-.046,'green')
        for a in (left-.01,right-.012):
            block(side,a,a+.021,1.798,1.952,bottom-.079,top+.09,'brown','lr')
        for z in (bottom-.04,top):
            block(side,left,right,1.808,1.959,z,z+.027,'dark','tu')
    # Exterior corner battens. Wrap one corner from each side.
    block(side,1.81,2.01,1.815,2.01,.138,3.314,'green','frlb',seed=side+28)
    if tier:
        block(side,1.812,1.838,2.002,2.024,.157,3.28,'green','frl',seed=side+41)
    if tier==2:
        block(side,-1.843,-1.806,1.995,2.017,.166,3.28,'green','frl',seed=side+8)
# The buried stone foundation is kept for hillside placements.
block(0,-1.983,1.983,-1.983,1.983,spec['lo'][2],.173,'brown','flrbt')
for s in range(4):
    wall(s)
    block(s,-2.011,2.011,1.96,2.008,.001,.166,'brown','ft',seed=8+s)
print('Siding',count())

def drift(side,x0,x1,d0,d1,z,height,steps,seed,depth=.32):
    # Open skirt seated into the supporting board. The wind scours the ends.
    rows=[]
    for j in range(steps+1):
        t=j/steps
        h=height*(.29+.71*sin(pi*t)**depth)*(.92+.13*sin(seed+15*t)+.086*sin(42*t+seed*6))
        x=x0+(x1-x0)*t
        outer=d1-.046*(2*t-1)**10+.015*sin(18*t+seed)
        if d1-d0<.1: outer=d1+.005*sin(t*15)
        path=[(d0-.006,h*.64),(.60*outer+.4*d0,h),(outer,h*.32),(outer-.005,-.003)]
        if height>.15:
            h*=.10+.90*sin(pi*t)**.23
            outer=d0+.018+(outer-d0-.018)*sin(pi*t)**.17
            path=[(d0-.02,h),(d0+.24*(outer-d0),h*.77),(outer,.0)]
        elif height<.04:
            outer-=.105+.089*sin(8*t+seed)
            path=[(d0,h*.46),(.33*outer+.67*d0,h),(outer,h*.32),(outer-.005,-.003)]
        if not tier and height<=.15: path.pop(2)
        rows.append([(x,d,z+y) for d,y in path])
    n=len(rows[0])-1
    for j in range(steps):
        for k in range(n):
            loop=((j,k),(j+1,k),(j+1,k+1),(j,k+1))[::-1]
            face([rows[a][b] for a,b in loop],'snow',[(a/steps,.15+.7*b/n) for a,b in loop],side)
    for i,row in enumerate((rows[0],rows[-1])):
        # Join the skirt end down to its supporting surface.
        p=row+[(row[0][0],row[0][1],z-.003)]
        if not i: p=p[::-1]
        face(p,'snow',[(.5+.42*cos(tau*j/len(p)),.5+.42*sin(tau*j/len(p))) for j in range(len(p))],side)

def window(side,cx,w,b,h):
    x0,x1=cx-w/2,cx+w/2
    t=b+h
    # Dark reveal and old green sash outside a single continuous reflection.
    plate(side,x0,x1,1.864,b-.009,t+.008,'glass',
          ((0,.092),(1,.092),(1,1),(0,1)) if not side else
          ((0,0),(1,0),(1,1),(0,1)) if side==3 else ((1,0),(0,0),(0,1),(1,1)))
    for j,x in enumerate((x0,x1)):
        block(side,x-.047,x+.047,1.842,2.016,b-.035,t+.04,'trim','flr',seed=j+side)
        if tier:
            a=x+.031 if not j else x-.058
            block(side,a,a+.028,1.881,2.032,b+.014,t-.028,'frame','flr',seed=j+4)
        if tier==2:
            block(side,x-.029,x+.029,2.013,2.036,b+.03,t-.015,'green','flr',seed=6+j)
    block(side,x0-.088,x1+.088,1.875,2.069,t-.026,t+.068,'trim','flrtu',seed=side)
    block(side,x0-.119,x1+.119,1.853,2.187,b-.101,b-.016,'trim','flrtu',seed=side+7)
    block(side,cx-.035,cx+.035,1.86,1.941,b-.019,t,'frame','flr',seed=side)
    if side!=0:
        block(side,x0+.025,x1-.025,1.861,1.944,b+h*.51-.034,b+h*.51+.034,'frame','ftu',seed=side)
    else:
        for j in range(5):
            z=t-.044-(j+1)*.137
            block(side,x0+.031,x1-.031,1.942,1.986,z,z+.108,'shutter','ftu',seed=j*3)
            if tier:
                block(side,x0+.035,x1-.035,1.979,1.998,z-.003,z+.013,'metal','fu',seed=j)
        for x in (x0+.046,x1-.067):
            block(side,x,x+.024,1.921,1.999,b+.044,t-.008,'shutter','flr',seed=11)
    if tier:
        block(side,x0-.075,x1+.075,1.979,2.144,b-.137,b-.09,'green','flur',seed=3+side)
        block(side,x0-.081,x1+.081,2.01,2.082,t+.059,t+.078,'metal','ftu',seed=8)
    drift(side,x0-.092,x1+.092,1.968,2.178,b-.015,.092,(5,8,11)[tier],side+11)
window(0,-.83,1.24,1.58,1.3)
window(1,0,1.5,1.34,1.44)
window(3,0,1.5,1.34,1.44)
print('With windows',count())

def doorway():
    # The outer lining projects beyond the clapboards. The red jamb is set
    # behind the face of the lining, and the boarded leaf is another 7 cm in.
    left,right=.527,1.533
    for a in (.393,1.594):
        block(0,a,a+.073,1.807,2.015,.139,3.32,'green','flr',seed=5)
    for i in range(7):
        x=.439+i*1.189/7
        block(0,x,x+.17,1.81,1.922,2.632,3.302,'door','f',seed=i)
    for i in range(7):
        x=left+i*(right-left)/7
        block(0,x,x+(right-left)/7-.004,1.8,1.83+.005*sin(i*3),.169,2.591,'door','flr',seed=17+i)
    for j,a in enumerate((.446,1.499)):
        block(0,a,a+.115,1.798,1.934,.17,2.558,'red','flr',seed=j+63)
    block(0,.403,1.657,1.805,1.969,2.538,2.686,'red','ftulr',seed=18)
    for i,z in enumerate((.501,1.951)):
        block(0,.602,1.465,1.826,1.882,z,z+.119,'green','flrtu',seed=i+12)
    block(0,1.367,1.441,1.831,1.882,1.192,1.499,'shutter','flrtu')
    block(0,1.385,1.43,1.865,1.953,1.371,1.42,'shutter','flrtu')
    block(0,1.235,1.431,1.941,1.981,1.376,1.415,'shutter','flrtu')
    if tier:
        for z in (.55,2.015):
            for x in (.649,1.409):
                block(0,x-.011,x+.011,1.88,1.89,z-.012,z+.012,'metal','ftu')
        for x in (.453,1.578):
            block(0,x,x+.022,1.928,1.944,.176,2.54,'red','flr')
        block(0,.42,1.648,1.96,1.979,2.645,2.676,'red','ftu')
        block(0,1.393,1.419,1.881,1.889,1.26,1.312,'dark','f')
        for x in (.463,1.578):
            plate(0,x,x+.017,1.972,2.584,2.601,'metal')
        for z in (1.222,1.457):
            plate(0,1.395,1.411,1.883,z,z+.018,'dark')
    if tier==2:
        for j in range(1,7):
            x=left+j*(right-left)/7
            block(0,x-.012,x+.006,1.82,1.846,.181,2.538,'door','flr',seed=j)
        for a in (.482,1.536):
            for z in (.344,2.311):
                plate(0,a,a+.015,1.936,z,z+.015,'metal')
        for z in (.455,1.925):
            block(0,.572,.754,1.838,1.903,z+.063,z+.132,'metal','flrtu')
            block(0,.564,.595,1.866,1.928,z+.046,z+.151,'metal','flrtu')
    # The three exposed treads are worn in the center, with short frozen
    # sections at the two ends and a dark compressed riser against the ground.
    block(0,.347,1.712,1.864,2.416,0,.132,'brown','flrt')
    for i in range(3):
        a=1.85+i*.2
        block(0,.316,1.744,a,min(a+.199,-spec['lo'][1]),.126,.184,'step','flrt',axis=0,seed=i)
    if tier:
        for j,x in enumerate((.318,1.632)):
            drift(0,x,x+.118,1.978,2.366,.184,.034,(2,3,4)[tier],j+8)
doorway()
drift(0,-1.787,-.092,1.939,2.308,.0,.28,(6,8,12)[tier],1,1.6)
drift(1,-1.475,1.123,1.938,2.304,.0,.251,(6,8,12)[tier],12,2.4)
print('With entry',count())

def eaves():
    w=spec['hi'][0]
    a=w-.006
    block(0,-a,a,-a,a,3.284,3.437,'trim','flrbu')
    block(0,-w,w,-w,w,3.437,3.48,'metal','flrbt')
    for side in range(4):
        # The ends project individually from the sheltered, dark soffit.
        n=6 if side%2 else 7
        edge=(2.416,2.364,2.376,2.364)[side]
        for i in range(n):
            a=(-2.16+i*.72) if n==7 else (-2.08+i*.832)
            base=2.226 if side%2 and i in (0,n-1) else 1.922
            block(side,a-.071,a+.071,base,edge,3.145+.003*(side%2),3.289,
                  'brown','flru',axis=1,cap='end',seed=i)
        if tier:
            block(side,-w,w,w-.026,w-.001,3.415,3.433,'green','fu',seed=14)
            block(side,-w+.003,w-.003,2.231,2.32,3.262,3.284,'green','fu',seed=14)
        if tier==2:
            block(side,-w,w,w-.014,w-.002,3.479,3.492,'metal','ft',seed=7)
    for i,x in enumerate((-1.89,-1.741,-1.584,-1.313,-1.157,-.986,-.623,-.467,-.272,-.127)):
        h=(.182,.379,.163,.261,.214,.113,.246,.183,.129,.206)[i]
        cyl(x,-2.323,3.301,3.284-h,.009+.012*h,(3,4,5)[tier],'ice',0)
eaves()

def mast():
    cyl(1.35,1.55,3.571,spec['hi'][2],.035,(6,8,10)[tier],'metal')
    block(0,1.19,1.25,-1.6,-1.5,4.74,4.98,'metal')
    block(0,1.22,1.35,-1.58,-1.52,4.85,4.9,'metal','fbtu')
    if tier:
        cyl(1.35,1.55,3.652,3.792,.067,8,'metal')
    if tier==2:
        cyl(1.35,1.55,4.828,4.918,.047,8,'dark')
mast()
print('With fascia',count())

def roof():
    # Crusted snow drapes over a shallow pitched core with a scalloped
    # ablation edge set back from the rolled flashing and exposed end blocks.
    edges=(5,7,11)[tier]
    rows=[]
    rings=[(2.365,3.464,.012),(2.312,3.594,.031),(2.142,3.678,.047)]
    if tier:
        rings.append((1.552,3.7,.033))
    if tier==2:
        rings.insert(2,(2.248,3.641,.029))
    for j,(r,h,amp) in enumerate(rings):
        p=[]
        for s in range(4):
            for i in range(edges):
                q=s+i/edges
                a=i/edges*2-1
                drift=sin(10*q+.2*j)+.53*sin(31*q+1.7*j)+.23*cos(77*q)
                corner=.029*(abs(a)**12)
                d=min(2.374,r-corner+.011*drift)
                z=h+amp*(drift*.68+.34*cos(q*5))-.62*corner
                x,y,z=place((a*d,d,z),s)
                p.append((x,-y,z))
        rows.append(p)
    def uv_snow(p):
        x,d,z=p
        return .5+x*.204,.5-d*.204
    for j,(a,b) in enumerate(zip(rows,rows[1:])):
        for i in range(len(a)):
            pts=(a[i-1],a[i],b[i],b[i-1])
            # Change projection at the lip to retain real snow grain on the
            # near-vertical crust instead of stretching the roof texels down.
            if j==0:
                t0=((i-1)%edges)/edges
                t1=t0+1/edges
                tc=[(t0,.33),(t1,.33),(t1,.391),(t0,.391)]
            else:
                tc=list(map(uv_snow,pts))
            face(pts,'snow',tc,blend=.79)
    for i in range(len(rows[-1])):
        pts=(rows[-1][i-1],rows[-1][i],(.24,.49,3.742))
        face(pts,'snow',list(map(uv_snow,pts)),blend=.91)
roof()
print('Total',count())
mesh=bpy.data.meshes.new('Ski patrol | worn clapboards')
assert count()<=(1439,2158,2878)[tier],count()
mesh.from_pydata(vertices,[],polys)
mesh.update()
assert not mesh.validate()
obj=bpy.data.objects.new('Patrol 025 | Alpine shelter',mesh)
bpy.context.scene.collection.objects.link(obj)
layer=mesh.uv_layers.new()
assert len(layer.data)==len(texcoords)
for j,t in enumerate(texcoords):
    layer.data[j].uv=t
sums={}
for f,w in zip(mesh.polygons,soft):
    if w:
        for j in f.vertices:
            key=tuple(vertices[j])
            sums.setdefault(key,Vector())
            sums[key]+=f.normal
normals=[]
for f,w in zip(mesh.polygons,soft):
    f.use_smooth=True
    for j in f.vertices:
        n=f.normal
        if w:
            n=n.lerp(sums[tuple(vertices[j])].normalized(),w).normalized()
        normals.append(n)
mesh.normals_split_custom_set(normals)
mat=materials.build_material('Patrol | old spruce and snow','paper',overrides={
    'Roughness':.84,'Specular IOR Level':.16})[0]
tree=mat.node_tree
bsdf=tree.nodes['Principled BSDF']
paint=tree.nodes.new('ShaderNodeTexImage')
paint.location=(-550,240)
paint.image=bpy.data.images.load(str(Path(work)/'patrol.jpg'))
paint.image.pack()
tree.links.new(paint.outputs['Color'],bsdf.inputs['Base Color'])
mesh.materials.append(mat)
mesh.update()
