atlas('Signal | construction enamel and steel',(1024,1024),.62,.08)
for i,key in enumerate(('access','back','end','lid')):
    yellow(512,256,(216,143,0),1 if i<3 else .05)
    blend((grit*.71+patch*.43+fine*.38+1.6*edges(.034)-1.74)*1.36,[100,79,63])
    add(-32*band(1-y,.013))
    if not i:
        seam=np.maximum(abs(x-.5)-.459,abs(y-.5)-.426)
        add(-87*band(seam,.005)+32*band(seam+.009,.008))
        for s in (.064,.936):
            for t in (.131,.877):bolt(s,t,.012,2.23)
    if i==3:
        add(-44*band(np.hypot((x-.5)*1.62,y-.5),.258))
    end(key,(i%2)*512,i//2*256)
for i,key in enumerate(('hem','edge','lip','grille')):
    if i<3:yellow(512,96,[181,110,0] if not i else [219,149,0],.54)
    else:
        zinc(512,96,[94,84,70]);add(41*band(y-.83,.069)-28*band(y-.09,.067))
        for t in (.032,.968):bolt(t,.5,.012,5.2)
    end(key,i%2*512,512+i//2*96)
for i,k in enumerate(('leg','skid','flange','bolt')):
    zinc(256,160,[(61,54,48),(44,38,34),(85,78,69),(151,133,116)][i])
    if i==2:
        for q in (.126,.373,.626,.874):bolt(q,.48,.042,2.32)
    else:add(17*edges(.033))
    end(k,i*256,704)
zinc(1024,160,[146,146,144],True)
add(6*fine+9*grit+7*noise(123,160))
add(-23*band(y,.067)-28*band(1-y,.074));end('tube',0,864)
atlas('Signal | rubber, hubs and cast housings',(1024,1024),.66,.115)
for i,k in enumerate(('wheel','hub')):
    start(384,384,[46,44,42])
    dx,dy=x-.5,y-.5
    r=2*np.hypot(dx,dy)*(1 if not i else .624)
    phi=np.arctan2(dy,dx)
    add(5*fine+4*grit+3*patch+13*band(r-.92,.047))
    add(-15*band(r-.751,.021)+13*band(r-.716,.03))
    add(11*band(np.sin(phi*23),.123)*band(r-.945,.059))
    w=np.clip((.651-r)*74,0,1)
    blend(w,[127,116,103])
    add(w*(patch*6+grit*9+fine*10+dy*41))
    for rad,t,v in [(.62,.02,73),(.57,.018,-75),(.535,.016,35),(.48,.018,-28),(.281,.025,-60),(.242,.019,73),(.163,.102,25)]:
        add(v*band(r-rad,t))
    for q in range(4):
        t=q*np.pi/2;r0=.195 if not i else .309
        bolt(.5+np.cos(t)*r0,.5+np.sin(t)*r0,.034 if not i else .055)
    end(k,i*384,0)
for i,k in enumerate(('tire','rubber','hubring','sidewall')):
    start(256,96,[(45,42,39),(36,33,31),(117,109,99),(49,48,45)][i])
    surface(.25);add(7*grit)
    end(k,768,i*96)
start(1024,128,[49,47,44]);surface(.48)
u=(x*29+.5*np.abs(y-.5)+.8*(y>.5))%1
groove=band(u-.5,.059)+band(y-.5,.029)+band(y-.194,.027)+band(y-.806,.027)
add(-34*groove+8*np.roll(groove,3,axis=1)+6*grit+6*fine);end('tread',0,384)
for i,key in enumerate(('fascia','backplate','side')):
    start(256,512,[53,51,50] if not i else [62,60,59]);surface(.43)
    add(20*edges(.028)-32*edges(.015))
    for t in (.076,.924):
        for q in (.054,.354,.648,.946):
            if i==2:bolt(q,t,.012,3.46)
            else:bolt(t,q,.031,.412)
    if not i:
        for q in (.19,.5,.81):
            add(-24*band(np.hypot((x-.5)*.4,y-q),.15))
    end(key,i*256,512)
for i,k in enumerate(('rim','visor','lipsteel','gasket')):
    start(256,128,[(56,55,54),(48,46,45),(90,81,72),(31,28,25)][i])
    surface(.54);add(18*band(y-.975,.018))
    if not i:add(23*edges(.022))
    end(k,768,512+i*128)
atlas('Signal | prismatic lenses',(768,256),.39,.087)
for i,(k,c) in enumerate((('red',[204,22,26]),('amber',[249,133,0]),('green',[0,136,66]))):
    start(256,256,c)
    dx,dy=(x-.5)*2,(y-.5)*2
    r=np.hypot(dx,dy)
    t=(dy*10)%1;s=(dx*9+np.floor(dy*10)*.5)%1
    d=np.hypot(t-.5,s-.5)
    a[:]*=(1.05-.35*r**2-.22*dy+.075*np.sin(dx*40)+.082*np.cos(dy*35))[:,:,None]
    add(29*band(d-.34,.075)-32*band(d-.45,.05)+27*band(d,.17)+3*fine)
    blend(.36*band(np.hypot(dx+.11,dy-.15)-.41,.076)*np.clip((dy-.08)*4,0,1),[217,229,246])
    blend(.12*band(np.hypot(dx+.13,dy-.31),.29),[233,241,253])
    blend(.74*band(np.hypot(dx+.41,dy-.31),.061),[245,252,255])
    add(-74*band(r-.976,.044)-24*band(r-.89,.1))
    end(k,256*i,0)
