"""Alpine 037. Solid cantilevered launch lip, true glazed opening and sprung arm."""
import sys
sys.dont_write_bytecode=True
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
import tools as m
from tools import V,X,Y,Z,face,rod,lathe,block,strip,cap,tau,cos,sin
def quad(pts,mat,uv=m.uv4,sign=1,soft=False):
    face(pts[::sign],mat,uv[::sign],soft)
def wood(a,b,w,d,mat,up=Z,ends=False,bevel=0):
    a=V(a);b=V(b);delta=b-a
    v=delta.cross(up).normalized()
    u=v.cross(delta).normalized()
    w*=.5;d*=.5
    if bevel:
        e=bevel
        cross=[(-w+e,-d),(w-e,-d),(w,-d+e),(w,d-e),(w-e,d),(-w+e,d),(-w,d-e),(-w,-d+e)]
        p=[a+u*x+v*y for x,y in cross]
        for j in range(8):
            hi,lo=(1,0) if j%2 else (.87,.74)
            face([p[j-1],p[j],p[j]+delta,p[j-1]+delta],mat,[(0,lo),(0,hi),(1,hi),(1,lo)])
    else:
        p=[a-u*w-v*d,a+u*w-v*d,a+u*w+v*d,a-u*w+v*d]
        strip(a,b,w*2,d*2,mat,up)
    if ends:
        cap(p,mat,True);cap([q+delta for q in p],mat)
def screw(p,n,r,depth=.013):
    p=V(p);n=V(n)
    if tier==2:
        rod(p-n*.002,p+n*depth,r,6,'zinc','t',False)
    else:
        a=n.cross(Z if abs(n.z)<.4 else X).normalized();b=n.cross(a)
        k=6 if tier else 4
        for i in range(k):
            face([p+r*(a*cos(j*tau/k)+b*sin(j*tau/k)) for j in (i-1,i)]+[p+n*depth],'zinc',[(0,0),(1,0),(.5,1)])
def mound(a,b,r,h,steps):
    a=V(a);b=V(b)
    length=b-a
    side=Z.cross(length).normalized()
    for j in range(steps+1):
        f=j/steps
        c=a+length*f
        amp=(.055 if j in (0,steps) else .87+.12*sin(j*4.7))
        hh=h*amp
        profile=[(-r,0),(-.73*r,.84*hh),(.42*r,hh),(r,0)]
        if tier==2:profile=[(-r,0),(-.86*r,.56*hh),(-.45*r,.94*hh),(.22*r,hh),(.78*r,.86*hh),(r,0)]
        row=[c+side*x+Z*z for x,z in profile]
        if j:
            for k in range(len(row)-1):
                face([prev[k],row[k],row[k+1],prev[k+1]],'snow',[(f-1/steps,k/(len(row)-1)),(f,k/(len(row)-1)),(f,(k+1)/(len(row)-1)),(f-1/steps,(k+1)/(len(row)-1))],True)
        prev=row
def launch():
    m.region='track'
    # The terrain skirt is recessed under the thin projecting timber deck.
    block((0,0,-.412), (2.228,4.497,1.17596),'grout','tu')
    for y,d in [(-.05,1.46),(1.5,1.56)]:
        block((1.19,y,-.508),(.28004,d,.98396),'grout','ul')
    block((0,.015,.14),(2.2798,4.53012,.18),'trim','u',top='liner')
    for i in range(9):
        y=-2.263+i*.196
        z=.252-.014*max(0,1-i/2)
        w=.188;h=.226
        pts=[V((x,y+t*w,z)) for x,t in [(-.913,0),(.913,0),(.913,1),(-.913,1)]]
        face(pts,'run',[(0,i/9),(1,i/9),(1,(i+1)/9),(0,(i+1)/9)])
        for k in (1,3) if tier==0 else (0,1,2,3):
            a,b=pts[k-1],pts[k]
            face([V((a.x,a.y,h)),V((b.x,b.y,h)),b,a],'trim')
    block((0,-2.251 if tier else -2.26,.165),(2.205,.04,.083),'iron','b',front='lip')
    block((0,-2.245,.228),(2.207,.07,.018),'zinc','u',top='lip')
    if tier:
        for a in (.025,.178,.33,.5,.67,.822,.975):
            screw(((a-.5)*2.205,-2.271,.165),-Y,.019,.009)
    m.region='snowbanks'
    for s in (-1,1):mound((1.02*s,-2.258,.229),(1.02*s,-.483,.229),.119,.164,6+2*tier)
    mound((-1.13,1.944,.228),(1.13,1.944,.228),.327,.267,6+2*tier)

def gate():
    m.region='start gate'
    for s in (-1,1):
        x=.82*s
        wood((x,-1.91,.225),(x,-1.91,1.217),.151,.158,'trim',X,bevel=.011)
        block((x,-1.91,.302),(.177,.18,.115),'iron','u')
        block((x,-1.91,.261),(.207,.211,.033),'zinc','u')
        lathe(V((x,-1.91,0)),Z,[(1.174,.093),(1.209,.131),(1.304,.131),(1.343,.092)],(6,8,12)[tier],'amber','bt',tau/8,False)
        screw((x,-2.001,.316),-Y,.019)
        if tier:
            for j in (-1,1):screw((x+j*.091,-2.001,.276),Z,.012)
    block((0,-1.91,.86),(1.52,.093,.132),'gate','lr')
    block((-.737,-1.946,.86),(.143,.092,.23),'zinc','b')
    block((.74,-1.948,.86),(.084,.082,.187),'zinc','b')
    rod((-.734,-1.992,.739),(-.734,-1.992,.98),.026,6+tier*2,'iron','bt')
    for z in [.775,.946]:screw((-.782,-1.992,z),-Y,.016)
    screw((.75,-1.989,.86),-Y,.017)
    # Two-part keeper on the right post. A sliding zinc tongue traps the arm.
    block((.782,-1.999,.86),(.052,.025,.189),'iron','b')
    block((.758,-2.012,.861),(.119,.025,.043),'zinc','b')
    if tier:screw((.782,-2.024,.861),-Y,.012,.006)
    if tier:
        for z in (.741,.915):rod((-.734,-1.992,z),(-.734,-1.992,z+.055),.033,8,'zinc','bt')
        block((.747,-2.003,.867),(.032,.03,.201),'iron')
    m.region='timer'
    wood((-1.03,-2.09,.219),(-1.03,-2.09,1.55),.104,.109,'trim',X,True)
    block((-1.03,-2.09,1.085),(.212,.215,.27),'case')
    if tier:
        block((-1.03,-2.09,1.087),(.218,.192,.241),'case','fb')
        for z in (.99,1.18):
            for x in (-1.103,-.958):screw((x,-2.1975,z),-Y,.01,.006)

def siding():
    m.region='shell'
    # Each external board has its own weathered surface and overhanging lower edge.
    for side,(base,u,out,a,b) in enumerate([(V((-.958,0,0)),Y,-X,-.451,1.564),(V((0,1.58,0)),X,Y,-.91,.91),(V((.958,0,0)),Y,X,-.451,1.564)]):
        sign=1 if side==2 else -1
        for j in range(10):
            z=.222+j*.264
            segments=[(a,-.188),(.515,b)] if side==2 and 4<=j<9 else [(a,b)]
            for x1,x2 in segments:
                p1=base+u*x1;p2=base+u*x2
                top=[p+Z*(z+.266)+out*.001 for p in (p1,p2)]
                bot=[p+Z*z+out*.039 for p in (p1,p2)]
                offset=((j*7+side*4)%11)*.017
                l,r=(offset+.8*(q-a)/(b-a) for q in (x1,x2))
                if (j+side)%2:l,r=1-l,1-r
                mat='lap'+str((j*3+side*5)%8)
                quad([*bot,*top[::-1]],mat,[(l,0),(r,0),(r,1),(l,1)],sign)
                quad([bot[1],bot[0],p1+Z*z-out*.019,p2+Z*z-out*.019],mat,sign=sign)
            if side==1:
                face([V((x,1.458,h)) for x,h in [(-.897,z),(.897,z),(.897,z+.264),(-.897,z+.264)]],'lap'+str((j*3)%8))
        if side!=1:
            for x1,x2,z1,z2 in ([(a,-.188,.23,2.86),(.515,b,.23,2.86),(-.188,.515,.23,1.276),(-.188,.515,2.5,2.86)] if side==2 else [(a,b,.23,2.86)]):
                quad([base+u*x+Z*h-out*.073 for x,h in [(x1,z1),(x2,z1),(x2,z2),(x1,z2)]],'liner',[((x-a)/(b-a),h/2.86) for x,h in [(x1,z1),(x2,z1),(x2,z2),(x1,z2)]],-sign)
    for s in (-1,1):
        for y in (-.46,1.58):wood((s*.95,y,.226),(s*.95,y,2.897),.20,.20,'post',X,bevel=.014)
        wood((s*.908,-.568,.232),(s*.908,-.568,2.847),.149,.07,'red',X,bevel=.007 if tier else 0)
    wood((-1.021,-.562,2.798),(1.021,-.562,2.798),.17,.18,'red',Z,True)
    for x in (-.91,.91):screw((x,-.652,2.818),-Y,.021)
    block((0,1.21,1.003),(1.808,.495,.083),'trim')
    wood((-.855,.955,1.007),(.855,.955,1.007),.052,.038,'trim')
    block((0,.471,.25),(1.714,1.807,.032),'post','u',top='liner')
    block((0,1.412,2.425),(1.44,.075,.45),'linen')
    if tier:
        for s in (-1,1):
            strip(V((s*.797,1.443,.639)),V((s*.797,1.019,.98)),.073,.074,'post',X)
    m.region='window'
    for y in (-.175,.495):wood((.997,y,1.22),(.997,y,2.56),.225,.095,'post',X)
    block((1.037,.16,2.54),(.211,.9,.127),'trim')
    block((1.061,.16,1.24),(.253,.942,.11),'trim')
    face([V((1.016,y,z)) for y,z in [(-.17,1.278),(.494,1.278),(.494,2.528),(-.17,2.528)]],'glass')
    wood((1.043,.16,1.288),(1.043,.16,2.52),.061,.041,'trim',X)
    block((1.045,.16,1.893),(.061,.633,.051),'trim')
    for y in (-.188,.511):
        strip(V((.966,y,.981)),V((1.163,y,1.199)),.061,.073,'post',Y)
    mound((1.094,-.26,1.292),(1.094,.58,1.292),.099,.091,5+tier*3)
def roof():
    m.region='roof'
    for y,sign in [(-.675,1),(1.723,-1)]:
        for i in range(3):
            lower=2.835+.253*i;upper=lower+.253
            a=1.067*(3-i)/3;b=1.067*(2-i)/3
            if b:
                quad([V((x,y,z)) for x,z in [(-a,lower),(a,lower),(b,upper),(-b,upper)]],'lap'+str(2*i+1),[(.5-a*.43,0),(.5+a*.43,0),(.5+b*.43,1),(.5-b*.43,1)],sign)
            else:
                pts=[V((x,y,z)) for x,z in [(-a,lower),(a,lower),(0,upper)]]
                quad(pts,'lap2',[(.31,0),(.69,0),(.5,1)],sign)
        block((0,y+sign*.047,2.87),(2.056,.142,.071),'red' if sign==1 else 'post','tu')
    for s in (-1,1):
        wood((1.112*s,-.735,2.756),(1.112*s,1.828,2.756),.117,.128,'post',Z,True)
        for y in (-.752,1.79):
            # Plumb cuts meet at the ridge and keep a closed joint over the clock.
            lower=[V((0,y+side,3.455)) for side in (-.071,.071)]
            upper=[V((0,y+side,3.659)) for side in (-.071,.071)]
            bottom=[V((s*1.17,y+side,2.689)) for side in (-.071,.071)]
            top=[V((s*1.26411,y+side,2.834)) for side in (-.071,.071)]
            for k in (0,1):
                quad([lower[k],bottom[k],top[k],upper[k]],'trim',sign=s*(1-2*k))
            quad([upper[0],top[0],top[1],upper[1]],'post',sign=s)
            quad([lower[0],lower[1],bottom[1],bottom[0]],'post',sign=s)
            quad([bottom[0],bottom[1],top[1],top[0]],'post',sign=s)
        quad([V((x,y,z)) for x,y,z in [(0,-.748,3.54),(s*1.178,-.748,2.742),(s*1.178,1.822,2.742),(0,1.822,3.54)]],'post',sign=-s)
        if tier:
            for j in range(4):
                x=(.206+.236*j)*s
                wood((x,-.70,3.54-abs(x)*.678),(x,1.77,3.54-abs(x)*.678),.077,.079,'trim')
    for x in (-1.158,1.158):
        wood((x,-.72,2.818),(x,1.788,2.818),.132,.119,'post',Z,True)
    m.region='roof snow' 
    # The cross section wraps the ridge and settles over the fascia and gable ends.
    half=[(0,4.04160),(.195,4.005),(.857,3.546),(1.171,3.252),(1.243,2.984),(1.149,2.775)]
    if tier:half=[(0,4.04160),(.129,4.03),(.293,3.972),(.721,3.672),(1.066,3.404),(1.188,3.237),(1.245,3.047),(1.241,2.892),(1.148,2.773)]
    profile=[(-x,z) for x,z in half[:0:-1]]+half
    steps=(6,9,14)[tier]
    for j in range(steps+1):
        f=j/steps
        y=-.809+2.656*f
        row=[]
        for k,(x,z) in enumerate(profile):
            e=abs(x)/1.245
            sag=sin(21.1*f+2*x)+.57*sin(41*f-7*x)
            edge=j in (0,steps)
            if edge:
                z=z-.088*(1-.76*e)
                x*=.991
            z+=e**3*.036*sag-.009*(1+cos(33*f))
            if j==steps//2 and x==0:z=4.04160
            row.append(V((x+.006*sag*e,y,z)))
        if j:
            for k in range(len(row)-1):
                a=k/(len(row)-1);b=(k+1)/(len(row)-1)
                face([last[k],last[k+1],row[k+1],row[k]],'snow',[(a,(j-1)/steps),(b,(j-1)/steps),(b,f),(a,f)],True)
        if j in (0,steps):
            # Triangulate the overhanging lip, whose cross section hooks under at each eave.
            from mathutils.geometry import tessellate_polygon
            rim=[*row,V((0,y,3.552))]
            for indices in tessellate_polygon([rim]):
                pts=[rim[k] for k in indices]
                normal=(pts[1]-pts[0]).cross(pts[2]-pts[0])
                if (normal.y<0)!=(j==0):pts.reverse()
                face(pts,'snow',[(.5+p.x*.391,(p.z-2.65)*.71) for p in pts])
        last=row
def clock():
    m.region='clock'
    p=V((0,-.663,3.131))
    n=(16,24,32)[tier]
    profile=[(0,.22),(.167,.25),(.202,.253),(.206,.224)]
    lathe(p,-Y,profile,n,['iron','trim','post'],'',soft=False)
    ring=[p-Y*.204+.227*(X*cos(tau*i/n)+Z*sin(tau*i/n)) for i in range(n)]
    cap(ring,'clock')
    for x,z,w in ((.157,-.09,.018),(.092,.116,.019)):
        a=p-Y*.214
        strip(a-V((x,0,z))*.24,a+V((x,0,z)),w,.016,'iron',Z)
    screw(p-Y*.226,-Y,.019)
def build(t):
    global tier
    tier=t
    launch();siding();roof();clock();gate()
m.make(build)
