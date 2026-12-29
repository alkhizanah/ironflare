"""Four-bay Alpine washhouse. Blender -- 041 041-medium 041-high."""
from pathlib import Path
import sys
sys.dont_write_bytecode=True
here=Path(__file__).resolve().parent
sys.path[:0]=[str(here),str(here.parent/'trough_dfkit')]
from meshkit import k,generate,V,X,Y,Z,Random,pi,cos,sin,tau
import finishes

PAIR=(-1,1)
BAYS=(-3.15,-1.05,1.05,3.15)
PITCH=.1541667


def ceiling(y):
    return 3.19-y*PITCH


def frame(c):
    c.box('Bedrock',(0,0,-.499985),(8.87,4.34,.99997),X,(-Z,))
    for s in PAIR:
        c.box('Bedrock',(s*4.28,-2.33,-.499985),(.984,.455,.99997),X,(-Z,))
    c.box('Bedrock',(0,0,.068),(8.98,4.46,.136),X,(-Z,))
    c.box('Posts',(0,-2.067,.147),(8.68,.348,.061),X,(-Z,Y))
    # Rear and end cladding with individual thickness, a bevel facing
    # into the joint, weather-darkened feet and a shared sloped wall plate.
    rng=Random(4101)
    for origin,across,normal,length,n in ((Y*2.013,X,Y,8.39,42),(X*4.24,Y,X,4.03,20),(-X*4.24,Y,-X,4.03,20)):
        w=length/n
        def point(u,v,d):
            p=origin+across*u+normal*d
            p.z=ceiling(p.y)-.116 if v else .134
            return p
        c.face('Slot',[point(-length/2,0,-.045),point(length/2,0,-.045),point(length/2,1,-.045),point(-length/2,1,-.045)],normal)
        for j in range(n):
            u=-length/2+w*j
            offset=rng.random()
            d=rng.uniform(.008,.024)
            profile=[(0,-.006),(.012,d),(w-.009,d),(w,-.006)]
            if not c.tier:
                profile=[(0,-.006),(.009,d),(w,d)]
            for (a,z),(b,t) in zip(profile,profile[1:]):
                pts=[point(u+a,0,z),point(u+b,0,t),point(u+b,1,t),point(u+a,1,z)]
                uv=[(offset+((p-origin).dot(across)-u)/2.13,p.z/3.53) for p in pts]
                c.face('Side planks',pts,normal,uv=uv)
        if normal!=Y:
            c.box('Oak',(normal.x*4.3,0,1.627),(.086,3.96,.157),Y,(-normal,))
    for x in (-4.22,-2.1,0,2.1,4.22):
        c.box('Posts',(x,-2.091,1.771),(.268,.216,3.232),Z,(-Z,Z),seed=x*.619)
        for s in PAIR:
            if c.tier:
                c.box('Reveal',(x+s*.151,-2.039,1.76),(.039,.107,3.191),Z,(Z,-Z,Y))
    for x in PAIR:
        c.box('Posts',(x*4.205,1.984,1.467),(.228,.223,2.68),Z,(-Z,Z),seed=.368*x)
    c.box('Posts',(0,-2.019,3.29),(8.65,.19,.122),X,(Y,Z))


def stud(c,base,r,normal=-Y,key='Plate'):
    n=(5,6,8)[c.tier]
    axis=normal.cross(Z)
    pts=[V(base)+r*(Z*cos(tau*j/n)+axis*sin(tau*j/n)) for j in range(n)]
    top=V(base)+normal*r*.55
    for j in range(n):
        c.face(key,[pts[j],pts[(j+1)%n],top],normal,group=base)


def doors(c):
    rng=Random(4199)
    for i,x in enumerate(BAYS):
        def box(key,a,y,z,w,d,h,axis=Z,hide=(Y,)):
            c.box(key,(x+a,y,z),(w,d,h),axis,hide,seed=.123*i+a*.81)
        def sheet(key,a,y,z,w,h,grain=X):
            c.face(key,[(x+a-w/2,y,z-h/2),(x+a+w/2,y,z-h/2),(x+a+w/2,y,z+h/2),(x+a-w/2,y,z+h/2)],-Y,grain,seed=i*.13)
        # Shadowed reveals and stiles project in front of the door leaf.
        sheet('Slot',0,-1.862,1.762,2.1,3.229)
        for s in PAIR:
            box('Weatherboard',s*.795,-1.974,1.479,.31,.205,2.62,X,(Z,-Z,Y))
            box('Posts',s*.626,-2.019,1.43,.112,.218,2.514,Z,(Z,-Z,Y))
            box('Reveal',s*.556,-1.978,1.413,.056,.183,2.489,Z,(Z,-Z,Y))
        box('Oak',0,-2.035,2.727,1.414,.202,.13,X)
        box('Reveal',0,-1.936,2.811,1.835,.138,.061,X)
        box('Oak',0,-2.055,.189,1.25,.272,.038,X,(Y,-Z))
        # Each of the four independent doors has five larch boards.
        for j in range(5):
            u=-.532+j*.213
            y=-1.949+rng.uniform(-.002,.002)
            sx=rng.random()
            pts=[(x+u,y,.21),(x+u+.201,y,.21),(x+u+.201,y,2.643),(x+u,y,2.643)]
            c.face('Shutter',pts,-Y,uv=[(sx,.022),(sx+.124,.022),(sx+.124,.955),(sx,.955)])
            if c.tier:
                c.face('Oak',[pts[0],(x+u-.004,y+.019,.21),(x+u-.004,y+.019,2.643),pts[-1]],-X,Z,seed=sx)
        for j in range(3):
            box('Posts',0,-1.969,2.891+.119*j,1.785,.166,.059,X,(Y,X,-X))
        sheet('Slot',0,-1.959,2.15,.414,.287)
        for j in range(3):
            box('Charcoal',0,-1.986,2.042+.105*j,.441,.062,.044,X)
        for z in (.531,2.374):
            box('Charcoal',-.416,-1.996,z,.385,.076,.102,X)
            box('Charcoal',-.598,-2.132,z,.087,.076,.223,Z)
            if c.tier:
                box('Charcoal',-.567,-2.064,z,.071,.168,.096,Y,())
                for dx in (-.477,-.258):
                    stud(c,(x+dx,-2.034,z),.019)
        box('Plate',.403,-1.976,1.36,.114,.056,.34,Z)
        box('Charcoal',.401,-2.014,1.36,.052,.049,.186,Z)
        box('Plate',.404,-2.067,1.368,.043,.069,.157,Z,())
        if c.tier:
            for h in (1.23,1.49):
                stud(c,(x+.403,-2.004,h),.012,-Y,'Charcoal')


def fittings(c):
    c.box('Charcoal',(0,-2.286,2.397),(.07,.259,.057),Y)
    c.box('Charcoal',(0,-2.325,2.343),(.267,.235,.057),X)
    c.box('Lens',(0,-2.32,2.16),(.209,.191,.303),Z,(Z,-Z),taper=(.96,.96))
    c.box('Charcoal',(0,-2.32,1.998),(.213,.205,.043),X)
    for x in PAIR:
        for y in PAIR:
            c.box('Charcoal',(.095*x,-2.32+.088*y,2.157),(.025,.026,.305),Z,(Z,-Z))
    for j in range(2):
        c.box('Bench',(4.806+.237*j,.4,.672),(.234,2.026,.092),Y,seed=.6*j)
    c.box('Bench',(4.392,.4,1.115),(.107,2.032,.277),Y)
    for y in (-.441,1.241):
        c.box('Posts',(4.968,y,.319),(.139,.142,.638),Z,(Z,-Z))
        c.box('Posts',(4.668,y,.588),(.756,.124,.088),X,(Z,))
        if c.tier:
            c.box('Posts',(4.333,y,1.103),(.065,.114,.32),Z)
            for z in (1.03,1.201):
                stud(c,(4.4455,y,z),.019,X)
    if c.tier:
        for s in PAIR:
            for y in PAIR:
                stud(c,(s*4.343,y*1.816,1.627),.024,s*X)


def roof(c):
    a,b=-2.403,2.4
    r=4.806
    for key,h,n in (('Zinc',0,Z),('Reveal',-.133,-Z)):
        c.face(key,[(x,y,ceiling(y)+h) for x,y in ((-r,a),(r,a),(r,b),(-r,b))],n,Y)
    for s in PAIR:
        x=s*4.76193
        c.beam('Oak',(x,a,ceiling(a)-.079),(x,b,ceiling(b)-.079),.096,.138)
        y=s*2.407
        c.box('Oak',(0,y,ceiling(y)-.076),(9.616,.105,.136),X)
        c.box('Zinc',(0,y,ceiling(y)),(9.616,.113,.033),X,(Z,-Z))
        for j in range(11):
            c.box('Posts',(-4.27+j*.854,s*2.224,ceiling(y)-.198),(.136,.369,.166),Y,(Z,-s*Y))
    for j in range(17):
        x=-4.5+j*.5625
        c.beam('Zinc',(x,-2.412,3.59),(x,2.411,2.847),.068,.063)
    # Outer rolled edges break the snow line in the end elevations.
    for side in PAIR:
        c.beam('Zinc',(side*4.768,-2.412,3.602),(side*4.768,2.411,2.859),.079,.115)
    # Low shelves of snow recede unevenly from both exposed eaves.
    nx,ny=((16,5),(19,8),(29,11))[c.tier]
    rng=Random(4383)
    last=None
    for j in range(ny+1):
        v=j/ny
        row=[]
        for i in range(nx+1):
            u=i/nx
            x=-4.75+9.5*u+rng.uniform(-.041,.041)
            y=-2.22+4.42*v+.071*sin(17*u)+.089*cos(28*u)+rng.uniform(-.048,.048)
            h=.102+.032*sin(4*x+2*y)+.021*cos(7*x)+rng.uniform(-.011,.024)
            if j in (0,ny):
                h=.011+.04*abs(sin(5.1*i+j))
            if i in (0,nx):
                h=.007
            row.append((x,y,ceiling(y)+h))
        if last:
            for i in range(nx):
                c.face('Powder',[last[i],last[i+1],row[i+1],row[i]],Z,Y,group='snow')
        last=row
    # The rolled front edges of all standing seams define the peak.
    for i,p in enumerate(c.verts):
        if p[2]>3.645:
            c.verts[i]=(p[0],p[1],3.65942)


def tracks(c):
    for rear in (False,True):
        nx,ny=((20,3),(26,4),(44,6))[c.tier]
        r=Random(4367+rear)
        last=None
        for j in range(ny+1):
            v=j/ny
            row=[]
            for i in range(nx+1):
                u=i/nx
                x=(-4.172+8.24*u if rear else -4.487+8.967*u)+r.uniform(-.039,.039)
                if rear:
                    y=2.015+.48*v
                    if j==ny:
                        y=2.49583-r.uniform(.004,.055) if i!=nx//2 else 2.49583
                    h=(.34+.081*sin(x*1.42)+r.uniform(-.04,.05))*(1-v**2)
                else:
                    y=-2.68228+.497*v
                    if j==0:
                        y+=r.uniform(.008,.092) if i!=nx//2 else 0
                    h=.06+.07*v*v+(.12+.04*sin(x*2))*abs(cos(pi*x/2.1))**6*v+r.uniform(-.015,.019)
                if (rear and j==ny) or (not rear and not j) or i in (0,nx):
                    h=0
                row.append(V((x,y,h)))
            if last:
                for i in range(nx):
                    pts=[last[i],last[i+1],row[i+1],row[i]]
                    uv=[(p.x/2.1+.037*sin(p.x*1.8),(p.y+2.71)/.58+.105*sin(p.x*2.6)) for p in pts] if not rear else None
                    c.face('Powder' if rear else 'Track',pts,Z,Y,uv=uv,group=('path',rear))
            last=row


generate('041',finishes,[frame,doors,fittings,roof,tracks],[2300,3453,4604])
