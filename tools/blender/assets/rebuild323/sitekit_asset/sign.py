"""Freestanding folded left-chevron. The exact graphic is part of the retroreflective skin."""
group='Folded metal sign tray'
center=(0,0,1.49)
profiles=[(-.015,2,1.42,.04,None),(.029,2,1.42,.04,'return'),(.046,1.955,1.375,.023,'hem')]
if level:
    profiles=[(-.009,1.956,1.376,.024,None),(-.015,1.98,1.40,.032,'shadow'),(-.007,2,1.42,.04,'hem')]+profiles[1:]
cabinet(center,X,Z,profiles,'film','rear')
for s in (-1,1):
    x=s*.76
    group='Weighted rubber feet'
    cut=.018 if level==2 else 0
    cabinet((x,0,0),X,Y,[(0,.32,.50,cut,None),(.077,.315,.492,cut,'rubber'),(.1,.277,.444,cut,'shoulder')],'socket')
    group='Square section standards'
    block((x,.0575,.795),(.09,.09,1.404),'post','d',special={'t':'cap'})
    if level==2:
        block((x,.0575,.124),(.122,.122,.051),'boot','d',special={'t':'cap'})
    group='Pressed steel saddles'
    # Wrap the post with a raised centre and seat both flanges on the rear sheet.
    outline=[(-.128,.008),(.128,.008),(.128,.036),(.067,.036),(.055,.121),(-.055,.121),(-.067,.036),(-.128,.036)]
    lo,hi=[[(x+u,v,z) for u,v in outline] for z in (1.096,1.204)]
    for i in range(1,8):
        j=(i+1)%8
        face([lo[i],lo[j],hi[j],hi[i]],'flange' if i in (2,6) else 'clamp')
    for pts,d in ([(hi,Z)] if level!=2 else []):
        face(pts,'clamp',[(.5+u/.256,v/.122) for u,v in outline],d)
    if level:
        for q in (-1,1):
            rod((x+.096*q,.034,1.15),(x+.096*q,.056,1.15),.021,[4,4,6][level],'nut','t',phase=pi/6)
