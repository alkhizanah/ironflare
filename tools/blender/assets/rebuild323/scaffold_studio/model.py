"""A single scaffold bay. The only diagonal sits behind the platform."""
for k in 'Yellow Plank Toe Nut Clamp Brace Foot Collar'.split():
    palette[k]=('000000','steel')
features.update({'Yellow':(.58,.042),'Nut':(.53,.3),'Brace':(.61,.27),
                 'Foot':(.75,.16),'Collar':(.6,.28),'Clamp':(.65,.25)})

def tube(a,b,r,m,n,cap=False):
    a,b=V(a),V(b)
    axis=(b-a).normalized()
    u=axis.cross(Z if abs(axis.z)<.91 else X).normalized()
    v=axis.cross(u)
    path=[(u*cos(i*tau/n)+v*sin(i*tau/n))*r for i in range(n)]
    x=rand(0,.91)
    y=rand(.002,.179)
    l=(b-a).length/(1.58 if m=='Yellow' else 1.3)
    for i,p in enumerate(path):
        q=path[(i+1)%n]
        t=y+i*.8/n
        face([a+p,a+q,b+q,b+p],m,uv=[(x,t),(x,t+.8/n),(x+l,t+.8/n),(x+l,t)],soft=True)
    if cap:face([b+p for p in path],m)

def sleeve(x,y,z):
    # Pressed sleeve and transverse clamping ear. The hex end sits on the lip.
    u=X if x>0 else -X
    v=Y if y>0 else -Y
    c=V((x,y,z))
    h=.049 if z<3 else .046
    n=(6,8,8)[tier]
    points=[V((.059*cos(i*tau/n),.059*sin(i*tau/n),0)) for i in range(n)]
    a=[c+p-Z*h for p in points]
    b=[p+Z*h*2 for p in a]
    for i in range(n):
        j=(i+1)%n
        face([a[i],a[j],b[j],b[i]],'Collar',uv=[(i/n,0),((i+1)/n,0),((i+1)/n,1),(i/n,1)],soft=True)
    face(b,'Clamp')
    if tier:face(a[::-1],'Foot')
    if tier:
        box(c-u*.076,(.07,.091,.057),'Clamp',skip=(-1,1 if x>0 else 3))
    else:
        face([c+v*.052+X*(-v.y*dx)+Z*dz for dx,dz in cross_section(.118,.051)],'Clamp',uv=FULL)
    center=c-u*(.077 if tier else .0)+v*(.047 if tier else .053)
    axis=-v.y*X
    def head(at,depth):
        path=[(cos(i*tau/6),sin(i*tau/6)) for i in range(6)]
        ring=[at+.024*(axis*i+Z*j) for i,j in path]
        if depth:skin([p-v*depth for p in ring],ring,'Foot')
        face(ring,'Nut',uv=[(.5+i*.48,.5+j*.48) for i,j in path])
    head(center,.013 if tier==2 else 0.)

for sign in (-1,1):
    x=sign*1.94
    for y in (-.65,.65):
        box((x-.001,y,.0225),(.122,.124,.045),'Foot',skip=(-1,))
        tube((x,y,.043),(x,y,3.1),.04,'Yellow',(6,8,10)[tier],True)
        for z in (.2,1.93,3.035):
            sleeve(x,y,z)
    for z in (.20,1.93,3.064):
        tube((x,-.65,z),(x,.65,z),.029,'Yellow',(5,6,8)[tier])
print('Standards',tris())
for y in (-.65,.65):
    for z,r in [(.2,.032),(1.93,.032),(2.52,.026),(3.067,.028)]:
        tube((-1.94,y,z),(1.94,y,z),r,'Yellow',(6,7,8)[tier])
    # Toe boards stand proud of the deck, finished with a folded metal rim.
    box((0,y*.95,2.079),(3.8,.033,.153),'Toe',X,skip=(0,2))
    for s in (-1,1):
        corners=[V((0,y*.95+s*.0165,2.079))-X*s*a+Z*h for a,h in cross_section(3.8,.153)]
        face(corners,'Toe',uv=FULL if s==-1 else [(1-u,1-v) for u,v in FULL])
    box((0,y*.95,2.155),(3.814,.042,.012),'Clamp',X,skip=(-1,1,3))

for i in range(4):
    y=-.45+i*.3
    sec=cross_section(.288,.058,.007 if tier else 0)
    a=[V((-1.972,y+u,1.987+h)) for u,h in sec]
    b=[p+X*3.944 for p in a]
    for j in range(len(a)):
        dy=(a[j]-a[j-1]).length
        offset=((i*7+j*3)%19)*.014
        face([a[j-1],a[j],b[j],b[j-1]],'Plank',
             uv=[(.001,offset),(.001,offset+dy*2.4),(.997,offset+dy*2.4),(.997,offset)])
    face(a[::-1],'Clamp')
    face(b,'Clamp')
print('Deck',tris())
tube((-1.94,.679,.223),(1.94,.679,1.907),.028,'Brace',(6,8,10)[tier])
for x in (1.62,1.9):
    tube((x,-.692,0),(x,-.692,1.954),.018,'Yellow',(5,6,8)[tier])
for j in range(1,7):
    tube((1.62,-.692,j*.3),(1.90,-.692,j*.3),.014,'Yellow',(5,6,7)[tier])
if tier==2:
    for x,y in [(-1.94,.65),(1.94,.65)]:
        z=.248 if x<0 else 1.87
        box((x-copysign(.073,x),y+.019,z),(.075,.076,.071),'Clamp',skip=(0,))
print('Total',tris())
