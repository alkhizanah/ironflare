"""Skid generator. Distances in the local front projection are positive outwards."""
for cy in (-.402,.396):
    box(-1.25,1.25,cy-.088,cy+.088,0,.133,'skid',keys={'l':'iron','r':'iron'},bev=.009 if tier else 0)
box(-1.224,1.224,-.496,.502,.131,.223,'iron',keys={'f':'skid','u':'skid'},bev=.012 if tier==2 else 0)
box(-1.204,1.204,-.48,.486,.218,.392,'sill',keys={'l':'lip','r':'lip','t':'roof'},bev=.013)
box(-1.168,1.168,-.425,.431,.388,1.468,'shell',keys={'l':'end','r':'end'},bev=.025)
box(-1.19,1.19,-.48,.486,1.447,1.53,'sill',keys={'t':'roof','l':'lip','r':'lip'},bev=.012)
# Roof service points have separate welded base rings and folded cap returns.
lathe(-.75,0,[(.122,1.525),(.122,1.54),(.104,1.542),(.104,1.753),(.132,1.771),(.132,1.844),(.104,1.864)],(8,9,15)[tier],'iron','hood')
lathe(.8,-.169,[(.095,1.528),(.095,1.559),(.081,1.574)],(8,9,14)[tier],'filler')
for x in (-.329,.329):
    box(x-.037,x+.037,-.043,.041,1.527,1.711,'iron',bev=.006 if tier==2 else 0)
box(-.297,.297,-.036,.035,1.655,1.708,'iron',bev=.006 if tier==2 else 0)

def vent(center,z0,width,height,n,depth,num):
    x1,x2=center-width/2,center+width/2
    z1,z2=z0-height/2,z0+height/2
    rail=.036
    panel(x1,x2,depth+.003,z1,z2,'mesh')
    for l,r in [(x1,x1+rail),(x2-rail,x2)]:
        box(l,r,depth,depth+.036,z1,z2,'iron','flrtb' if tier else 'flr')
    for b,t in [(z1,z1+rail),(z2-rail,z2)]:
        box(x1+rail,x2-rail,depth,depth+.036,b,t,'iron','ftb')
    delta=(height-2*rail)/n
    for i in range(n):
        h=z2-rail-i*delta-.008
        a,b=x1+rail+.005,x2-rail-.005
        tile='lip' if n==5 else 'slat'
        profile=[(depth+.014,h),(depth+num,h-.061),(depth+num,h-.076),(depth+num-.009,h-.076),(depth+.012,h-.014)]
        for j in range(2+tier):
            d,z=profile[j]
            e,w=profile[j+1]
            face([p(a,e,w),p(b,e,w),p(b,d,z),p(a,d,z)],tile if j<2 else 'iron')
        if tier:
            for x in (a,b):
                # End return of the pressed louver.
                face([p(x,d,z) for d,z in profile[:3]],'iron',[(0,1),(1,.25),(1,0)],reverse=x==a)
for side in (0,2):
    orient(side)
    depth=.431 if not side else .425
    sign=1 if not side else -1
    vent(-sign*.705,.91,.67,.777,5,depth,.082)
    for j,(a,b) in enumerate([(-.258,.407),(.445,1.066)]):
        l,r=sorted([sign*a,sign*b])
        box(l-.012,r+.012,depth,depth+.012,.423,1.375,'seal','flrtb')
        box(l,r,depth+.01,depth+.029,.434,1.365,'shell','flrtb',{'f':'door'+str(side+j)},bev=.006 if tier else 0)
        # Outer zinc knuckles, pressed latch base and a horizontal lever.
        for z in (.559,1.241):
            x=sign*(a+.023)
            box(x-.048,x+.048,depth+.011,depth+.046,z-.045,z+.045,'zinc','flrtb' if tier else 'ftb',{'f':'hinge'})
            if tier:box(x-.009,x+.009,depth+.043,depth+.055,z-.05,z+.05,'zinc','flrtb')
        x=sign*(b-.064)
        box(x-.039,x+.039,depth+.028,depth+.043,.851,.982,'zinc','flrtb',{'f':'lock'})
        l,r=sorted([x-sign*.098,x+sign*.041])
        box(l,r,depth+.04,depth+.068,.925,.975,'zinc','flrtb',bev=.007 if tier==2 else 0)
for side in (1,3):
    orient(side)
    vent(0,.914,.642,.654,4,1.168,.063)
orient(0)
box(.544,.954,.456,.477,1.004,1.303,'iron','flrtb',{'f':'panel'})
for x,col in zip((.63,.749,.868),('amber','green','ivory')):
    box(x-.041,x+.041,.476,.489,1.179,1.262,'seal','flrtb')
    box(x-.033,x+.033,.488,.501,1.188,1.254,col,'flrtb')
box(.588,.910,.476,.49,1.041,1.137,'seal','flrtb')
panel(.599,.899,.491,1.052,1.128,'screen')
