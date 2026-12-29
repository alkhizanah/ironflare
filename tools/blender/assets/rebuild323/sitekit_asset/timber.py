"""Scaffold board surfaces. Fibre direction follows the UV long axis."""
def timber(w,h,colour,knots,tip=0):
    start(w,h,colour)
    curl=noise(7,11)*.018+noise(31,38)*.003
    fiber=y+curl
    for k in range(knots):
        dx=x-rng.uniform(.056,.944);dy=y-rng.uniform(.11,.89)
        dist=np.hypot(dx*5,dy)
        fiber=fiber+.057*np.sign(dy)*band(dist,.17)
        add(-41*band(dist,.064)-39*band(dist-.063,.009)+21*band(dist-.076,.012))
        add(17*np.cos(dist*221)*band(dist,.12))
    add(8*noise(19,16)+4*noise(64,77)+5*grit+6*fine+4*patch)
    add(6*np.sin(fiber*92)+4*np.sin(fiber*296)+4*np.sin(fiber*503))
    add(-24*band(y,.039)-27*band(1-y,.05)+11*band(y-.03,.014))
    splits=noise(14,119)+noise(120,85)*.32
    add(-32*np.maximum(0,splits-1.28))
    blend(.48*np.maximum(0,grit*.6+fine*.34+patch*.31-.88),[190,161,115])
    if tip:
        for side in (x,1-x):
            blend((side<tip).astype('f'),[96,89,80])
            add((10*fine+14*grit+5*patch)*(side<tip)+41*band(side-tip,.002))
            add(-51*band(side-tip-.003,.002))
        for xx in (tip*.5,1-tip*.5):
            for yy in (.18,.82):bolt(xx,yy,.0045,.075/.0045)
