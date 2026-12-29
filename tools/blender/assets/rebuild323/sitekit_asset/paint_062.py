atlas('Tote | ivory polymer and pallet',(1536,1536),.72)
for i in range(3):
    start(768,768,[210,188,158])
    add(2.4*patch+2.4*fine+grit*2+noise(7,6)*3)
    streak=noise(400,18)*.64+noise(180,8)*.5+noise(66,10)*.57+fine*.34+grit*.2
    mud=(streak+.33*patch+.33*noise(10,7)-1.0)
    if i<2:
        add(-21*band(y,.14)-10*band(1-y,.1))
        for t in (.015,.327,.645,.973):add(-11*band(y-t,.036))
        for t in ([.133,.347,.653,.867] if i==0 else [.178,.395,.605,.822]):add(-11*band(x-t,.024))
        mud+=1.52*band(y,.125)+.79*band(1-y,.085)
    else:mud=noise(19,17)*.59+noise(60,40)*.24+patch*.6+fine*.42+grit*.32-.7
    blend(np.maximum(0,mud)*(.28+.27*fine+.21*grit),[133,96,60])
    blend((mud+fine*.53-1.52)*.86,[80,55,38])
    end(['tank0','tank1','lid'][i],i%2*768,i//2*768)
for i,(name,c) in enumerate(dict(rim=(64,61,59),feet=(66,64,62),floor=(28,25,23),shoulder=(209,184,153),well=(202,177,149),inside=(164,137,99)).items()):
    start(384,256,c)
    surface(.65);add(4*grit+5*fine)
    add((band(y,.029)+band(1-y,.031))*20)
    if i<3:
        add(-14*band(y-.11,.065))
        blend((patch*.58+grit*.75+fine*.53+edges()-.99)*.62,[165,140,106])
    else:blend((noise(111,7)*.6+patch*.62+grit*.3+fine*.39-1.04)*.65,[138,102,70])
    end(name,768+i%2*384,768+i//2*256)
atlas('Tote | weathered zinc and fittings',(1024,1024),.53,.24)
for i in (0,1):
    start(256 if i==0 else 768,496 if i==0 else 192,[125,119,112])
    add(19*fine+15*grit+patch*5)
    weld=sum(band((y if not i else x)-t,.01) for t in [0,.174,.34,.5,.66,.826,1] if i or t in (0,.34,.66,1))
    add(-32*weld)
    blend(.67*(patch*.52+grit*.55+.41*fine+.69*weld-1.39),[116,72,40])
    if i:add(21+35*band(y-.38,.14)-38*band(y-.87,.19)-14*band(y,.08))
    else:add(-8+28*band(np.cos(2*np.pi*(x-.18))-.8,.21))
    end(['tube','rail'][i],256*i,0)
for i,name in enumerate(['tag','strap','thread','lever','red','capdark']):
    start(768,128,[[216,150,17],[66,54,42],[47,45,45],[130,70,51],[114,65,46],[38,33,30]][i])
    surface(.65)
    add(4*fine+4*grit)
    if name in ('tag','strap'):
        blend((grit*.54+fine*.39+patch*.4+edges()*.9-1.05),[87,57,37])
        for tx in (.036,.964):
            for ty in ((.08,.92) if not i else (.5,)):bolt(tx,ty,.011 if not i else .014,2.4 if not i else 9)
    elif name in ('thread','red'):
        s=(x*(15 if i==2 else 14))%1
        add(46*band(s-.17,.09)-38*band(s-.31,.105)-16*band(y,.08))
        if i==2:add(36*band(y-.24,.034)-27*band(y-.17,.069))
    end(name,256,192+i*128)
for i,name in enumerate(['face','captop']):
    start(256,256,[105,65,47] if not i else [40,38,36])
    surface(.64)
    r=2*np.hypot(x-.5,y-.5);ang=np.arctan2(y-.5,x-.5)
    add(-42*band(r-.85,.052)+58*band(r-.795,.03)+18*band(r-.93,.032)+fine*4)
    if not i:add(41*band(np.sin(ang*4),.17)*band(r-.93,.09))
    else:add(-14*band(r-.62,.02)+13*band(r-.6,.015))
    end(name,0 if not i else 0,768 if not i else 500)
