"""Cement skin and sawn timber, sampled directly in the unwrapped chart."""
from surface import Atlas,Material,np,tint,g,mix,sat

def aggregate(p,cut=False):
    # Air voids trap shadow on the upper lip. Cut aggregate is more abundant
    # and larger on the hollowcore end cut than on moulded tube surfaces.
    grain=p.grain+3*p.d+2.5*p.noise(1.8)
    if cut:grain+=p.stain*8
    stone=p.noise(2.2 if cut else 1.72)
    dust=1.15*p.stain+.8*stone
    m=2.35 if cut else 3.24
    hole=sat((dust-m)*2.37)
    spot=sat((p.stain+.68*p.noise(3.2)-m*.84)*2.7)
    chip=sat((stone+p.m*.11-.46*p.f-(1.05 if cut else 2.3))*3.1)
    pore=-113*hole+34*np.roll(hole,2,0)-93*spot+47*np.roll(spot,1,0)
    return grain+pore,chip

def wood(p,rgb,cut=False):
    x,y,d=p.x,p.y,p.d
    if not cut:
        a=Material('flatsawn',p.h,p.w,518)
        v=a.wood(rgb).transpose((1,0,2))
        shine=15*g(p.e-4,2.1)-31*g(p.e,.95)
        lift=8*p.noise(51,2.7)+6*p.noise(37,1.3)+2.8*p.f
        for a,b,c in ((.187,.506,.067),(.255,.57,.028),(.745,.67,.108),(.53,.3,.052)):
            u=(x-a)/c
            t=(y-b+.068*p.noise(63,110))*p.h
            lift-=51*g(t,1.24)*g(u,1.)+21*g(t,6)*g(u,.13)
        return v+(shine+lift)[:,:,None]
    # Concentric end grain. A few radial checks open at the outside.
    u=(x-.47)*p.w
    t=(y-.32)*p.h
    a=np.arctan2(t,u)
    r=np.hypot(u,t*1.21)
    phase=.97*r+.9*p.m+1.9*p.b+.12*p.f+2.1*np.cos(2*a)
    v=tint(rgb,p.grain+7*p.d-15*sat(np.sin(phase))+7*np.sin(phase*.26))
    for angle in (1.53,-1.17,.18,2.84):
        d=np.sin(a-angle)*r+2.3*p.m+.6*p.f
        v-=sat(np.cos(a-angle)*2)[:,:,None]*(61*g(d,1.67)*sat((r-9)/17))[:,:,None]
    return v+(-27*g(p.e,1.91)+23*g(p.e-4,2.41))[:,:,None]

