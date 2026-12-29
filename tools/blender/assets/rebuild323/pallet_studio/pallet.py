"""Three packs across, four alternating courses. Bands return under
the boards and bear on the actual folded edges of the upper parcels."""
from workshop import *
from random import Random
def platform():
    for i in range(3):
        y=(i-1)*.43
        box((-.6,y-.06,0),(.6,y+.06,.03),'runner','fblrt',{'l':'edge','r':'edge'})
        for x in (-.53,0,.53):
            box((x-.07,y-.06,.03),(x+.07,y+.06,.11),'block','fblr')
    for i in range(5):
        x=(i-2)*.24
        box((x-.109,-.496,.11),(x+.109,.496,.15),'runner','fblrut',{'f':'edge','b':'edge','t':'wood'})
    # A pair of worn edge nails on every support location.
    if tier==2:
        for x in (-.48,0,.48):
            for y in (-.478,.478):disk((x,y,.1504),(0,0,1),.006,'crimp',6)
def is_inner(i,across,axis):
    return (axis==0 and i>0 or axis==2 and i<2) if across else (axis==1 and i<2 or axis==3 and i>0)
def parcel(level,i):
    rng=Random(710+level*4+i)
    across=level%2==0
    sx=.558 if across else .185
    sy=.152 if across else .46
    x=0 if across else (i-1)*.372
    y=(i-1)*.308 if across else 0
    z=.15+level*.232
    # Each package tapers 15 mm into the loaded seams. A different
    # deformation at each corner keeps the settling cross stack organic.
    slices=[(0,.015),(.016,0),(.215,0),(.232,.017)]
    if tier==2:slices.insert(2,(.114,-.002))
    layers=[]
    for j,(dz,d) in enumerate(slices):
        T=j==len(slices)-1
        B=j==0
        dx=sx-d;dy=sy-d
        c=.014 if tier else 0
        if c:
            pts=[(-dx+c,-dy),(dx-c,-dy),(dx,-dy+c),(dx,dy-c),
                 (dx-c,dy),(-dx+c,dy),(-dx,dy-c),(-dx,-dy+c)]
        else:pts=[(-dx,-dy),(dx,-dy),(dx,dy),(-dx,dy)]
        layer=[]
        for a,b in pts:
            # Keep the upper strapped corner on the same bend as its band.
            wiggle=rng.uniform(-.003,.003) if not T and not B else 0
            X=x+a+rng.uniform(-.001,.001)
            Y=y+b+(.001 if b>0 else -.001)*rng.random()
            if not (B or T):
                if across and (b<0 and i>0 or b>0 and i<2):Y+=.0021 if b>0 else -.0021
                if not across and (a<0 and i>0 or a>0 and i<2):X+=.0019 if a>0 else -.0019
            layer.append(V((X,Y,z+dz+wiggle)))
        layers.append(layer)
    n=len(pts)
    for j,(lower,upper) in enumerate(zip(layers,layers[1:])):
        for m in range(n):
            k=(m+1)%n
            points=[lower[m],lower[k],upper[k],upper[m]]
            axis=m//2 if n==8 else m
            diagonal=n==8 and m%2==1
            if tier==1 and is_inner(i,across,axis) and not diagonal and j==1:continue
            islong=(axis%2==0)==across
            key=('long'+str(level//2 if across else 2+i%2)) if islong else 'end'+str((level+i)%4)
            h0,h1=slices[j][0]/.232,slices[j+1][0]/.232
            u0,u1=(.015,.095) if diagonal else (0,1)
            tex=[(u0,h0),(u1,h0),(u1,h1),(u0,h1)]
            face(points,key,tex,.42 if not tier else .69)
    for top in (False,True):
        if not (top and level==3 or not top and level==0):continue
        ring=layers[-1] if top else layers[0][::-1]
        st=[((p.x-x)/(2*sx)+.5,(p.y-y)/(2*sy)+.5) for p in ring]
        if not across:st=[(b,a) for a,b in st]
        face(ring,'top'+str(i%2),st,.32)
def webbing(x):
    # Cross section runs up the front, over both compressed corners,
    # and under the five deck boards. Two small metal seals face up.
    path=[(-.5,.108),(-.5,.153),(-.465,.154),(-.464,1.061),(-.445,1.082),
          (.445,1.082),(.464,1.061),(.465,.154),(.5,.153),(.5,.108),(-.5,.108)]
    for i,(a,b) in enumerate(zip(path,path[1:])):
        A=V((x,*a));B=V((x,*b))
        U=V((.032,0,0))
        v=(B-A).cross(U).normalized()*.004
        face([A-U,A+U,B+U,B-U],'band',[(0,0),(0,1),(1,1),(1,0)])
        if i in (2,4,6) or (tier and i in (3,5)):
            for s in (-1,1):
                P=A+s*U;Q=B+s*U
                f=[P,Q,Q+v,P+v]
                if s>0:f=f[::-1]
                face(f,'shade')
    box((x-.035,-.14,1.081),(x+.035,-.081,1.088),'crimp','fblrt')
platform()
print('base',count())
for level in range(4):
    for package in range(3):parcel(level,package)
    # The shadowed fold down the middle of each course seals the
    # narrow cracks between the individual compressed bundles.
    z=.266+.232*level
    u=(.54,0,0) if level%2 else (0,.443,0)
    for s in (-1,1):
        direction=V((0,s,0) if level%2 else (s,0,0))
        plate(V((0,0,z))+direction*.0003,direction,u,(0,0,.114),'shade')
for z in (.382,.614,.846):
    for sign in (-1,1):plate((0,0,z+sign*.0005),(0,0,sign),(.54,0,0),(0,.443,0),"long0")
print('load',count())
for x in (-.3,.3):webbing(x)
print('TOTAL',tier,count())
assert count()<=(584,876,1168)[tier],count()
finish('Kraft parcels and webbing',Path(work)/'pallet.jpg')
