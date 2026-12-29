"""Alpine larch bench, dimensions in metres. +Y points toward the rear."""
up = (Z+.208*Y).normalized()
normal = X.cross(up)
slat_origin = Y*.162+Z*.42
def slat(z):
    return slat_origin+up*((z-.42)/up.z)

def chamfer(a,b,r):
    return [(-a+r,-b),(a-r,-b),(a,-b+r),(a,b-r),(a-r,b),(-a+r,b),(-a,b-r),(-a,-b+r)]

def timber(row,center,wide,outward,length,span,depth):
    a=span/2;b=depth/2;length*=.5
    r=.011 if row<3 else .009
    ends=(tier==2 or (tier and row>=3))
    stations=[(-length,.006),(-length+.008,0),(length-.008,0),(length,.006)] if ends else [(-length,0),(length,0)]
    sections=[]
    for x,ch in stations:
        profile=chamfer(a-ch,b-ch,r-ch*.7)
        section=[center+X*x+wide*y+outward*z for y,z in profile]
        sections.append(section)
        if abs(x)==length:
            s=1 if x>0 else -1
            uv=[(.5+y/span,.5+z/depth) for y,z in profile]
            face(section[::s],'Quarter sawn ends',uv=uv[::s])
    for j in range(len(sections)-1):
        x0=stations[j][0]; x1=stations[j+1][0]
        for i in range(8):
            k=(i+1)%8
            p=[sections[j][i],sections[j][k],sections[j+1][k],sections[j+1][i]]
            a0,a1=[.5+x*.5/length for x in (x0,x1)]
            l,h=[(.017,.983),(.92,.994),(.59,.925),(.941,.968),(.983,.017),(.047,.026),(.45,.132),(.012,.046)][i]
            if i==4 and row<3:l,h=.983,.017
            # The cut ends follow the longitudinal grain, but have their own ring map.
            band=row if i in (4,3,5) else 3+row%3
            uv=[(a0,(band+l)/6),(a0,(band+h)/6),(a1,(band+h)/6),(a1,(band+l)/6)]
            face(p,'Mountain larch',uv=uv)

def pedestal(x):
    levels=[(0,.112,.216,.039),(.043,.139,.251,.046),(.417,.124,.23,.037)]
    if tier:levels[-1:]=[(.379,.128,.234,.037),(.42,.114,.224,.03)]
    else:levels[-1]=(.42,.124,.23,.037)
    previous=None
    for z,w,d,corner in levels:
        pts=[V((x+i,-.028+j,z)) for i,j in chamfer(w,d,corner)]
        if previous:
            for j in range(8):
                k=(j+1)%8
                panel=[previous[j],previous[k],pts[k],pts[j]]
                axis=(pts[k]-pts[j]).normalized()
                uv=[(p.dot(axis)*2.1+x*.217,p.z/.422) for p in panel]
                face(panel,'Bush hammered granite',uv=uv)
        if z==0:face(pts[::-1],'Bush hammered granite')
        previous=pts
    face(previous,'Bush hammered granite')

def rivet(c,n,r=.017):
    m=(5,6,8)[tier]
    tangent=n.cross(X)
    rim=[c+(X*cos(i*tau/m)+tangent*sin(i*tau/m))*r for i in range(m)]
    if tier==2 and r<.015:
        crown=[c+(p-c)*.77+n*.005 for p in rim]
        skin(rim,crown,'Nickel rivets',soft=True)
        rim=crown
    for j in range(m):face([rim[j-1],rim[j],c+n*.009],'Nickel rivets',soft=True)

def supports():
    for s in (-1,1):
        x=s*.76
        pedestal(x)
        c=slat(.348)+x*X-normal*.042
        top=slat(.987)+x*X-normal*.042
        bar(c,top,.086,.03,'Blued steel',ref=normal)
        for z in (.635,.79,.945):
            p=slat(z)+x*X
            rivet(p+normal*.0273,normal)
            rivet(p-normal*.0569,-normal)
        rivet(c+up*.026-normal*.0149,-normal,.014)
        if tier:
            box((x,.195,.372),(.112,.032,.091),'Blued steel',skip=(0,))

def powder(center,rx,ry,rise,count,bias=0):
    """An asymmetric, low bank with a compressed rim and a rounded leeward shoulder."""
    p=V(center)
    rings=[]
    for i in range(count):
        t=i*tau/count
        f=1+.111*sin(5*t+.63)+.052*cos(9*t-.2)
        dx=cos(t)*rx*f
        dy=sin(t)*ry*(1+.075*sin(7*t))
        rings.append(V((dx+bias*sin(t),dy,0)))
    a=[p+r for r in rings]
    b=[p+r*(.76+.055*sin(i*2.72))+Z*rise*(.48+.19*sin(i*1.81)) for i,r in enumerate(rings)]
    skin(a,b,'Compacted snow',soft=True)
    if tier==2 and count>=20:
        inner=[p+r*.46+Z*rise*(.83+.086*cos(i*1.91)) for i,r in enumerate(rings)]
        skin(b,inner,'Compacted snow',soft=True)
        b=inner
    for i in range(count):
        face([b[i-1],b[i],p-X*rx*.106+Z*rise],'Compacted snow',soft=True)

def rail_dusting():
    n=(11,17,21)[tier]
    prev=None
    for i in range(n+1):
        x=-.965+1.93*i/n
        f=min(i,n-i,1)
        z=1.012+f*(.020+.0035*cos(1.226*i))
        edge=slat(.945)+up*.049+X*x
        row=[edge+normal*(.029+.0014*sin(i*.813)), V((x,edge.y-.003,z)),edge-normal*(.028+.0017*cos(i*.711))]
        if i==0 or i==n:
            face(row[::1 if i==0 else -1],'Compacted snow')
        if prev:
            for j in (0,1):face([prev[j],row[j],row[j+1],prev[j+1]],'Compacted snow',soft=True)
        prev=row

def bench():
    for i in range(3):
        timber(i,V((0,-.25+.18*i,.455)),Y,Z,1.98,.16,.07)
        timber(3+i,slat(.635+.155*i),up,normal,1.94,.11,.055)
    supports()
    powder((-.681,-.067,.487),.258,.217,.067,16+4*tier,.027)
    powder((-.159,.129,.486),.469,.057,.041,10+3*tier,.043)
    powder((.695,-.258,.488),.15,.047,.022,7+2*tier,.023)
    powder((.919,-.024,.0),.186,.194,.126,10+2*tier,-.035)
    rail_dusting()
    if tier:
        powder((.125,.077,.487),.154,.029,.018,7+tier,.018)
        powder((-.315,-.138,.487),.112,.018,.013,6+tier)
    # The remnant at the right foundation defines the asymmetric positive X bound.
    lo=V(tuple(map(min,zip(*verts))));hi=V(tuple(map(max,zip(*verts))))
    for p in verts:
        if p.x>.99:p.x=.99+(p.x-.99)*(.1341/(hi.x-.99))
        p.z*=spec['hi'][2]/hi.z
        if p.y>.3:p.y=.3+(p.y-.3)*((spec['hi'][1]-.3)/(hi.y-.3))
