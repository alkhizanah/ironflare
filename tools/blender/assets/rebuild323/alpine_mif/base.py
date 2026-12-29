"""Valley station. Run base_paint.py, then Blender -P base.py -- 004 004-medium 004-high."""
import sys,json,random
from pathlib import Path
from math import sin,cos,tau,pi
import bpy
from mathutils import Vector as V
sys.path.insert(0,'/home/siduck/ssd/ironflare/mif-test/blender-user/scripts/addons')
from MifBlender.ops_create import op_create_mesh
from MifBlender.ops_mesh import op_clean_mesh

OUT=Path('/home/siduck/ssd/ironflare/rebuild323/mif')
SPEC=json.loads((OUT.parent/'spec.json').read_text())['004']
D=Path('/home/siduck/ssd/tmp/base_mif_004')
X,Y,Z=V((1,0,0)),V((0,1,0)),V((0,0,1))
RECT=[(.002,.002),(.998,.002),(.998,.998),(.002,.998)]
SIGNS=(-1,1)
U=random.uniform

def material(name):
    mat=bpy.data.materials.new('Terminal | '+name)
    mat.use_nodes=True
    tree=mat.node_tree
    node=tree.nodes.new('ShaderNodeTexImage')
    node.image=bpy.data.images.load(str(D/(name+'.jpg')))
    node.image.pack()
    node.location=(-520,270)
    bs=tree.nodes.get('Principled BSDF')
    bs.inputs['Roughness'].default_value={'Marine':.50,'Flange':.43,'Bearing':.44,'Spun':.39,'Iron':.51,'Glazing':.30,'Snow':.62,'Cornice':.65}.get(name,.78)
    bs.inputs['Metallic'].default_value={'Spun':.51,'Iron':.29,'Marine':.26,'Rope':.31,'Flange':.22,'Bearing':.31}.get(name,0)
    bs.inputs['Specular IOR Level'].default_value=.19
    tree.links.new(node.outputs[0],bs.inputs['Base Color'])
    return mat.name

def index(p):
    k=tuple(p)
    if k not in cache:
        cache[k]=len(vertices)
        vertices.append(p)
    return cache[k]

def face(points,mat,axis=None,uv=None):
    p=list(map(V,points))
    if uv is None:
        n=(p[1]-p[0]).cross(p[2]-p[0]).normalized()
        along=axis if axis is not None else Z
        across=along.cross(n).normalized()
        if across.length<.25:across=(X if abs(n.x)<.9 else Y).cross(n).normalized()
        along=n.cross(across)
        scale={'Fir':1.81,'Dark':2.32,'Boards':2.31,'Snow':5.6,'Cornice':3.42}.get(mat,1.47)
        length={'Fir':4.18,'Dark':3.7,'Boards':4.52,'Snow':5.6}.get(mat,scale)
        uv=[(.323+q.dot(across)/scale,.047+q.dot(along)/length) for q in p]
        if mat in ('Boards','Apron') and abs(n.x)>.97:
            uv=[((3.3-q.z)/3.4,(q.y+3.81)/7.62) for q in p]
        if mat=='Snow' and abs(n.z)>.66:
            uv=[(.5+q.x/15.4,.5+q.y/9.2) for q in p]
    faces.append([index(q) for q in p])
    slots.append(materials.setdefault(mat,len(materials)))
    uvs.append(uv)

def panel(points,mat,normal):
    a,b,c=map(V,points[:3])
    if (b-a).cross(c-a).dot(normal)<0:points=[points[i] for i in (1,0,3,2)]
    face(points,mat,uv=RECT)

def plinth(a,b,w,d,mat,guide=Z,cut=0,caps=True):
    a,b=V(a),V(b)
    k=(b-a).normalized()
    i=guide.cross(k).normalized()
    if i.length<.1:i=(Y if abs(k.y)<.95 else X).cross(k).normalized()
    j=k.cross(i)
    x,y=w*.5,d*.5
    rect=[(-x,-y),(x,-y),(x,y),(-x,y)]
    if cut:
        rect=[(-x+cut,-y),(x-cut,-y),(x,-y+cut),(x,y-cut),(x-cut,y),(-x+cut,y),(-x,y-cut),(-x,-y+cut)]
    lower=[a+i*t+j*s for t,s in rect]
    upper=[b+i*t+j*s for t,s in rect]
    for t in range(len(rect)):
        face([lower[t-1],lower[t],upper[t],upper[t-1]],mat,k)
    if caps:
        face(lower[::-1],mat)
        face(upper,mat)

def box(x,y,z,w,d,h,m,cut=0,caps=True):
    if w>max(d,h):plinth((x-w/2,y,z),(x+w/2,y,z),d,h,m,Z,cut,caps)
    elif d>h:plinth((x,y-d/2,z),(x,y+d/2,z),w,h,m,Z,cut,caps)
    else:plinth((x,y,z-h/2),(x,y,z+h/2),w,d,m,Z,cut,caps)

def turn(c,axis,profile,finish,n,close=False,caps=False):
    # Profiles are listed counterclockwise in (radius,height). The horizontal
    # wheel and the two upright guides share the same machined groove.
    c=V(c)
    i=Y if abs(axis.x)>.8 else X
    j=axis.cross(i)
    steps=[i*cos(k*tau/n)+j*sin(k*tau/n) for k in range(n)]
    rings=[[c+axis*h+s*r for s in steps] for r,h in profile]
    if close:rings.append(rings[0])
    for section,(a,b,m) in enumerate(zip(rings,rings[1:],finish)):
        for k in range(n):
            u0,u1=k/n,(k+1)/n
            l=(k+1)%n
            uv=None
            if m=='Flange':
                # Circumferential machined edge and enamel wear are registered to the groove.
                v0,v1=(.015,.985) if section==0 else (.985,.015)
                uv=[(u0*6,v0),(u1*6,v0),(u1*6,v1),(u0*6,v1)]
            if m=='Schist':
                uv=[(u0*2,.063),(u1*2,.063),(u1*2,.96),(u0*2,.96)]
            face([a[k],a[l],b[l],b[k]],m,axis,uv)
    if caps:
        face(rings[0][::-1],finish[0])
        face(rings[-1],finish[-1])

def tube(a,b,r,m,n=6,caps=False,r2=None):
    a,b=V(a),V(b)
    axis=(b-a).normalized()
    if abs(axis.x)<.001 or abs(axis.x)>.999:
        turn(a,axis,[(r,0),(r if r2 is None else r2,(b-a).length)],[m],n,caps=caps)
    else:
        plinth(a,b,2*r,2*r,m,caps=caps)

def drift(c,rx,ry,h,n):
    a=[];b=[]
    for k in range(n):
        t=tau*k/n+U(-.12,.12)
        v=V((rx*cos(t),ry*sin(t),0))*U(.91,1.03)
        a.append(V(c)+v-Z*h*.07)
        b.append(V(c)+v*U(.57,.87)+Z*h*U(.38,.81))
    for k in range(n):
        face([a[k-1],a[k],b[k],b[k-1]],'Snow')
        face([b[k-1],b[k],V(c)+Z*h],'Snow')

def fastener(x,y,z,w,h,s):
    panel([(x+i*w/2,y,z+j*h/2) for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]],'Plate',Y*s)

GAUGE=1.82*1.3
AXLE_Y=5.25
AXLE_Z=9.608
RUN=AXLE_Y-.472
# Outgoing #032 center, in station space, per alpinelift.zig after base rotation.
EXIT=(6.,10.08)
DEFLECT=RUN-.379

def reeve(s):
    # Match the existing horizontal groove without pointing the rope at a
    # tower leg. The inside fairlead turns the haul line up the clear slot
    # between the rear overhang and crosshead, then over the upper sheave.
    steps=[3,4,5][tier]
    rings=[]
    def ring(x,y,z,a,r):
        v=(Z*cos(a)-Y*sin(a))
        i=-X
        # The upper terminal has 28 mm of overhead clearance. Preserve the
        # center of the span with its encased upper strand at full height.
        center=V((s*x,y,z))
        rings.append([center-i*r,center-v*r,center+i*r,center+v*r])
    ring(2.42,-1.75,1.94,0,.063)
    ring(2.42,-.55,1.94,0,.056)
    for i in range(steps+1):
        a=i*pi/(2*steps)
        ring(GAUGE,DEFLECT+.379*sin(a),2.319-.379*cos(a),a,.04)
    for i in range(steps+1):
        a=pi*.5*(1-i/steps)
        ring(GAUGE,AXLE_Y-.472*sin(a),AXLE_Z+.472*cos(a),a,.028)
    ring(GAUGE,*EXIT,0,.028)
    for a,b in zip(rings,rings[1:]):
        for k in range(4):
            face([a[k-1],a[k],b[k],b[k-1]],'Rope',uv=RECT)
    # Lower turning roller: shoulders emerge on opposite sides of the rope,
    # spindle retained by each bracket on the 2.37 m cross tie.
    x=GAUGE*s
    c=V((x,DEFLECT,2.319))
    n=[8,10,12][tier]
    turn(c,X,[(.338,-.115),(.338,.115)],['Bearing'],n,caps=True)
    for t in SIGNS:
        xx=x+t*.143
        plinth((xx,DEFLECT-.067,2.319),(xx,5.546,2.37),.07,.138,'Iron',Z,0,False)
    tube(c-X*.206,c+X*.206,.082,'Spun',5,True)

def bullwheel():
    c=V((0,-1.75,1.94))
    n=[24,32,40][tier]
    # Keep the 2.35 m pitch seat. Thicker rolled lips stand proud of the
    # 2.42 m tangent wire, and a dished six-arm spider hangs below it.
    profile=[(2.485,-.195),(2.485,-.071),(2.35,-.060),(2.35,.060),
             (2.485,.071),(2.485,.195),(2.115,.195),(2.115,-.195)]
    turn(c,Z,profile,['Flange','Spun','Coal','Spun','Flange','Spun','Marine','Spun'],n,True)
    for k in range(6):
        a=(k+.083)*tau/6
        u=V((cos(a),sin(a),0))
        root=c+u*.39-Z*.36
        head=c+u*2.17-Z*.102
        plinth(root,head,.264,.19,'Marine',Z,0,False)
        if tier:
            for s in SIGNS:
                plinth(root+Z*(s*.093),head+Z*(s*.093),.34,.032,'Spun',Z,0,False)
    for s in SIGNS:reeve(s)
    for k in range(n//2):
        a=pi+k*tau/n
        b=pi+(k+1)*tau/n
        def rim(t,z,r):return c+V((cos(t)*r,sin(t)*r,z))
        half=[(2.352,-.061),(2.483,0),(2.352,.061)]
        for (r,z),(r2,z2) in zip(half,half[1:]):
            face([rim(a,z,r),rim(b,z,r),rim(b,z2,r2),rim(a,z2,r2)],'Rope')
    n=[9,12,16][tier]
    turn(c,Z,[(1.136,-1.805),(.858,-.69)],['Schist'],n,caps=True)
    turn(c,Z,[(.768,-.694),(.768,-.593),(.474,-.592),(.474,-.478),(.624,-.478),(.624,-.233),(.232,-.233),(.232,1.335)],
         ['Bearing','Spun','Bearing','Spun','Bearing','Spun','Bearing'],n)
    box(0,-1.75,3.238,12.26,.275,.254,'Dark',caps=False)
    if tier==2:
        for k in range(6):
            a=(k+.083)*tau/6
            u=V((cos(a),sin(a),0))
            # Web stiffeners under the six spoke roots.
            plinth(c+u*.451-Z*.448,c+u*1.272-Z*.253,.119,.089,'Bearing',Z,0,False)
    if tier:
        for k in range(8):
            p=c+V((.689*cos(k*tau/8),.689*sin(k*tau/8),-.596))
            tube(p,p+Z*.074,.059,'Spun',5,caps=True)
        tube(c+Z*.598,c+Z*.68,.302,'Spun',n)

def sheave(s):
    c=V((s*GAUGE,AXLE_Y,AXLE_Z))
    n=[12,16,20][tier]
    prof=[(.50,-.105),(.444,-.034),(.444,.034),(.50,.105),(.355,.105),(.355,-.105)]
    turn(c,X,prof,['Marine','Coal','Marine','Marine','Iron','Marine'],n,close=True)
    tube(c-X*.326,c+X*.326,.118,'Spun',6 if not tier else 8,True)
    for k in range(2):
        a=k*pi*.5+.34
        v=Y*cos(a)+Z*sin(a)
        plinth(c-v*.392,c+v*.392,.082,.098,'Iron',X,0,False)
    # The two cheek plates also carry the last guide roller, directly under
    # the junction with the first #032 span. Keep the haul corridor clear.
    guide=V((c.x,5.87,10.052-.106))
    tube(guide-X*.169,guide+X*.169,.106,'Bearing',4 if not tier else 8)
    for q in SIGNS:
        yz=[(5.134,8.885),(5.366,8.885),(5.366,9.511),
            (5.984,9.803),(5.984,10.106),(5.134,9.801)]
        left,right=([V((c.x+q*.198+t*.0535,y,z)) for y,z in yz] for t in SIGNS)
        face(left[::-1],'Iron',Z)
        face(right,'Iron',Z)
        for k in (2,3,4,5,0): # Bottom seated inside the crosshead.
            face([left[k-1],left[k],right[k],right[k-1]],'Iron',X)
        if tier:tube(c+X*(q*.239),c+X*(q*.274),.158,'Iron',7,True)
    if tier==2:
        for q in SIGNS:
            tube(c+X*(q*.33),c+X*(q*.37),.076,'Spun',6,True)

def roof_stay(s,x,y,z,r):
    # Each inclined socket is centred on the stay, with the flashing skirt
    # sunk into the snow and the raised, bolted cap parallel to the roof.
    upper=V((s*x,5.216,8.79))
    foot=V((s*x,y,z))
    tube(upper,foot,r,'Rope',4)
    rise=(upper-foot)/(upper.z-foot.z)
    slope=3.377/7.418
    snow_z=6.926-x*slope-.051*(x-.178)/7.1
    def shoe(d,w,h):
        center=foot+rise*(snow_z-z+d)
        return [center+(X-Z*(s*slope))*(u*w)+Y*(v*h)
                for u,v in ((-1,-1),(1,-1),(1,1),(-1,1))]
    skirt=shoe(-.077,.237,.274)
    cap=shoe(.167,.129,.157)
    for k in range(4):
        face([skirt[k-1],skirt[k],cap[k],cap[k-1]],'Iron' if k%2 else 'Coal')
    face(cap,'Plate',uv=RECT)

def trestle():
    # Preserve the original concrete footing and sheave datums. Rake the
    # steel over the rear of each pad, retaining a clear 4.78 m line slot.
    def span(z):return 3.18-(z-.322)*.195
    def y(z):return 5.25+.484*(8.85-z)/8.44
    for s in SIGNS:
        box(s*3.144,5.24993,-.316,1.261,1.6,1.368,'Footing',.097)
        box(s*3.144,5.611,.418,.785,.819,.122,'Iron')
        plinth((s*span(.412),y(.412),.412),(s*span(8.85),5.25,8.85),.389,.425,'Iron',Y,.041 if tier else 0)
        drift((s*3.144,5.186,.364),.538,.411,.17,7+tier)
        if tier:
            for q in SIGNS:
                plinth((s*span(.429)+q*.18,y(.429),.429),(s*span(8.83)+q*.18,y(8.83),8.83),.047,.484,'Spun',Y,0,False)
        for z in [2.37,4.86,7.07]:
            fastener(s*span(z),y(z)+.247,z,.318,.373,1)
        plinth((s*span(2.37),y(2.37),2.37),(0,y(4.86),4.86),.171,.183,'Iron',Y,0,False)
        # Paired tie stays run from headstock lugs to the roof trusses.
        roof_stay(s,2.087,.84,5.79,.05)
        roof_stay(s,2.681,2.68,5.48,.045)
        for x in (2.087,2.681):
            fastener(s*x,4.946,8.787,.147,.218,-1)
        sheave(s)
    for z in [2.37,4.86,7.07]:
        box(0,y(z),z,span(z)*2,.267,.226,'Iron',caps=False)
    box(0,5.25,8.758,5.91,.595,.423,'Bearing',.043)
    for s in SIGNS:
        fastener(GAUGE*s,5.553,8.75,.354,.356,1)
        fastener(GAUGE*s,4.947,8.75,.354,.356,-1)
    if tier==2:
        for z in [2.37,4.86,7.07]:
            for s in SIGNS:
                box(0,y(z),z+s*.11,span(z)*2,.316,.044,'Spun',caps=False)
        for s in SIGNS:
            for t in SIGNS:
                tube((s*3.144+t*.257,5.86,.459),(s*3.144+t*.257,5.86,.526),.049,'Spun',6,True)

def windows(s):
    x=s*6.153
    # Continuous weatherboarding. Four inset boxes carry both faces of the glazing.
    box(x,0,1.707,.224,7.413,3.07,'Apron')
    for i in range(4):
        y=(i-1.5)*1.743
        z=1.871
        for q in SIGNS:
            c=V((x+s*q*.124,y,z))
            corners=[c+j*Y*.716+k*Z*.637 for j,k in [(-1,-1),(1,-1),(1,1),(-1,1)]]
            panel(corners,'Glazing',X*s*q)
        for j in SIGNS:
            box(x+s*.015,y+j*.728,z,.347,.111,1.374,'Fir',caps=False)
            box(x+s*.019,y,z+j*.648,.375,1.573,.112,'Fir')
            if tier==2:
                box(x+s*.218,y,z+j*.648,.042,1.515,.048,'Dark',caps=False)
        if tier:
            box(x+s*.151,y,z,.066,.054,1.25,'Fir',caps=False)
            box(x+s*.15,y,z,.064,1.43,.054,'Fir',caps=False)
        if tier==2:
            drift((x+s*.185,y,1.286),.069,.691,.053,7)
    box(x-s*.145,0,1.086,.203,7.214,.13,'Fir')
    if tier:
        for y in [-1.74,0,1.74]:
            box(x-s*.196,y,1.764,.19,.175,2.87,'Dark',caps=False)

def sign(s):
    y=s*3.819
    tri=[(-6.447,y,3.241),(6.447,y,3.241),(6.447,y,3.425),(0,y,6.366),(-6.447,y,3.425)]
    face(tri if s<0 else tri[::-1],'Boards',Z)
    face([(a,b-s*.093,c) for a,b,c in (tri[::-1] if s<0 else tri)],'Dark',Z)
    box(0,y,3.208,12.91,.288,.23,'Dark')
    # The rear truss crosses plain weatherboarding, leaving the plaque
    # only above the public boarding entrance.
    if s>0:return
    # Small mountain enamel sign, mechanically captured by four timber mouldings.
    panel([(i*1.772,y+s*.131,4.39+j*.442) for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]],'Peaks',Y*s)
    for i in SIGNS:
        box(0,y+s*.119,4.39+i*.46,3.782,.194,.112,'Fir')
        box(i*1.787,y+s*.119,4.39,.126,.19,.846,'Fir',caps=False)
    if tier==2:
        for i in SIGNS:
            for j in SIGNS:
                a=V((i*1.78,y+s*.216,4.39+j*.455))
                tube(a,a+Y*(s*.023),.029,'Spun',6,True)

def structure():
    box(0,0,-.41655,12.928,8.002,1.1671,'Footing')
    panel([(-6.461,-4,.169),(6.461,-4,.169),(6.461,4,.169),(-6.461,4,.169)],'Ice',Z)
    for s in SIGNS:
        windows(s)
        sign(s)
        box(s*6.173,0,3.243,.363,8.274,.306,'Dark')
        for k in SIGNS:
            x=s*6.139
            y=k*3.724
            box(x,y,.256,.826,.847,.56,'Footing',.046)
            box(x,y,.609,.662,.68,.235,'Iron')
            # Both ends are mortised into the metal shoe and roof beam.
            box(x,y,1.96,.59,.595,2.633,'Fir',.042 if tier else 0,caps=False)
            fastener(x,y+k*.306,2.911,.347,.374,k)
            fastener(x,y+k*.342,.618,.487,.181,k)
            plinth((x,y,2.087),(s*4.872,y,3.137),.246,.247,'Fir',Y,0,False)
            if tier:
                plinth((x,y,2.394),(s*7.139,y,2.968),.19,.217,'Dark',Y,0,False)
                box(x,y,.77,.621,.623,.047,'Spun')
                plinth((x,y,2.118),(x,k*2.729,3.186),.185,.208,'Dark',X,0,False)
    drift((6.418,-.967,-.012),.807,2.657,.714,10+tier*4)
    drift((6.338,1.365,-.023),.597,1.739,.443,7+tier*4)
    if tier:
        drift((-6.312,2.673,.003),.512,1.38,.38,7+tier*2)

def roof():
    # A folded fascia mitred at the center, with an irregular rolled lip on
    # all four sides of the snow mantle. The ridge is continuous across sections.
    n=[7,12,17][tier]
    rng=random.Random(195)
    crest=[6.965+rng.uniform(-.031,.049) for _ in range(n+1)]
    for s in SIGNS:
        yf,yb=-4.369,4.369
        sh=V((s*7.418,0,-3.377))
        def point(t,y,z=0):
            return V((0,y,6.368+z))+t*sh
        a=[point(0,yf),point(1,yf),point(1,yb),point(0,yb)]
        if s<0:a.reverse()
        b=[p-.206*Z for p in a]
        face(b[::-1],'Boards',Y)
        for k in range(3):face([b[k],b[k+1],a[k+1],a[k]],'Dark',sh.normalized())
        for y in [yf+.034,yb-.034]:
            plinth(point(.003,y,-.107),point(.995,y,-.107),.204,.213,'Fir',Y)
            plinth(point(.004,y,-.214),point(.993,y,-.214),.055,.231,'Dark',Y)
        box(s*7.384,0,2.873,.157,8.821,.227,'Fir')
        # The short edge rolls down onto the fascia but never hides it.
        strips=[]
        for i in range(n+1):
            y=yf+(yb-yf)*i/n
            end=i in (0,n)
            j=1 if i else -1
            y0=y+j*.132 if end else y
            high=U(.444,.554)
            lip=7.57259 if i==n//2 else U(7.464,7.559)
            strips.append([V((0,y0,crest[i])),point(.024,y0,.558),point(.981,y0,high),V((s*lip,y0,3.165+U(-.061,.117))),point(1,y,-.013)])
        for a,b in zip(strips,strips[1:]):
            for k in range(len(a)-1):
                poly=[a[k],a[k+1],b[k+1],b[k]]
                if k<2:
                    face(poly if s>0 else poly[::-1],'Snow',Y)
                else:
                    # Wrap a pale crest and a shaded base over the rolled eave.
                    v0,v1=(.995,.41) if k==2 else (.41,.008)
                    u0,u1=a[k].y/3.39,b[k].y/3.39
                    uv=[(u0,v0),(u0,v1),(u1,v1),(u1,v0)]
                    face(poly if s>0 else poly[::-1],'Cornice',Y,uv if s>0 else uv[::-1])
        for side,row in zip(SIGNS,[strips[0],strips[-1]]):
            # Irregular snow relief follows the overhanging barge boards.
            y=side*4.369
            # Rounded cap with a slightly wind-scalloped drip line in front
            # of the darker lower crust. The back and front sag independently.
            row_a=[]
            steps=[10,12,15][tier]
            for k in range(steps+1):
                t=0 if k==0 else .024+.976*(k-1)/(steps-1)
                y1=y+side*.132
                bottom=point(t,y+side*.026,U(-.057,.021) if k else 0.)
                belly=point(t,y1+side*(U(.052,.16) if k else .074),U(.129,.218) if k else .212)
                top=row[0] if k==0 else row[1].lerp(row[2],(k-1)/(steps-1))
                row_a.append([bottom,belly,top])
            for a,b in zip(row_a,row_a[1:]):
                for k in range(2):
                    q=[a[k],b[k],b[k+1],a[k+1]]
                    v0,v1=(.008,.375) if k==0 else (.375,.993)
                    u0,u1=a[0].x/3.39,b[0].x/3.39
                    uv=[(u0,v0),(u1,v0),(u1,v1),(u0,v1)]
                    face(q if s*side<0 else q[::-1],'Cornice',Y,uv if s*side<0 else uv[::-1])

            corner=[*row_a[-1],row[3],row[4]]
            face(corner if s*side>0 else corner[::-1],'Cornice')
        if tier:
            for j in range(7):
                y=-3.136+j*1.046
                plinth(point(.006,y,-.299),point(.988,y,-.299),.182,.129,'Dark',Y,0,False)
        if tier==2:
            for j in range(5):
                box(1.146*s*(j+1),0,5.792-.5215*(j+1),.163,7.411,.181,'Dark',caps=False)

def boarding():
    for s in SIGNS:
        x=3.396*s
        f=-6.24983
        # Tread strips slope into grade. Extend each into the sheltered loading zone.
        a=[V((x-.532,f,.056)),V((x+.532,f,.056)),V((x+.532,-3.974,.213)),V((x-.532,-3.974,.213))]
        face(a,'Grating',uv=[(0,0),(1,0),(1,2.19),(0,2.19)])
        for i in [0,1,2]:
            p,q=a[i-1],a[i]
            face([p-.193*Z,q-.193*Z,q,p],'Iron',Y)
        box(x,-2.702,.184,1.061,2.562,.052,'Grating')
        for d in SIGNS:
            xx=x+d*.682
            y0=-5.423 if s*d>0 else -4.381
            y1=-2.049
            z=1.326 if s*d>0 else 1.108
            n=[6,6,8][tier]
            if tier:
                # Sweep a radiused return around the ends of each handrail.
                ys=[(y0,-.035),(y0,z-.119),(y0+.032,z-.032),(y0+.119,z),(y1-.119,z),(y1-.032,z-.032),(y1,z-.119),(y1,.135)]
                rings=[]
                for j,(y,zz) in enumerate(ys):
                    prev=V((0,*ys[max(0,j-1)]))
                    nex=V((0,*ys[min(len(ys)-1,j+1)]))
                    center=V((0,y,zz))
                    tangent=((center-prev).normalized()+(nex-center).normalized()).normalized()
                    cross=tangent.cross(X)
                    rings.append([center+X*xx+.043*(X*cos(i*tau/n)+cross*sin(i*tau/n)) for i in range(n)])
                for a,b in zip(rings,rings[1:]):
                    for i in range(n):face([a[i-1],a[i],b[i],b[i-1]],'Spun')
            else:
                for yy in (y0,y1):tube((xx,yy,-.035),(xx,yy,z+.012),.046,'Spun',n)
                tube((xx,y0-.032,z),(xx,y1+.032,z),.048,'Spun',n)
            tube((xx,y0,z-.337),(xx,y1,z-.337),.032,'Spun',n if tier else 5)
            if s*d>0:
                tube((xx,-3.628,.141),(xx,-3.628,z),.039,'Spun',n if tier else 5)
                if tier==2:
                    for yy in (y0,-3.628,y1):
                        tube((xx,yy,-.019),(xx,yy,.249),.071,'Iron',8,True)

def build(key):
    global tier,vertices,cache,faces,slots,materials,uvs
    tier=['004','004-medium','004-high'].index(key)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    vertices=[];cache={};faces=[];slots=[];materials={};uvs=[]
    for fn in [structure,roof,bullwheel,trestle,boarding]:
        random.seed(4721)
        before=sum(len(f)-2 for f in faces)
        fn()
        print(fn.__name__,sum(len(f)-2 for f in faces)-before)
    count=sum(len(f)-2 for f in faces)
    cap=[3164,4746,6328][tier]
    print('TRIS',key,count,cap,flush=True)
    assert count<=cap
    lo=V(map(min,zip(*vertices)));hi=V(map(max,zip(*vertices)))
    assert (lo-V(SPEC['lo'])).length<.002 and (hi-V(SPEC['hi'])).length<.002,(lo,hi)
    res=op_create_mesh(dict(name='Valley terminal',vertices=[list(v) for v in vertices],faces=faces,uvs={'Terminal':uvs},materials=[material(m) for m in materials],materialIndices=slots,smooth=False))
    assert not res.get('zeroAreaFaces'),res
    ob=bpy.data.objects[res['name']]
    op_clean_mesh(dict(object=ob.name,triangulate='ngons'))
    ob.data.calc_loop_triangles()
    assert len(ob.data.loop_triangles)==count
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(key+'.blend')),compress=True)
    bpy.ops.export_scene.gltf(filepath=str(OUT/(key+'.glb')),export_format='GLB',export_image_format='AUTO',export_yup=True,export_animations=False)

for key in sys.argv[sys.argv.index('--')+1:]:build(key)
