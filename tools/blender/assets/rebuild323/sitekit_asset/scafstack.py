"""Twenty true open cylinders with short ring flanges and five separately protected boards."""
group='Galvanised pole bundle'
n=[10,16,26][level]
# Stagger each projection independently. The extrema retain the measured game pivot.
a0=[.031,.108,.071,0,.087,.111,.043,.019,.102,.057,.068,.035,.13,.073,.018,.116,.035,.074,.043,.086]
a1=[.077,.11,.008,.102,.047,.03,.068,.102,.055,.006,.114,.097,.033,.042,.01,.04,.088,0,.092,.043]
for j in range(4):
    for i in range(5):
        k=5*j+i
        y=.0635+.119*i+.0595*(j%2)
        z=.158+(.104*j)
        lo=-2.02967+a0[k];hi=2.01356-a1[k]
        r=.0604
        rod((lo,y,z),(hi,y,z),r,n,'pole'+str((i+j*2)%5),phase=pi/2)
        # No cap or centre polygon. Four rim strips around an empty centre use a
        # radial trim mask to preserve round cut edges down to Low.
        for end,side in [(lo,-1),(hi,1)]:
            def rim(s):
                return [(end,y+u*s,z+v*s) for u,v in [(-1,-1),(1,-1),(1,1),(-1,1)]]
            outer,inner=rim(.062),rim(.032)
            for a in range(4):
                pts=[outer[a-1],outer[a],inner[a],inner[a-1]]
                face(pts,'rim',[(.5+(b-y)/.124,.5+(c-z)/.124) for _,b,c in pts],X*side)
group='Five end-banded planks'
for i,(y,j,lo,hi) in enumerate([(-.521,0,-1.962,1.989),(-.521,1,-1.995,1.92),(-.21,0,-1.906,1.978),(-.21,1,-1.967,1.894),(-.21,2,-1.931,1.962)]):
    h=.087
    piece='timber'+str(i)
    block(((lo+hi)/2,y,.1+h*(j+.5)),(hi-lo,.299,h),'cut'+str(i%2),special={'d':piece,'t':piece,'f':'long'+str(i%2),'b':'long'+str((i+1)%2)})
group='Transverse cradles'
for x in (-1.4861,1.4965):
    block((x,0,.05),(.1392,1.50,.10),'channel','d')
    for y,w,h in ((-.71,.075,.56),(-.03,.056,.53),(.707,.082,.56)):
        if level:
            cabinet((x,y,0),X,Y,[(.098,.10,w,.008,None),(h-.01,.10,w,.008,'stand'),(h,.088,w-.012,.005,'chafe')] if level==2 else [(.098,.10,w,.008,None),(h,.10,w,.008,'stand')],'channel')
        else:block((x,y,(.098+h)/2),(.1,w,h-.098),'stand','d',special={'t':'chafe'})
    group='Tension bands'
    # Rolled strap reaches the outboard edge of the crown and turns around its tube.
    profile=[(-.026,.488),(.033,.517),(.085,.530),(.122,.531),(.6,.531),(.635,.521),(.655,.502),(.677,.452)]
    for i,((y,z),(v,t)) in enumerate(zip(profile,profile[1:])):
        face([(x-.04,y,z),(x+.04,y,z),(x+.04,v,t),(x-.04,v,t)],'strap')
        if level:
            for s in (-1,1):
                q=x+s*.04
                face([(q,y,z),(q,v,t),(q,v,t-.005),(q,y,z-.005)],'chafe',normal=X*s)
    block((x,.504,.535),(.098,.099,.018),'channel','d',special={'t':'clasp'})
    group='Transverse cradles'
