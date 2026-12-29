"""Clipped sheet steel chassis, turned edges and formed rear saddle clamps."""
def skin():
    def rim(inset,d):
        x=1-inset;b=.78+inset;t=2.20-inset;c=.032-inset*.44
        points=[(-x+c,b),(x-c,b),(x,b+c),(x,t-c),(x-c,t),(-x+c,t),(-x,t-c),(-x,b+c)]
        return [p(u,d,v) for u,v in points],[((u+x)/(2*x),(v-b)/(t-b)) for u,v in points]
    fields=[(.021,.039),(0,.031),(0,-.024),(.023,-.033)]
    if tier==2:fields=[(.022,.039),(.012,.043),(0,.029),(0,-.024),(.012,-.036),(.023,-.033)]
    runs=[rim(*f) for f in fields]
    face(runs[0][0],'film',runs[0][1])
    face(runs[-1][0],'back',runs[-1][1],False,True)
    for (a,_),(b,_) in zip(runs,runs[1:]):
        for i in range(8):
            j=(i+1)%8
            uv=section(0,1,0,min(1,(a[j]-a[i]).length/1.42))
            face([a[i],b[i],b[j],a[j]],'fold',uv)
def foot(x):
    loops=[]
    for w,h,z in [(.16,.25,0),(.16,.25,.073),(.139,.229,.10)]:
        loops.append([V((x+u,v,z)) for u,v in section(-w,w,-h,h)])
    for a,b,k in [(loops[0],loops[1],'mass'),(loops[1],loops[2],'socket')]:
        for i in range(4):
            j=(i+1)%4
            face([a[i],a[j],b[j],b[i]],k)
    face(loops[-1],'top')
    if tier==2:
        box(x-.059,x+.059,-.132,-.018,.099,.12,'socket','flrtu')
def saddle(c):
    # Formed U-shape with two flanges bolted to the rear sheet.
    z=1.117
    path=[(-.126,.047),(-.054,.047),(-.054,.137),(.054,.137),(.054,.047),(.126,.047)]
    for j,((u,v),(u2,v2)) in enumerate(zip(path,path[1:])):
        key='flange' if j in (0,4) else 'strap'
        face([p(c+u,-v,z),p(c+u2,-v2,z),p(c+u2,-v2,z+.105),p(c+u,-v,z+.105)],key,UV,False,True)
        if j in (0,4):
            for t in ((z,z+.105) if tier else (z+.105,)):
                face([p(c+u,-.031,t),p(c+u2,-.031,t),p(c+u2,-v2,t),p(c+u,-v,t)],'strap',UV,False,t==z)
    if tier:
        for sign in (-1,1):
            x=c+sign*.09
            n=6
            pts=[(cos(tau*i/n),sin(tau*i/n)) for i in range(n)]
            a=[p(x+.021*i,-.046,z+.052+.021*j) for i,j in pts]
            b=[p(x+.021*i,-.069,z+.052+.021*j) for i,j in pts]
            face(b,'nut',[(.5+.47*i,.5+.47*j) for i,j in pts],False,True)
            for i in range(n):
                j=(i+1)%n
                face([a[i],b[i],b[j],a[j]],'strap')
skin()
for x in (-.76,.76):
    box(x-.045,x+.045,-.122,-.032,.09,1.458,'post','flrtu',keys={'t':'fold'})
    foot(x)
    saddle(x)
