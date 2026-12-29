"""MifBlender construction bag. Run blender -b -t 1 --factory-startup -P this_file."""
import sys
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from workshop import Mesh,Paint,paint,run,Random,X,Y,Z,V,sin,cos,pi,tau,np

PAINTS=[('Flax canvas',.93,0.),('Olive webbing',.87,0.),('Pit sand',.94,0.)]
def sq(x):return np.exp(-x*x)
def textile(k):
    f=Paint((768,704),619+k)
    rng=Random(158+k)
    u,v=f.u,f.v
    grit=f.grain
    c=f.layer()
    twitch=f.noise(21,28)
    x=u+.009*f.noise(7,4)+.0028*twitch+.0013*c
    y=v+.005*f.noise(6,7)+.0016*twitch+.0018*c
    # Tension ridges fan from the lifted corners. Small pleats concentrate at the
    # sole, particularly where the loading weight has pressed the foot sideways.
    folds=np.zeros_like(u)
    for s in (0,1):
        d=np.abs(x-s)
        for i in range(9):
            t=1-y
            ang=rng.uniform(-.31,1.51)
            scale=.009+.038*t
            line=(d-.096-ang*t+.019*np.sin(12*t+ang*7))
            r=line/scale
            near=sq(t/rng.uniform(.18,.41))*sq((d-.062)/.36)
            folds+=near*(.115*sq(r-1.04)-.219*sq(r))
        for i in range(12):
            arc=rng.uniform(-.51,.64)
            spread=rng.uniform(.065,.265)
            r=(y-rng.uniform(.025,.429)-arc*(d-.094)-.164*d*d)/rng.uniform(.008,.028)
            folds+=(.080*sq(r-.99)-.143*sq(r))*sq((d-.073)/spread)
    # Alternating warp / weft highlights on a plain two-thread weave.
    a=tau*(x*151+folds*.32+.083*f.noise(84,38))
    b=tau*(y*139-folds*.36+.083*f.noise(27,84))
    weave=(.089*np.cos(a)+.082*np.cos(b)+.092*np.sin(a*.5)*np.cos(b*.5))
    shade=1.005+.062*c+.068*grit+weave+np.clip(folds,-.42,.18)
    shade+=.03*f.noise(183,9)+.027*f.noise(8,162)+.019*f.noise(39,6)
    shade-=.25*np.exp(-v*13)+.09*np.clip((-c-.42)*2.3,0,1)*np.exp(-v*3.9)
    seam=np.minimum(u,1-u)-.102+.005*twitch+.008*np.sin(6*y)
    hem=v+.0011*c+.0027*f.noise(21,4)
    # Twin tracers, double lockstitch, raised folded edge, and corner binding.
    band=hem+.017*np.cos(6.28*u)*np.sin(pi*v)
    shade-=.255*((abs(band-.747)<.017)|(abs(band-.809)<.017))
    shade-=.24*sq(seam/.0032)+.155*sq((seam-.006)/.004)
    shade+=.145*sq((seam+.006)/.004)
    shade+=.19*(np.cos(646*y)>.05)*sq((seam-.003)/.0027)
    for line in (.948,.987,.035):
        shade-=.202*sq((hem-line)/.004)
        shade+=.148*sq((hem-line-.005)/.003)*(.73+.39*np.sin(628*x))
    soil=sq((v-.04)/.127)*np.clip(.25-c+grit*.46,0,1)
    shade-=.125*soil+.23*(grit<-2.34)*np.clip(.97-v+1.19*c,0,1)
    shade-=.11*sq((abs(seam)-.022)/.041)*sq((y-.932)/.132)
    shade*=(.995,1.07,1.058,.93)[k]*(1-.153*np.exp(-v*5))
    return shade[:,:,None]*[148,131,114]-soil[:,:,None]*[2,10,16]

def textures():
    paint(PAINTS[0][0],np.hstack([textile(k) for k in range(4)]))
    f=Paint((144,896),602)
    u,v=f.u,f.v
    cross=np.minimum(v,1-v)
    x=u+.003*f.noise(7,29)
    w=1.02+.183*np.sin(14*pi*x)+.139*np.cos(49*pi*x)+.082*f.grain+.105*f.layer()
    w+=.085*np.sin(597*v*2*pi)+.072*f.noise(27,8)
    w-=.19*(abs(x-.5)>.429)
    end=(cross>.012)&(cross<.164)
    lock=(np.abs(.5-abs(x-.5)-.067)<.014)&end
    lock|=((np.abs(cross-.013)<.0018)|(np.abs(cross-.16)<.0018))&(abs(u-.5)<.46)
    lock|=(np.abs(abs(x-.5)-np.abs(cross-.086)*5.76)<.024)&end
    w+=.66*lock*(np.cos(cross*798+x*46)>-.29)
    paint(PAINTS[1][0],w[:,:,None]*[65,54,43])
    f=Paint((512,512),6984)
    u,v=f.u,f.v
    radius=np.maximum(abs(u-.5),abs(v-.5))
    w=1+.174*f.grain+.153*f.layer()-.24*np.clip((radius-.316)*6,0,1)
    rng=Random(441)
    for _ in range(1400):
        a,b=rng.randrange(5,506),rng.randrange(5,506)
        patch=np.s_[b-5:b+6,a-5:a+6]
        dx,dy=(u[patch]*512-a)/rng.uniform(.76,3.1),(v[patch]*512-b)/rng.uniform(.65,2.51)
        w[patch]+=rng.uniform(.23,.55)*sq(np.hypot(dx+.18,dy-.27))-.42*sq(np.hypot(dx-.35,dy+.49))
    paint(PAINTS[2][0],w[:,:,None]*[144,110,72])

def model(g,tier):
    # Panel stations follow four convex faces. Loaded corners are pulled in
    # at the ends and pressed out at the widest point below the midline.
    U=(X,Y,-X,-Y)
    params=[(0,.398,.337,.0),(.083,.462,.391,.081),(.352,.49,.392,.386),
            (.61,.451,.371,.694),(.798,.426,.355,1)]
    if not tier:params.pop(3)
    cuts=([0,.256,.744],[0,.151,.50,.849],[0,.151,.50,.849])[tier]
    n=len(cuts)
    def point(panel,t,p):
        z,bulge,edge,h=p
        end=2*t-1
        k=tau*(panel+t)
        q=edge*end*(1+.098*(1-end*end))
        d=bulge-(bulge-edge)*abs(end)**3.55
        if h:
            d+=.008*sin(k*1.56+z*12)*sin(h*pi)
            z+=.009*sin(k*2.2+h*7)+.011*cos(k*.75-1.42)
        z+=.094*end*end*h**2.82
        return U[panel%4]*q+U[(panel-1)%4]*d+Z*z
    def layer(p):
        return [point(k,t,p) for k in range(4) for t in cuts]
    def ring(a,b,u0,u1):
        for i in range(4*n):
            j=(i+1)%(4*n)
            panel=i//n
            t1=cuts[i%n];t2=cuts[i%n+1] if i%n<n-1 else 1
            uv=lambda t,v:((panel+.004+.992*t)/4,.003+v*.994)
            def normal(t,h):
                outward=U[(panel-1)%4]
                side=U[panel%4]
                nrm=outward+side*((2*t-1)**3)
                if u1<u0:
                    if u0>.99:return Z
                    return (-nrm+Z*.32).normalized()
                return (nrm+Z*(.17*h-.635*np.exp(-h*12))).normalized()
            g.face([a[i],a[j],b[j],b[i]],0,[uv(t1,u0),uv(t2,u0),uv(t2,u1),uv(t1,u1)],True,
                   [normal(t1,u0),normal(t2,u0),normal(t2,u1),normal(t1,u1)])
    start=prev=layer(params[0])
    for a,b in zip(params,params[1:]):
        cur=layer(b)
        ring(prev,cur,a[3],b[3])
        prev=cur
    g.face(start[::-1],0,[(.123+.18*p.x,.34+.29*p.y) for p in start[::-1]])
    if tier==2:
        hem=[V((p.x*.969,p.y*.969,p.z+.002*sin(i*2.51))) for i,p in enumerate(prev)]
        ring(prev,hem,.994,.965)
        prev=hem
    rim=[V((p.x*.929,p.y*.929,.738+.009*sin(i*2.12))) for i,p in enumerate(prev)]
    ring(prev,rim,.67,.41)
    def sand(q):
        g.face(q,2,[(.5+p.x*1.18,.5+p.y*1.18) for p in q],True)
    if tier==2:
        crest=[V((p.x*.63,p.y*.63,.774+.014*sin(i*1.29))) for i,p in enumerate(rim)]
        for i in range(len(rim)):
            sand([rim[i-1],rim[i],crest[i],crest[i-1]])
        rim=crest
    for i,b in enumerate(rim):sand([rim[i-1],b,V((.002,-.039,.824))])
    # Each webbing eye is one long two-sided ribbon from the reinforced tail
    # of one panel, through a rounded crown, back down its neighbour.
    for k in range(4):
        A=U[k]; B=U[(k-1)%4]
        def on(panel,t,level):
            row=layer(params[level])
            j=panel*n
            if t>.5:j+=n-1
            l=(j+1)%(4*n)
            lo=cuts[j%n];hi=1 if j%n==n-1 else cuts[j%n+1]
            return row[j].lerp(row[l],(t-lo)/(hi-lo))
        p=on(k,.097,-1)
        q=on((k-1)%4,.903,-1)
        a=on(k,.097,-2).lerp(p,1-.154/(p.z-on(k,.097,-2).z))+.007*B
        b=on((k-1)%4,.903,-2).lerp(q,1-.154/(q.z-on((k-1)%4,.903,-2).z))-.007*A
        p+=.006*B;q-=.006*A
        cross=(p-q).normalized()
        r=(p-q).length*.5
        arch=(3,6,9)[tier]
        shoulder=(p+q)*.5+(.143+.007*sin(k))*Z+.013*sin(6.59*k+1.8)*(A-B)
        spine=[(a,A,.006),(p,A,.163)]
        for i in range(arch+1):
            t=i/arch;angle=t*pi
            c=shoulder+cross*(r+.012)*cos(angle)
            c.z+=.104*sin(angle)+.009*sin(k*3.8+angle)
            c+=(A-B)*(.015*sin(k*2.97+angle))
            w=(A*cos(.19+angle*.379)-B*sin(.19+angle*.379)+.37*Z*sin(angle)).normalized()
            spine.append((c,w,.378+.244*t))
        spine.extend([(q,-B,.837),(b,-B,.994)])
        prev=None
        for ctr,w,t in spine:
            half=w*.0271
            pair=[ctr-half,ctr+half]
            if prev:g.face(prev+pair[::-1],1,[(.01,v),(.99,v),(.99,t),(.01,t)],True)
            prev=pair;v=t

run('044',PAINTS,textures,model)

