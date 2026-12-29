"""Spring cut from one half log. The feed stands on the -Y end."""
LIP='Powdered ledge'
palette[LIP]=('653e21','timber')
palette.update({WOOD:('724c29','timber'),END:('593d2b','rings'),OLD:('22180f','timber'),ZINC:('656a72','iron'),WATER:('303435','pool')})
def create():
    n=(8,12,18)[tier]
    front=-.841;rear=.919
    rim=.697
    def arc(inner=False,expand=0):
        rx,rz=(.263,.248) if inner else (.344+expand,.388+expand)
        return [(-rx*cos(i*pi/n),rim-rz*sin(i*pi/n)) for i in range(n+1)]
    def cut(y,inside):
        profile=arc(inside)
        points=[V((x,y,z)) for x,z in profile]
        s=1 if (y<0)!=inside else -1
        face(points[::s],WET if inside else END,uv=[(.5+x/.703,.02+(z-.307)/.404) for x,z in profile][::s])
    def hull(y0,y1,inside=False,expand=0,m=WOOD):
        profile=arc(inside,expand)
        for j in range(n):
            x,z=profile[j];q,h=profile[j+1]
            panel=[(x,y0,z),(x,y1,z),(q,y1,h),(q,y0,h)]
            s=-1 if inside else 1
            t=.019+.961*j/n
            uv=[(.01,t),(.99,t),(.99,t+.961/n),(.01,t+.961/n)]
            face(panel[::s],m,uv=uv[::s],soft=True)
    hull(front,rear);hull(front+.077,rear-.076,True,0,WET)
    for y in (front,rear):
        s=1 if y<0 else -1
        cut(y,False);cut(y+s*.077,True)
        face([(-.263,y,rim),(.263,y,rim),(.263,y+s*.077,rim),(-.263,y+s*.077,rim)][::s],WET,X)
    for s in (-1,1):
        x=s*.303
        face([(s*.263,front,rim),(s*.344,front,rim),(s*.344,rear,rim),(s*.263,rear,rim)][::s],WOOD,Y)
        prism((x,.039,.696),X,-Z,Y,octagon(.04,.022,.009),1.762,WOOD,END,skip=(0,4))
        face([(x-.031,front-.001,.718),(x+.031,front-.001,.718),(x+.031,rear+.001,.718),(x-.031,rear+.001,.718)],
             LIP,uv=[(0,0),(0,1),(1,1),(1,0)][::s])
    face([(-.176,-.764,.508),(.176,-.764,.508),(.176,.843,.508),(-.176,.843,.508)],WATER,
         uv=[(0,0),(1,0),(1,1),(0,1)])
    for y in (-.609,.648):
        for j in (0,1):
            profile=octagon(.145-j*.028,.088-j*.012,.034-j*.006)
            if tier and j:
                profile[5:5]=[(.044,.057),(-.044,.057)]
            prism((0,y,.088+j*(.174 if tier else .161)),Y,Z,X,profile,.671-j*.072,OLD,OLD)
        hull(y-.042,y+.042,False,.009,ZINC)
        for s in (-1,1):
            # The band turns over the rim. Its studs follow the curvature of the belly.
            box((s*.314,y,.705),(.078,.084,.032),ZINC,Y,skip=(-1,))
            for a in (.152,.42,.737):
                p=V((s*.353*cos(a),y,.697-.395*sin(a)))
                stud(p,V((s*cos(a),0,-sin(a))),.0165,METAL,.011,(4,6,9)[tier])
            if tier:
                for t in (-1,1):
                    for j in range(n//2):
                        k=j if s<0 else n-j-1
                        corners=[V((xx,y+t*.042,zz)) for exp in (.0,.009) for xx,zz in arc(False,exp)[k:k+2]]
                        face([corners[j] for j in (0,1,3,2)][::t],ZINC)
    # Grain is locked on each face, avoiding a change in tone between tiers.
    corners=octagon(.078,.083,.012)
    shaft=[V((x,y-.917,0)) for x,y in corners]
    for i,p in enumerate(shaft):
        q=shaft[(i+1)%8]
        a=.151 if i%4==0 else .710
        b=a+(.012 if i%2 else .105)
        u=.091+i*.027
        face([p,q,q+Z*.848,p+Z*.848],WOOD,uv=[(u,a),(u,b),(u+.642,b),(u+.642,a)])
    face(shaft[::-1],OLD)
    face([p+Z*.848 for p in shaft],OLD)
    rng.seed(4040)
    drift((0,-.917,.837),.099,.089,.069,(6,10,14)[tier])
    # Blackened rectangular spout with a visible opening and an angled lower lip.
    a=[V((x,-.858,.782+z)) for x,z in octagon(.039,.027,.007)]
    b=[V((x,-.707+.26*z,.766+z)) for x,z in octagon(.036,.025,.006)]
    skin(a[::-1],b[::-1],METAL,Y)
    c=[V((x,-.707+.26*z,.766+z)) for x,z in octagon(.03,.019,.005)]
    skin(b,c,ZINC)
    if tier:
        skin(c,[p-Y*.045 for p in c],METAL)
    else: face(c[::-1],METAL)
    path=[V((0,-.71,.751)),V((0,-.68,.734)),V((0,-.634,.651)),V((0,-.614,.502))]
    if tier==0:path.pop(1)
    for a,b in zip(path,path[1:]):pipe(a,b,.004,WATER,(3,4,6)[tier],closed=False,soft=True)
    for s,jobs in [(-1,[(-.749,-.358),(.236,.745)]),(1,[(-.614,-.112),(.201,.825)])]:
        for y0,y1 in jobs:
            steps=(3,5,8)[tier]
            prev=None
            for j in range(steps+1):
                t=j/steps
                x=.303*s+.004*sin(t*11+s)
                y=y0+(y1-y0)*t
                r=(.021+.01*min(1,sin(pi*t)*2.25))*rand(.81,1.14)
                row=[V((x+dx*r,y,.717+r*dz)) for dx,dz in [(-1,0),(0,rand(.33,.586) if 0<j<steps else .018),(1,0)]]
                if prev:
                    for k in range(2):
                        face([prev[k],prev[k+1],row[k+1],row[k]],SNOW,soft=True)
                prev=row
    fit()
