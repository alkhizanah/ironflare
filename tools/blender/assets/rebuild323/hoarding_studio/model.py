"""Four-sheet timber enclosure with a concrete shoe row and two rear stays."""
for m in ['Ply0','Ply1','Ply2','Ply3','Rear','FaceGrain','Timber','Toe','Seam','Cast','Nose','Dust','Cut','Pin']:
    palette[m]=('000000','rings' if m in ['Cut','Pin'] else 'grain')
features.update({'Cast':(.95,0.),'Nose':(.93,0.),'Pin':(.56,.28),'Timber':(.79,0.)})

def pin(c,u,v,r,d=0.):
    c=V(c)
    n=u.cross(v)
    k=(5,6,8)[tier]
    loop=[(cos(i*tau/k),sin(i*tau/k)) for i in range(k)]
    q=[c+r*(u*a+v*b)+n*d for a,b in loop]
    if d>0: skin([p-n*(d+.00065) for p in q],q,'Seam')
    face(q,'Pin',uv=[(.5+.465*a,.5+.465*b) for a,b in loop])

def beam_wood(a,b,w,h,cut=0,material='Timber',axis=X):
    a,b=V(a),V(b)
    n=(b-a).normalized()
    u=axis
    v=n.cross(u)
    shape=cross_section(w,h,cut)
    c=[a+u*x+v*y for x,y in shape]
    d=[p+(b-a) for p in c]
    for j in range(len(shape)):
        s=(d[j]-d[j-1]).length
        offset=rand(0,.73)
        t=rand(.07,.31)
        scale=(b-a).length/2.31
        if scale+offset>.998:
            scale=min(scale,.996)
            offset=.002
        if material=='Toe' and s>.19:
            offset,t,scale=.002,.005,.996
        narrow=min(s/.241,.994-t)
        normal=(c[j]-c[j-1]).cross(d[j]-c[j]).normalized()
        surface='FaceGrain' if normal.y>.93 and material=='Timber' else material
        face([c[j-1],c[j],d[j],d[j-1]],surface,
             uv=[(offset,t),(offset,t+narrow),(offset+scale,t+narrow),(offset+scale,t)])
    face(c[::-1],'Cut')
    face(d,'Cut')

# A narrow black backing inside each reveal stops daylight at the joint.
for x in (-1,0,1):
    box((x,.002,1.265),(.021,.022,2.053),'Seam',skip=(1,3,-1,-2))
for i in range(4):
    x=i-1.5
    f=-.025+(.0,.001,-.001,.0003)[i]
    b=.034
    w=.987
    pts=cross_section(w,b-f,.0042)
    lower=[V((x+a,(b+f)*.5+d,.24)) for a,d in pts]
    upper=[p+Z*2.05 for p in lower]
    for j in range(8):
        k=(j+1)%8
        # Stripes wrap just onto the edge before the exposed lamination.
        if j in (0,4):
            uv=FULL if j==0 else [((i+a)*.25,d) for a,d in FULL]
        elif j in (2,6):
            uv=[(.211,.002),(.266,.002),(.266,.998),(.211,.998)]
        else:
            uv=[(.002,.002),(.007,.002),(.007,.998),(.002,.998)]
        face([lower[j],lower[k],upper[k],upper[j]],'Rear' if j==4 else 'Ply'+str(i),uv=uv)
    for side in [-1,1]:
        for z in (.36,.96,2.18):
            pin((x+.418*side,f-.0007,z),X,Z,.0115,.0026 if tier==2 and z>1 else 0.)
print('Ply',tris())

beam_wood((-2,.0325,2.345),(2,.0325,2.345),.195,.11,.011,axis=Y)
beam_wood((-2,-.01,.12),(2,-.01,.12),.09,.24,.008,'Toe',Y)
for x in (-1.96,-.65,.65,1.96):
    beam_wood((x,.079,0),(x,.079,2.29),.08,.09,.0043 if tier else 0)
    for z in (.114,2.193):
        pin((x,.1247,z),-X,Z,.012)
    if tier:
        for z in (.119,2.346):
            pin((x,(-.0557 if z<1 else -.0657),z),X,Z,.009)
for x in (-.65,.65):
    # The brace lands toward the outside of the heel, clear of the post.
    splay=copysign(.066,x)
    beam_wood((x,.103,1.55),(x+splay,.43,.09),.079,.07,.0038 if tier else 0)
    beam_wood((x,.115,.12),(x+splay,.402,.12),.063,.059,.003 if tier==2 else 0)
    beam_wood((x,.34,.045),(x,.469,.045),.225,.09,.008)
    normal=V((0,1,.327/1.46)).normalized()
    for k in (.04,.943):
        p=V((x+splay*k,.103+.327*k,1.55-1.46*k))+normal*.0357
        pin(p,-X,V((0,-normal.z,normal.y)),.014,.003 if tier else 0.)
    if tier:
        for z in (.117,1.49):
            for s in (-1,1):
                pin((x+splay*(1.55-z)/1.46+s*.0407,.424 if z<1 else .12,z),s*Y,Z,.0108)
print('Wood',tris())

def shoe(x,idx):
    # Worn arrises on the block, a flat heel, a slight slope then a raised toe.
    rear=-.054
    front=-.475
    contour=[(front,0.),(rear,0.),(rear,.188),(-.066,.20),(-.265,.20),(-.296,.193),
             (-.451,.116),(-.475,.094)]
    if tier:
        contour[-1:]=[(-.47,.104),(-.475,.093),(-.475,.019),(-.466,0.)]
        contour=contour[1:]
    def section(offset,bevel):
        return [V((x+offset, y+bevel*(.98 if y<-.326 else -.88 if y>-.16 else .0),
                   z-(bevel*(1 if z>.087 else 0.)))) for y,z in contour]
    left=section(-.24,.0115)
    right=section(.24,.012)
    a=section(-.229,0.)
    b=section(.228,0.)
    for l,r in [(left,a),(a,b),(b,right)]:
        for i in range(len(a)):
            if a[i].z==a[i-1].z==0:continue
            src=[l[i-1],l[i],r[i],r[i-1]]
            side=a[i].z<=.116 and a[i-1].z<=.116
            if side:
                uv=[(.01+(.245+p.x-x)*1.98,p.z/.137+.002) for p in src]
            else:
                uv=[(.51+(p.x-x)*1.69+idx*.22,p.y*1.83+p.z*.75+.1*idx) for p in src]
            face(src,'Nose' if side else 'Cast',uv=uv)
    for pts in [left[::-1],right]:
        face(pts,'Nose',uv=[(p.y*1.81+.1*idx,p.z*4.821+.004) for p in pts])
    # A thin coverage mask extends beyond each side of the cast concrete.
    face([(x-.463,-.475,.00055),(x+.463,-.475,.00055),(x+.463,-.031,.00055),(x-.463,-.031,.00055)],
          'Dust',uv=FULL if idx!=1 else FULL[2:]+FULL[:2])
    if tier:
        rng=Random(936+idx)
        for j in range(6 if tier==1 else 11):
            side=rng.choice([-1,1])
            cx=x+side*rng.uniform(.235,.364)
            cy=rng.uniform(-.437,-.077)
            radius=rng.uniform(.004,.016)
            v=[V((cx+radius*cos(t),cy+.74*radius*sin(t),.0004)) for t in (0,2.22,4.31)]
            for k in range(3):
                face([v[k-1],v[k],V((cx,cy,radius*.65))],'Cast')
for i,x in enumerate((-1.30,0,1.30)):
    shoe(x,i)
print('Total',tris())
