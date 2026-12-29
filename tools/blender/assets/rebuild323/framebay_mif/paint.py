"""Iron oxide on partially erected shoring, with punched steel decking."""
from pigment import noise,bell,sat,mix,rgb,rivet
import pigment as g
import numpy as np

TINT={'lip':(102,67,48),'web':(77,55,46),'post':(73,48,37),'under':(69,45,35),
      'strap':(88,61,47),'metal':(146,148,147),'splice':(53,50,48),'bolt':(75,71,66),
      'base':(85,57,41),'pad':(99,90,82),'head':(91,63,45),'deck':(75,74,74),'shaft':(111,73,53)}

def draw(key):
    x,y=g.x,g.y
    color=TINT[key]
    if key=='deck':
        f=x*7
        rib=(f%1)-.5
        grime=.049*noise(151,27)+.023*noise(17,7)+.083*g.grain
        groove=.27*bell((rib+.234)/.023)-.16*bell((rib-.242)/.039)-.2*bell((abs(rib)-.49)/.025)
        s=1+grime+groove+.033*noise(146,98)-.21*bell((abs(y-.5)-.499)/.011)
        for dy in (0,.91):
            for col in range(7):
                s-=.44*bell((f-col-.5)/.034)*bell((y-.045-dy)/.008)
        return rgb(color,s)
    if key=='pad':
        return rgb(color,.98+.048*noise(15,13)+.132*noise(130,155)+.086*g.grain-.23*bell(g.edges/.044))
    # Fine-scale corrosion at the exposed edges, with a much slower base variation.
    long=key in ('lip','web','post','under','strap','metal','shaft')
    pitting=noise(419 if long else 88,26 if long else 89)
    rust=pitting+.48*g.grain+.54*noise(131 if long else 42,11 if long else 41)
    edges=bell((g.edges-.034)/.017)
    s=1+.026*noise(24 if long else 8,5)+.070*pitting+.097*g.grain
    s+=.24*edges-.39*bell(g.edges/.024)
    if key=='web':s*=1-.44*bell((abs(y-.5)-.497)/.16)
    if key=='shaft':s*=1-.29*bell((abs(y-.5)-.497)/.105)
    if key=='post':s*=1-.38*bell(x/.056)
    if key=='head':s*=1-.29*bell((x-y)/.052)
    out=rgb(color,s)
    if key not in ('metal','bolt','splice'):
        out=mix(out,(141,79,51),.49*sat((rust+edges*.59-1.38)*1.9))
        out=mix(out,(46,32,24),.57*sat((-rust-1.54)*1.8))
        out=mix(out,(191,160,127),.59*sat((.79*rust+edges-2.03)*2))
    if key=='splice':
        for b in (.235,.765):out=rivet(out,.5,b,.121)
    if key=='head':
        for a,b in ((.12,.844),(.723,.858),(.118,.267)):
            out=rivet(out,a,b,.039)
        for a,b in ((.371,.855),(.123,.598)):out=rivet(out,a,b,.031)
    if key=='base':
        out*=(1-.53*bell((abs(x-.5)-.23)/.053)-.26*bell((abs(y-.5)-.22)/.036))[...,None]
    return out
g.bake(draw)
