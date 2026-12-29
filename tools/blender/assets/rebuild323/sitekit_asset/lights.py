"""Portable temporary signal with four wheels and integral post socket."""
group='Battery pod'
cabinet((0,0,0),X,Y,[
    (.175,1.01,.603,.034,None),(.218,1.074,.68,.034,'hem'),
    (.628,1.074,.68,.034,['access','edge','end','edge','back','edge','end','edge']),
    (.679,1.003,.606,.029,'edge')],'lid','rubber')
if not level:block((0,0,.696),(.945,.546,.044),'lip','d',special={'t':'lid'})
else:cabinet((0,0,0),X,Y,[(.676,.945,.546,.022,None),(.718,.945,.546,.022,'lip')],'lid')
for z in (.363,.457,.551):
    block((-.058,-.355,z),(.407,.04,.038),'grille','b',special={'d':'rubber'})
group='Jacks'
for s in (-1,1):
    block((s*.573,0,.155),(.08,.108,.305),'leg','d')
    block((s*.573,0,.012),(.094,.126,.024),'skid','d')
group='Four wheels and hubs'
for s in (-1,1):
    x=s*.34
    for j in (-1,1):
        wheel=[(.341,.17,None),(.481,.17,'tread'),(.501,.157,'tire')]
        if not level:wheel=[(.341,.17,None),(.501,.17,'tread')]
        if level==2:wheel=[(.341,.153,None),(.361,.17,'tire'),(.474,.17,'tread'),(.501,.151,'tire')]
        lathe((x,0,.17),j*Y,wheel,[12,14,16][level],'wheel','rubber',phase=pi*.5)
    rod((x,-.35,.17),(x,.35,.17),.047,4,'skid')
group='Socket and pole'
lathe((0,0,0),Z,[(.716,.136,None),(.74,.136,'leg'),(.74,.087,'flange'),(.838,.087,'leg')],[10,10,14][level],'skid')
if level==2:
    for x in (-.078,.078):
        for y in (-.078,.078):
            rod((x,y,.738),(x,y,.762),.015,6,'bolt','t')
rod((0,0,.834),(0,0,1.518),.055,[8,12,16][level],'tube')
group='Bolted signal case'
cabinet((0,0,1.935),X,Z,[
    (-.155,.348,.881,.036,None),(-.12,.4,.93,.048,'rim'),
    (.117,.4,.93,.048,['rim','rim','side','rim','rim','rim','side','rim']),
    (.152,.348,.881,.036,'rim')],'fascia','backplate')
group='Individual prismatic lenses with raked hoods'
for z,k in ((2.205,'red'),(1.935,'amber'),(1.665,'green')):
    n=[12,16,20][level]
    pts=[X*cos(i*tau/n)+Z*sin(i*tau/n) for i in range(n)]
    center=Z*z-Y*.151
    rim=[center+d*.132 for d in pts]
    hood=[center+d*.128-Y*(.126+.083*d.z) for d in pts]
    inner=[center+d*.12-Y*(.126+.083*d.z) for d in pts]
    for j,p in enumerate(pts):
        i=(j-1)%n
        a,b=pts[i],p
        face([rim[i],rim[j],hood[j],hood[i]],'visor',[(j/n,0),((j+1)/n,0),((j+1)/n,1),(j/n,1)],ns=[a,b,b,a])
        face([hood[i],hood[j],inner[j],inner[i]],'lipsteel')
    socket=[(.001,.121,None),(.022,.108,'gasket')]
    if level:socket=[(.001,.12,None),(.022,.108,'gasket'),(.028,.102,'lipsteel')]
    lathe(center,-Y,socket,n,k)
