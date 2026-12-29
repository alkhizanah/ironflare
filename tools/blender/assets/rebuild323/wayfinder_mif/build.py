"""Trail wayfinder. Post/board coordinates follow the alpine game mesh."""
import sys,random
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
import tools as m
from tools import face,make,lathe,block,X,Y,Z,V,PLANKS,cos,sin,tau

def post(tier):
    m.region='post'
    # Eased corners. Continuous vertical grain on all four faces.
    corners=[(-.079,-.07),(.079,-.07),(.09,-.059),(.09,.079),(.079,.09),(-.079,.09),(-.09,.079),(-.09,-.059)]
    for j,(x,y) in enumerate(corners):
        u,v=corners[(j+1)%8]
        uv=[(0,0),(0,1 if not j%2 else .108),(1,1 if not j%2 else .108),(1,0)]
        face([(x,y,.38),(u,v,.38),(u,v,2.548),(x,y,2.548)],'post'+str(j//2),uv)
    # The galvanized socket overlaps the snow and terminates in a rolled lip.
    m.region='socket'
    def ring(w,z):
        return [(i*w,j*(w-.01)+.01,z) for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))]
    last=ring(.115,.172)
    rows=[(.115,.394),(.106,.41)]
    if tier: rows=[(.115,.389),(.119,.398),(.112,.413)]
    for k,(w,z) in enumerate(rows):
        row=ring(w,z)
        for j in range(4):
            face([last[j-1],last[j],row[j],row[j-1]],'socket' if not k else 'head')
        last=row
    face(last,'rim')
    if tier==2:
        for s in (-1,1):
            lathe(V((0,.01+s*.104,.292)),s*Y,[(0,.026),(.013,.019)],5,'head','t',soft=False)

def drift(tier,top):
    m.region='cap' if top else 'bank'
    n=(8,8,11)[tier] if top else (14,14,16)[tier]
    rng=random.Random(594+int(top))
    radii=[]
    for j in range(n):
        a=j*tau/n
        r=rng.uniform(.89,1.103)
        radii.append((r*cos(a),r*sin(a)))
    def remap(x,i,lo,hi):
        vals=[v[i] for v in radii]
        return lo+(x-min(vals))*(hi-lo)/(max(vals)-min(vals))
    if top:
        xy=[(remap(x,0,-.108,.108),remap(y,1,-.094,.112)) for x,y in radii]
        levels=[(1,2.533,.004),(.78,2.609,.027)]
        peak=(.004,.009,2.6543)
    else:
        xy=[(remap(x,0,-.52,.5432214),remap(y,1,-.460596,.45768)) for x,y in radii]
        levels=[(1,0,0),(.58,.167,.036)] if not tier else [(1,0,0),(.81,.079,.031),(.49,.193,.037)]
        peak=(.011,.005,.266)
    def snow(ps):
        size=.23 if top else 1.1
        face(ps,'snow',[(.5+x/size,.5+y/size) for x,y,_ in ps],True)
    for k,(w,z,amp) in enumerate(levels):
        row=[(x*w,y*w,z+rng.uniform(-amp,amp)) for x,y in xy]
        if k:
            for j in range(n):snow([last[j-1],last[j],row[j],row[j-1]])
        last=row
    for j in range(n):snow([last[j-1],last[j],peak])

def crust(tier,i,l,r,z,side):
    m.region='edge snow'
    # Sections run across the narrow upper edge with thin, uneven overhangs.
    a,b=l+(.064 if side<0 else .002),r-(.064 if side>0 else .002)
    n=(4,5,7)[tier]
    rng=random.Random(8033+i)
    for j in range(n+1):
        t=j/n
        u=a+(b-a)*(.068+.864*t if j not in (0,n) and n<5 else t)
        if j==1:u=a+.024
        if j==n-1:u=b-.026
        h=rng.uniform(.029,.045)
        if j==(n//2+i-1) and n>4:h=.014
        front=-.159+rng.uniform(-.006,.005)
        back=-.084+rng.uniform(-.004,.008)
        if j in (0,n):
            row=[(u,front,z-.002),(u,front,z-.002),(u,back,z-.002),(u,back,z-.002)]
        else:
            row=[(u,front,z-rng.uniform(.004,.012)),(u,front+.008,z+h),
                 (u,back-.009,z+h+rng.uniform(-.008,.008)),(u,back,z-.005)]
        if j:
            for k in range(3):
                ps=[last[k],row[k],row[k+1],last[k+1]]
                coords=[(t-1/n,0),(t,0),(t,1),(t-1/n,1)]
                if j==1 and k!=1:ps.pop();coords.pop()
                if j==n and k!=1:ps.pop(2);coords.pop(2)
                face(ps,'snow',coords,True)
        last=row

def plank(tier,i,l,r,z,side):
    m.region='plank'
    def outline(y,e):
        a,b=l+e,r-e
        top=z+.111-e
        bot=z-.111+e
        pts=[(a,y,bot),(b,y,bot)]
        if side>0:pts.extend([(b,y,top-.053),(b-.065,y,top),(a,y,top)])
        else:pts.extend([(b,y,top),(a+.071,y,top),(a,y,top-.055)])
        return pts
    def planar(ps,tag):
        face(ps,'board'+str(tag),[((x-l)/(r-l),(w-z+.111)/.222) for x,y,w in ps])
    ends=[(-.151,0),(-.091,0)]
    if tier:ends=[(-.151,.005),(-.146,0),(-.089,0)]
    for k,(y,e) in enumerate(ends):
        row=outline(y,e)
        if not k:planar(row,i)
        else:
            for j in range(5):
                ps=[last[j],last[j-1],row[j-1],row[j]]
                if abs(last[j][0]-last[j-1][0])<.08:
                    v0,v1=[(.02,.83),(.12,.99),(.39,.997)][i]
                    if i==1:v0,v1=v1,v0
                    face(ps,'end',[(0,v1),(0,v0),(1,v0),(1,v1)])
                else:
                    face(ps,'board'+str(i),[(.032,.11),(.961,.11),(.961,.26),(.032,.26)])
        last=row
    planar(last[::-1],i+3)
    crust(tier,i,l,r,z+.111,side)
    m.region='bolts'
    # One continuous steel saddle runs behind the board and laps onto the post.
    block((0,-.078,z),(.35,.032,.092),'rim','f',rear='strap')
    for s in (-1,1):
        x=.134*s
        block((x,-.159,z),(.068,.018,.072),'rim','b',front='nut')
        if tier:
            lathe(V((x,-.167,z)),-Y,[(0,.021),(.013,.015)],5 if tier==1 else 6,'head','t')
        if tier==2:
            lathe(V((x,-.063,z)),Y,[(0,.022),(.017,.018)],5,'head','t',soft=False)
def build(tier):
    post(tier)
    for i,q in enumerate(PLANKS):plank(tier,i,*q)
    for top in (False,True):drift(tier,top)
make(build)
