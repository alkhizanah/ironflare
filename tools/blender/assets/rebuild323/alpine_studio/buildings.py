"""Folded seam Alpine roof, mitred timbers, storm door and recessed glazing."""
front,back=-3.12,4.98
ridge=6.40
run=2.526
span=back-front
def peg(x,y,z,r=.027):
    # Square blacksmith's pin with a small diamond-shaped head.
    sign=copysign(1,y)
    ring=[(x+r*cos(i*pi/2),y,z+r*sin(i*pi/2)) for i in range(4)]
    for i in range(4):
        face([ring[i-1],ring[i],(x,y+sign*.014,z)][::-int(sign)],'iron')
def framing():
    # Structural plinth and the entry porch, including the original right side return.
    box((0,.9,-.325),(4.64,8.10,1.35),'block',X,skip=(-1,))
    box((0,-4.05,-.325),(4.935,1.90,1.35),'block',X,skip=(-1,2))
    # Snow catches at the foot of the rear wall, masking the transition to stone.
    rear=[(-2.395,5.43256,-.006),(-1.91,5.287,-.006),(-.68,5.336,-.006),(.37,5.168,-.006),(1.36,5.303,-.006),(2.405,5.25,-.006)]
    for j in range(1,len(rear)):
        a,b=rear[j-1],rear[j]
        l=(a[0]*.91,4.587,.51+.08*sin(j*1.3))
        r=(b[0]*.91,4.587,.51+.08*sin((j+1)*1.3))
        ll=(a[0]*.967,4.96,.431+.066*cos(j*1.49))
        rr=(b[0]*.967,4.96,.431+.066*cos((j+1)*1.49))
        face([a,ll,rr,b],'snow',soft=True)
        face([ll,l,r,rr],'snow',soft=True)
        if j in (1,len(rear)-1):
            p,q,v,sign=(a,ll,l,-1) if j==1 else (b,rr,r,1)
            # End the drift in the ground beneath the rake, including its outer return.
            foot=(p[0],v[1],-.008)
            face([p,q,v,foot][::sign],'snow',soft=True)
    box((2.69,-4.84,-.305),(.58,1.28,1.39),'block',X,skip=(-1,))
    box((2.69,-4.84,.397),(.575,1.28,.11),'deck',Y,skip=(-1,))
    box((0,-3.79,.397),(4.69,2.44,.11),'deck',Y,skip=(-1,))
    box((0,-5.033,.369),(4.965,.076,.117),'cedar',X,skip=(2,))
    if tier:
        for i in range(20):
            x=-2.345+(i+.5)*.2345
            top=.467+.004*sin(3.2*i)
            w=.1125
            face([(x-w,-5.071,top),(x+w,-5.071,top),(x+w,-2.56,top),(x-w,-2.56,top)],'larch' if i%4==1 else 'cedar',Y)
            face([(x-w,-5.071,.421),(x+w,-5.071,.421),(x+w,-5.071,top),(x-w,-5.071,top)],'oak',Y)
            if tier==2:
                for s in [-1,1]:
                    face([(x+s*w,-5.071,.451),(x+s*w,-2.56,.451),(x+s*w,-2.56,top),(x+s*w,-5.071,top)][::s],'oak',Y)
    for x,y,w,d,h in [(-1.92,-4.56,.57,.415,.155),(1.82,-4.41,.54,.3,.13),(2.69,-4.762,.265,.555,.112)]:
        drift((x,y,.449),w,d,h,7+tier)
    # Facades are set back beneath the barge boards.
    face([(-2.375,-2.56,.334),(2.375,-2.56,.334),(0,-2.56,6.28)],'glass',uv=[(.001,0),(.999,0),(.5,1)])
    face([(2.375,4.62,.335),(-2.375,4.62,.335),(0,4.62,6.28)],'clad',Z)
    for x in (-1.43,-.698,.698,1.43,0):
        z0=.443 if x else 3.044
        z1=6.10-abs(x)*2.49
        box((x,-2.646,(z0+z1)/2),(.133 if x else .11,.19,z1-z0),'cedar',Z,skip=(2,-1,-2))
    for z,w in [(.492,4.43),(3.035,2.62),(4.244,1.62)]:
        box((0,-2.68,z),(w,.18,.155 if z<4 else .114),'cedar',X,skip=(2,1,3))
    box((0,-2.664,1.708),(1.28,.118,2.486),'oak',Z,skip=(2,))
    box((0,-2.746,1.708),(1.098,.062,2.41),'clad',Z,skip=(2,))
    for s in (-1,1):
        box((s*.618,-2.759,1.711),(.132,.143,2.50),'larch',Z,skip=(2,-1,-2))
        box((0,-2.81,1.715+s*.644),(1.048,.073,.117),'iron',X,skip=(2,))
        if tier:
            for x in (-.435,.435):
                peg(x,-2.848,1.715+s*.644,.026)
            box((s*.545,-2.793,1.699),(.036,.055,2.439),'oak',Z,skip=(2,-1,-2))
    box((0,-2.782,2.925),(1.51,.16,.126),'larch',X,skip=(2,))
    box((.397,-2.82,1.638),(.083,.105,.288),'metal',Z,skip=(2,))
    if tier:
        box((.337,-2.908,1.69),(.19,.079,.052),'iron',skip=(2,))
        box((0,-2.837,.476),(1.17,.26,.075),'larch',skip=(2,-1))
    if tier:
        # Small trim lips over the transom and the door catch the light.
        for z,w in [(3.11,2.51),(4.30,1.53)]:
            box((0,-2.762,z),(w,.085,.043),'larch',X,skip=(2,-1))
        for s in (-1,1):
            for z in (1.071,2.36):
                box((s*.494,-2.849,z),(.052,.035,.129),'metal',Z,skip=(2,))
        for x in (-1.124,1.124):
            peg(x,-2.772,3.026,.03)
    if tier==2:
        for x in (-1.43,-.698,.698,1.43):
            for z in (.72,1.96):
                peg(x,-2.742,z,.022)
        for x in (-.421,-.215,0,.219,.422):
            box((x,-2.78,1.70),(.013,.015,2.372),'oak',Z,skip=(2,-1,-2))
    # Rear sash and linen reveal.
    box((0,4.658,2.65),(1.37,.113,1.39),'oak',Z,skip=(0,))
    face([(.564,4.719,2.111),(-.564,4.719,2.111),(-.564,4.719,3.19),(.564,4.719,3.19)],'sash',uv=[(0,0),(1,0),(1,1),(0,1)])
    for sign in (-1,1):
        box((sign*.626,4.739,2.65),(.119,.16,1.137),'cedar',Z,skip=(0,-1,-2))
        box((0,4.775,2.65+sign*.626),(1.492,.299,.135),'larch',X,skip=(0,))
    box((0,4.766,2.65),(.052,.067,1.142),'larch',Z,skip=(0,-1,-2))
    box((0,4.768,2.65),(1.142,.069,.052),'larch',X,skip=(0,1,3))
    drift((.02,4.865,2.084),.639,.115,.074,8+tier)
    if tier==2:
        for s in (-1,1):
            box((s*.572,4.787,2.65),(.029,.041,1.079),'larch',Z,skip=(0,-1,-2))
            for z in (2.024,3.276):
                peg(s*.619,4.925,z,.022)
    # A single profile per rake, with the mitre planes meeting at x=0.
    for s in (-1,1):
        for y,o in ((front,-1),(back,1)):
            a=V((s*2.47,y,.06));b=V((0,y,6.37))
            axis=(b-a).normalized()
            xz=[(s*2.279,.004),(s*2.61,.004),(0,6.64),(0,5.831)]
            beam(xz,y,.252,'larch',axis)
            beam([(s*2.204,.113),(s*2.301,.113),(0,5.91),(0,5.676)],y+.026*o,.16,'oak',axis)
            if tier:
                bar((s*2.571,y+.112*o,.12),(0,y+.112*o,6.615),.042,.044,'cedar',skip=(-1,-2))
                for t in (.13,.77):
                    p=a.lerp(b,t)
                    peg(p.x,y+o*.127,p.z,.031)
            if tier==2:
                bar((s*2.35,y+.133*o,.134),(0,y+.133*o,6.109),.039,.038,'cedar',skip=(-1,-2))
                for t in (.47,.88):
                    p=a.lerp(b,t)
                    peg(p.x,y+o*.127,p.z,.022)

def metal_roof():
    for s in (-1,1):
        a=V((0,front,ridge+.063));b=V((s*run,front,.021))
        slope=b-a
        normal=V((-s*slope.z,0,abs(slope.x))).normalized()
        def q(t,f,d):return a+slope*t+Y*(f*span)+normal*d
        def sheet(f,g,h,k):
            face([q(0,f,h),q(1,f,h),q(1,g,k),q(0,g,k)][::s],'roof',
                 uv=[(0,f),(1,f),(1,g),(0,g)][::s])
        # Close the roof at each end and fold the drip edge below the metal skin.
        sheet(0,1,.012,.012)
        face([V((0,front,5.942)),q(1,0,-.19),q(1,1,-.19),V((0,back,5.942))][::-s],'oak',slope.normalized())
        for j in (0,1):
            face([q(0,j,.012),q(1,j,.012),q(1,j,-.19),V((0,front+j*span,5.942))][::s*(1-2*j)],'oak',slope.normalized())
        box((s*2.482,.93,.021),(.204,8.175,.133),'metal',Y,skip=(-2,))
        for j in range(1,9):
            f=j/9
            sheet(f-.004,f,.011,.061)
            if tier:sheet(f,f+.0027,.061,.061)
            sheet(f+(.0027 if tier else 0),f+.0055,.061,.011)
        # Asymmetric feathered snow catches only at the ridge and along the eave.
        for e,count in [(0,14+3*tier),(1,11+2*tier)]:
            rows=[]
            for j in range(count+1):
                f=j/count
                if e:
                    t=1-rand(.004,.019)-.015*sin(j*1.8)**2
                    shoulder=q(.993,f,rand(.085,.15))
                    shoulder.x=s*(2.70265 if j==3 else rand(2.583,2.688))
                    rows.append([q(t,f,.009),shoulder,V((shoulder.x,shoulder.y,-.008))])
                else:
                    t=rand(.022,.042)+.009*cos(j*2.3)**2
                    f=f*1.034-.017
                    rows.append([V((0,front+span*f,6.745+.022*sin(8*f)+.018*sin(53*f))),q(t*.56,f,rand(.113,.176)),q(t,f,.006)])
                if j:
                    for l in range(2):
                        face([rows[j-1][l],rows[j-1][l+1],rows[j][l+1],rows[j][l]][::s],'snow',soft=True)
            for j in (0,-1):
                end=rows[j]
                if e==0:
                    center=V((0,end[0].y,6.47))
                    face((end+[center])[::s if j==0 else -s],'snow')
                else:face(end[::s if j==0 else -s],'snow')
        # Thin tapered accumulations follow the rake at the two exposed ends.
        for f in (0,1):
            m=1 if f==0 else -1
            prev=None
            for j in range(4+2*tier):
                t=j/(3+2*tier)
                w=rand(.063,.123)
                row=[q(t,f-m*.017,.051),q(t,f-m*.014,.037+w),q(t,f+m*w*.188,.009)]
                if prev:
                    for l in (0,1):
                        face([prev[l],row[l],row[l+1],prev[l+1]][::s*m],'snow',soft=True)
                prev=row
        if tier==2:
            for j in (1,2,4,5,7,8):
                for t in (rand(.04,.145),rand(.78,.89)):
                    f=j/9
                    ring=[q(t,f+.002,.063),q(t+.041,f+.012,.013),q(t+.081,f+.006,.013),q(t+.118,f+.002,.047)]
                    face(ring[::-s],'snow')

def flue():
    # Original game location. Folded flashing enters the roof along the slope.
    x,y=.82,3.05
    k=[8,9,12][tier]
    def ring(r,z):
        return [(x+r*cos(t*tau/k),y+r*sin(t*tau/k),z) for t in range(k)]
    pipe((x,y,3.69),(x,y,7.58),.133,'iron',k,closed=False,soft=True)
    for r,z,r2,z2 in [(.16,7.363,.16,7.421),(.212,7.576,.074,7.70)]:
        skin(ring(r,z),ring(r2,z2),'metal',soft=True)
    face(ring(.074,7.70),'metal');face(ring(.212,7.576)[::-1],'iron')
    bar((.635,y,4.857),(1.04,y,3.829),.52,.103,'metal')
    if tier:
        for z,r in ((4.877,.173),(6.057,.144),(7.355,.161)):
            skin(ring(r,z),ring(r,z+.05),'metal',soft=True)
        if tier==2:
            skin(ring(.214,7.546),ring(.214,7.58),'iron',soft=True)
            for i in range(4):
                a=i*pi/2
                box((x+.138*cos(a),y+.138*sin(a),7.49),(.025,.025,.174),'metal',skip=(-1,-2))

def aframe():
    framing()
    metal_roof()
    flue()
recipes[1]=aframe
