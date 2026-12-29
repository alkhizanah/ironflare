"""Ground-level scatter, with a clear center and fractured, tapered edges."""
# x, y, long radius, width ratio, height, azimuth, weathered face.
chips = [
    (-1.34,-.195,.192,.7,.054, .27,'Quartz'),
    (-1.21, .043,.183,.74,.05874,-.48,'Flint'),
    (-1.08,-.16,.117,.5,.039,.47,'Shale'),
    (-1.48,-.081,.08,.56,.022,.43,'Flint'),
    (-1.46, .16,.061,.8,.023,.32,'Shale'),
    (-1.092, .23,.096,.66,.022,-.35,'Flint'),
    (-1.34, .224,.111,.55,.025,-.4,'Shale'),
    (-1.284,.487,.099,.64,.029,.41,'Quartz'),
    (-.87,.099,.065,.73,.031,.2,'Quartz'),
    (-.603,-.991,.144,.66,.042,.12,'Quartz'),
    (-.50,-.845,.066,.54,.017,-.83,'Flint'),
    (-.183,-.746,.09,.37,.021,.49,'Shale'),
    (-.12,-.981,.106,.66,.025,.23,'Quartz'),
    (.072,-1.283,.126,.78,.046,-.76,'Flint'),
    (.203,-1.22,.054,.55,.021,.88,'Shale'),
    (.667,-.778,.077,.34,.012,.45,'Flint'),
    (.928,-.37,.118,.66,.049,-.44,'Quartz'),
    (1.168,-.532,.104,.5,.034,.55,'Shale'),
    (1.366,-.416,.096,.52,.042,.18,'Quartz'),
    (1.51,-.217,.156,.73,.046,.41,'Flint'),
    (1.496,-.064,.094,.38,.022,.88,'Quartz'),
    (1.319,.278,.136,.57,.047,.47,'Flint'),
    (1.231,.159,.093,.39,.018,.11,'Shale'),
    (1.218,.476,.079,.62,.033,.26,'Quartz'),
    (.921,.755,.095,.62,.031,-.4,'Flint'),
    (.697,.929,.076,.77,.019,.22,'Shale'),
    (.348,1.495,.066,.58,.02,.2,'Flint'),
    (.164,1.239,.094,.55,.031,-.61,'Quartz'),
    (-.146,1.432,.115,.64,.045,.1,'Flint'),
    (-.322,1.282,.087,.51,.022,.36,'Shale'),
    (-.261,1.18,.054,.47,.019,.43,'Quartz'),
    (-1.124,-.324,.039,.72,.014,.8,'Flint')]
for k in ['Shale','Quartz','Flint','Fracture','Fines']:
    palette[k]=('000000','rock')

def shard(index,data):
    x,y,r,b,h,ang,key=data
    rng=Random(2279+index)
    n=(5 if r>.097 else 4)
    along=V((cos(ang),sin(ang),0))
    across=Z.cross(along)
    center=V((x,y,0))
    phi=rng.uniform(.1,.9)
    crease=rng.uniform(0,tau)
    a,belt,top=[],[],[]
    randshape=Random(1587*index)
    for i in range(n):
        t=tau*(i+phi+randshape.uniform(-.163,.163))/n
        radial=randshape.uniform(.81,1.11)
        p=r*radial*(along*cos(t)+across*b*sin(t))
        # Exposed edges break at an angle. The high shelf leans toward one edge.
        k=.776+.213*cos(crease-t)+randshape.uniform(-.12,.13)
        a.append(center+p*.954)
        belt.append(center+p+Z*h*(.37+.22*cos(t-crease)))
        top.append(center+p*randshape.uniform(.44,.91)+Z*(k*h))
    # Break a pair of long edges but keep the LOD footprint and major corners.
    for step in range(tier):
        i=max(range(n),key=lambda j:(a[j]-a[j-1]).length)
        def inset(row,factor,z):
            q=(row[i]+row[i-1])*.5-center
            q.z+=z*h
            row.insert(i,center+q*factor)
        inset(a,1.037,0)
        inset(belt,1.042,0)
        inset(top,.865 if step else 1.078,.154 if step else -.133)
        n+=1
    peak=max(p.z for p in top)
    for p in top:p.z*=h/peak
    def uv_map(material,uv):
        if material not in ('Flint','Quartz'):return uv
        base=.5 if r>.145 else 0
        return [(.004+base+.492*u,v) for u,v in uv]

    if tier==2 and r>.096:
        for j in range(n):
            face([a[j-1],a[j],belt[j],belt[j-1]],key,uv=uv_map(key,[(.12,.3),(.55,.3),(.55,.51),(.12,.51)]))
        a=belt
    for i in range(n):
        u0=((index*63+i*77)%614)/1000
        uv=[(u0,.012),(u0+.322,.012),(u0+.322,.98),(u0,.98)]
        material='Fracture' if (i+index)%3 else key
        face([a[i-1],a[i],top[i],top[i-1]],material,uv=uv_map(material,uv))
    u,v=.5+.077*sin(index*1.95),.37*index
    face(top,key,uv=uv_map(key,[(u+(p-center).dot(along)*.37/r,v+(p-center).dot(across)*.36/(r*b)) for p in top]))

for index,data in enumerate(chips):
    shard(index,data)

# Smaller fractured chips fill gaps within each group and leave the center clear.
for index,(x,y) in enumerate([(-1.05,-.26),(-1.385,-.348),(.042,-1.148),(.883,-.482),
        (-.328,1.43),(-1.14,.143),(1.522,-.381),(.967,-.498),(-.547,-1.11),
        (-1.203,-.31),(-.215,1.295),(1.237,.402),(.036,-1.102)]):
    if index>=(4,13,13)[tier]:break
    scale=.033+.012*sin(5*index)
    t=index*2.61
    pts=[V((x+scale*cos(t+i*tau/3),y+scale*.75*sin(t+i*tau/3),0)) for i in range(3)]
    for i in range(3):
        face([pts[i-1],pts[i],V((x+.002,y-.003,scale*.42))],'Shale' if i else 'Flint')
print('Stone',tris())
last_stone=len(verts)
# Map the fines around actual centers before conforming the whole scatter.
for i,(x,y,w,d) in enumerate([
    (-1.251,-.079,.613,.841),(-.603,-.99,.361,.331),(-.125,-.948,.304,.29),
    (.064,-1.258,.33,.272),(.92,-.395,.33,.36),(1.451,-.243,.405,.566),
    (1.318,.279,.384,.431),(.916,.759,.325,.25),(-.155,1.391,.505,.339),
    (-1.298,.498,.272,.222),(.166,1.238,.267,.24)]):
    q=[(x+w*u*.5,y+d*v*.5,.00045+i*.000048) for u,v in ((-1,-1),(1,-1),(1,1),(-1,1))]
    face(q,'Fines',uv=FULL[i%4:]+FULL[:i%4])

# Conform the stones to the original mesh extent, never relying on a transparent border.
lo,hi=V(spec['lo']),V(spec['hi'])
for j in (0,1):
    mn=min(p[j] for p in verts[:last_stone])
    mx=max(p[j] for p in verts[:last_stone])
    for p in verts:
        p[j]=max(lo[j],min(hi[j],lo[j]+(p[j]-mn)*(hi[j]-lo[j])/(mx-mn)))
print('Total',tris())
