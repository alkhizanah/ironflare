"""Bent-steel runner sled with a rolled tub, taut harness and a piped canvas pad."""
def ring(rx,ry,z,r):
    p=[]
    subdivisions=(2,3,3)[tier]
    for j,(sx,sy) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
        for i in range(subdivisions+1):
            a=(j+i/subdivisions)*pi/2
            p.append(V((sx*(rx-r)+r*cos(a),.095+sy*(ry-r)+r*sin(a),z)))
    return p

def band(bottom,top,material,start,end,soft=True):
    n=len(top)
    dist=[0]
    for i in range(n):
        dist.append(dist[-1]+(top[(i+1)%n]-top[i]).length)
    for i in range(n):
        j=(i+1)%n
        l=dist[i]/dist[-1];r=dist[i+1]/dist[-1]
        face([bottom[i],bottom[j],top[j],top[i]],material,
             uv=[(l,start),(r,start),(r,end),(l,end)],soft=soft)

def shell():
    keel=ring(.26,.695,.126,.117)
    chine=ring(.364,.821,.207,.171)
    shoulder=ring(.414,.896,.345,.194)
    edge=ring(.42838,.912,.367,.204)
    inside=ring(.393,.882,.38,.185)
    basin=ring(.331,.781,.234,.156)
    face(keel[::-1],'Fire enamel',Y)
    if tier==2:
        fore=ring(.326,.774,.155,.141)
        band(keel,fore,'Fire enamel',0,.24)
        band(fore,chine,'Fire enamel',.24,.44)
    else:
        band(keel,chine,'Fire enamel',0,.44)
    band(chine,shoulder,'Fire enamel',.44,1)
    if tier:
        curl=ring(.42838,.912,.346,.204)
        band(shoulder,curl,'Folded lip',.02,.16,False)
        band(curl,edge,'Folded lip',.16,.43)
    else:band(shoulder,edge,'Folded lip',.02,.43)
    if tier==2:
        roll=ring(.42,.905,.383,.199)
        band(edge,roll,'Folded lip',.43,.63)
        band(roll,inside,'Folded lip',.63,.997)
    else:band(edge,inside,'Folded lip',.43,.997)
    band(inside,basin,'Fire enamel',1,.19)
    # Topstitching is continuous around the pad, with a radiused drop to the liner.
    pad=ring(.308,.743,.328,.148)
    def cushion(pt):
        return (.5+(pt.y-.095)/1.58,.5+pt.x/.677)
    def panel(points):
        face(points,'Oiled canvas',uv=[cushion(p) for p in points],soft=True)
    n=len(pad)
    for i in range(n):
        panel([basin[i-1],basin[i],pad[i],pad[i-1]])
    if tier:
        crown=ring(.269,.696,.348,.133)
        for i in range(n):
            panel([pad[i-1],pad[i],crown[i],crown[i-1]])
        panel(crown)
    else:
        for i in range(n):
            panel([pad[i-1],pad[i],V((0,.095,.356))])
    # Wind-scoured beads of ice are discontinuous along the exposed flange.
    for s in ([-1,1] if tier else []):
        for y0,y1 in [(-.595,-.261),(-.108,.313),(.468,.765)]:
            h=(y1-y0)
            if tier==1:
                # A closed snow bank. All lower edges bed into the sloped rim.
                border=[(s*.405,y0,.372),(s*.425,y0+.38*h,.366),
                        (s*.418,y0+.81*h,.368),(s*.402,y1,.375),
                        (s*.395,y0+.47*h,.378)]
                peak=(s*.407,y0+.425*h,.394+.005*sin(43*y0))
                for j in range(len(border)):
                    face([border[j-1],border[j],peak][::s],'Frost',soft=True)
                continue
            points=[(s*.396,y0,.379),(s*.411,y0+.21*h,.392),
                    (s*.419,y0+.52*h,.4),(s*.405,y0+.73*h,.387),
                    (s*.396,y1,.378),(s*.396,y0+.45*h,.379)]
            face(points[::s],'Frost',soft=True)
            face([points[0],points[1],points[2],(s*.425,y0+.545*h,.371)][::-s],'Frost',soft=True)
            if tier==2:
                face([points[2],points[3],points[4],(s*.425,y0+.545*h,.371)][::-s],'Frost',soft=True)

def runners():
    for s in (-1,1):
        x=s*.31
        path=[]
        k=3+tier
        for side,center in [(-1,-.533),(1,.716)]:
            for j in range(k+1):
                a=(1-j/k if side<0 else j/k)*pi*.476
                y=center+side*.233*sin(a)
                z=.0214+.157*(1-cos(a))
                dy=.233*cos(a);dz=side*.157*sin(a)
                offset=V((0,-dz,dy)).normalized()*.023
                p=V((x,y,z))
                path.append([p-X*.017-offset,p-X*.017+offset,p+X*.017+offset,p+X*.017-offset])
        total=sum((a[0]-b[0]).length for a,b in zip(path,path[1:]))
        d=0
        for a,b in zip(path,path[1:]):
            nxt=d+(a[0]-b[0]).length/total
            for i in range(4):
                j=(i+1)%4
                h,l=((.02,.98),(.87,.99),(.98,.02),(.01,.09))[i]
                face([a[i],a[j],b[j],b[i]],'Runner',uv=[(d,h),(d,l),(nxt,l),(nxt,h)],soft=(i%2==1))
            d=nxt
        face(path[0][::-1],'Strut');face(path[-1],'Strut')
        for y in (-.369,.559):
            a=[V((x+i*.021,y+j*.047,.022)) for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))]
            b=[p+V((-s*.004,0,.163)) for p in a]
            for i in range(4):
                j=(i+1)%4
                face([a[i],a[j],b[j],b[i]],'Mount' if i%2 else 'Strut',
                     uv=[(0,0),(1,0),(1,1),(0,1)])
            if tier==2:
                for dy in (-.021,.021):
                    p=V((x+s*.02,y+dy,.064))
                    tip=p+s*.006*X
                    disk=[p+.008*cos(a*pi*.5)*Y+.008*sin(a*pi*.5)*Z for a in range(4)]
                    for i in range(4):
                        face([disk[i-1],disk[i],tip][::s],'Buckle')

def harness():
    for y in (-.214,.356):
        profile=[(-.425,.386),(-.297,.351),(.0,.363),(.297,.351),(.425,.386)]
        if tier:
            profile=[(-.43,.386),(-.39,.386),(-.263,.355),(.0,.358),(.263,.355),(.39,.386),(.43,.386)]
        def arc(x):
            for (a,z),(b,w) in zip(profile,profile[1:]):
                if a<=x<=b:return z+(w-z)*(x-a)/(b-a)
        for (a,z),(b,w) in zip(profile,profile[1:]):
            u=.5+a/.844; v=.5+b/.844
            face([(a,y-.043,z),(b,y-.043,w),(b,y+.043,w),(a,y+.043,z)],
                 'Seat belt',uv=[(u,0),(v,0),(v,1),(u,1)])
            if tier==2 and -.3<a<.26:
                for s in (-1,1):
                    face([(a,y+s*.043,z-.005),(b,y+s*.043,w-.005),(b,y+s*.043,w),(a,y+s*.043,z)][::-s],
                         'Seat belt',uv=[(u,.04),(v,.04),(v,.09),(u,.09)])
        for s in (-1,1):
            strap=[(s*.425,y-.043,.386),(s*.425,y+.043,.386),
                   (s*.407,y+.043,.286),(s*.407,y-.043,.286)]
            face(strap[::-s],'Seat belt',uv=[(.05,0),(.05,1),(.172,1),(.172,0)])
            plate=[(s*.416,y-.052,.319),(s*.416,y+.052,.319),
                   (s*.41,y+.052,.286),(s*.41,y-.052,.286)]
            face(plate[::-s],'Buckle',uv=[(.04,.02),(.97,.02),(.97,.135),(.04,.135)])
            if tier:
                face([plate[0],plate[1],(s*.396,y+.052,.319),(s*.396,y-.052,.319)][::s],'Strut')
        # Recessed locking bar, with its return folding against the webbing.
        left,right=.142,.229
        bottom=[V((x,y+oy,arc(x)-.002)) for x,oy in ((left,-.057),(right,-.057),(right,.057),(left,.057))]
        top=[V((p.x,p.y,.38)) for p in bottom]
        skin(bottom,top,'Strut')
        face(top,'Buckle',uv=[(0,0),(1,0),(1,1),(0,1)])
        if tier==2:
            box((.185,y,.38),(.022,.112,.014),'Buckle',skip=(-1,))

def tug():
    for s in (-1,1):
        bar((s*.162,-.722,.261),(s*.127,-.981,.232),.032,.048,'Strut',skip=(-1,-2))
    n=(5,8,10)[tier]
    pipe((-.146,-.981,.232),(.146,-.981,.232),.0268,'Hand grip',n,ends='Strut',soft=True)

def make_sled():
    shell()
    runners()
    harness()
    tug()
    if not tier:
        # A small clump at the forward bend of each rail.
        for s in (-1,1):
            face([(s*.388,-.593,.378),(s*.416,-.519,.385),(s*.403,-.348,.38)][::s],'Frost')
    lo=V(tuple(map(min,zip(*verts))));hi=V(tuple(map(max,zip(*verts))))
    for p in verts:
        for i in range(3):
            p[i]=spec['lo'][i]+(p[i]-lo[i])*(spec['hi'][i]-spec['lo'][i])/(hi[i]-lo[i])
