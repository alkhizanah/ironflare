atlas('Tower | safety yellow and steel',(1024,1152),.61,.09)
for i,k in enumerate(('case','door','rear','lid')):
    yellow(512,384,(213,143,0),1 if i<3 else .05)
    if not i:
        for t in (.056,.944):add(-71*band(x-t,.003)+19*band(x-t-.005,.003))
    if i in (1,2):
        add(-114*edges(.011))
        if i==2:
            for t in (.225,.78):
                m=np.maximum(abs(x-.041)-.027,abs(y-t)-.06)
                blend((.005-m)*490,[101,88,75])
                add(38*band(x-.041,.012)*band(y-t,.065))
    if i==3:
        add(-30*band(x-.5,.226)*band(y-.5,.247))
    end(k,i%2*512,i//2*384)
yellow(768,128,(222,151,0),.52)
add(-41*band(y-.81,.024)+40*band(y-.88,.042))
end('lip',0,768)
zinc(256,384,[142,137,128]);end('gusset',768,768)
for i,k in enumerate(('rail','skid','collar','screw','plate','lock')):
    zinc(256,128,[(112,103,91),(77,70,63),(126,123,118),(111,100,88),(114,103,90),(68,66,62)][i])
    if k=='collar':
        for xx in (.216,.784):bolt(xx,.5,.094,2.05)
    if k=='screw':add(37*np.sin(y*np.pi*24))
    if k=='plate':
        for xx in (.095,.905):
            for yy in (.1,.9):bolt(xx,yy,.061)
    if k=='lock':
        blend((np.maximum(abs(x-.54)-.136,abs(y-.54)-.28)<0),[151,135,106])
    end(k,i%3*256,896+i//3*128)
atlas('Tower | galvanized column and fittings',(1024,1024),.49,.23)
zinc(256,1024,[117,116,114]);add(3*noise(53,5));end('mast',0,0)
for i,(k,c) in enumerate(dict(vent=(45,41,37),louver=(104,96,86),fins=(24,23,21),rim=(53,49,45),bezel=(37,35,33),head=(34,33,33),connector=(74,70,66),bolt=(164,153,135),shadow=(27,26,24),wire=(24,22,21),gasket=(49,36,28),hinge=(123,110,91),zinc=(127,122,114),silver=(191,185,177),glass=(151,150,143)).items()):
    start(256,204,c);surface(.51)
    if k=='fins':
        t=x*12%1
        add(54*band(t-.4,.093)-20*band(t-.58,.18))
        add(31*edges(.064))
    if k=='louver':add(-47*y+18*band(y-.05,.038))
    if k=='bezel':
        for t in (.042,.958):bolt(t,.45,.023,.26)
    if k=='vent':
        m=np.maximum(abs(x-.5)-.429,abs(y-.5)-.442)
        blend(m*540,[107,97,84]);add(46*band(m-.046,.012))
    if k=='connector':
        for t in (.125,.875):bolt(t,.78,.058)
    if k in ('silver','glass'):
        t=x if k=='silver' else y
        add(31*np.sin(t*112)+14*np.cos(53*t)+13*np.cos(41*x+12*y)+23*band(x-.56,.125))
        if k=='glass':
            add(-69*band(y-.5,.105)-36*band(x-.5,.16))
            add(62*band(x-.5,.092)*band(y-.5,.221)+39*band(y-.43,.036))
            add(79*band(np.abs(x-.5)-np.abs(y-.5),.028))
        else:add(-63*band(y-.83,.19)+43*band(y-.09,.048))
    end(k,256+(i%3)*256,(i//3)*204)
