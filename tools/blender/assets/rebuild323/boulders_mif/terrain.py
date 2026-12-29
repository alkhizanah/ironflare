"""The pose and snow heightfield shared by MifBlender and the contact bake."""
import random
from math import sin, cos, pi, tau, copysign

# Center, half-extents, peak, displacement of top, footprint rotation, crown slope.
ROCKS = [
    ( .231, .190,.351,.332,1.579, .241, .033, .16,-.043, .048),
    (-.451, .312,.417,.409,1.264,-.011,-.117,-.28,-.036,-.041),
    ( .695,-.085,.327,.309, .876,-.128, .081, .43, .056, .048),
    (-.099,-.258,.306,.237, .731,-.018, .037,-.17, .048, .037),
    ( .191,-.479,.396,.276, .467,-.036, .046, .12, .015, .025),
    (-.698,-.305,.229,.203, .481, .029, .045,-.19, .009, .027),
    (-.460,-.508,.177,.167, .339, .025, .021, .53, .033, .017),
    (-1.012,-.036,.095,.087,.220, .011, .018,-.36, .014, .023),
    ( .906, .342,.113,.108, .225,-.022,-.016,-.21,-.018, .018),
    ( .714,-.501,.113,.104, .197,-.015,-.025, .32, .008, .015),
]
# The changing slope at each break is shared by all tiers.
PROFILES = [
    [(0,1.09),(.31,1.032),(.692,1.013),(.905,.861),(.963,.523)],
    [(0,1.09),(.36,1.012),(.66,.944),(.819,.838),(.944,.591)],
    [(0,1.07),(.48,1.02),(.812,.815),(.95,.51)],
    [(0,1.03),(.506,.989),(.792,.889),(.934,.625)],
    [(0,1.06),(.455,.951),(.802,.796),(.924,.628)],
    [(0,1.019),(.53,1.07),(.918,.69)],
    [(0,1.10),(.574,.916),(.896,.62)],
    [(0,1.13),(.61,.875),(.88,.53)],
    [(0,1.08),(.54,.99),(.912,.56)],
    [(0,1.09),(.53,.98),(.887,.61)],
]
PLAN = [
    ([11,11,9,8,8,7,6,5,5,5],[5,5,3,3,3,3,3,3,3,3],11,12),
    ([14,14,11,10,10,9,8,6,6,6],[6,6,4,4,5,4,3,3,3,3],14,13),
    ([17,17,14,12,12,11,10,7,7,7],[7,7,5,4,5,5,4,3,3,3],15,15),
]

# The cross sections below define a single blanket, starting at the toe.
# Two ridges fill the channel on either side of the central wedge, with
# a leeward gully rising to the lip between the rear buttresses.
COLUMNS = [-1,-.83,-.66,-.45,-.27,-.10,.07,.24,.43,.65,.84,1]
DRIFT = [
 (-.849,.27, [0]*12),
 (-.773,.626,[0,.016,.018,.030,.027,.037,.040,.036,.036,.022,.019,0]),
 (-.650,.885,[0,.029,.047,.056,.082,.087,.061,.092,.111,.085,.040,0]),
 (-.505,1.02,[0,.043,.091,.106,.154,.240,.267,.229,.219,.085,.044,0]),
 (-.361,1.09,[0,.059,.151,.225,.336,.401,.452,.385,.347,.216,.081,0]),
 (-.206,1.16,[0,.053,.252,.431,.590,.637,.595,.541,.571,.306,.092,0]),
 (-.045,1.17,[0,.073,.297,.611,.843,.891,.772,.651,.644,.373,.082,0]),
 ( .101,1.16,[0,.096,.282,.678,.998,1.024,.949,.906,.726,.403,.103,0]),
 ( .249,1.125,[0,.108,.337,.711,1.133,1.084,1.121,1.231,.637,.258,.088,0]),
 ( .385,1.044,[0,.107,.331,.674,.898,.923,1.041,.914,.628,.193,.085,0]),
 ( .527,.913,[0,.086,.181,.206,.262,.193,.27,.35,.263,.114,.083,0]),
 ( .721,.628,[0,.054,.091,.129,.126,.102,.126,.122,.104,.074,.037,0]),
 ( .831,.149,[0]*12),
]

def segmented(n,target,importance):
    # Keep every silhouette break. New cuts divide the broad faces.
    cuts=set(sorted(range(n),key=importance,reverse=True)[:target-n])
    return [(j,k) for j in range(n) for k in ([0,1] if j in cuts else [0])]

def rock(idx,columns,levels,poly):
    cx,cy,rx,ry,h,lx,ly,turn,tx,ty=ROCKS[idx]
    profile=PROFILES[idx]
    if levels==3 and idx in (2,3,4):
        profile=[profile[0],profile[2],profile[3]]
    seed=random.Random(47+idx*756)
    u=seed.uniform
    count=PLAN[0][0][idx]
    phase=1.42+idx*.301
    directions=[tau*(j+u(-.18,.18))/count for j in range(count)]+[tau]
    directions[-1]=directions[0]+tau
    major=[u(.91,1.08) for j in range(count)]
    weights=[directions[j+1]-directions[j] for j in range(count)]
    cuts=segmented(count,columns,lambda j:weights[j])
    steps=segmented(len(profile)-1,levels-1,lambda j:profile[j+1][0]-profile[j][0])
    steps.append((len(profile)-1,0))
    rings=[]
    for row,mid in steps:
        z,rad=profile[row]
        if mid:
            z2,r2=profile[row+1]
            z=z*.51+z2*.49
            rad=rad*.51+r2*.49
        ring=[]
        for j,extra in cuts:
            r=random.Random(900000*idx+611*row+277*mid+11*j+83*extra+24).uniform
            f=.465 if extra else 0
            th=directions[j]+weights[j]*f+phase
            strong=major[j]*(1-f)+major[(j+1)%count]*f
            th+=r(-.031,.031)+.064*sin(z*4+idx)
            strength=strong*rad*(1+r(-.067,.067))
            if extra:
                strength*=.993+r(-.029,.029)
            if mid:
                strength*=1+r(-.034,.035)
            def facet(v):
                return copysign(abs(v)**(.66 if idx<3 else .78),v)
            a,b=facet(cos(th)),facet(sin(th))
            x=rx*a*strength
            y=ry*b*strength
            # Faults dip toward the east. The hanging wall retreats in broken steps.
            strike=(x*.83+y*.52)/rx
            shoulder=max(-.078,min(.051,(z-.63+strike*.11)*.56))
            dx=lx*z+rx*(shoulder+.05*sin(z*6+idx))
            dy=ly*z+ry*(shoulder*.57-.064*sin(z*4.2+idx))
            if idx==1:
                dx-=.023*sin(pi*z)
            qx=cx+dx+x*cos(turn)-y*sin(turn)
            qy=cy+dy+x*sin(turn)+y*cos(turn)
            # Shear the two banks in opposite directions. The angular rim
            # faces dip into the protected half of the notch.
            if idx==0:
                qy+=.095*(z-.60)+.052*a*(1-z)
                qx-=max(0,b)*.075*(1-z)
            if idx==1:
                qy+=.121*(.41-z)+.097*a*(1-z)
                qx+=max(0,b)*.258*max(0,1-z*1.17)
            qz=h*z
            if row or mid:
                qz+=(tx*a+ty*b)*z+h*r(-.047,.048)*(.49 if z>.85 else 1)
                qz+=min(.036,h*.07)*strike*(1-z)
            qz=max(0,min(qz,h*.991))
            v=(.35*z+.65*qz/h)*(.873 if idx<2 else .833)
            if row==len(profile)-1:
                v=.885 if idx<2 else .853
            uprint=(directions[j]+weights[j]*f-directions[0])/tau
            ring.append(((qx,qy,qz),(uprint,v)))
        rings.append(ring)
    top=(cx+lx+.027*rx,cy+ly+.091*ry,h)
    for j in range(columns):
        k=(j+1)%columns
        def pair(row):
            p,(u,v)=row[j]
            q,(a,b)=row[k]
            return p,q,(u,v),(a if k else 1,b)
        for row,after in zip(rings,rings[1:]):
            p,q,p_uv,q_uv=pair(row)
            r,s,r_uv,s_uv=pair(after)
            poly([p,q,s,r],idx,[p_uv,q_uv,s_uv,r_uv])
        p,q,uv,wv=pair(rings[-1])
        poly([p,q,top],idx,[uv,wv,((uv[0]+wv[0])*.5,1.)])

def snow(nx,ny,poly):
    xx=segmented(len(COLUMNS)-1,nx,lambda j: [0,1,4,3,6,9,8,7,5,2,0][j])+[(11,0)]
    yy=segmented(len(DRIFT)-1,ny,lambda i: [0,1,2,3,8,6,4,9,5,7,10,0][i])+[(12,0)]
    nodes=[]
    for i,mid in yy:
        y,width,data=DRIFT[i]
        if mid:
            y2,w2,data2=DRIFT[i+1]
            y=(y+y2)/2
            width=(width+w2)/2
            data=[(a+b)/2 for a,b in zip(data,data2)]
        row=[]
        for j,ext in xx:
            r=random.Random(883*i+57*j+17*mid+31*ext+33).uniform
            x=COLUMNS[j]
            z=data[j]
            if ext:
                x=(x+COLUMNS[j+1])*.5
                z=(z+data[j+1])*.5
            qx=x*width+r(-.013,.013)*width
            qy=y+r(-.010,.010)
            if z>0:
                z+=r(-.019,.018)*min(1,z/.18)
                z+=.015*sin(qx*11+qy*6.7)
                if qy<-.20 and abs(qx)<.40:
                    z+=.021*sin(qx*16+qy*15)*min(1,z/.21)
                z=max(.008,z)
                if i in (1,11):
                    z*=.64+.30*cos(qx*34)
                if j in (1,10):
                    z*=.80+.16*sin(qy*25)
                # Soft lateral shoulders on the saddle, no detached snow plates.
                if -.32<qx<.32 and -.32<qy<.34:
                    z+=.013*cos(19*qy+4*qx)-.019*cos(qx*10)
            else:
                # Frayed, uneven melt perimeter. Keep the lip in ground contact.
                if i==0:
                    qy+=.023*(.54+.46*sin(38*qx+1.7))+.014*cos(qx*67)
                elif i==12:
                    qy-=.02*(.50+.50*cos(38*qx))
                else:
                    qx+=r(-.042,.029)*width
                    qy+=r(-.023,.017)
                if i not in (0,12):
                    qx+=.017*sin(qy*35+qx*4)
            row.append((qx,qy,z))
        nodes.append(row)
    for a,b in zip(nodes,nodes[1:]):
        for j in range(nx):
            p=[a[j],a[j+1],b[j+1],b[j]]
            poly(p,10,[(.5+v[0]*.403,.5+v[1]*.563) for v in p])
    return nodes[0]+[row[-1] for row in nodes[1:-1]]+nodes[-1][::-1]+[row[0] for row in nodes[-2:0:-1]]


def compose(tier,poly):
    n,m,nx,ny=PLAN[tier]
    for i in range(10):
        rock(i,n[i],m[i],poly)
    buttress(tier,poly)
    snow(nx,ny,poly)


def buttress(tier,poly):
    # Two exposed parts of the parent blocks. The missing face of each
    # strip is embedded in the host. Run the crest down into the joint.
    shoulders=[
        [(-.124,.314,0),(-.088,.59,0),(.206,.731,0),(.519,.688,0),(.698,.452,0),(.471,.262,0)],
        [(-.060,.301,.64),(-.038,.544,.54),(.158,.660,.54),(.462,.705,.73),(.684,.525,.82),(.511,.253,.74)],
        [(.114,.266,1.00),(.144,.487,1.155),(.278,.601,1.386),(.497,.589,1.311),(.642,.482,1.156),(.542,.26,1.112)]]
    spur=[
        [(-.255,.510,.014),(-.177,.705,.009),(.047,.797,.02),(.211,.698,.008),(.225,.485,.014)],
        [(-.177,.502,.162),(-.154,.642,.170),(.021,.739,.226),(.149,.664,.176),(.154,.501,.161)]]
    def ledge(rows,chart,peak):
        if tier>0:
            a,b=rows[:2]
            rows.insert(1,[(.46*x+.54*u,.46*y+.54*v+.032*sin(j*1.8),.46*z+.54*w+.039*cos(j*1.2))
                           for j,((x,y,z),(u,v,w)) in enumerate(zip(a,b))])
        if tier==2 and chart==11:
            for row in rows:
                x,y,z=row[2]
                u,v,w=row[3]
                row.insert(3,((x+u)*.5,(y+v)*.5+.024,max(0,(z+w)*.5-.026)))
        for j in range(len(rows[0])-1):
            # The High split lands halfway across the same mineral seam.
            cuts = ([0,.167,.373,.487,.601,.816,1] if len(rows[0])==7 else
                    [0,.167,.373,.601,.816,1] if chart==11 else [0,.22,.51,.75,1])
            a,b=cuts[j:j+2]
            for k,(lower,upper) in enumerate(zip(rows,rows[1:])):
                def height(v,index):
                    if v is rows[0]:return 0.
                    if v is rows[-1]:return .87
                    return (.646 if chart==11 else 2.88)*v[index][2]
                poly([lower[j+1],lower[j],upper[j],upper[j+1]],chart,
                     [(b,height(lower,j+1)),(a,height(lower,j)),(a,height(upper,j)),(b,height(upper,j+1))])
            poly([rows[-1][j+1],rows[-1][j],peak],chart,[(b,.87),(a,.87),((a+b)/2,1)])
    ledge(shoulders,11,(.317,.439,1.428))
    ledge(spur,12,(-.026,.598,.258))
