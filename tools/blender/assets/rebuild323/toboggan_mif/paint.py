"""Procedural, original Alpine surface studies. Run once with system Python before build.py."""
from pathlib import Path
from PIL import Image
import numpy as np
import random
D=Path('/home/siduck/ssd/tmp/toboggan_mif')
D.mkdir(exist_ok=True)
rng=np.random.default_rng(7575)
random.seed(7575)
u=random.uniform
def canvas(n):
 global N,x,y
 N=n
 y,x=np.mgrid[0:n,0:n].astype('f')/n
def noise(w,h=None):
 a=rng.normal(size=(h or w,w)).astype('f')
 return np.asarray(Image.fromarray(a).resize((N,N),Image.Resampling.BICUBIC))
def photo(name,rgb):
 im=Image.fromarray(np.clip(rgb,0,255).astype('uint8'))
 im.save(D/(name+'.jpg'),quality=93,subsampling=0)
def mix(a,b,k):
 return a+(np.float32(b)-a)*np.clip(k,0,1)[:,:,None]
def tone(c,f):
 return np.float32(c)*f[:,:,None]
def exp(a):
 return np.exp(-a*a)

# u runs across the wood, v down each slat or around the steam-bent runners.
def oak(c):
    warp=x+.018*noise(4,5)+.004*noise(14,21)+.0016*noise(36,57)
    knots=0
    for k in range(7):
        i=(x-u(0,1))/u(.028,.085)
        j=(y-u(0,1))/u(.005,.017)
        r=np.hypot(i,j)
        warp+=.033*i*exp(r/1.89)
        knots+=-.46*exp(r/.811)-.17*exp((r-1.14)/.25)
    f=1+.093*np.sin(134*warp+noise(28,8))+.101*noise(64,8)+.073*noise(19,5)+.08*noise(187,33)+.08*noise(N)+.084*noise(123,137)+knots
    g=noise(124,13)+.431*noise(N)
    f*=1-np.maximum(0,g-1.36)*.257
    t=np.minimum(x,1-x)
    f*=1-.316*exp(t/.045)+.319*exp((t-.063)/.027)
    scrapes=.21*noise(42,29)+.167*noise(85,39)+.204*noise(N)
    wore=np.maximum(0,scrapes-.491+.223*exp(t/.153))
    return mix(tone(c,f),tone((210,146,89),f),wore*1.7)
def frost(tex,center):
    shape=np.zeros_like(x)
    for cx,cy,wx,wy in center:shape+=exp((x-cx)/wx)*exp((y-cy)/wy)
    grit=.14*noise(N)+.138*noise(101,268)+.147*noise(42,109)+.138*noise(12,51)
    return mix(tex,tone((225,231,247),1+.058*noise(N)),(shape+grit-.737)*7)
def rivet(tex,u,v,w,d):
    a=(x-u)/w;b=(y-v)/d
    r=np.hypot(a,b)
    v=1+.386*np.sin(3*b)-.262*exp(a/.197)+.51*exp((r-.76)/.086)
    tex*=1-.616*exp((r-1.01)/.218)[:,:,None]
    return mix(tex,tone((55,44,39),v),(1-r)*11)
def save_strip(name,maps,w,h):
    m=np.concatenate([np.uint8(np.clip(Image.fromarray(np.uint8(np.clip(m,0,255))).resize((w,h),Image.Resampling.LANCZOS),0,255)) for m in maps],axis=1)
    photo(name,m)
def deck():
    canvas(640)
    strips=[]
    for i,c in enumerate([(144,84,39),(161,93,44),(158,88,39),(163,91,36),(139,81,32)]):
        top=oak(c)
        top*=(1-.225*exp((y-.19)/.038)-.21*exp((y-.91)/.034)-.087*exp(y/.043))[:,:,None]
        if i==0:top=frost(top,[(.11,.028,.46,.021),(.168,.077,.249,.044)])
        if i==4:top=frost(top,[(.793,.13,.293,.023)])
        strips.append(top)
    save_strip('Ash',strips,128,768)
    base=oak((57,38,29))
    base*=1+.353*exp((x-.102)/.081)[:,:,None]
    # Water-darkened vertical runner faces, lighter fibres on the inner curl.
    base*=1+(.516*exp((y-.071)/.157))[:,:,None]
    track=mix(base,tone((94,95,96),1+.105*noise(N)),(x-.919)*84)
    # The narrow steel shoe is let into the underside and ends where the
    # runner starts curling back. Keep the nose itself exposed bentwood.
    track=mix(track,base,(.218-y)*55)
    abrasion=(.153*noise(46,27)+.081*noise(N)+.2*noise(12,17))
    scar=np.clip(.28+abrasion+.391*exp((x-.089)/.068)-.446,0,1)
    photo('Track',mix(track,(173,107,61),scar))
    bow=oak((70,39,22))
    bow*=1+(.53*exp((y-.084)/.128))[:,:,None]
    photo('Bow',mix(bow,(181,121,71),scar))
    photo('Runner',oak((124,72,33)))
    photo('Inside',oak((80,44,22)))
    for i,patch in enumerate([[(.391,.062,.433,.056),(.235,.349,.206,.023),(.53,.607,.3,.017)],[(.833,.767,.347,.042),(.28,.675,.312,.023),(.822,.264,.389,.046)]]):
        r=oak((99,68,49))
        photo('Lip'+str(i),frost(r,patch))
    side=oak((79,47,33))
    for v in (.151,.81):side=rivet(side,.5,v,.166,.009)
    photo('Side',side)
    f=oak((107,64,38))
    for j in range(7):f=rivet(f,.5,.034+.15533*j,.194,.015)
    photo('Batten',f)
    photo('Column',oak((90,53,29)))
    canvas(192)
    for k in range(5):
        i=x-u(.35,.65);j=(y-u(.086,.674))*.579
        t=np.hypot(i,j)+.008*noise(9,6)+.002*noise(55,29)
        f=1+.123*np.sin(94*t)+.068*np.sin(245*t)+.155*noise(N)
        f*=1-.193*exp(np.minimum(y,1-y)/.093)-.559*exp((i+.113*j+.012*noise(1,15))/.013)*exp((y-.16)/.204)
        f*=1+.31*exp(np.minimum.reduce([x,y,1-x,1-y])/.059)
        photo('Cut'+str(k),tone((119,65,37),f))
    photo('Iron',tone((92,91,91),1+.092*noise(39)+.137*noise(N)))
    photo('Snow',tone((228,231,245),1+.054*noise(48)+.065*noise(N)))
    photo('Nail',tone((50,43,39),1+.317*np.sin(7*y)-.29*exp((x-.51)/.071)+.095*noise(N)))
    canvas(384)
    # Helical three-ply coir, fibre shadows continue around tube azimuths.
    t=(3*x-8*y+.018*noise(38))%1
    f=1+.176*np.cos((t-.459)*6.28)-.397*exp(t/.091)+.086*noise(N)+.122*noise(127,42)+.069*np.sin(153*x+117*y)
    photo('Hemp',tone((169,133,93),f))
    wrap=(x*2.7-y*3.93+noise(32)*.016)%1
    twist=1+.151*np.cos((wrap-.443)*6.28)-.311*exp(wrap/.12)+.076*noise(N)+.099*noise(163,29)
    twine=tone((154,114,74),twist*(1-.33*exp((y-.463)/.049)-.249*exp(y/.144)-.31*exp((1-y)/.084)))
    photo('Knot',twine)
deck()
