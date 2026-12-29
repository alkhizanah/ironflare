"""Two tied square cages and eighteen staggered loose lengths on transverse timber."""
import sys,random
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'crane_mif'))
from fabrication import Parts,build,tau,cos,sin,Vector

def rebar(name,tier):
    cells={i:(0,(i*96+2)/512,4/1024,92/512,1016/1024) for i in range(4)}
    for i in range(4):
        cells[i+4]=(0,386/512,(256*i+3)/1024,124/512,250/1024)
        cells[i+8]=(1,2/512,(64*i+2)/256,508/512,60/256)
        cells[i+12]=(1,(i*128+2)/512,194/256,124/512,60/256)
    m=Parts('rebar_mif',[('Rolled reinforcement',.65,.38),('Split timber',.84,.0)],cells)
    # The two cut sections are oriented normal to the long axis.
    def bar(p,q,r,n,cell,axial,phase):
        start=len(m.v)
        ring=[(cos(tau*k/n+phase),sin(tau*k/n+phase)) for k in range(n)]
        for x,y,z in (p,q):
            m.v.extend((x,y+a*r,z+b*r) if axial else (x+r*a,y+r*b,z) for a,b in ring)
        for k in range(n):
            i=start+k;j=start+(k+1)%n
            m.face([i,j,j+n,i+n],cell,[(k/n,0),((k+1)/n,0),((k+1)/n,1),(k/n,1)],True)
        uv=[(.5+.49*a,.5+.49*b) for a,b in ring]
        if axial:m.face(range(start+n-1,start-1,-1),4,uv[::-1])
        m.face(range(start+n,start+n*2),4,uv)
    # The half-diameter stirrup is continuous around all four bends.
    # Each end turns back toward the core at a different corner.
    def hoop(x,y,z,level):
        half=.302
        k=len(m.v)
        path=[]
        for sx,sy in ((-1,-1),(1,-1),(1,1),(-1,1)):
            if tier:
                if sx==sy:path.extend([(sx*half,sy*.271),(sx*.271,sy*half)])
                else:path.extend([(sx*.271,sy*half),(sx*half,sy*.271)])
            else:path.append((sx*half,sy*half))
        n=3
        for a,b in path:
            normal=Vector((a if abs(a)>.3 else 0,b if abs(b)>.3 else 0,0)).normalized()
            for i in range(n):
                t=i*tau/n
                m.v.append((x+a+normal.x*.014*cos(t),y+b+normal.y*.014*cos(t),z-.014*sin(t)))
        for j in range(len(path)):
            for v in range(n):
                def idx(t,s):return k+(t%len(path))*n+s%n
                m.face([idx(j,v),idx(j,v+1),idx(j+1,v+1),idx(j+1,v)],6,
                       [(v/n,0),((v+1)/n,0),((v+1)/n,1),(v/n,1)],True)
        # Projecting wire tails lie on the outside of the bend, the
        # stirrup hook itself aims inward. Each has a physical attachment.
        s=1 if level%2 else -1
        for sign in ((s,-s) if tier and (tier==2 or level>0) else (s,)):
            start=Vector((x+sign*.294,y-.291,z))
            end=start+Vector((-sign*.078,.082,-.017))
            if tier==2:m.tube(start,end,.010,6,3)
            else:
                i=len(m.v)
                for p in (start,end):m.v.extend([tuple(p+Vector((0,0,d))) for d in (-.009,.009)])
                m.face([i,i+2,i+3,i+1],6)
            # One clipped tail on Low and a two-turn lashing on High.
            base=Vector((x+sign*.277,y-.302,z))
            outer=base+Vector((sign*.037,-.027,-.043))
            i=len(m.v)
            for p in (base,outer):m.v.extend([tuple(p+Vector((sign*d,d,0))) for d in (-.004,.004)])
            m.face([i,i+2,i+3,i+1],7)
            if tier==2:
                i=len(m.v)
                for a,b,dz in [(.268,-.312,.002),(.29,-.313,.018),(.314,-.291,.011),(.316,-.278,-.01)]:
                    m.v.extend((x+sign*a,y+b,z+dz+o) for o in (-.004,.004))
                for j in range(i,i+6,2):m.face([j,j+2,j+3,j+1],7)
    for index,(x,y,h) in enumerate([(-.5,.5,2.),(.5,.46,1.72)]):
        for a,b in [(-1,-1),(1,-1),(1,1),(-1,1),(-1,0),(1,0),(0,1),(0,-1)]:
            xx=x+.28*a
            yy=y+.28*b
            # Only the outside legs are above timber. Inner legs reach the ground.
            z=.119 if abs(xx)>.65 else 0.
            bar((xx,yy,z),(xx,yy,h if a*b else h-.04),.022 if a*b else .020,(4,5,6)[tier],index,False,0.)
        for j in range(6-index):hoop(x,y,.28+.3*j,j+index)
    rng=random.Random(71)
    for row in range(3):
        n=(5,6,8)[tier]
        for i in range(7-row):
            y=-.42+(i-3+row*.5)*.089
            z=.167+row*(.070 if tier==1 else .075)
            a=-.938+rng.uniform(-.04,.035)
            b=.93+rng.uniform(-.04,.04)
            if i==2 and row==1:a=-.9892
            if i==1 and row==2:b=.97479
            bar((a,y,z),(b,y,z),.048,n,2+(i+row)%2,True,-tau/4)
    for x in (-.4,.4):
        k=len(m.v)
        profile=[(-.688,.115),(-.16,.115),(-.105,.147),(-.104,.184),(-.191,.34),(-.218,.354),(-.62,.354),(-.652,.34),(-.735,.184),(-.735,.15)]
        if tier!=1:profile=[(y,z+(.01 if z>.3 else 0)) for y,z in profile]
        for y,z in profile:m.v.extend([(x-.031,y,z),(x+.031,y,z)])
        for i in range(len(profile)):
            a=k+2*i;b=k+2*((i+1)%len(profile))
            m.face([a,b,b+1,a+1],5)
    for i,x in enumerate((-.75,.75)):
        m.box((x,0,.06),(.2,2,.12),8+i,(5,),{0:12+i,2:14+i,4:10})
        uv=m.u[-1]
        m.u[-1]=uv[1:]+uv[:1]
    m.save(name,'Construction / Tied reinforcement',tier)
build('071',rebar)
