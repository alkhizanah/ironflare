"""Single construction bay with a six-rung access ladder and one rear diagonal."""
group='Standards and shoes'
for s in (-1,1):
    x=s*1.9
    for t in (-1,1):
        y=t*.64
        block((x-.001,y,.015),(.202,.144,.03),'shoe','d',special={'t':'foot'})
        if level:
            rod((x,y,.028),(x,y,.084),.051,6,'thread','t')
        rod((x,y,.024),(x,y,3.10),.04,[6,8,10][level],'standard','t',phase=(s+t)*.21)
group='Guardrails and ledgers'
for s in (-1,1):
    for i,(z,r) in enumerate(((.235,.027),(1.906,.03),(2.57,.024),(3.022,.026))):
        n=[4,6,7][level]
        rod((-1.89,s*.64,z),(1.89,s*.64,z),r,n,'ledger'+str((i+s)%2),phase=.23*s)
        rod((s*1.90,-.638,z),(s*1.90,.638,z),r,n-(level==1),'short',phase=.33*s)
group='Split couplers'
for s in (-1,1):
    for t in (-1,1):
        x=1.9*s;y=.64*t
        for i,(z,width) in enumerate(((.235,.128),(1.93,.156),(2.57,.088),(3.022,.102))):
            r=.068 if i<2 else .059
            rod((x,y,z-width/2),(x,y,z+width/2),r,[5,6,7][level]-(i>1 and level<2),'split' if i<2 else 'clip','td',phase=s*.22)
            if i<2 or level==2:
                # Forged ear overlaps the split jaw. Bolt axis is parallel to the ledger.
                if level:
                    q=.066*s
                    block((x+q,y,z),(.033,.076,.059),'forging','l' if s>0 else 'r')
                rod((x+.048*s,y-.021*t,z),(x+.099*s,y-.021*t,z),.022,[4,5,5][level],'thread','t',phase=.4)
            
group='Four sawn planks'
for i in range(4):
    name='board'+str(i)
    block((-.001,(i-1.5)*.296,1.969),(3.914,.287,.068),'end',special={'t':name,'d':name,'b':'edge','f':'edge'})
group='Toe boards with turned cap'
for t in (-1,1):
    block((0,t*.612,2.055),(3.77,.035,.192),'end',special={'f':'toe','b':'toe','t':'fold','d':'edge'})
    block((0,t*.609,2.154),(3.77,.052,.016),'fold','dlr' if not level else 'd')
group='Single rear sway brace'
rod((-1.883,.64,.258),(1.877,.64,1.898),.029,[5,7,9][level],'brace')
group='Six rung ladder'
for x in (1.62,1.90):
    rod((x,-.679,.03),(x,-.679,1.936),.0175,[4,5,6][level],'short','d')
for i in range(6):
    z=.30*i+.30
    rod((1.62,-.679,z),(1.9,-.679,z),.0154,[4,5,6][level],'rung')
