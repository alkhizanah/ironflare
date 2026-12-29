"""Separate faces for all four weathered plywood panels. No photo input."""
import numpy as np
import pigment as g
from pigment import bell,sat,noise,rgb,mix,metal,rivet

def sheet(i):
    x,y=g.x,g.y
    paper=noise(15,6)+.44*noise(37,15)
    flow=x+.015*noise(6,17)+.007*noise(23,51)
    curl=np.sin(129*flow+.4*noise(5,22))
    fine=noise(89,32)+.38*g.grain
    s=.982+.065*paper+.065*fine+.041*g.grain+.058*curl+.037*noise(12,91)
    col=[(85,62,48),(90,65,54),(90,66,55),(87,63,51),(91,71,58),(93,72,60),(94,74,62),(89,71,58)][i]
    edge=np.minimum(.5-abs(x-.5),(.5-abs(y-.5))*3)
    s*=1-.51*bell(edge/.047)-.30*bell((y-.504)/.024)
    if i>3:
        for z in (.11,.224,.351,.639,.781,.90):s*=1-.29*bell((y-z)/.027)
    else:
        for z in (.296,.817):
            for u in (.269,.731):
                r=np.hypot((x-u)*.87,(y-z)*2.93)
                s*=1-.43*bell(r/.084)
    out=rgb(col,s)
    # Dried cement, torn release film and short dribbles collect at bottom corners.
    finepit=noise(130,408)
    wash=.13*paper+.38*noise(52,51)+.51*finepit+.31*g.grain+.81*bell(y/.083)+.55*bell((1-y)/.13)+.46*bell(edge/.066)
    out=mix(out,(191,183,165),.71*sat((wash-1.29)*1.77))
    for j in range(22):
        u,v=g.rng.uniform(.04,.96),g.rng.uniform(.02,.99)
        d=x-u+(y-v)*g.rng.uniform(-1.4,1.4)+.003*finepit
        out=mix(out,(171,147,122),bell(d/.004)*bell((y-v)/g.rng.uniform(.004,.031))*.68)
    return out
def draw(tag):
    x,y=g.x,g.y
    if tag.startswith('ply'):return sheet(int(tag[-1]))
    if tag=='wood':return rgb((176,143,109),1+.12*noise(16,66)+.09*g.grain+.059*noise(7,8)-.32*bell(g.edges/.049))
    base={'right':(249,171,3),'left':(242,160,2),'chipped':(244,163,2),'rail':(243,169,3),
          'waler':(239,166,5),'collar':(253,172,4),'brace':(135,126,115),'zinc':(187,182,174),
          'thread':(132,124,111),'pin':(135,132,127),'dark':(75,65,53),'wear':(151,112,54),
          'plate':(127,121,114),'tie':(74,65,55),'pad':(133,125,117),'silver':(193,190,183),'socket':(104,93,81)}
    out=metal(base[tag],1 if tag in ['chipped','waler','right','left'] else .69)
    if tag in ('right','left','chipped'):
        out*=(1-.31*bell(x/.068))[...,None]
        for u in np.linspace(.066,.952,12):out*= (1-.55*bell((x-u)/.009)*bell((y-.55)/.101))[...,None]
    if tag=='waler':out*= (1-.35*bell((y-.45)/.033)+.16*bell((y-.39)/.023))[...,None]
    if tag=='zinc':out*=(.97+.21*np.cos(2*np.pi*(x*3.1+.44))+.061*noise(68,9))[...,None]
    if tag=='thread':out*=(.91+.42*np.sin(2*np.pi*(y*23+x)))[...,None]
    if tag=='collar':out*=(1-.49*bell((abs(y-.5)-.406)/.031))[...,None]
    if tag=='plate':
        for u in (.267,.733):out=rivet(out,u,.5,.201)
    if tag=='pad':
        for a in (.116,.884):
            for b in (.135,.865):out=rivet(out,a,b,.098)
    if tag=='socket':out=rivet(out,.5,.5,.33)
    if tag=='tie':
        r=np.hypot(x-.5,y-.5)
        out=rgb((57,49,41),.94+.145*g.grain+.44*bell((r-.449)/.026)-.48*bell(r/.287))
    if tag in ('rail','left','right','chipped','waler'):
        out=mix(out,(81,55,28),.82*sat(.39*noise(132,34)+.57*g.grain-.94))
        out*=(1-.24*bell((y-.111)/.081)+.07*bell((y-.74)/.065))[...,None]
    return out
g.bake(draw)
