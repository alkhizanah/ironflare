import numpy as np


def bake(role,tint,n):
    rng = np.random.default_rng(1702+sum(map(ord,role)))
    v,u = (np.indices((n,n),dtype='f')+.5)/n
    def noise(a,b=None):
        b = b or a
        grid = rng.normal(size=(b,a)).astype('f')
        x,y = u*a,v*b
        i,j = x.astype('i'),y.astype('i')
        h,k = (i+1)%a,(j+1)%b
        p,q = x-i,y-j
        return ((grid[j,i]*(1-p)+grid[j,h]*p)*(1-q)+(grid[k,i]*(1-p)+grid[k,h]*p)*q).astype('f')
    def spot(x,r):
        return np.exp(-np.square(x/r))
    def tone(c,a):
        return np.float32(c)*a[:,:,None]
    def mix(a,b,q):
        return a+(np.float32(b)-a)*np.clip(q,0,1)[:,:,None]
    grit = rng.normal(size=u.shape).astype('f')
    coarse,mid,fine = noise(8),noise(32),noise(109)
    base = np.float32(tint)
    field = 1 + .053*coarse+.061*mid+.097*fine+.119*grit
    edge = np.minimum.reduce((u,v,1-u,1-v))
    # Each map below is evaluated once, then embedded in every tier.
    if role in ('Ivory','Crown','Pocket'):
        run = noise(118,9)+.53*noise(311,62)+.49*coarse+.39*fine
        depth = spot(v,.13)*1.16+spot(v-.917,.095)*.43
        level = (.26*mid+.37*fine+.45*grit+.38*coarse+.49*run)
        color = tone(base,1+.015*coarse+.018*mid+.023*fine+.022*grit)
        color = mix(color,(146,105,68),(.22+.08*run)*depth+.225*np.clip(run-.48,0,2))
        color = mix(color,(104,67,36),np.clip(level+depth-1.48,0,1)*.93)
        color = mix(color,(101,77,58),(.66*grit+.6*fine+.24*mid+.14*run+depth*.52-1.89)*1.7)
        if role=='Ivory':
            color *= (1-.125*spot(v,.185)-.065*spot(v-.64,.024)-.092*spot(v-.334,.026))[:,:,None]
        if role=='Pocket':
            color *= (1-.075*v)[:,:,None]
    elif role in ('Zinc','Upright'):
        color = tone(base,1+.087*grit+.091*fine+.065*mid+.071*noise(49,9))
        color = mix(color,(129,75,36),(.43*mid+.45*fine+.38*grit+.32*coarse-1.04)*2)
        if role=='Zinc':
            color *= (1+.34*spot(u-.093,.037)-.23*spot(u-.85,.073))[:,:,None]
        if role=='Upright':
            color *= (1-.19*(spot(v-.337,.024)+spot(v-.65,.024)))[:,:,None]
    else:
        color = tone(base,field+.062*noise(91,19))
        abrasion = .71*grit+.58*mid+.54*fine+.29*coarse
        if role=='Pallet':
            color *= (1-.18*spot(v,.013)+.53*spot(v-.013,.008)+.51*spot(v-.174,.009))[:,:,None]
            abrasion+=.42*spot(v-.16,.027)
        if role in ('Tag','Rubber','Pallet','Valve','Outlet','Lid'):
            color = mix(color,(165,141,109),(abrasion-1.43)*.83)
        if role=='Tag':
            color *= (1-.55*spot(edge,.022)+.15*spot(edge-.028,.006))[:,:,None]
            color=mix(color,(94,61,31),(.51*grit+.72*mid+.41*fine+.75*spot(edge,.08)-1.73)*2)
        if role=='Outlet':
            r=np.hypot(u-.5,v-.5)
            phi=np.arctan2(u-.5,v-.5)
            color *= (.91-.61*spot(r-.43,.024)+.82*spot(r-.4,.016)+.63*spot(r-.37,.009)
                      -.52*spot(np.sin(phi*4),.17)*spot(r-.446,.053))[:,:,None]
        if role=='Lid':
            rib = ((u*13+.5)%1-.5)
            color *= (1+.54*spot(v-.18,.032)-.52*spot(v-.21,.031)+1.36*spot(rib,.064)-.78*spot(rib-.09,.058))[:,:,None]
    return color


def mat(name,tint,pixels=256,rough=.75,spec=.22,metal=0):
    return (lambda: bake(name,tint,pixels),rough,spec,metal)


maps = {
    'Ivory':mat('Ivory',(222,203,174),768,.41,.28),
    'Pocket':mat('Pocket',(244,217,177),128),
    'Crown':mat('Crown',(211,197,176),384,.41),
    'Pallet':mat('Pallet',(69,66,65),384),
    'Zinc':mat('Zinc',(142,139,134),384,.44,.44,.58),
    'Upright':mat('Upright',(104,100,94),256,.44,.39,.57),
    'Lid':mat('Lid',(36,35,35),256,.58),
    'Rubber':mat('Rubber',(42,38,36),192),
    'Tag':mat('Tag',(217,149,49),384,.64),
    'Valve':mat('Valve',(136,58,38),192,.63),
    'Outlet':mat('Outlet',(123,72,52),192,.68),
}
