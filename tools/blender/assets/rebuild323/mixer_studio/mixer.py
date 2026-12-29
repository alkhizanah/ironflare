"""Portable mixer with spun shell, open throat and real mixing fin."""
from workshop import *

def spin(c,axis,u,N,points,bands,caps=(),ratio=1):
    # Cylindrical UV and smooth revolution normals independently of the
    # profile tangents. Sharp fold lines remain sharp at all resolutions.
    c,f,u=map(V,(c,axis,u))
    v=f.cross(u)
    R=[cos(tau*i/N)*u+sin(tau*i/N)*v for i in range(N)]
    raw=[r.dot(u)*u*ratio+r.dot(v)*v for r in R]
    rings=[[c+f*t+p*radius for p in raw] for t,radius in points]
    for i,item in enumerate(bands):
        k,lo,hi=item if isinstance(item,tuple) else (item,0,1)
        p,q=rings[i:i+2]
        dt=points[i+1][0]-points[i][0]
        dr=points[i+1][1]-points[i][1]
        nm=[(r*dt-f*dr).normalized() for r in R]
        for j in range(N):
            l=(j+1)%N
            face((p[j],p[l],q[l],q[j]),k,[(j/N,lo),((j+1)/N,lo),((j+1)/N,hi),(j/N,hi)],
                 [nm[j],nm[l],nm[l],nm[j]])
    st=[(.5+.497*cos(tau*j/N),.5+.497*sin(tau*j/N)) for j in range(N)]
    if caps:
        if caps[0]:face(rings[0][::-1],caps[0],st[::-1])
        if caps[1]:face(rings[-1],caps[1],st)

def drum():
    n=(20,24,32)[tier]
    c=V((0,0,.82))
    f=V((0,-.62,.72)).normalized()
    x=V((1,0,0)); y=f.cross(x)
    t=(spec['hi'][2]-.82-.256*y.z)/f.z
    profile=[(-.42,.159),(-.275,.361),(-.105,.407),(-.078,.428),(-.008,.428),(.36,.252),
             (t-.014,.268),(t,.256),(t-.008,.240),(.021,.394),(-.31,.21)]
    bands=[('bowl',0,.49),('bowl',.49,1),'band','band','cone',('lip',0,.36),('lip',.36,.71),('lip',.71,1),
           ('inner',0,.63),('inner',.63,1)]
    if tier:
        profile.insert(1,(-.356,.292))
        bands[0:1]=[('bowl',0,.21),('bowl',.21,.49)]
        profile.insert(6,(.009,.412))
        bands[5:6]=[('cone',0,.08),('cone',.08,1)]
    else:
        profile.pop(2)
        bands[1:3]=[('bowl',.49,1)]
    spin(c,f,x,n,profile,bands,('back','grime'))
    for s in (-1,1):
        # A pair of opposing radial scraper blades welded onto the inner cone.
        radial=(x*.80-y*.60)*s
        a=c+f*.286+radial*(.282 if tier==1 else .283)
        b=c+f*.035+radial*.389
        plate_pts=[a,b,b-radial*.248+y*.046*s,a-radial*.126+y*.03*s]
        face(plate_pts,'zinc')
        face(plate_pts[::-1],'zinc')
    if tier==2:
        rod(c-f*.43,c-f*.415,.15,'yellow',16,1,'back')
def tyre(s):
    c=V((s*.44,.329,.17))
    n=(12,16,20)[tier]
    sec=[(-.055,.149),(-.034,.17),(.035,.17),(.058 if tier else .062,.152)]
    spin(c,(s,0,0),(0,1,0),n,sec,[('tread',0,.2),('tread',.2,.8),('tread',.8,1)],('wheel','wheel'),.16167962/.17)
    if tier:
        rod((s*.498,.329,.17),(s*.502,.329,.17),.034,'ring',8,2,'nut')
def tilt():
    c=V((-.487,0,.75))
    n=(14,18,24)[tier]
    section=[(-.014,.156),(.010,.16),(.002,.133),(-.014,.156)]
    if tier:
        section=[(-.013,.155),(.009,.16),(.014,.143),(-.007,.134),(-.013,.155)]
    spin(c,(-1,0,0),(0,1,0),n,section,['ring']*(len(section)-1))
    for j in range(5):
        a=tau*j/5
        d=V((0,sin(a),cos(a)))
        beam(c,c+d*.148,.0115,.015,'ring',0,3 if not tier else 4)
    rod((-.439,0,.75),(-.502,0,.75),.036,'ring',8,2,'pin')
def motor():
    # Formed engine guard with octagonal returns and a louvered end.
    coords=[(0,.12),(.12,0),(.88,0),(1,.12),(1,.88),(.88,1),(.12,1),(0,.88)]
    ends=[[(x,u*.38-.22,.2+.31*v) for u,v in coords] for x in (.17,.46)]
    face(ends[0][::-1],'yellow',coords[::-1])
    face(ends[1],'motor',coords)
    for j in range(8):
        face([ends[0][j-1],ends[0][j],ends[1][j],ends[1][j-1]],'motor' if j==0 else 'cover',[(0,1),(0,0),(1,0),(1,1)])
    if tier:
        for i in range(5):
            z=.2+.31*(.266+i*.129)
            box((.459,-.14,z-.008),(.469,.079,z+.007),'yellow','rtu')
drum()
print('shell',count())
for s in (-1,1):
    tyre(s)
    box((s*.38-.06,-.499,0),(s*.38+.06,-.38,.05),'rubber','fblrt')
    beam((s*.38,-.448,.032),(s*.413,-.01,.75),.062,.07,'brace')
    beam((s*.355,.329,.17),(s*.413,.02,.75),.063,.07,'brace')
    beam((s*.381,-.289,.287),(s*.362,.31,.207),.046,.057,'brace')
    a,b=sorted([s*.399,s*.452])
    box((a,-.073,.672),(b,.073,.827),'pivot')
    if s==1:rod((.451,0,.75),(.496,0,.75),.059,'yellow',10 if tier else 8,2,'bearing')
    if tier==2:
        for y in (-.054,.054):
            for z in (.694,.806):
                rod((s*.45,y,z),(s*.46,y,z),.009,'ring',4,2,'zinc')
beam((-.422,.329,.17),(.422,.329,.17),.056,.055,'brace')
print('machine',count())
tilt()
motor()
print('TOTAL',tier,count())
assert count()<=(884,1326,1768)[tier],count()
finish('Mixer enamel and spun steel',Path(work)/'mixer.jpg')
