"""58 m luffing crane. Original placement measured from construction_tall.py."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).parent))
from fabricate import *

def build(md):
    t=md.t
    box,beam,cyl,face,panel=md.box,md.beam,md.cyl,md.face,md.panel
    def tube(a,b,r,n=0,m='Tube',caps=False):
        cyl(a,b,r,m,n or (4,6,8)[t],caps)
    def joint(c,o,w,h,name='Bolts'):
        v=Z if abs(o.z)<.95 else Y
        u=v.cross(o)
        panel([c+u*(s*w/2)+v*(q*h/2) for s,q in ((-1,-1),(1,-1),(1,1),(-1,1))],name,o)
    def plate(points,y,depth,m='Signal'):
        # Pin clevis made of two cut steel cheek plates.
        l=[V((x,y-depth/2,z)) for x,z in points];h=[p+Y*depth for p in l]
        panel(l,m,-Y,[(p.x*.54,p.z*.54) for p in l])
        panel(h,m,Y,[(p.x*.54,p.z*.54) for p in h])
        area=sum(a.x*b.z-b.x*a.z for a,b in zip(l,l[1:]+l[:1]))
        for k in range(len(l)):
            v=[l[k-1],l[k],h[k],h[k-1]]
            face(v if area<0 else v[::-1],m)
    for s in S:
        for q in S:
            box(3*s,3*q,.45,1.8,1.8,.9,'Aggregate',.106)
            box(3*s,3*q,.968,1.259,1.259,.15,'Pin')
            beam((3*s,3*q,1.205),(s*1.28,q*1.28,1.205),.582,.372,'Signal',.075 if t else 0)
            tube((2.86*s,2.86*q,1.228),(s*1.28,q*1.28,5.25),.235,8)
            box(2.89*s,2.89*q,1.409,.746,.746,.305,'Signal')
            joint(V((2.89*s,q*3.266,1.405)),q*Y,.592,.299)
            if t:
                for xx in S:
                    for yy in S:
                        p=V((3*s+xx*.512,3*q+yy*.512,1.026))
                        cyl(p,p+Z*.174,.084,'Zinc',6,True,flat=True)
    print('foot',md.triangles())
    # Fifteen braced bays. Opposite diagonals sit on separate lands.
    corners=[V((x*1.28,y*1.28,0)) for x,y in ((-1,-1),(1,-1),(1,1),(-1,1))]
    for p in corners:
        beam(p+Z*1.,p+Z*42.52,.398,.398,'Signal',.056)
    for k in range(16):
        z=1.2+k*41.3/15
        for j,p in enumerate(corners):
            a=p+Z*z;b=corners[j-1]+Z*z
            d=(b-a).normalized()
            n=Z.cross(d)
            tube(a,b,.109,(4,5,6)[t])
            if k<15:
                for offset,u,v in ((.086,a,b),(-.086,b,a)):
                    tube(u+n*offset,v+n*offset+Z*(41.3/15),.091,(4,5,6)[t])
            for normal in (n,-d):
                joint(a+normal*(.243 if t else .202),normal,.468 if t else .399,.437,'Bolts')
            if t:
                box(a.x,a.y,z,.48,.48,.462,'Signal')
            if t==2 and k==1:
                for normal in (n,-d):
                    for side in S:
                        for high in S:
                            stud=a+normal*.227+Z*(high*.127)+Z.cross(normal)*(.124*side)
                            cyl(stud,stud+normal*.068,.048,'Zinc',6,True,flat=True)
    # Internal ladder lands on the lower mast tie. Rungs stay visible between
    # the braces. Landing gratings stop at the stile rather than crossing it.
    for x in (.452,1.041):tube((x,0,1.17),(x,0,42.443),.048,4,'Zinc')
    beam((.762,-1.27,1.194),(.762,1.27,1.194),.85,.097,'Pin')
    for i in range((76,111,122)[t]):
        z=1.321+i*41/(76,111,122)[t]
        tube((.45,0,z),(1.05,0,z),.026,(3,3,5)[t],'Zinc')
    for j in (5,10):
        z=1.2+j*41.3/15
        box(-.484,0,z+.017,1.59,2.592,.117,'Zinc')
        if t:
            box(.776,0,z,.141,2.56,.14,'Signal')
    print('mast',md.triangles())
    box(0,0,42.602,3.25,3.25,.41,'Signal',.077)
    cyl((0,0,42.756),(0,0,43.298),1.411,'Pin',16,False)
    cyl((0,0,42.94),(0,0,43.09),1.49,'Zinc',16,True)
    box(4.422,0,43.465,12.372,2.93,.47,'Signal',.093)
    box(6.135,0,43.195,8.819,2.363,.115,'Pin')
    # Low, glazed side cab and its separate enclosed drive house.
    box(-.558,-2.153,41.025,2.371,1.685,.35,'Signal',.069)
    box(-.558,-2.206,41.487,2.161,1.435,.597,'Signal')
    box(-.558,-2.206,42.362,2.119,1.398,1.222,'Glass')
    box(-.558,-2.156,43.099,2.402,1.701,.257,'Enamel',.085)
    for sy in S:
        for x in (-1.604,-.62,.492):box(x,-2.206+sy*.685,42.365,.091,.111,1.239,'Enamel',caps=False)
        beam((-.94+sy*.504,-1.349,42.69),(-.94+sy*.504,-1.661,43.146),.176,.159,'Pin',caps=False)
    box(5.287,0,44.744,4.096,2.165,2.12,'Enamel',.163)
    box(5.287,0,45.868,4.291,2.345,.205,'Signal',.045)
    for s in S:
        joint(V((4.308,s*1.088,44.804)),s*Y,1.55,1.381,'Vents')
        joint(V((6.271,s*1.089,44.804)),s*Y,1.491,1.471,'Hatch')
        for xa,xb in ((-1.45,3.091),(7.5,10.486)):
            count=3 if xa<0 else 2
            for j in range(count+1):
                x=xa+(xb-xa)*j/count
                tube((x,s*1.396,43.664),(x,s*1.396,44.925),.047,4)
            for z in (44.261,44.924):
                tube((xa,s*1.396,z),(xb,s*1.396,z),.044,4)
        if t:
            for x in (3.601,5.141,5.486,7.055):box(x,s*1.109,44.788,.041,.044,1.583,'Zinc')
            box(4.44,s*1.48,43.441,12.163,.071,.128,'Tube')
    for z in (44.261,44.924):tube((10.486,-1.396,z),(10.486,1.396,z),.044,4)
    for j in range(3):
        x=8.33+.96*j
        box(x,0,42.294,.86,2.9,1.794,'Weight',.12)
        box(x,0,43.149,.442,1.053,.295,'Pin')
        for s in S:joint(V((x,s*1.454,42.937)),s*Y,.392,.266,'Pinplate')
    print('deck',md.triangles())
    for s in S:
        tube((.144,s*1.051,43.603),(3.24,.32*s,50.828),.189,8)
        tube((6.686,s*.958,45.904),(3.35,s*.33,50.776),.152,7)
        tube((3.3,.317*s,50.84),(10.233,1.083*s,43.682),.06,4,'Strand')
        for x,z,dy in ((.144,43.779,1.051),(6.686,45.971,.958),(10.233,43.751,1.083)):
            box(x,s*dy,z,.36,.368,.233,'Pin')
    for ratio in (.34,.685):
        a=V((.144,1.051,43.603)).lerp(V((3.24,.32,50.828)),ratio)
        tube(a,(a.x,-a.y,a.z),.094)
    cyl((3.3,-.52,50.8),(3.3,.52,50.8),.362,'Signal',10)
    cyl((3.3,-.593,50.8),(3.3,.593,50.8),.171,'Pin',8)
    # The tapered triangular jib has continuous chords between the two kicks.
    root=V((-1.45,0,44.))
    tip=V((-39.3,0,57.6))
    axis=(tip-root).normalized()
    up=axis.cross(Y)*-1
    def node(k,s=0):
        taper=.315+.685*min(1,k/2,(15-k)/2)
        return root.lerp(tip,k/15)+(Y*(s*.931) if s else up*1.534)*taper
    for s in (-1,0,1):
        for a,b in [(0,2),(2,13),(13,15)]:tube(node(a,s),node(b,s),.146 if s else .155,8 if not t else 10)
    for i in range(15):
        for s in S:
            tube(node(i,s),node(i+.5),.107)
            tube(node(i+.5),node(i+1,s),.107)
        s=1 if i%2 else -1
        tube(node(i,s),node(i+1,-s),.072,(3,5,7)[t])
        if t: tube(node(i,1),node(i,-1),.07)
    for s in S:
        plate([(-1.01,43.61),(-1.11,44.298),(-1.627,44.728),(-2.934,44.811),(-2.79,44.319),(-1.77,43.648)],.428*s,.194)
        box(-1.375,s*.592,43.861,.674,.217,.561,'Signal')
        tube((3.166,s*.268,50.874),node(12)+Y*(s*.093),.049,4,'Strand')
        if t==2:
            for x,z in ((-1.745,44.486),(-2.208,44.52),(-2.608,44.585)):
                cyl((x,.511*s,z),(x,.606*s,z),.078,'Zinc',6,True,flat=True)
            tube((3.203,.307*s,50.87),(2.765,.281*s,50.949),.11,8,'Pin',True)
    cyl((-1.45,-.83,44.102),(-1.45,.83,44.102),.235,'Pin',10)
    cyl((-1.45,-.87,44.102),(-1.45,.87,44.102),.133,'Zinc',8)
    head=V((-39.53527,0,57.68462))
    cyl(head-Y*.288,head+Y*.288,.548,'Pin',16)
    for s in S:
        cyl(head+Y*(s*.278),head+Y*(s*.384),.559,'Signal',16)
        cyl(head+Y*(s*.362),head+Y*(s*.421),.169,'Zinc',8)
    # Pendants terminate at the head pin and at the inboard crown.
    end=V((-39.33527,0,58.259178-.043*abs((head.x-3.)/math.hypot(head.x-3.,7.259))))
    start=V((3.024,0,50.986))
    end.z=58.259178-.043*abs((end-start).normalized().x)
    tube(start,end,.043,4,'Strand')
    beam(head, end-Z*.056,.127,.18,'Pin',caps=False)
    hx=-40.05527
    tube((hx,0,57.694),(hx,0,35.34),.053,6,'Strand')
    box(hx,0,34.853,.841,.641,1.329,'Signal',.139)
    box(hx,0,34.716,.88,.707,.203,'Pin')
    for s in S:
        joint(V((hx,s*.326,35.146)),s*Y,.581,.538,'Pinplate')
    tube((hx,0,34.27),(hx,0,33.64),.118,8,'Pin')
    # Forged curved hook, swept with taper towards the safety tip.
    pts=[(0,33.83,.095),(-.044,33.57,.108),(-.306,33.344,.113),(-.314,33.117,.123),(-.189,32.936,.116),(.076,32.926,.098),(.267,33.064,.081),(.335,33.353,.032)]
    n=(6,8,10)[t]
    rings=[]
    for i,(x,z,r) in enumerate(pts):
        a=pts[max(0,i-1)];b=pts[min(i+1,len(pts)-1)]
        d=V((b[0]-a[0],0,b[1]-a[1])).normalized()
        rings.append([V((hx+x,0,z))+r*(Y*cos(tau*j/n)+d.cross(Y)*sin(tau*j/n)) for j in range(n)])
    for l,h in zip(rings,rings[1:]):
        for i in range(n):face([l[i-1],l[i],h[i],h[i-1]],'Pin',RECT)
    face(rings[-1],'Pin')
    print('rig',md.triangles())
    md.save('Luffing crane',{'Signal':(.61,.21),'Tube':(.61,.18),'Zinc':(.49,.4),'Pin':(.49,.41),'Glass':(.23,.1)})
run('053',build)

