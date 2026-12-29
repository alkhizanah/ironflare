"""Baked spotted fines, cast-in air voids, water tracks and broken aggregate."""
from workshop import *

NAME='Washed aggregate'
TW,TH=2048,1024
FW,FH=672,344
EW=336
UNIT=1.64/FW
H=.795

def faceuv(i,x,z):
    return ((FW*(i%3+.5)+x/UNIT)/TW,(FH*(i//3+.5)+(z-H*.5)/UNIT)/TH)

def enduv(i,y,z):
    return ((EW*(i%4+.5)+y/.00256)/TW,(FH*2+168+(z-H*.5)/.00256)/TH)

def beduv(x,y):
    return ((1344+336+x/.00259)/TW,(FH*2+168+y/.00259)/TH)

def ramp(x):
    return np.clip(x,0,1)
def bell(x):
    return np.exp(-x*x)

def cast(i,kind):
    end=kind=='end'; bed=kind=='bed'
    w,h=(EW,EW) if end else ((FW,EW) if bed else (FW,FH))
    unit=.00256 if end or bed else UNIT
    f=Paint((w,h),3251+150*i)
    u,v=f.u,f.v
    x=(u-.5)*unit*w;z=(v-.5)*unit*h+H*.5
    grain=f.grain; cloud=f.layer()
    edge=(.41 if end else .7915)-abs(x)
    toe=np.minimum(z,H-z)
    fall=ramp((z-.31)*2.2)
    # Mottling on the form, variable vertical wash and sandy surface.
    streak=.77*f.noise(w//8,3)+.44*f.noise(w//3,6)+.39*f.noise(w//30,2)
    tone=1.016+.058*cloud+.049*f.noise(w//7,h//7)+.096*grain+.024*streak
    tone+=.016*cos(i*7.71)
    cold=f.noise(w//29,18)
    run=ramp((streak-.82)*1.21)*fall
    tone-=run*.175
    tone-=.095*bell((edge-.012)/.04)+.096*bell((toe-.018)/.061)
    tone-=.226*bell(z/.081)*(.88+.28*cold)
    tone+=.121*bell((toe-.027)/.007)
    if bed:tone+=.052*cloud
    # Voids trapped in the form have a bright lower rim, a dark interior and a halo.
    void=ramp((f.noise(w//3,h//3)+.48*grain+.42*cloud-2.15)*2.2)
    void=np.maximum(void,ramp((f.noise(w//6,h//6)+.21*grain-1.98)*2))
    tone+=np.roll(void,-1,axis=0)*.27-void*.76
    tone-=ramp((grain-1.76)*.92)*.21
    if not bed and not end:
        a=abs(x)-.635
        b=abs(z-.598)-.024
        groove=np.maximum(a,b)+.00075*grain
        tone-=.106*ramp(.5-272*groove)
        tone-=(z>.598)*.268*bell(groove/.006)
        tone+=(z<.598)*.184*bell(groove/.005)
        ap=np.maximum(abs(x)-.09,abs(z-.267)-.063)
        tone-=.176*bell((ap-.005)/.012)
        tone*=.077+.923*ramp((ap+.023)*61)
        tone+=.07*bell((ap-.008)/.004)*(z<.263)
    # Irregular broken arrises. Pale gravel in darker exposed cement paste.
    wear=np.maximum(.083-np.hypot(edge,z*1.16),.05-np.hypot(edge,(H-z)*1.16))
    wear=np.maximum(wear,-.004-np.minimum(edge,toe))
    wear=np.maximum(wear,.015-np.hypot(abs(x)-.087,abs(z-.267)-.061))
    if end or bed:
        wear=np.maximum(.103-np.hypot(edge,z),-.008-np.minimum(edge,toe))
    if bed:
        dist=np.hypot(abs(x)-.4,z-H*.5)
        tone-=.16*bell((dist-.163)/.023)
        wear=np.maximum(wear,.014-abs(dist-.149))
    chips=ramp((wear+cloud*.039+.007*grain+.009*cold)*151)
    aggregate=f.noise(w//4,h//4)+grain*.247
    quartz=ramp((aggregate-.07)*4)
    chipcolor=.51+quartz*.57+.23*grain+.11*cloud
    chipcolor+=.38*np.maximum(0,quartz-np.roll(quartz,1,axis=0))
    pigment=[132,124,116] if not end else [130,121,113]
    rgb=tone[:,:,None]*np.array(pigment,dtype='f')
    rgb+=(.79*run+.39*cloud+.24*cold)[:,:,None]*[3.8,-2.5,-8.2]
    rgb+=(.35*grain)[:,:,None]*[6,1,-6]
    blot=chipcolor[:,:,None]*np.array([137,120,102],dtype='f')
    rgb+=(blot-rgb)*chips[:,:,None]*.92
    return rgb

def textures():
    image=np.zeros((TH,TW,3),dtype='f')
    for i in range(6):
        a,b=FW*(i%3),FH*(i//3)
        image[b:b+FH,a:a+FW]=cast(i,'face')
    for i in range(4):
        image[688:,i*EW:i*EW+EW]=cast(12+i,'end')
    image[688:,1344:2016]=cast(27,'bed')
    image[:,2016:]=image[:,2015:2016]
    paint(NAME,image)
