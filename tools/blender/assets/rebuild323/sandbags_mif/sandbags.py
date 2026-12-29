"""Five compressed courses of staggered canvas sacks, one bag deep."""
import sys,random
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'crane_mif'))
from fabrication import Parts,build,sin,cos,tau,Vector,SPEC

def level(row,x,y):
    if not row:return 0.
    base=[0,.198,.412,.64,.892,1.173][row]
    return base+.014*sin(7.32*x+3.5*row+.68*y)+.012*cos(3.2*x+row*4.2)+.012*y*sin(8.41*x-row)
def sandbags(name,tier):
    cells={i:(0,(i%6*170+4)/1024,(i//6*73+4)/1024,162/1024,65/1024) for i in range(80)}
    m=Parts('sandbags_mif',[('Field canvas',.91,0.)],cells)
    profiles=[(-.635,-1),(.635,-1),(1.,0),(.58,1),(-.58,1),(-1,0)]
    if tier==2:
        profiles=[(-.65,-1),(.65,-1),(1.,-.1),(.91,.62),(.55,1),(-.55,1),(-.91,.62),(-1,-.1)]
    n=len(profiles)
    def bag(row,a,b,left,right,serial):
        rnd=random.Random(7145+serial)
        width=b-a
        offset=rnd.uniform(-.016,.016)
        yaw=rnd.uniform(-.022,.022)
        bulge=rnd.uniform(.985,1.06)*(.305-.018*row)
        roll=rnd.uniform(-.022,.022)
        bend=rnd.uniform(.01,.026)
        ends=[rnd.uniform(-.44,.41),rnd.uniform(-.37,.44)]
        shoulders=[rnd.uniform(.134,.224),rnd.uniform(.145,.206)]
        stations=[0,shoulders[0],1-shoulders[1],1]
        if tier:stations.insert(2,rnd.uniform(.419,.578))
        start=len(m.v)
        # Adjacent bags share the same crooked end plane. Their tucked
        # corners press together at the lower and upper contact surfaces.
        for j,u in enumerate(stations):
            terminal=u in (0,1)
            k=int(u>.5)
            sx=2*k-1
            exposed=left if not k else right
            for i,(r,t) in enumerate(profiles):
                x=a+width*u
                kink=sin(serial*7+i*1.112+u*4.5)
                s=(x+2.)*3.
                if terminal:
                    if exposed:
                        x+=sx*(-.029+.008*kink+.026*(1-abs(t)))
                    else:
                        x+=.044*t*sin(s*3.71+row)+.023*r*cos(s*2.31-row*3.)+sx*(.014+.009*(1-abs(t)))
                else:
                    x+=.028*kink*(width/.666)
                depth=bulge*(1-.19*terminal+.038*kink+.052*sin(u*3.91+serial+i*.2))
                y=offset+yaw*(u-.5)*2+depth*r
                # The free lip can rise or drop separately at either end.
                # Keep the buried joint thick enough to seal under load.
                if terminal and abs(t)<.2:
                    y+=r*.018*(1+.47*sin(2.739*serial+r))
                    t+=ends[k]*(1 if r<0 else -.62)
                floor=level(row,x,r)
                roof=level(row+1,x,r)
                z=(roof+floor)*.5
                extra=.027 if row else .016
                if terminal:extra=.012 if exposed else .001
                z+=t*((roof-floor)*.5+extra)
                z+=roll*(2*u-1)+.008*kink
                z-=bend*sin(u*tau*.5)*(.77 if t<0 else .21)
                if row==4 and t>.55:z-=.025*terminal
                if not row and t==-1:z=0.
                if not row:z=max(0,z)
                m.v.append((x,y,z))
        # The cloth on the roof changes direction between bags. Side panels
        # travel up and around the shoulder without a horizontal UV join.
        for j,(u,v) in enumerate(zip(stations,stations[1:])):
            for i,(r,t) in enumerate(profiles):
                s,w=profiles[(i+1)%n]
                if i==0:continue # hidden underside against the row below or the ground
                p=start+j*n+i
                q=start+j*n+(i+1)%n
                if t==1 and w==1:
                    top=42+(serial-26)%6 if row==4 else serial
                    uv=[(u,1),(u,0),(v,0),(v,1)]
                    m.face((p,q,q+n,p+n),top,uv,True)
                else:
                    pu,pv=(u,v) if r<0 else (1-u,1-v)
                    uv=[(pu,t*.5+.5),(pu,w*.5+.5),(pv,w*.5+.5),(pv,t*.5+.5)]
                    m.face((p,q,q+n,p+n),serial if r<0 else 48+serial,uv,True)
        for k in (0,1):
            j=k*(len(stations)-1)
            ids=list(range(start+j*n,start+j*n+n))
            uv=[(.5+r*.49,.5+t*.49) for r,t in profiles]
            if k==0:ids.reverse();uv.reverse()
            endcell=32+row*2+k if (left,right)[k] else serial
            if tier and (left,right)[k]:
                # The visible gusset carries a little extra fill under
                # the end seam. Give it a separate crest on the finer meshes.
                c=sum((Vector(m.v[i]) for i in ids),Vector())/n
                c.x+=(2*k-1)*.027
                c.z+=.016*sin(2.26*serial)
                middle=len(m.v)
                m.v.append(tuple(c))
                for a in range(n):
                    b=(a+1)%n
                    m.face((ids[a],ids[b],middle),endcell,[uv[a],uv[b],(.5,.5)],True)
            else:m.face(ids,endcell,uv,True)
            if tier:
                # Fold a pair of narrow ears back against the shoulder.
                # Both facets are sewn to the principal shell along an edge.
                for side in ((-1,) if (left,right)[k] else (1,-1)):
                    i=2 if side==1 else n-1
                    l=start+j*n+i
                    step=-1 if k else 1
                    h=l+step*n
                    p=Vector(m.v[l]);q=Vector(m.v[h])
                    c=p.lerp(q,.43)
                    c.y+=side*.008
                    c.z+=.014+.008*cos(serial*2.526+side*2.+k)
                    o=len(m.v)
                    m.v.extend([tuple(c),tuple(c+Vector((.016*step,-.018*side,.009)))])
                    f=(l,h,o) if side*step<0 else (h,l,o)
                    m.face(f,serial,[(.26,.52),(.56,.59),(.46,.69)])
                    m.face((f[1],o+1,o),serial,[(.56,.59),(.43,.72),(.46,.69)])
    serial=0
    for row in range(5):
        boundaries=list(range(0,13,2)) if not row%2 else [0,1,3,5,7,9,11,12]
        for i,(p,q) in enumerate(zip(boundaries,boundaries[1:])):
            bag(row,p/3-2,q/3-2,p==0,q==12,serial)
            serial+=1
    assert serial==32
    spec=SPEC['073']
    for axis in (0,1,2):
        low=min(p[axis] for p in m.v)
        high=max(p[axis] for p in m.v)
        scale=(spec['hi'][axis]-spec['lo'][axis])/(high-low)
        for i,point in enumerate(m.v):
            p=list(point)
            p[axis]=spec['lo'][axis]+scale*(p[axis]-low)
            m.v[i]=tuple(p)
    m.save(name,'Construction / Field sandbags',tier)
build('073',sandbags)

