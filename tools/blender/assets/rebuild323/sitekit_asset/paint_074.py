exec((Path(__file__).parent/'timber.py').read_text())
atlas('Scaffold | worn timber and toe strip',(1536,1024),.78)
for i,c in enumerate(([152,99,48],[139,93,50],[143,97,57],[156,103,51],[128,91,53],[112,76,44])):
    timber(1536,160,c,3,.018 if i<4 else 0)
    if i==4:
        add(-22*band(y-.28,.022)+9*band(y-.255,.027))
        for t in (.018,.982):bolt(t,.59,.0037,20)
    end('board'+str(i) if i<4 else ['toe','edge'][i-4],0,i*160)
start(1536,64,[160,107,39]);surface(.98)
add(4*grit+3*fine-25*band(y,.25)+21*band(y-.9,.093));end('fold',0,960)
atlas('Scaffold | painted tubes and swivel clips',(1280,1280),.55,.22)
for i,key in enumerate(('standard','ledger0','ledger1','short','brace')):
    if i==4:zinc(192,1280,[128,122,113],True)
    else:
        start(192,1280,[(223,170,0),(220,168,0),(226,174,0),(226,172,0)][i])
        add(3*fine+2*patch+3*grit)
        chip=(noise(43,289)*.8+noise(29,116)*.63+grit*.38+fine*.4)
        blend((chip-1.29)*1.38,[131,83,32])
        blend((chip-1.63)*2.1,[113,106,96])
        blend((chip-2.24)*4,[156,148,137])
        if not i:
            for q in (.068,.62,.83,.972):add(-24*band(y-q,.024))
            blend(band(y,.034)*(.78+grit*.15),[97,57,22])
        else:add(-36*(band(y,.023)+band(1-y,.019)))
    end(key,192*i,0)
for i,key in enumerate(('split','clip','forging','thread','shoe','foot','end','rung')):
    zinc(320,160,[(139,139,132),(139,136,130),(105,99,88),(96,80,62),(77,61,47),(106,87,67),(118,95,70),(213,163,1)][i])
    if i<2:
        add(32*band(y-.81,.054)-22*band(y-.14,.04)-23*band(y,.16))
        if not i:add(-63*band(y-.46,.044)+25*band(y-.51,.035))
        for xx in (.235,.759):
            add(-44*band(x-xx,.017))
            bolt(xx-.046,.6,.051,2.84)
            bolt(xx+.046,.6,.051,2.84)
    if i==3:add(23*np.sin(y*39))
    if i==5:
        for xx in (.125,.875):
            for yy in (.173,.827):bolt(xx,yy,.069,1.4)
    if i==6:
        blend(np.maximum(0,.55-abs(x-.5))*1.45,[146,99,50])
        for t in (.124,.876):bolt(t,.5,.046,3.65)
    end(key,960,160*i)
