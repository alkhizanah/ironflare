"""Four crossed courses of folded kraft bundles on a real five-board deck."""
from pathlib import Path
import sys
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).parent))
from fabricate import *

def pallet(md):
    def timber(x,y,z,w,d,h,kind,index=0):
        corners=[V((x+s*w/2,y+q*d/2,z)) for s,q in ((-1,-1),(1,-1),(1,1),(-1,1))]
        top=[p+Z*h for p in corners]
        if kind=='Deck':
            a=index%5
            lo,hi=(a+.008)/5,(a+.992)/5
            md.face(top,'Deck',[(lo,0),(hi,0),(hi,1),(lo,1)])
        elif kind!='Block':md.face(top,'Rough',[(0,0),(0,3),(1,3),(1,0)])
        if kind in ('Deck','Bearer'):md.face(corners[::-1],'Rough')
        for i in range(4):
            span=(corners[i]-corners[i-1]).length
            end=(kind=='Deck' and i%2) or (kind!='Deck' and i%2==0)
            p=[corners[i-1],corners[i],top[i],top[i-1]]
            off=(index*.183+i*.119)%1
            if end:
                md.face(p,'End',[(off,0),(off+.29,0),(off+.29,h/span*.53),(off,h/span*.53)])
            else:
                md.face(p,'Rough',[(.038,off),(.038,off+span/.97),(.038+h*1.35,off+span/.97),(.038+h*1.35,off)])
    for i in range(3):
        y=(i-1)*.43
        timber(0,y,0,1.2,.12,.023,'Skid',i)
        for j in range(3):
            timber((j-1)*.53,y,.023,.14,.12,.067,'Block',i+j)
        timber(0,y,.09,1.2,.12,.026,'Bearer',i)
    for a in range(5):timber((a-2)*.24,0,.116,.219,.993,.034,'Deck',a)

def parcel(md,layer,k):
    across=layer%2==0
    h=.23125
    z=.15+h*layer
    cy=(k-1)*(.94/3) if across else 0
    cx=0 if across else (k-1)*.372
    a,b=(.558,.94/6+.00005) if across else (.18605,.47)
    # Front and back layers share one common strap contact plane.
    if across and k==0:cy+=.00005
    if across and k==2:cy-=.00005
    bot=.010+(.001 if k==1 else 0)
    top=.022 if layer==3 else .011
    def loop(z0,shrink,r):
        w,d=a-shrink,b-shrink
        return [V((x+cx,y+cy,z+z0)) for x,y in [
         (-w+r,-d),(w-r,-d),(w,-d+r),(w,d-r),(w-r,d),(-w+r,d),(-w,d-r),(-w,-d+r)]]
    rings=[loop(0,bot,0),loop(.015,0,.010 if md.t else 0)]
    if md.t==2:rings.append(loop(h*.5,-.0007,.0085))
    rings.extend([loop(h-top,0,.010 if md.t else 0),loop(h,top,0)])
    def coords(v,j):
        if j in (1,5):
            t=(v.x-cx)/(a*2)+.5
            short=not across
        else:
            t=(v.y-cy)/(b*2)+.5
            short=across
        frac=(v.z-z)/h
        n,idx=(12,3*layer+k) if short else (4,layer)
        return (.005+.99*t,(idx+.009+.982*frac)/n)
    for lo,hi in zip(rings,rings[1:]):
        for j in range(8):
            q=list(dict.fromkeys([tuple(v) for v in (lo[j-1],lo[j],hi[j],hi[j-1])]))
            if len(q)<3:continue
            q=list(map(V,q))
            if j%2==0:
                # Carry the paper around the crushed return with a darker tuck
                # on either side of a joined pair. Project vertically so it
                # never stretches across the pale top face.
                sx,sy=[(-1,-1),(1,-1),(1,1),(-1,1)][j//2]
                joined=(k-1)*(sy if across else sx)<=0
                uv=[]
                normals=[]
                for v in q:
                    dx=a-sx*(v.x-cx)
                    dy=b-sy*(v.y-cy)
                    w=min(1,max(0,.5+(dx-dy)/.020))
                    dz=(v.z-z)/h
                    n=V((sx*(1-w+.19),sy*(w+.19),max(-.91,min(.91,(dz-.5)*.57))))
                    normals.append(n.normalized())
                    uv.append((.023+.442*w+(.51 if joined else 0),.008+.984*dz))
                md.face(q,'Return',uv,normals)
            else:
                short=(j in (1,5))!=across
                normals=[]
                for v in q:
                    # Spread the turn from the flat into the compressed edge.
                    normal=[None,-Y,None,X,None,Y,None,-X][j].copy()
                    dz=v.z-z
                    if dz<.001:normal-=Z*1.21
                    elif dz>h-.001:normal+=Z*1.21
                    elif dz<.032:normal-=Z*.20
                    elif dz>h-.032:normal+=Z*.19
                    normals.append(normal.normalized())
                md.face(q,'Folds' if short else 'Kraft',[coords(v,j) for v in q],normals)
    for ring,side in [(rings[0],-Z),(rings[-1],Z)]:
        q=ring[1::2]
        if across:uv=[((v.y-cy)/(2*b)+.5,(k+.5+(v.x-cx)/(2*a))/3) for v in q]
        else:uv=[((v.x-cx)/(2*a)+.5,(k+.5+(v.y-cy)/(2*b))/3) for v in q]
        if side.z<0:md.panel(q,'Return',side,[(.038+.39*u,.005+.99*v) for u,v in uv])
        else:md.panel(q,'Crown',side,uv)

def webbing(md,x):
    # An unbroken, tensioned strip follows the two corners under the bearer.
    # The top of the kraft is 1.075 m. The crimp reaches the cap at 1.088 m.
    trace=[(-.5,.088),(-.5,.151),(-.4712,.169),(-.4712,1.055),(-.45,1.076),
           (.45,1.076),(.4712,1.055),(.4712,.169),(.5,.151),(.5,.088),(-.5,.088)]
    if md.t==2:
        trace[2:4]=[(-.4712,.169),(-.472,.49),(-.472,.93),(-.4712,1.055)]
    band=[[(x+s*.029,y,z) for s in S] for y,z in trace]
    for i in range(len(trace)-1):
        y,z=trace[i];yy,zz=trace[i+1]
        a,b=band[i];c,d=band[i+1]
        distance=math.hypot(yy-y,zz-z)
        md.face([a,b,d,c],'Webbing',[(0,0),(1,0),(1,distance/.475),(0,distance/.475)])
        if md.t:
            for s,l,r in [(-1,a,c),(1,b,d)]:
                p=V((0,zz-z,y-yy)).normalized()*.004
                md.panel([l,r,V(r)+p,V(l)+p],'Webbing',s*X)
    if not md.t:
        md.face([(x-.034,-.351,1.076),(x+.034,-.351,1.076),(x+.034,-.295,1.088),(x-.034,-.295,1.088)],'Crimp',RECT)
        md.face([(x-.034,-.295,1.088),(x+.034,-.295,1.088),(x+.034,-.280,1.076),(x-.034,-.280,1.076)],'Crimp',RECT)
    else:
        md.box(x,-.314,1.082,.067,.063,.012,'Crimp',.004 if md.t==2 else 0)

def build(md):
    pallet(md)
    for layer in range(4):
        for k in range(3):parcel(md,layer,k)
    for x in (-.30,.30):webbing(md,x)
    md.save('Bound cargo',dict(Webbing=(.88,0),Crimp=(.42,.58),Kraft=(.90,0),Crown=(.90,0),Folds=(.90,0)))
run('066',build)
