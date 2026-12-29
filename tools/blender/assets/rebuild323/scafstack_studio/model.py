"""Twenty round scaffold tubes and five steel-shod boards in two cradles."""
for k in 'Wood End Zinc Bore Frame Shoe Band'.split():
    palette[k]=('000000','steel')
features.update({'Zinc':(.59,.34),'Shoe':(.66,.22),'Bore':(.73,.06),'Frame':(.72,.23),'Band':(.69,.09)})

_make_surface=texture
def texture(key):
    mat=_make_surface(key)
    if key=='Band':
        mat.use_backface_culling=False
    return mat

def pole(row,i):
    # Offsets retain clear end stagger at both sides of the stock.
    k=row*5+i
    rng=Random(951+k*107)
    delta=rng.uniform(-.125,.125)
    left=-2.02967 if k==16 else -1.87+delta+rng.uniform(-.013,.013)
    right=2.01356 if k==8 else 1.87+delta+rng.uniform(-.013,.013)
    y=.62-i*.125-(row%2)*.055
    z=.158+row*.112
    n=(8,11,10 if row==3 or (row==0 and i in (0,1,4)) else 9)[tier]
    def ring(x,radius):
        return [V((x,y+radius*cos(tau*j/n),z+radius*sin(tau*j/n))) for j in range(n)]
    a,b=ring(left,.058),ring(right,.058)
    start=rng.random()
    rot=rng.random()
    for j in range(n):
        v=rot+j/n
        face([a[j-1],a[j],b[j],b[j-1]],'Zinc',soft=True,
             uv=[(start,v),(start,v+1/n),(start+2.08,v+1/n),(start+2.08,v)])
    # The two smaller tiers recess each mouth into a dark socket. At high
    # resolution the full interior runs through from one cut rim to the other.
    for s,edge,x in [(-1,a,left),(1,b,right)]:
        if tier==2:
            lip=ring(x,.052)
            if s<0:inner=lip
        for j in range(n):
            if tier==2:
                pts=[edge[j-1],edge[j],lip[j],lip[j-1]]
                uv=[(.015,.996),(.98,.996),(.98,.908),(.015,.908)]
            else:
                pts=[edge[j-1],edge[j],(x-.042*s,y,z)]
                uv=[(.015,.996),(.98,.996),(.48,.001)]
            face(pts if s>0 else pts[::-1],'Bore',uv=uv if s>0 else uv[::-1])
    if tier==2:
        for j in range(n):
            face([inner[j],inner[j-1],lip[j-1],lip[j]],'Bore',
                 uv=[(.02,.11),(.97,.11),(.97,.61),(.02,.61)])
for row in range(4):
    for col in range(5):
        pole(row,col)
print('Tubes',tris())

def plank(y,z,x,idx):
    # End shoes wrap the four edges of each board, leaving the sawn face visible.
    sec=cross_section(.281,.074,.007 if tier==1 else 0)
    def loop(x):return [V((x,y+u,z+v)) for u,v in sec]
    a,b=loop(x-1.826),loop(x+1.826)
    for j in range(len(a)):
        span=(a[j]-a[j-1]).length
        if span>.1:
            v,h=.005,.48
        elif span>.02:
            v,h=.5+idx*.1,.1
        else:
            v,h=.123,.02
        face([a[j-1],a[j],b[j],b[j-1]],'Wood',uv=[(.005,v),(.005,v+h),(.995,v+h),(.995,v)])
    p,q=loop(x-1.914),loop(x+1.914)
    skin(p,a,'Shoe')
    skin(b,q,'Shoe')
    for ring in (p[::-1],q):
        face(ring,'End',uv=[(.5+(pt.y-y)/.284,.5+(pt.z-z)/.075) for pt in ring])
for i,offset in enumerate([-.025,.062,-.077,.031,-.049]):
    plank(-.219 if i<3 else -.538,.137+(i if i<3 else i-3)*.076,offset,i)
print('Boards',tris())

def strap(x):
    # The tensioned band bears on the high tube row then falls to the divider.
    path=[(-.701,.457),(-.671,.487),(.008,.548),(.068,.556),(.572,.556),(.633,.533),(.697,.418)]

    left=[V((x-.027,y,z)) for y,z in path]
    right=[v+X*.054 for v in left]
    for j in range(1,len(path)):
        vertices=[left[j-1],right[j-1],right[j],left[j]]
        face(vertices,'Band',uv=FULL)
        # The rolled outer edge remains visible when sighting down the tubes.
        edge=right if x>0 else left
        p,q=edge[j-1],edge[j]
        hem=[p,q,q-.0055*Z,p-.0055*Z]
        face(hem if x<0 else hem[::-1],'Band',uv=FULL)

    if tier:
        box((x,.706,.427),(.102,.072,.071),'Frame',skip=(-1,-2))
        box((x,-.709,.318),(.098,.081,.073),'Shoe',skip=(-1,-2))

for x in (-1.5,1.5):
    box((x,0,.05),(.143,1.5,.1),'Frame',skip=(-1,))
    for y in (-.712,.016,.709):
        box((x,y,.33),(.083,.068,.46),'Frame',skip=(-1,))
    strap(x)
print('Total',tris())
