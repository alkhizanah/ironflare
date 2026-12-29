"""A strapped, cross-stacked load. The wrapping folds around the pack, never the pallet voids."""
import sys
from pathlib import Path
from math import sin,cos,pi
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'cabins_mif'))
import geometry as g
from geometry import face,box,V,quad
M={n:(.78,0,.11) for n in ('Kraft_A','Kraft_B','Kraft_C','Flap_A','Flap_B','Flap_C','Deck','Block','Growth')}
M.update(Web=(.68,0,.15),Buckle=(.42,.52,.33))
def timber(level):
    g.section='Pine pallet'
    for y in [-.43,0,.43]:
        box((0,y,.014),(1.2,.12,.028),'Deck','u',{'l':'Growth','r':'Growth'})
        for x in [-.526,0,.526]:
            box((x,y,.069),(.143,.12,.082),'Block','tu',{'f':'Growth','b':'Growth'})
    for i in range(5):
        box(((i-2)*.24,0,.13),(.216,.992,.04),'Deck','',{'f':'Growth','b':'Growth'},{'t':[(0,0),(0,1),(1,1),(1,0)]})
def cargo(j,i,level):
    # Local X runs across a package, Y along its length.
    g.section='Pressed bundles'
    lengthwise=(j%2==1)
    pitch=.367 if lengthwise else .31
    hw=(pitch-.00018)*.5
    L=.465 if lengthwise else .55
    base=.15+j*.232
    height=.232
    c=V(((i-1)*pitch,0,base)) if lengthwise else V((0,(i-1)*pitch,base))
    ex=V((1,0,0)) if lengthwise else V((0,-1,0));ey=V((0,1,0)) if lengthwise else V((1,0,0))
    ez=V((0,0,1))
    def section(k,t,u):
        w=hw-t;h=height-2*t
        r=.016 if j!=3 else .022
        out=[]
        for m,(x,z,dx,dz) in enumerate([(-w+r,0,-.19,-1),(w-r,0,.19,-1),(w,r,1,-.21),(w,h-r,1,.21),(w-r,h,.19,1),(-w+r,h,-.19,1),(-w,h-r,-1,.21),(-w,r,-1,-.21)]):
            n=ex*dx+ez*dz+ey*u
            out.append((c+ex*x+ey*k+ez*(z+t),n,(x/(hw*2)+.5,(z+t)/height)))
        return out
    margin=.016 if level==2 or (level==1 and i!=1 and j>0) else 0
    slices=[section(-L+margin,0,-.19),section(L-margin,0,.19)]
    if level==2 and j==3:
        slices.insert(1,section((i-1)*.038,-.001,0))
    if level==2 or (level==1 and i!=1 and j>0):
        slices=[section(-L,.013,-2.8),*slices,section(L,.013,2.8)]
    skin='Kraft_'+'ABC'[(i+2*j)%3]
    for a,b in zip(slices,slices[1:]):
        for k in range(8):
            l=(k+1)%8
            data=[a[k],b[k],b[l],a[l]]
            pts,norm,st=zip(*data)
            uv=[((p-c).dot(ey)/(2*L)+.5,(q if k in (2,6) else x) if k%2==0 else (.98 if p in (pts[2],pts[3]) else .92)) for p,(x,q) in zip(pts,st)]
            face(pts,skin,uv,norm)
    for end,row in enumerate([slices[0],slices[-1][::-1]]):
        flap='Flap_'+'ABC'[(i+j+end)%3]
        p,n,uv=zip(*row)
        face(p,flap,uv,[ey*(2*end-1)+ex*((u-.5)*.38)+ez*((v-.5)*.43) for u,v in uv])
def straps(level):
    g.section='Tension bands'
    # Bearing surfaces follow the deck edge, compressed top roll and flat top.
    bend=1.079 if not level else 1.068
    yz=[(-.497,.107),(-.5,.117),(-.5,.152),(-.47,.171),(-.47,1.039),(-.467,bend),(-.443,1.082),(.443,1.082),(.467,bend),(.47,1.039),(.47,.171),(.5,.152),(.5,.117),(.497,.107)]
    for x in [-.30,.30]:
        face([(x-.032,.497,.107),(x+.032,.497,.107),(x+.032,-.497,.107),(x-.032,-.497,.107)],'Web')
        for i,((y1,z1),(y2,z2)) in enumerate(zip(yz,yz[1:])):
            def point(q,y,z):return (x+q*.032,y,z)
            p=[point(-1,y1,z1),point(1,y1,z1),point(1,y2,z2),point(-1,y2,z2)]
            v=max(.044,((y2-y1)**2+(z2-z1)**2)**.5*3.5)
            face(p,'Web',[(0,0),(1,0),(1,v),(0,v)])
            if level==2 or (level and i in (3,6,9)) or i==6:
                for side in (-1,1):
                    u=[point(side,y,z) for y,z in [(y1,z1),(y2,z2),(y2*.984,z2-.005),(y1*.984,z1-.005)]]
                    face(u if side<0 else u[::-1],'Web')
        box((x,-.313,1.084),(.069,.073,.008),'Buckle','u')
        if level:box((x,.313,1.084),(.069,.073,.008),'Buckle','u')
def build(level):
    timber(level)
    for j in range(4):
        for i in range(3):cargo(j,i,level)
    straps(level)
g.make('066',M,build)
