"""Studio recipe for #008. Right-handed local façades, with Z up in metres."""
from math import pi, sin, cos, hypot
from random import Random
from mathutils import Vector
from charts import CHART,SIZE

vertices,faces,uvs,materials,soft=[],[],[],[],[]
cache={}
side=0
UV=[(0,0),(1,0),(1,1),(0,1)]
def transform(p):
    x,y,z=p
    return ((x,y,z),(-y,x+1.25,z),(-x,2.5-y,z),(y,-x+1.25,z))[side]

def face(points,tag,uv=None,smooth=False):
    if uv is None:
        uv=UV if len(points)==4 else [(.5+.465*cos(2*pi*i/len(points)),.5+.465*sin(2*pi*i/len(points))) for i in range(len(points))]
    ox,oy,w,h=CHART[tag]
    uvs.extend([((ox+4+(w-8)*a)/SIZE,(oy+4+(h-8)*b)/SIZE) for a,b in uv])
    ix=[]
    for pt in points:
        p=tuple(round(c,6) for c in transform(pt))
        if p not in cache:
            cache[p]=len(vertices)
            vertices.append(p)
        ix.append(cache[p])
    assert len(set(ix))==len(ix),points
    faces.append(ix)
    materials.append({'glass':1,'metal':2,'latch':2,'ice':1}.get(tag,0))
    soft.append(smooth)

def count():
    return sum(len(p)-2 for p in faces)

def horizontal(l,r,a,b,z):
    return [(l,a,z),(r,a,z),(r,b,z),(l,b,z)]
def vertical(l,r,y,a,b):
    return [(l,y,a),(r,y,a),(r,y,b),(l,y,b)]

def bridge(a,b,tag,skip=(),smooth=False):
    for j in range(len(a)):
        if j in skip:continue
        k=(j+1)%len(a)
        face([a[j],a[k],b[k],b[j]],tag,smooth=smooth)

def stock(center,vectors,mat,skip='',end=None):
    # Map the long axis down the grain on each exposed face of a sawn beam.
    axes=[Vector(a)*.5 for a in vectors]
    sizes=[v.length*2 for v in axes]
    for u,v,w,key in [(0,2,1,'f'),(1,2,0,'r'),(0,2,1,'b'),(1,2,0,'l'),(0,1,2,'u'),(0,1,2,'d')]:
        if key in skip:continue
        c=Vector(center)+axes[w]*(-1 if key in 'fld' else 1)
        su=-1 if key in 'bld' else 1
        points=[c+axes[u]*(su*i)+axes[v]*j for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]]
        typ=end if end and sizes[w]==max(sizes) else mat
        uv=UV
        if typ in ('pine','cedar','batten','smoke','shutter','larch'):
            span=max(sizes[u],sizes[v])
            take=min(.998,.16+span*.155)
            shift=.5*(1+sin(sum(center)*31+u+v))*(1-take)
            uv=[(shift+take*a,b) for a,b in (UV if sizes[u]>=sizes[v] else [(b,1-a) for a,b in UV])]
        if typ=='stone':
            uv=[(a*min(1,sizes[u]/4.1),b*min(1,sizes[v]/3.25)) for a,b in UV]
        face(points,typ,uv)
def box(l,r,f,b,z,t,mat,skip='',end=None):
    stock(((l+r)/2,(f+b)/2,(z+t)/2),[(r-l,0,0),(0,b-f,0),(0,0,t-z)],mat,skip,end)

def beam(a,b,w,h,tag,skip='',end=None):
    p,q=Vector(a),Vector(b)
    X=q-p
    Y=Vector((0,0,1)).cross(X).normalized()
    Z=X.cross(Y).normalized()
    stock((p+q)*.5,[X,Y*w,Z*h],tag,skip,end)

def pad(l,r,f,b,z,t,s=.024,mat='stone'):
    a=horizontal(l,r,f,b,z)
    c=horizontal(l,r,f,b,t-s)
    d=horizontal(l+s,r-s,f+s,b-s,t)
    bridge(a,c,mat)
    bridge(c,d,mat)
    face(d,mat)

def foundation():
    base=-1.00005
    for l,r in [(-4.2,0),(0,4.2)]:
        box(l,r,-1.9,4.4,base,.465,'stone','drl')
    for s in [-1,1]:
        l,r=sorted((4.2*s,4.31*s))
        for a,b in ((-1.9,1.25),(1.25,4.4)):
            box(l,r,a,b,base,.465,'stone','df' if b==4.4 else 'db')
        l,r=sorted((4.31*s,3.21*s))
        box(l,r,-4.56,-1.85,base,.31,'stone','dub')
    box(-1.08,1.08,-5.00001,-4.41,base,.148,'stone','db')
    box(-1.128,1.128,-4.987,-4.375,.148,.216,'batten','bd')
    box(-4.388,4.388,-4.56,-1.82,.291,.396,'smoke')
    face(horizontal(-4.386,4.386,-4.561,-1.813,.404),'boards')
    box(-4.39,4.39,-4.57,-4.451,.315,.406,'pine','bd')
    if tier:
        for i in range(22):
            x=-4.378+i*.398
            box(x,x+.391,-4.572,-1.84,.387,.417,'batten' if i%3 else 'pine','db')

    # Wind-loaded lee of the foundation, kept below the bottom log.
    outer=[(-3.01,4.512),(-2.72,4.951),(-2.07,5.099),(-1.14,5.1803),
           (-.34,5.054),(.23,4.851),(.87,4.683),(1.01,4.44)]
    rows=[]
    for i,(x,y) in enumerate(outer):
        amp=(y-4.39)*.55
        rows.append([(x,y,-.026),(x,(y+4.4)*.5,amp*.77),(x,4.31,amp)])
    for i in range(len(rows)-1):
        for j in range(2):
            face([rows[i][j],rows[i][j+1],rows[i+1][j+1],rows[i+1][j]],'snow',smooth=True)

def roundlog(left,right,y,z,step,seed,outer):
    n=(8,10,12)[tier]
    radius=.232+.004*sin(seed*8.27)
    phase=.029*sin(seed*.94)
    def ring(x):
        return [(x,y-radius*cos(i*2*pi/n+phase),z+radius*sin(i*2*pi/n+phase)) for i in range(n)]
    A,B=ring(left),ring(right)
    shade=['cedar','pine','pine','batten','pine','larch','cedar','pine'][seed%8]
    u0=.04+abs(sin(seed+4))*.09
    span=(right-left)/10
    for i in range(n):
        j=(i+1)%n
        # The inward face is hidden by the dark core. Keep the complete outer profile.
        if cos((i+.5)*2*pi/n)<-.2 and not (outer[0] or outer[1]):continue
        def uv(pt):return (u0 if pt[0]==left else u0+span,.5+(pt[2]-z)/.5)
        P=[A[i],B[i],B[j],A[j]]
        face(P,shade if cos((i+.5)*2*pi/n)>.1 else 'smoke',list(map(uv,P)),True)
    for boundary,exists,sign in [(A,outer[0],-1),(B,outer[1],1)]:
        if not exists:continue
        rot=seed*.783
        loop=boundary[::(-sign)]
        if tier==2:
            cut=[(x+.019*sign,y+(v-y)*.928,z+(w-z)*.928) for x,v,w in loop]
            bridge(loop,cut,'batten')
            loop=cut
        tex=[(.5+((v-y)*cos(rot)+(w-z)*sin(rot))/.485,
              .5+((w-z)*cos(rot)-(v-y)*sin(rot))/.485) for x,v,w in loop]
        face(loop,'end',tex)

def fastener(x,y,z,r=.018):
    pts=[(x+r*cos(2*pi*i/5),y,z+r*sin(2*pi*i/5)) for i in range(5)]
    for i in range(5):face([pts[i-1],pts[i],(x,y-.012,z)],'latch')

def window(x,y,z,w,h,shutters):
    a,b=x-w/2,x+w/2
    t=z+h
    face(vertical(a,b,y-.034,z,t),'glass')
    for u in (a-.032,b-.072):
        box(u,u+.104,y-.262,y-.028,z-.005,t,'pine','bud')
    for v in (z-.023,t-.066):
        box(a-.03,b+.03,y-.238,y-.02,v,v+.089,'batten','blr')
    box(x-.028,x+.028,y-.185,y-.024,z+.061,t-.058,'larch','bud')
    box(a+.062,b-.059,y-.171,y-.032,z+h*.5-.029,z+h*.5+.029,'batten','blr')
    box(a-.114,b+.114,y-.333,y-.087,z-.137,z-.018,'larch','b')
    box(a-.109,b+.109,y-.312,y-.088,t,t+.116,'pine','b')
    if tier:
        for u in [a+.072,b-.095]:
            box(u,u+.024,y-.108,y-.033,z+.062,t-.047,'larch','bdu')
        for v in (z+.059,t-.081):
            box(a+.073,b-.073,y-.111,y-.033,v,v+.024,'pine','blr')
    if shutters:
        for s in (-1,1):
            l,r=sorted((x+s*(w/2+.084),x+s*(w/2+.724)))
            box(l,r,y-.268,y-.195,z-.054,t+.04,'smoke','b')
            for j in range(3):
                p=l+j*(r-l)/3
                box(p+.004,p+.208,y-.291,y-.264,z-.05,t+.036,'shutter','b')
            for v in (z+.105,t-.213):
                box(l-.012,r+.012,y-.328,y-.29,v,v+.099,'shutter','b')
                box(l+.024,r-.024,y-.343,y-.324,v+.021,v+.058,'latch','b')
                if tier:
                    for u in [l+.087,r-.087]:
                        fastener(u,y-.345,v+.041)

def door(y):
    box(-.759,.759,y-.055,y+.02,.428,3.261,'soot','b')
    for j in range(6):
        a=-.658+j*.219
        box(a,a+.211,y-.143,y-.05,.488,3.216,'cedar' if j in (0,3) else 'pine','bdu')
    for u in [-.79,.657]:
        box(u,u+.133,y-.264,y,.43,3.226,'batten','bud')
    box(-.841,.841,y-.277,y,3.224,3.37,'batten','b')
    box(-.827,.827,y-.42,y,.394,.486,'larch','bd')
    for z in [1.051,2.813]:
        box(-.026,.693,y-.199,y-.141,z,z+.075,'latch','b')
        box(.627,.697,y-.226,y-.163,z-.045,z+.12,'latch','b')
        if tier:
            for u in (.051,.297,.55):
                fastener(u,y-.201,z+.038,.024)
    box(-.563,-.474,y-.172,y-.141,1.521,1.841,'latch','b')
    box(-.535,-.488,y-.266,y-.171,1.72,1.767,'latch','b')
    box(-.529,-.352,y-.309,y-.255,1.712,1.769,'latch','b')

def walls():
    global side
    for side in range(4):
        L,y=(3.88,-1.66) if side%2==0 else (2.91,-3.88)
        holes=[ [(-2.38,1.512,1.417,1.408),(2.38,1.512,1.417,1.408),(0,.428,1.441,2.877)],
               [],[(0,1.493,1.435,1.377)],[(0,1.531,1.384,1.338)] ][side]
        # Shadow under the interlocked sills fills small chinks between the courses.
        face(vertical(-L,L,y+.036,.438,3.59),'soot')
        for j in range(8):
            z=.65+.401*j+(.178 if side%2 else 0)
            gap=sorted((u-w/2,u+w/2) for u,b,w,h in holes if z+.2>b-.016 and z-.2<b+h+.024)
            lo=-L-.432-.043*sin(3.25*j+side)
            hi=L+.435+.051*cos(2.2*j+side*7)
            if side%2 and j==7:
                # Clip the top gable course back under the sloping barge board.
                if side==1:hi=2.685
                else:lo=-2.685
            for l,r in zip([lo]+[a[1] for a in gap],[a[0] for a in gap]+[hi]):
                roundlog(l,r,y,z,.401,j+side*11,(l==lo,r==hi))
        for x,z,w,h in holes:
            if h>2:door(y)
            else:window(x,y,z,w,h,side!=0)
        if side%2:
            box(-3.127,3.127,y-.173,y+.111,.455,.675,'smoke','bdu')
            pts=[(-3.031,y+.02,3.545),(3.031,y+.02,3.545),(0,y+.02,6.346)]
            face(pts,'boards',[(0,0),(1,0),(.5,1)])
            box(-3.126,3.126,y-.142,y+.087,3.554,3.719,'smoke','b')
            if tier:
                for j in range(1,22):
                    u=-3.03+6.06*j/22
                    v=6.29-abs(u)*.926
                    if v>3.73:box(u-.018,u+.018,y-.036,y+.032,3.69,v,'pine','bdu')
    side=0


def porch():
    for i,x in enumerate((-4.10,-1.35,1.35,4.10)):
        box(x-.116,x+.116,-4.414,-4.182,.39,3.122,'batten','du')
        for s in (-1,1):
            if abs(x+s*.54)>4.38:continue
            beam((x,-4.289,2.516),(x+s*.566,-4.289,3.082),.14,.157,'larch','lr')
        if tier:
            box(x-.136,x+.136,-4.434,-4.16,.402,.508,'smoke','d')
            for z in (1.282,2.676,2.973):
                fastener(x,-4.419,z,.028)
    for s in (-1,1):
        l,r=sorted((s*1.4,s*4.04))
        for z in (.461,1.329):
            box(l,r,-4.365,-4.21,z,z+.115,'batten','lr')
            box(s*4.106-.073,s*4.106+.073,-4.246,-1.752,z,z+.115,'batten','fb')
        for j in range(1,6):
            u=l+(r-l)*j/6
            box(u-.05,u+.05,-4.34,-4.24,.556,1.34,'pine','du')
        for j in range(1,5):
            u=-4.26+j*.482
            box(s*4.1-.047,s*4.1+.047,u-.05,u+.05,.568,1.34,'pine','du')
        if tier:
            for z in (1.431,.557):
                box(l,r,-4.393,-4.182,z,z+.046,'larch','dlr')
    # Each shallow rafter bears on the porch beam and the upper log plate.
    box(-4.917,4.917,-4.414,-4.14,2.991,3.166,'cedar','u','end')
    for i in range(9+tier*2):
        x=-4.642+i*9.284/(8+tier*2)
        beam((x,-4.71,3.088),(x,-1.506,3.693),.135,.177,'pine','u','end')

def roof():
    # Independent decking surfaces, with overlapping drip edges at the change in pitch.
    slopes=[(-4.785,3.258,-1.58,3.853),(-1.854,3.649,1.25,6.48),(1.25,6.48,5.047,3.096)]
    for i,(a,z,b,t) in enumerate(slopes):
        surface=[(-5.073,a,z),(5.073,a,z),(5.073,b,t),(-5.073,b,t)]
        face(surface,'shingle')
        bottom=[(x,y,v-.143) for x,y,v in surface]
        face(bottom[::-1],'smoke')
        bridge(bottom,surface,'cedar' if i!=1 else 'smoke',skip=[(),(2,),(0,)][i])
        for s in (-1,1):
            beam((s*5.028,a,z-.136),(s*5.028,b,t-.136),.196,.217,'batten',end='end')
            beam((s*5.097,a,z-.033),(s*5.097,b,t-.033),.126,.091,'smoke','d')
            if tier:
                beam((s*4.634,a,z-.22),(s*4.634,b,t-.22),.152,.20,'pine','u','end')
                beam((s*5.108,a,z-.102),(s*5.108,b,t-.102),.082,.042,'larch','u')
    # Purlin ends following the gable angle, below the two main roof decks.
    for y in (-1.38,-.06,1.25,2.61,4.042):
        z=6.48-abs(1.25-y)*(.912 if y<1.25 else .891)
        box(-5.036,5.036,y-.113,y+.113,z-.36,z-.116,'cedar','u','end')
    box(-5.109,5.109,1.174,1.327,6.121,6.375,'smoke','u','end')
    box(-5.092,5.092,-4.794,-4.666,3.065,3.253,'batten','bu')
    box(-5.092,5.092,4.957,5.061,2.927,3.115,'cedar','fu')
    # Raised, lapped shingles at the fold throw a narrow continuous shadow onto the apron.
    box(-5.062,5.062,-1.982,-1.641,3.783,3.906,'smoke','bu')
    if tier:
        for j in range(28):
            a=-4.996+9.992*j/28
            box(a,a+.352,-2.003,-1.714,3.836,3.878+.009*sin(j),'shingle','bdu')
    # End cuts of the porch rafters sit just below the drip fascia.
    for j in range(9+tier*2):
        x=-4.642+j*9.284/(8+tier*2)
        beam((x,-4.835,3.049),(x,-4.211,3.161),.128,.138,'cedar','ru','end')
    snow()
    # Narrow frozen drips, in sparse groups at the thaw line.
    for i,x in enumerate((-4.37,-2.74,-2.69,-1.42,.78,.863,2.326,3.731,3.785,3.838,4.58)):
        p=.022+.008*sin(i)
        y=-4.80
        r=[(x-p,y,3.284),(x,y-p,3.284),(x+p,y,3.284),(x,y+p,3.284)]
        for j in range(4):
            face([r[j],r[j-1],(x+.007,y,3.116-.089*sin(2.33*i))],'ice')

def snow():
    # Axial rows follow both slopes. Each lip rolls back to meet the dark shingle.
    n=[16,23,31][tier]
    def band(rows,start):
        paths=[]
        for k,(y,z,variation,reach) in enumerate(rows):
            row=[]
            for i in range(n+1):
                x=(i/n-.5)*9.95
                phase=.63*sin(x*3.7+start)+.36*sin(x*7.13)+.22*sin(x*12.4+3.1*y)
                heel=max(0,(abs(x)-4.54)*2.27)
                dx=(.033*sin(y*6.55+x)+.025*sin(k+x))*heel
                dy=reach*(phase+.25*sin(i*.77))
                dz=variation*phase+.013*sin(5*y+2.23*x)-.032*heel
                row.append((x+dx,y+dy,z+dz))
            paths.append(row)
        # Seamless arc-length UVs avoid stretching the snow on long pitches.
        lengths=[0.]
        for row_a,row_b in zip(rows,rows[1:]):
            lengths.append(lengths[-1]+hypot(row_a[0]-row_b[0],row_a[1]-row_b[1]))
        for i in range(n):
            for j in range(len(rows)-1):
                lo,hi=paths[j:j+2]
                v=[lo[i],lo[i+1],hi[i+1],hi[i]]
                face(v,'snow' if j and j<len(rows)-2 else 'pale',
                     [(.5+x/10.4,lengths[j+k//2]/lengths[-1]) for k,(x,y,z) in enumerate(v)],0<j<len(rows)-2)
        for idx,s in ((0,1),(n,-1)):
            for j in range(len(rows)-1):
                a,b=paths[j][idx],paths[j+1][idx]
                def edge(p):
                    x,y,z=p
                    return x-s*.027,y,z-.254
                face([edge(a),a,b,edge(b)][::s],'pale')
    apron=[(-4.723,3.244,.009,.026),(-4.809,3.299,.082,.075),(-4.676,3.405,.066,.059),
           (-4.269,3.502,.038,.018),(-2.701,3.781,.024,.016),(-1.903,3.862,.014,.01),
           (-1.748,3.788,.012,.01)]
    main=[(-1.94,3.853,.011,.006),(-2.016,3.94,.028,.027),(-1.837,4.008,.034,.029),
          (-1.514,4.155,.024,.018),(.89,6.353,.025,.013),(1.143,6.578,.02,.011),
          (1.252,6.628,.025,.013),(1.382,6.594,.025,.013),(1.813,6.204,.026,.008),
          (4.54,3.76,.032,.017),(4.978,3.339,.042,.023),(5.068,3.206,.058,.051),
          (5.024,3.062,.025,.058)]
    band(apron,2.7)
    band(main,0.)

def fireplace():
    # Wider firebox, corbelled shoulders and a tall square fieldstone shaft.
    box(3.982,4.981,-.003,2.408,-1.00005,1.189,'stone','lud')
    box(3.953,4.935,.157,2.341,1.164,2.315,'stone','lud')
    pad(3.964,4.975,.101,2.421,1.161,1.282,.045)
    strip0=horizontal(3.948,4.935,.157,2.341,2.304)
    strip1=horizontal(3.962,4.817,.738,1.765,2.657)
    bridge(strip0,strip1,'stone')
    for i in range(2):
        z=2.644+2.337*i
        # Cut the external arrises of the stack while preserving the masonry coursing.
        c=.047
        l,r,a,b=3.965,4.823,.743,1.76
        outline=[(l+c,a),(r-c,a),(r,a+c),(r,b-c),(r-c,b),(l+c,b),(l,b-c),(l,a+c)]
        for j in range(8):
            x0,y0=outline[j]
            x1,y1=outline[(j+1)%8]
            reach=hypot(x0-x1,y0-y1)/4.1
            offset=[0,.1,.333,.667][(j//2+i)%4]
            face([(x0,y0,z),(x1,y1,z),(x1,y1,z+2.341),(x0,y0,z+2.341)],
                 'stone',[(offset,0),(offset+reach,0),(offset+reach,.779),(offset,.779)])
    # Counter-flashing fitted around the shaft. Both aprons track the underlying deck.
    for s in (-1,1):
        def apron(x,d,z):
            return (x,1.25+s*d,6.763-d*.897+z)
        a,b=3.878,4.924
        positions=[apron(a,.51,.005),apron(b,.51,.005),apron(b,.793,-.016),apron(a,.793,-.016)]
        face(positions[::s],'metal')
        # Turn down the outer lead edges, fully burying the lips under the snow skin.
        for x,sg in ((a,-1),(b,1)):
            face([apron(x,.51,-.178),apron(x,.793,-.178),
                  apron(x,.793,-.016),apron(x,.51,.005)][::s*sg],'metal')
        face([positions[3],positions[2],apron(b,.793,-.105),apron(a,.793,-.105)][::-s],'latch')
        face([apron(a,.519,0),apron(b,.519,0),apron(b,.519,.258),apron(a,.519,.258)][::-s],'metal')
        for x,sg in [(3.945,-1),(4.845,1)]:
            face([apron(x,0,-.061),apron(x,.52,-.061),apron(x,.52,.254),apron(x,0,.189)][::s*sg],'metal')
            face([apron(x,0,.041),apron(x+sg*.105,0,.014),apron(x+sg*.105,.553,.014),apron(x,.553,.041)][::s*sg],'metal')
            if tier:
                for j in range(3):
                    d=j*.175
                    face([apron(x+.012*sg,d,.148),apron(x+.012*sg,d+.187,.148),
                          apron(x+.012*sg,d+.187,.444),apron(x+.012*sg,d,.274)][::s*sg],'metal')
    pad(3.904,4.929,.677,1.836,7.296,7.467,.038)
    lower=horizontal(3.917,4.914,.689,1.819,7.449)
    mid=horizontal(3.968,4.883,.721,1.778,7.506)
    upper=horizontal(4.144,4.677,.838,1.618,7.54306)
    bridge(lower,mid,'pale')
    bridge(mid,upper,'snow')
    face(upper,'snow')

def cabin():
    for fn in (foundation,walls,porch,roof,fireplace):
        before=count()
        fn()
        print(fn.__name__,count()-before)
    return count()


def finish():
    n=cabin()
    if n>limit:
        raise ValueError((n,limit))
    mesh=bpy.data.meshes.new('Cabin | hand-hewn spruce')
    mesh.from_pydata(vertices,[],faces)
    mesh.update()
    obj=bpy.data.objects.new('Cabin 008',mesh)
    bpy.context.scene.collection.objects.link(obj)
    albedo=bpy.data.images.load('/home/siduck/ssd/tmp/cabin_studio/cabin008.jpg')
    albedo.pack()
    for label,roughness,metalness in [('Timber and granite',.79,0),('Glass',.24,0),('Iron and lead',.54,.47)]:
        mat=bpy.data.materials.new('Cabin | '+label)
        mat.use_nodes=True
        bs=mat.node_tree.nodes.get('Principled BSDF')
        tx=mat.node_tree.nodes.new('ShaderNodeTexImage')
        tx.location=(-320,390)
        tx.image=albedo
        mat.node_tree.links.new(tx.outputs['Color'],bs.inputs['Base Color'])
        bs.inputs['Roughness'].default_value=roughness
        bs.inputs['Metallic'].default_value=metalness
        mesh.materials.append(mat)
    mesh.polygons.foreach_set('material_index',materials)
    mesh.polygons.foreach_set('use_smooth',soft)
    uv=mesh.uv_layers.new(name='Cabin')
    uv.data.foreach_set('uv',[e for pair in uvs for e in pair])
    assert not mesh.validate(verbose=True)
    for label,op in [('lo',min),('hi',max)]:
        v=list(map(op,zip(*vertices)))
        assert all(abs(a-b)<.002 for a,b in zip(v,spec[label])),(label,v)
    return n

result=finish()

