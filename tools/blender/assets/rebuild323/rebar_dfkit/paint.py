"""Roll marks and mill scale, split end grain, scuffed galvanizing."""
from pigment import noise,sat,rgb,mix,bell
import pigment as p
import numpy as np
def draw(k):
    u,v,g=p.x,p.y,p.grain
    cloud=noise(19,8)
    scale=noise(298,61)
    chip=.8*scale+g+cloud*.43
    s=1+.086*cloud+.191*g+.148*scale
    if k in ('rib','rod','bundle','tie'):
        # Alternating hot-rolled oblique ribs. Raised crest, occluded edge, longitudinal seam.
        n={'rib':68,'rod':74,'bundle':48,'tie':26}[k]
        q=abs((v*2+.22)%1-.5)
        f=u*n+q*2.47+.048*cloud
        phase=(f%1)-.5
        s+=.51*bell((phase+.1)/.125)-.4*bell((phase-.116)/.146)
        s+=.26*bell((q-.456)/.022)-.37*bell((q-.492)/.027)
        s*=.85+.14*bell((q-.237)/.201)
        color={'rib':(89,67,54),'rod':(82,62,49),'bundle':(81,61,50),'tie':(103,75,55)}[k]
        a=rgb(color,s)
        a=mix(a,(61,56,54),.7*sat((-chip-.71)*1.6))
        a=mix(a,(159,95,53),.57*sat((chip-1.29)*1.6))
        return a
    if k=='strap':
        return rgb((120,118,115),s-.037*scale+.29*bell((p.edges-.056)/.025)-.46*bell(p.edges/.038))
    if k=='wire':return rgb((39,34,32),s+.4*bell((u-.56)/.24))
    if k=='cut':
        d=np.hypot(u-.5,v-.5)
        return rgb((151,121,93),s*.952-.32*bell((d-.431)/.049)-.30*bell((d-.5)/.024)+.12*noise(11,82))
    if k=='sawn':
        d=np.hypot(u-.236,(v-.16)*.68)
        lines=np.sin(d*184+.53*noise(6,9))
        split=bell((u-.466-.017*np.sin(9*v)-.011*noise(1,37))/.013)
        return rgb((104,81,61),s+.16*lines-.8*split-.23*bell(p.edges/.083))
    w=noise(14,169)
    return rgb((101,79,62),s+.15*w+.12*noise(9,58)-.14*bell(p.edges/.052))
p.bake(draw)
