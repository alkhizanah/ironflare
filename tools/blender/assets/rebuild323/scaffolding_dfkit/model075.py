"""Twenty individually staggered pipes beside two separate piles of decking."""
def pipe(l,r,y,z,index):
    n=(8,12,16)[tier]
    circle=[V((0,cos(i*tau/n),sin(i*tau/n))) for i in range(n)]
    # True continuous bore, one concentric inward-facing sleeve and one
    # weathered exterior. End cuts meet both walls with a thin sawn edge.
    for k,radius,reverse in [('zinc'+str(index%4),.0593,False),('liner',.049,True)]:
        for i in range(n):
            a=circle[i]*radius;b=circle[(i+1)%n]*radius
            start=V((l+.00018,y,z));end=V((r-.00018,y,z))
            v0=0
            v1=1
            if not reverse and index%2:v0,v1=1,0
            face([start+a,start+b,end+b,end+a],k,[(v0,i/n),(v0,(i+1)/n),(v1,(i+1)/n),(v1,i/n)],True,reverse)
    h=.0633
    for x in [l,r]:
        face([V((x,y+a,z+b)) for a,b in section(-h,h,-h,h)],'rim',UV,False,x==l)
def stack():
    # Measured stagger offsets from the original game object. The innermost
    # tubes are aligned between cradle stakes so they cannot clip a divider.
    starts=[-1.8088,-1.7116,-1.7190,-1.8173,-1.9405,
            -1.7217,-1.8775,-1.7755,-1.8610,-1.9376,
            -1.6849,-1.7965,-1.7385,-1.8359,-1.7692,
            -1.9475,-1.8552,-1.9033,-1.7121,-2.02967]
    for i,l in enumerate(starts):
        row,col=divmod(i,5)
        r=2.01356 if i==10 else l+3.69846+(i%5-2)*.002
        pipe(l,r,.621-.121*col-.059*(row%2),.1593+.103*row,i)
    for i,(l,r) in enumerate([(-2.008,1.845),(-1.948,1.909),(-1.915,1.961),(-1.948,1.907),(-1.861,2.003)]):
        d=.208 if i<3 else .523
        z=.1+(i if i<3 else i-3)*.088
        edge='end'+str(i%3)
        box(l,r,d-.145,d+.145,z,z+.087,'timber'+str(i),keys={'l':edge,'r':edge})
    for x in (-1.4861,1.4861):
        box(x-.07,x+.07,-.75,.75,0,.10,'rack','flrtu')
        for d in (-.715,-.002,.708):
            depth=.034 if d!=-.002 else .016
            top=.56 if abs(d)>.1 else .439
            box(x-.049,x+.049,d-depth,d+depth,.099,top,'leg','flrtu',keys={'t':'buckle'})
        # Wide webbing wraps the upper row and turns down to bolted saddles
        # on the two outer supports. Its inner side is visible over the wood.
        path=[(-.68,.454),(-.636,.497),(-.565,.529),(.512,.529),(.598,.522),(.644,.487),(.678,.431)]
        for j,((p0,b0),(p1,b1)) in enumerate(zip(path,path[1:])):
            a=x-.044;b=x+.044
            if not tier:b0-=.0016;b1-=.0016
            face([p(a,p0,b0),p(a,p1,b1),p(b,p1,b1),p(b,p0,b0)],'strap',section(j/6,(j+1)/6,0,1))
            if tier:
                for sign in [-1,1]:
                    q=x+sign*.044
                    face([p(q,p0,b0-.006),p(q,p1,b1-.006),p(q,p1,b1),p(q,p0,b0)],'strap',UV,False,sign>0)
                face([p(a,p0,b0-.006),p(b,p0,b0-.006),p(b,p1,b1-.006),p(a,p1,b1-.006)],'strap')
        for d in [-.658,.664]:
            z=.435 if d>0 else .455
            box(x-.052,x+.052,d-.025,d+.025,z-.018,z+.025,'buckle','flrtu' if tier else 'lrt')
stack()
