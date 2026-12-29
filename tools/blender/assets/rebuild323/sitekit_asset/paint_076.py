# Match the six measured corners of the retroreflective decal, independent of resolution.
atlas('Sign | amber microprismatic film',(1536,1088),.52,.09)
start(1536,1088,[246,174,0])
prism=np.cos(2*np.pi*(x*221-y*94))+np.cos(2*np.pi*(y*191+x*34))
add(prism*2.26+fine*3.5+grit*1.33+patch*.76)
distance=np.abs(y-.5)/.459
left=.144+.437*distance
right=.406+.437*distance
blend(np.minimum.reduce([x-left,right-x,1-distance])*1240+.5,[33,32,31])
add(1.55*grit+2.5*fine+patch*.85)
blend((grit*.77+fine*.61+patch*.64+edges(.038)*1.25+band(x-.07,.16)*band(y,.068)*1.72-3.18)*1.42,[99,66,27])
add(51*band(y-x*1.32+.946,.0014)*band(x-.893,.051))
add(-56*edges(.005)-25*edges(.013))
for tx in (.025,.975):
    for ty in (.034,.966):
        dx=(x-tx)/.0088;dy=(y-ty)/.0126
        r=np.hypot(dx,dy)
        add(-81*band(np.hypot(dx-.12,dy+.22),1.2))
        blend((1-r)*8,[145,141,135])
        add((dy-dx)*96*band(r-.63,.37)+85*band(np.hypot(dx+.29,dy-.34),.36))
end('film',0,0)
atlas('Sign | graphite, zinc and road dust',(1024,1280),.63,.22)
start(1024,704,[122,119,116])
add(4.8*fine+4*grit+2*patch+4*noise(17,17)+noise(152,7)*1.3)
for i in range(42):
    u,v=rng.random(2);size=rng.uniform(.004,.013)
    r=np.hypot((x-u)*1.4,y-v)+grit*.001
    add(16*band(r-size,.0019)+8*band(r,.007))
for i in range(11):
    u,v=rng.random(2)
    add(27*band(y-v+(x-u)*rng.uniform(-.2,.2),.0011)*band(x-u,rng.uniform(.018,.084)))
add(-39*edges(.023)+125*edges(.012))
for t in (.119,.881):add(-27*band(x-t,.032)*np.clip((.539-y)*19,0,1))
end('rear',0,0)
for i,(k,c) in enumerate(dict(post=(79,78,77),rubber=(50,48,46),shoulder=(74,71,67),socket=(64,60,57),boot=(57,55,52),cap=(82,80,76),nut=(119,104,90),flange=(179,172,161),clamp=(198,191,180),hem=(158,152,144),shadow=(99,95,91),**{'return':(125,123,119)}).items()):
    start(256,192,c);surface(.41)
    add(3*grit+5*fine+2*patch)
    if k in ('post','rubber','boot'):
        dust=band(y,.12 if k=='post' else .25)
        blend((grit*.72+patch*.47+fine*.4+2*dust-1.89)*.98,[152,125,91])
        add(8*edges(.033))
        if k=='post':add((y-.5)*20)
    if k=='flange':bolt(.5,.5,.347,.566)
    if k in ('hem','return','clamp'):
        add(31*band(y-.74,.132)-44*band(y-.08,.112))
        blend((grit*.57+patch*.42+fine*.4-1.54),[112,74,40])
    if k=='socket':add(-31*band(x-.5,.202)*band(y-.59,.19))
    end(k,i%4*256,704+i//4*192)
