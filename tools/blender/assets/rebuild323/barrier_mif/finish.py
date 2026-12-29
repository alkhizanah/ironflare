"""Molded water-ballast HDPE. Color atlases include lens faceting and caked site mud."""
from workshop import *

def dist(x,y,a,b,w,h,r):
    m=abs(x-a)-w+r; n=abs(y-b)-h+r
    return np.hypot(np.maximum(m,0),np.maximum(n,0))+np.minimum(0,np.maximum(m,n))-r

def falloff(a):
    return np.exp(-a*a)

def tone(c,sh):
    return sh[:,:,None]*np.array(c,dtype='f')

def mix(a,b,m):
    return a+(b-a)*np.clip(m,0,1)[:,:,None]

def surface(red,end=False):
    f=Paint((448 if end else 704,768),42092+red*315+121*end)
    u,v=f.u,f.v; x=(u-.5)*(.72 if end else 1.024);z=v*1.112-.016
    rng=Random(551+red)
    grit=f.grain;c=f.layer()
    fade=1+.023*c+.017*grit+.011*f.noise(18,2)+.035*z
    if end:
        fade-=.081*falloff((x-.002)/.003)
        fade+=.079*falloff((x+.002)/.003)
    else:
        fade-=.077*falloff(x/.002)
        fade+=.047*falloff((x+.003)/.002)
        fade+=.074*falloff((z-.42)/.005)-.037*falloff((z-.397)/.013)
        fade-=.078*falloff((z-.23)/.006)
        fade+=.072*falloff((abs(x)-.446)/.012)
        fade-=.177*np.clip((abs(x)-.453)*43,0,1)
    base=(175,37,14) if red else (204,195,179)
    rgb=tone(base,fade)
    # Crazing, dragged scratches, tire rub at the molded shoulders.
    for _ in range(104):
        a,b=rng.uniform(-.47,.47),rng.uniform(0,1.09)
        width=rng.uniform(.002,.047)
        y=z-b-(x-a)*rng.uniform(-.85,.91)+.0025*c+.0006*grit
        scratch=falloff(y/rng.uniform(.00059,.0022))*np.clip((width-abs(x-a))*141,0,1)
        rgb=mix(rgb,[66,47,36],scratch*rng.uniform(.14,.55))
        rgb+=np.roll(scratch,1,axis=0)[:,:,None]*rng.uniform(7,33)
    def cavity(d,level,r):
        nonlocal rgb
        # Directional return shadow, polished shoulder and dark floor.
        t=np.clip(.5-d/.003,0,1)
        ny,nx=np.gradient(d)
        slope=-(ny+.42*nx)*624
        roll=.435*falloff((d+.008)/r)-.245*falloff((d-.006)/.007)
        rgb*=np.clip(1+slope*roll,.37,1.32)[:,:,None]
        if level:
            rgb=mix(rgb,tone(level,.82+.09*c+.06*grit),t*np.clip((-d-.006)*108,0,1))
        else:
            rgb*=np.clip(1-.234*t-.164*falloff((d+.01)/.017),.23,1)[:,:,None]
        rgb+=np.clip(-d*90,0,1)[:,:,None]*np.clip(slope,0,1)[:,:,None]*8
    if not end:
        for s in (-1,1):
            cavity(dist(x,z,.217*s,.511,.172,.061,.048),None,.015)
            cavity(dist(x,z,.231*s,.148,.136,.084,.032),(36,31,30),.013)
            d=np.hypot(x-s*.411,z-.939)-.022
            cavity(d,(21,19,16),.008)
        d=dist(x,z,0,.748,.393,.116,.032)
        cavity(d,None,.014)
        prism=np.cos(965*x)*np.cos(926*z)+np.cos(771*(x+.46*z))
        tape=tone((186,178,172) if red else (147,1,3),.985+.084*prism+.036*grit+.023*c)
        rgb=mix(rgb,tape,np.clip((-d-.018)*261,0,1))
        # Retaining hooks running over the top edge.
        for side in (-1,1):
            hook=abs(x*side-.425+.16*(1.051-z))
            w=np.clip((z-.981)*612,0,1)*np.clip((.016-hook)*431,0,1)
            rgb=mix(rgb,tone((74,65,53),1+.31*grit+1.32*falloff((hook-.008)/.004)),w*.91)
    elif not red:
        for h in (.414,.776):
            cavity(dist(x,z,0,h,.094,.087,.026),None,.016)
    mass=f.noise(21,30)*.53+f.noise(51,43)*.36+f.noise(91,98)*.26+.25*grit
    noise=mass+.41*c+.23*f.noise(165,213)
    mask=np.clip((.076+.10*noise-z)*81,0,1)
    for j in range(5):
        dirtline=f.noise(17+j*9,27+j*6)
        mask=np.maximum(mask,np.clip((dirtline+.38*noise-1.76-1.64*z)*4,0,1))
    mud=tone([78,59,42],.97+.26*mass+.161*grit)
    mud+=np.maximum(mask-np.roll(mask,-1,axis=0),0)[:,:,None]*61
    rgb=mix(rgb,mud,mask*.84)
    rgb=mix(rgb,mud,np.clip((.35-z)*1.21,0,1))
    return rgb

def textures():
    for i,name in enumerate(('Vermilion','Chalk')):
        paint(name,surface(i==0))
        paint(name+' shell',surface(i==0,True))
    f=Paint((192,160),59)
    u,v=f.u,f.v
    for name,tint in [('Zinc',[128,121,110]),('Polyamide',[27,24,24]),('Safety lens',[221,126,8])]:
        gain=.941+.054*f.grain+.09*f.layer()+.123*np.cos(tau*22*u)
        if name=='Safety lens':
            gain+=.14*np.sin(26*tau*v)+.16*falloff((v-.718)/.11)
        paint(name,tone(tint,gain))

