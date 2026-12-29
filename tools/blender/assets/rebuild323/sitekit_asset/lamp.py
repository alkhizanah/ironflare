"""Nine-metre site tower, all six lamps independently mounted on a fixed tilt frame."""
group='Skid and four levelling outriggers'
block((0,0,.192),(1.94,1.44,.166),'skid')
for s in (-1,1):
    x=.816*s
    block((x,0,.163),(.13,3.33,.098),'rail')
    for k in (-1,1):
        y=1.62*k
        n=[8,10,12][level]
        foot=[(0,.1201,None),(.038,.1201,'skid')]
        if level:foot.append((.051,.098,'rail'))
        lathe((x,y,0),Z,foot,n if n!=10 else 8,'rail')
        rod((x,y,.038),(x,y,.295),.038,[5,6,8][level],'screw','t')
        if level:
            block((x,y,.192),(.151,.142,.089),'zinc','lr')
            rod((x-.069,y,.285),(x+.069,y,.285),.016,5,'rail','td')
group='Generator enclosure'
block((0,0,.79),(1.80,1.29,1.04),'case','dt')
block((0,0,1.333),(1.86,1.354,.099),'lip',special={'t':'lid'})
block((0,0,1.273),(1.814,1.303,.027),'gasket','td')
block((0,0,1.403),(.49,.45,.052),'rail','d',special={'t':'plate'})
for front in (1,-1):
    block((.394,-.657*front,.787),(.77,.035,.929),'gasket','b' if front>0 else 'f',special={'f' if front>0 else 'b':'door' if front>0 else 'rear'})
    block((.679,-.687*front,.788),(.097,.032,.155),'rail','b' if front>0 else 'f',special={'f' if front>0 else 'b':'lock'})
    for z in (.554,1.086):
        rod((.768,-.673*front,z-.067),(.768,-.673*front,z+.067),.031,6,'hinge','td')
for u,v,d,x in ((X,-Y,.644,-.414),(-X,Y,.644,.414),(Y,X,.9,0)):
    center=u*x+v*d+Z*.800
    block(center+v*.023,(.633,.06,.67),'rail','b',(u,-v,Z),{'f':'vent'})
    for i in range(7):
        o=center+v*.054+Z*(-.231+i*.078)
        a=o-u*.264;b=o+u*.264
        offset=v*.044-Z*.032
        face([a+offset,b+offset,b+Z*.016,a+Z*.016],'louver')
        face([a+offset-Z*.012,b+offset-Z*.012,b+offset,a+offset],'rail')
    if level or v==X:
        for s in (-1,1):
            block(center+v*.069+u*.296*s,(.051,.045,.661),'rail','b',(u,-v,Z))
group='Telescoping mast'
for i,(z,t,w) in enumerate(((1.413,3.8,.328),(3.8,6,.282),(6,7.965,.235))):
    if level:
        cabinet((0,0,0),X,Y,[(z,w,w,.023,None),(t,w,w,.023,'mast')],None)
    else:block((0,0,(z+t)*.5),(w,w,t-z),'mast','dt')
for z,w in ((3.80,.42),(6,.374)):
    block((0,0,z),(w,w,.164),'collar',special={'t':'rail','d':'skid'})
    rod((w*.49,0,z),(w*.5+.095,0,z),.029,6,'rail','t')
    cable([(w*.5+.07,0,z),(w*.5+.112,0,z-.133),(w*.5+.074,0,z-.18),(w*.5+.043,0,z-.129),(w*.5+.07,0,z)],.008,'wire')
    for s in (-1,1):
        rod((s*w*.284,-w*.49,z),(s*w*.284,-w*.5-.033,z),.036,6,'bolt','t')
for a,b,x in ((1.374,3.75,.191),(3.83,5.96,.166),(6.04,7.81,.139)):
    rod((x,0,a),(x,0,b),.018,4,'wire')
    if level:
        for t in (.19,.74):
            block((x-.016,0,a+(b-a)*t),(.08,.054,.025),'rail','l')
group='Swivel and triangular carrier'
for s in (-1,1):
    pts=[(.079*s,-.044,7.59),(.855*s,-.044,7.934),(.079*s,-.044,7.934)]
    other=[(x,.054,z) for x,y,z in pts]
    face(pts,'gusset',normal=-Y)
    face(other,'gusset',normal=Y)
    face([pts[0],pts[1],other[1],other[0]],'skid',normal=-Z)
block((0,0,7.94),(1.746,.15,.084),'rail')
block((0,.107,8.325),(.152,.085,.944),'zinc')
block((0,-.09,7.893),(.304,.13,.135),'collar')
for s in (-1,1):
    block((s*.12,.073,7.977),(.041,.168,.294),'skid')
    rod((s*.114,.09,7.99),(s*.18,.09,7.99),.052,6,'bolt','t')
group='Six recessed reflector assemblies'
u=X; v=Z*cos(.067)-Y*sin(.067); normal=u.cross(v)
for row in (0,1):
    z=8.997-.235*cos(.067)+.075*sin(.067)-row*.507
    block((0,.030,z),(1.798,.102,.098),'skid')
    for col in (-1,0,1):
        x=col*.674
        center=V((x,-.101,z))
        rings=[(-.1,.621,.435,.024,None),(.075,.652,.47,.023,'head'),(.103,.623,.443,.021,'rim'),(.103,.508,.356,.01,'bezel'),(.077,.49,.339,.007,'shadow'),(.016,.349,.205,.005,'silver')]
        if not level:
            rings=[(s,w,h,0,t) for s,w,h,r,t in rings]
        cabinet(center,u,v,rings,'glass','fins')
        block((x,.034,z-.033),(.138,.133,.181),'connector','f')
        if level==2:
            for s in (-1,1):
                rod((x+s*.31,-.074,z),(x+s*.326,-.074,z),.028,6,'bolt','t')
        if level==2:
            for side in (-1,1):
                for dx in (.108,.154,.203,.252):
                    block((x+side*dx,.022,z),(.019,.067,.362),'head','f')
        cable([(x,.086,z-.079),(x,.108,z-.225),(x*.84,.112,z-.292),(x*.45,.111,z-.273),(.015*col,.106,z-.195)] if col else
              [(0,.1,z-.065),(.118,.138,z-.221),(.072,.117,z-.291),(0,.109,z-.245)],.014,'wire')
