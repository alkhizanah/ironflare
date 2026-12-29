exec((Path(__file__).parent/'timber.py').read_text())
atlas('Stack | seasoned boards and worn ends',(1536,1024),.78)
for i,c in enumerate([(157,109,63),(159,115,72),(166,115,67),(154,108,66),(159,112,68),(157,105,59),(140,94,50)]):
    timber(1536,128,c,4,.024)
    add(-23*band(1-y,.03)+24*band(y-.042,.014))
    end(('timber'+str(i)) if i<5 else 'long'+str(i-5),0,i*128)
for i in range(2):
    start(768,128,[149,104,66])
    r=np.hypot(x-.13-i*.57,(y-.16)*.31)
    add((np.sin(r*223+noise(37,8)*1.1)+np.sin(r*441)) *6+grit*6+fine*13+7*patch)
    for k in (.225,.47,.639):
        add(-51*band(x-k+.006*noise(8,9),.002)*band(y,.57))
    for t in (x,1-x):
        blend((t<.124).astype('f'),[140,135,127])
        add((11*grit+9*fine+7*patch)*(t<.124)+33*band(t-.115,.006)-30*band(t-.13,.006))
    for t in (.064,.936):
        for z in (.207,.807):bolt(t,z,.014,3.32)
    add(-33*edges(.024))
    end('cut'+str(i),i*768,896)
atlas('Stack | rolled steel and charcoal strapping',(1024,1536),.47,.32)
for i,c in enumerate([(143,140,135),(151,147,141),(139,136,134),(146,144,141),(148,145,141)]):
    start(160,1536,c)
    add(13*fine+8*grit+5*patch+4*noise(96,36))
    for t in (y,1-y):
        add(26*band(t-.006,.004)-31*band(t,.024)-17*band(t-.119,.021))
    blend((noise(23,230)*.75+grit*.41+patch*.26+.23*fine+1.09*(band(y,.017)+band(1-y,.017))-1.7),[121,72,34])
    end('pole'+str(i),160*i,0)
for i,(k,c) in enumerate(dict(stand=[58,54,50],channel=[65,60,57],chafe=[93,86,78],strap=[55,54,52],clasp=[86,78,67]).items()):
    zinc(224,304,c)
    add(31*edges(.033))
    if k=='clasp':
        for t in (.163,.837):bolt(t,.48,.092,.96)
        add(-38*band(y-.7,.064))
    if k=='strap':add(26*band(x-.06,.04)+25*band(x-.946,.028))
    end(k,800,i*304)
atlas('Stack | cut rims',(256,256),.47,.46)
start(256,256,[166,157,143])
r=2*np.hypot(x-.5,y-.5)
add(6*patch+11*fine+12*grit-85*band(r-.838,.036)+58*band(r-.917,.024))
blend((grit*.45+patch*.36+fine*.17-.75)*1.34,[131,82,47])
end('rim',0,0)
images[-1].putalpha(Image.fromarray((255*np.clip(np.minimum(.949-r,r-.801)*175+.5,0,1)).astype('uint8')))
