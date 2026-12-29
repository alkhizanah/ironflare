"""Red oxide hot rolled sections and galvanized pressed deck. Original procedural paint."""
from plan import ID
from pigment import noise,bell,sat,mix,metal,rgb,rivet
import pigment as g
import numpy as np
def draw(key):
    x,y=g.x,g.y
    color={'lip':(145,81,61),'web':(108,61,47),'post':(103,59,48),'under':(92,50,38),
           'strap':(123,68,52),'stair':(128,74,56),'yellow':(225,157,42),
           'guard':(232,173,43),'shaft':(134,78,61),'metal':(159,157,148),
           'splice':(144,137,128),'bolt':(115,113,105),'base':(124,71,55),'pad':(172,157,136),
           'tread':(135,139,142),'head':(138,73,50),'riser':(122,122,118),'deck':(132,137,140),'lower':(104,114,122)}
    if ID=='058':
        color.update(lip=(151,89,60),post=(131,76,54),web=(120,68,46),deck=(98,99,99),
                     strap=(141,82,61),head=(131,73,48),pad=(156,151,144))
    cloud=noise(11,8)
    if key in ('deck','lower'):
        f=x*(9 if ID=='057' else 7)
        rib=(f%1)-.5
        grime=.042*noise(113,17)+.060*noise(12,4)+.032*g.grain
        groove=.13*bell((rib+.27)/.04)-.26*bell((rib-.275)/.048)-.36*bell((abs(rib)-.49)/.05)
        wear=.056*noise(89,44)+.04*noise(6,12)
        s=1.008+grime+groove+wear-.34*bell((abs(y-.5)-.498)/.014)
        for dy in (0,.91):
            for col in range(8):
                s-=.43*bell((f-col-.5)/.04)*bell((y-.045-dy)/.008)
        return rgb(color[key],s)
    if key=='pad':
        return rgb(color[key],.98+.054*cloud+.093*noise(140,160)+.097*g.grain-.23*bell(g.edges/.044))
    out=metal(color[key],.47,under=(83,61,47))
    if key in ('metal','lip','web','post','under','stair','shaft'):
        chip=.089*noise(61,12)+.059*noise(7,6)
        s=1+chip+.17*bell((abs(y-.5)-.452)/.044)
        if key=='web':s*=1-.49*bell((abs(y-.5)-.497)/.16)
        if key in ('post','shaft'):s*=1-.29*bell(x/.056)
        out*=s[...,None]
        out=mix(out,(193,159,125),.59*sat(.42*noise(128,21)+.39*g.grain+.19*cloud-.997))
    if key in ('splice','base','head'):
        for a in (.15,.85):
            for b in (.146,.854):out=rivet(out,a,b,.099)
        if key=='base':
            out*=(1-.53*bell((abs(x-.5)-.23)/.053)-.26*bell((abs(y-.5)-.22)/.036))[...,None]
    if key=='tread':
        out*=(1-.43*bell(((x*7%1)-.5)/.16)-.26*bell(((y*21%1)-.5)/.13))[...,None]
    return out
g.bake(draw)
