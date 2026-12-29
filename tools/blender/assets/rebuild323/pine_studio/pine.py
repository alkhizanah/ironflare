"""An open-grown winter spruce. Bearings in degrees looking down, front is -Y."""
# collar, azimuth, reach, fall, bend, load (0 clean, 1 dusted, 2 snowy, 3 heavy).
# The long extensions at 178, 91 and 6 degrees establish the three lower landmarks.
BOUGHS=[
 (1.26,151,2.34,.794,.11,1),(1.41,-101,2.092,.593,-.17,2),
 (1.47,49,2.02,.52,.17,1),(1.56,84,2.84,.89,-.10,2),
 (1.68,-147,2.29,.72,-.19,0),(1.86,179,2.51,1.036,.09,3),
 (1.737,-39,2.198,.804,.12,1),(1.97,119,2.19,.71,-.21,0),
 (2.284,6,2.72,.66,.069,3),(2.38,69,2.37,.651,.15,1),
 (2.841,-63.5,2.47,.553,-.19,3),(2.72,-169,1.93,.62,.14,1),
 (2.86,-128,1.61,.51,.12,2),(3.03,52,2.09,.58,-.12,2),
 (3.12,137,2.05,.59,.157,2),(3.26,-25,1.78,.71,-.143,0),
 (3.53,-158,1.96,.64,-.223,3),(3.64,106,2.21,.53,-.086,1),
 (3.76,15,1.77,.47,.16,1),(3.88,-83,1.68,.54,-.09,0),
 (4.44,176,2.251,.178,.118,2),(4.16,-44,1.77,.52,.12,3),
 (4.27,66,1.56,.6,.115,1),(4.56,-117,1.34,.49,-.13,3),
 (4.77,137,1.73,.52,-.18,0),(5.21,-2,1.792,.522,.12,3),
 (5.06,84,1.62,.39,.11,2),(5.25,-71,1.18,.36,-.16,2),
 (5.38,-162,1.63,.49,.11,1),(5.49,38,1.39,.31,.107,2),
 (5.79,108,1.21,.26,-.083,0),(5.92,-41,1.21,.34,.064,1),
 (5.973,184,1.34,.20,.034,3),(6.21,-113,1.035,.28,-.066,0),
 (6.32,54,1.11,.24,.058,1),(6.415,1,1.075,.184,-.07,3),
 (6.77,156,1.24,.218,.071,2),(6.81,-145,.86,.1,-.085,0),
 (6.93,-65,.81,.16,.043,3),(7.04,101,.83,.125,.047,0),
 (7.19,14,.78,.13,-.055,1),(7.38,173,.755,.079,.057,0),
 (7.54,-76,.53,.063,-.061,0),(7.62,67,.57,.04,-.03,0),
 (7.76,-165,.65,-.04,.042,0), (7.91,142,.47,.028,.033,0),(7.95,2,.51,-.067,.033,0),
 (8.04,104,.42,-.1,.024,0),(8.22,-148,.386,-.154,-.031,0),
 (8.361,83,.35,-.134,.018,0),(8.37,-59,.295,-.118,.014,0),(8.51,29,.307,-.186,-.017,0),
 (8.68,167,.253,-.221,.007,0),
 (1.118,-71,1.369,.42,.12,1), (2.06,-140,1.201,.53,-.067,0)]
STEM=[
 (0,0,0,.256),(-.009,.002,.185,.221),(-.022,.011,.63,.202),
 (-.043,.032,1.24,.19),(-.084,.047,2.10,.174),(-.097,.02,3.04,.165),
 (-.114,-.019,3.84,.144),(-.084,-.034,4.8,.125),(-.017,-.047,5.55,.105),
 (.054,-.072,6.32,.088),(.105,-.119,7.08,.069),(.137,-.173,7.55,.048),
 (.204,-.186,8.082,.029),(.259,-.181,8.616,.019),(.253,-.195,9.075,.009)]
def bough(idx,data):
    z,az,length,fall,bend,load=data
    if z>2.62:
        length*=1+min(.248,(z-2.62)*.076)
    angle=radians(az)
    d=V((cos(angle),sin(angle),0))
    side=Z.cross(d)
    base,r=station(z)
    radius=min(r*.57,length*.034)
    R=Random(8791+113*idx)
    rr=R.uniform
    S=min(1,length*.92)
    def line(t):
        drift=bend*sin(t*pi)+.035*S*sin(2.7*pi*t)
        return base+d*(t*length)+side*drift+Z*(-fall*(.7*t+.3*t*t)+(.109*sin(t*pi)+.035*sin(2*pi*t))*S)
    count=(3,4,5)[tier] if length>1 else (2,3,3)[tier]
    ts=[k/count for k in range(count+1)]
    path=[line(t) for t in ts]
    wood(path,[radius*(1-.89*t)**1.27 for t in ts],(3,3,4)[tier])
    def at(t):
        q=min(count-1,int(t*count))
        return path[q].lerp(path[q+1],t*count-q)
    def facefan(p,q,w,side_dir,texture,fold,arch):
        # Cross-sections align with each twig. Keep bark and snow visible in profile.
        f=(q-p).normalized()
        side_dir=(side_dir-f*f.dot(side_dir)).normalized()
        x=texture%NX;y=texture//NX
        last=None
        for t in ((0,.5,1) if fold else (0,1)):
            center=p.lerp(q,t)+Z*(sin(pi*t)*arch)
            axis=(side_dir+f.cross(side_dir)*sin(pi*t)*.22).normalized()
            row=[center+axis*w*k for k in (-.5,.5)]
            a=(x+.006+.989*t)/NX
            if last:
                face([last[0],row[0],row[1],last[1]],LEAF,
                     uv=[(b,(y+.007)/NY),(a,(y+.007)/NY),(a,(y+.993)/NY),(b,(y+.993)/NY)])
            b=a;last=row
    n=round(2.2+length*3.55) if z<8.033 else 2
    for k in range(n):
        t=(.281 if z<3.28 else .198)+((.612 if z<3.28 else .677)*k+rr(-.19,.19))/(n-1)
        p=at(t)
        s=(-1)**(k+idx)
        # Each loaded side shoot sweeps outward and hangs below the main branch.
        reach=min(.873 if z<2.5 else .966,length*.54)*rr(.79,1.097)*(1.16-.357*t)
        droop=rr(.481,.798)+.034*load if z<6.414 else rr(.21,.422) if z<7.72 else rr(-.21,.15)
        delta=(d*rr(.46,.96)+side*s*rr(.52,.92)-Z*droop).normalized()*reach
        tip=p+delta
        fork=p.lerp(tip,.5)+Z*(.116*reach)
        # Fat shoots at the lower forks have a woody underside.
        if tier>0 and k%3==0:
            wood([p,fork],[radius*(.52-.31*t),radius*.09],3)
        width=reach*rr(.599,.792)
        lean=side*s+Z*rr(-1.31,-.68)
        variant=R.randrange(4)
        if load and (k+idx)%5<load+1 and t>.245:
            variant=4 if load>1 and k%2 else 5
        facefan(p,tip,width,lean,variant,tier>0 or k%3!=1,.116*reach)
        if z<7.4 and (k%3 or t>.714):
            anchor=at(max(t-.024,.06))
            q=p+delta*.85+Z*(-.183*reach)+d*.089
            facefan(anchor,q,width*.818,side*s*.73+Z,(k+idx)%4,tier==2,.062*reach)
        if tier==2 and k%3==0:
            facefan(fork,tip+side*s*reach*.18-Z*.071,width*.58,side*s-Z*.39,(idx+k+3)%4,False,0)
    # Upper crest of a bough: wind-frayed drifts on the upper surfaces only.
    if load>0:
        strips=(4,5,6)[tier] if length>1.15 else (3,4,5)[tier]
        start=(.24,.14,.075)[load-1]
        end=(.811,.923,1.01)[load-1]
        f=R.uniform(.91,1.055)*(.55,.86,1.05)[load-1]
        panel=6+(idx%2)
        prev=None
        for i in range(strips+1):
            a=i/strips
            t=start+(end-start)*a
            w=min(.701,length*.334)*f*(.45+.65*sin(pi*(a**.86)))
            center=at(t)+Z*(radius*(1-t)+(.071+.029*sin(pi*a))*S)
            row=[]
            for k in (-1,0,1):
                # Asymmetry and varying lower lips break up the drift in end view.
                skew=.123*sin(3.52*idx+5.3*a)
                edge=k*(1+.119*sin(k*4.43+idx*3.58+5*a)) if k else skew
                shift=d*(abs(k)*w*.182)+side*(edge*w)
                falloff=(.397+.138*sin(5.81*a+idx*2.44+1.37*k))*w*abs(k)
                row.append(center+shift-Z*falloff)
            ua=(panel%2+.005+.99*a)/2
            if prev:
                for k in (0,1):
                    va=(3+.008+.492*k)/4
                    vb=va+.492/4
                    face([prev[k],row[k],row[k+1],prev[k+1]],LEAF,uv=[(up,va),(ua,va),(ua,vb),(up,vb)],soft=True)
            prev=row;up=ua
    else:
        facefan(at(.133),at(.893),min(.76,length*.64),side+Z*.19,idx%4,True,.103*S)
    p=at(.645);q=path[-1]+d*min(.122,length*.19)-Z*(.042*S)
    facefan(p,q,min(.59,length*.396),Z,(idx+2)%4,tier>=1,.04*S)

def grow():
    wood([V(p[:3]) for p in STEM],[p[3] for p in STEM],(9,11,14)[tier],True,True)
    for i,data in enumerate(BOUGHS):
        bough(i,data)
    for i in range(2):
        start=station(8.734)[0]
        spray(start,V((.254,-.195,9.09903)),i*pi*.5,.135,2+i,True,.001)
    lo=V(tuple(map(min,zip(*verts))));hi=V(tuple(map(max,zip(*verts))))
    for p in verts:
        for i in range(2):
            p[i]*=spec['hi'][i]/hi[i] if p[i]>0 else spec['lo'][i]/lo[i]
        p.z=max(p.z,0.)*spec['hi'][2]/hi.z
