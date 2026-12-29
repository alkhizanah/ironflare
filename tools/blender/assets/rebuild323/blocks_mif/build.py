"""Dry-stacked precast wall. Omit four fully hidden boss and socket pairs."""
from pathlib import Path
import sys
sys.dont_write_bytecode=True
sys.path[:0]=[str(Path(__file__).resolve().parent),str(Path(__file__).resolve().parent.parent/'bag_mif')]
from workshop import *
from finish import NAME,H,faceuv,enduv,beduv,textures

def connect(a,b,emit):
    # Every vertex of the outer form runs to its corresponding arris on the inner.
    for j in range(len(a)):
        emit([a[j-1],a[j],b[j],b[j-1]])

def bridge(short,long,emit):
    for j in range(4):
        emit([short[j-1],short[j],long[j*2],long[j*2-1]])
        emit([long[j*2],long[j*2+1],short[j]])

def rectangle(s,t,b,h,d=0):
    return [(s,b,d),(t,b,d),(t,h,d),(s,h,d)]

def arris(dx,dz,zc,d,k):
    a,b=-dx,dx;l,h=zc-dz,zc+dz
    # Per corner the first pair of points straddles the chamfer.
    return [(a,l+k,d),(a+k,l,d),(b-k,l,d),(b,l+k,d),
            (b,h-k,d),(b-k,h,d),(a+k,h,d),(a,h-k,d)]

def aperture(emit,outer,tier,rng):
    chamfer=tier>0
    last=outer
    for he,ve,depth,k in [(.101,.074,0,.014),(.085,.056,.021,.009),(.067,.043,.161,.007)]:
        cur=arris(he,ve,.267,depth,k) if chamfer else rectangle(-he,he,.267-ve,.267+ve,depth)
        jitter=.005 if depth<.005 else .0025
        cur=[(x+rng.uniform(-jitter,jitter),z+rng.uniform(-jitter,jitter),d) for x,z,d in cur]
        (bridge if len(cur)!=len(last) else connect)(last,cur,emit)
        last=cur
    emit(last)

def block(g,tier,id,cx,z0):
    rng=Random(id*511+1809)
    def solid(pts,uv,out):
        g.face([(x+cx,y,z+z0) for x,y,z in pts],0,uv,out=out)
    def localbed(p,n):
        solid(p,[beduv(x*(-1 if id%2 else 1),y*(-1 if id>1 else 1)) for x,y,z in p],n)
    def cap(z,k):
        return [(-.7915+k,-.41+k,z),(.7915-k,-.41+k,z),
                (.7915-k,.41-k,z),(-.7915+k,.41-k,z)]
    def section(h,jit):
        s=[]
        for x,y,z in cap(h,0):
            c=rng.uniform(.019,.038)
            if h<.05 and rng.random()<.53:c+=rng.uniform(.005,.033)
            a=(x*(1-c/.7915),y,h+rng.uniform(-jit,jit))
            b=(x,y*(1-c/.41),h+rng.uniform(-jit,jit))
            s.extend([b,a] if x*y>0 else [a,b])
        return s
    base=cap(0,.036);crest=cap(H,.026)
    low,high=section(.024,.009),section(H-.027,.005)
    localbed(base,-Z);localbed(crest,Z)
    for ring,ext,s in [(base,low,-1),(crest,high,1)]:
        bridge(ring,ext,lambda p:localbed(p,s*Z))
    for sign in (-1,1):
        j=1 if sign<0 else 5
        a,b=sorted([low[j],low[j+1]])
        c,d=sorted([high[j],high[j+1]])
        left,right=[],[]
        # Upper split separates the fine mold strip from the lift opening.
        for p,q,ls in [(a,c,left),(b,d,right)]:
            ls.append(p)
            for h in ([.168,.428,.687] if tier==2 else [.428]):
                xx=p[0]+(q[0]-p[0])*(h-p[2])/(q[2]-p[2])
                if tier==2:xx-=np.sign(xx)*rng.uniform(-.006,.021)
                ls.append((xx,sign*.41,h))
            ls.append(q)
        def wall(loop):
            view=id if sign<0 else (id+3)%6
            flip=-1 if sign>0 else 1
            pts=[(x,sign*(.41-t),z) for x,z,t in loop]
            solid(pts,[faceuv(view,flip*x,z-.005 if t>0 and .20<z<.223 else z) for x,z,t in loop],sign*Y)
        for ix in range(1,len(left)):
            p=[left[ix-1],right[ix-1],right[ix],left[ix]]
            boundary=[(x,z,0) for x,y,z in p]
            h1=boundary[0][1];h2=boundary[-1][1]
            if h1<.267<h2:aperture(wall,boundary,tier,rng)
            elif h1<.598<h2:
                mouth=rectangle(-.635,.635,.574,.622)
                inner=rectangle(-.63,.63,.58,.616,.008)
                connect(boundary,mouth,wall);connect(mouth,inner,wall);wall(inner)
            else:wall(boundary)
        for pts,tail in [(left,-1),(right,1)]:
            k=(0 if tail<0 else 3) if sign<0 else (7 if tail<0 else 4)
            lip=[low[k],*pts,high[k]]
            n=sign*Y+tail*X
            solid(lip,[enduv(id,(.81*(y-(abs(x)-.7915)*sign)),z) for x,y,z in lip],n)
        k=3 if sign>0 else 7
        p=[low[k],low[(k+1)%8],high[(k+1)%8],high[k]]
        solid(p,[enduv(id+int(sign>0),y,z) for x,y,z in p],sign*X)

def boss(g,tier,id,x,h):
    rng=Random(51+295*id);n=(9,14,17)[tier]
    start=rng.random()*tau
    radii=[rng.uniform(-.005,.005) for j in range(n)]
    spall=rng.randrange(n)
    previous=None
    profile=[(-.001,.172),(.068,.148),(.08,.13)]
    if tier==2:profile.insert(1,(.012,.173))
    for z,r in profile:
        cur=[]
        for j in range(n):
            a=start+tau*j/n
            loss=(.012 if j==spall and z>.02 else 0)
            radius=r+radii[j]-loss
            height=z-rng.uniform(0,.001 if z<0 else .003)-.38*loss
            if id==1 and j==0 and z==.08:height=z
            cur.append((x+radius*cos(a),radius*sin(a),h+height))
        if previous:
            for j in range(n):
                p=[previous[j-1],previous[j],cur[j],cur[j-1]]
                # Keep local weathering within each cast island.
                # Wrap the collar in two strips, each a continuous 53 cm across.
                mid=(n+1)//2
                offset=-.372 if j<mid else -.205
                uv=[enduv(id,offset+.53*(j%mid+(k in [1,2]))/mid,.014+max(0,v[2]-h)) for k,v in enumerate(p)]
                g.face(p,0,uv)
        previous=cur
    uv=[beduv(xx-x+.17*(id%4-1.5),y+.15*(id%3-1)) for xx,y,z in cur]
    g.face(cur,0,uv,out=Z)

def model(g,tier):
    for i,c in enumerate([-1.5885,0,1.5885,-.79425,.79425]):
        block(g,tier,i,c,H if i>=3 else 0)
    for j,x in enumerate([-1.985625,-1.191375,-.397125,.397125,1.191375,1.985625]):
        boss(g,tier,j,x,H if abs(x)>1.5 else 2*H)

run('046',[(NAME,.91,0.)],textures,model)
