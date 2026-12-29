"""Generate the Mortised trestle atlas from local surface coordinates."""
import numpy as np
from PIL import Image
from layout033 import CHART,SIZE,WORK

def make(w,h):
    global x,y,W,H
    W,H=w,h
    y,x=np.indices((h,w),dtype='f')
    x/=w-1;y/=h-1

def grain(a,b=None):
    ar=rng.normal(0,1,(b or a,a)).astype('f')
    return np.asarray(Image.fromarray(ar).resize((W,H),Image.Resampling.BICUBIC))

def tone(c,t):
    return np.asarray(c,dtype='f')+t[:,:,None]

def mix(a,b,t):
    return a+(b-a)*np.clip(t,0,1)[:,:,None]

def stud(src,u,v,r,aspect=1.,color=(163,169,172)):
    dx=(x-u)*aspect;dy=y-v
    d=np.hypot(dx,dy)/r
    shade=12*grain(W,H)+23*(dy-dx)/r
    shade+=41*np.exp(-((d-.77)/.11)**2)-55*(d>.88)
    src=src*(1-.64*np.exp(-(d/1.54)**2))[:,:,None]
    return mix(src,tone(color,shade),(1-d)*13)

def bake(k):
    grit=grain(W,H)
    grit2=grain(W//4,H//3)
    chip=grain(136,91)+grit*.44
    if k=='snow':return tone((245,249,252),grit*12+grain(25,7)*8+chip*9-62*np.exp(-(y/.087)**2))
    if k in ('iron','strap','zinc'):
        value=grit*14+grain(13)*10+grain(5)*6
        d=np.minimum(np.minimum(x,1-x),np.minimum(y,1-y))
        value+=np.exp(-((d-.04)/.019)**2)*61-42*np.exp(-(d/.13)**2)
        base=tone((128,127,120) if k!='zinc' else (171,168,162),value)
        if k=='strap':base=stud(base,.5,.5,.181,.86)
        return base
    if k.startswith('cut') or k=='heart':
        a=x-rng.uniform(.34,.63);b=y-rng.uniform(.26,.65)
        r=np.hypot(a,b)+grain(13)*.007+.002*grit
        theta=np.arctan2(b,a)
        val=grit*17+grit2*9+np.sin(176*r)*15+grain(W,12)*8+grain(8,H)*8
        for d in rng.uniform(-3.14,3.14,4):
            val-=73*np.exp(-((theta-d+.04*chip)*r/.009)**2)*np.minimum(1,r*8)
        e=np.minimum(np.minimum(x,y),np.minimum(1-x,1-y))
        val+=np.exp(-((e-.055)/.037)**2)*29-29*np.exp(-(e/.017)**2)
        return tone((123,88,58) if k=='heart' else (65,50,36),val)
    v=y+.008*grain(11,8)+.004*grain(69,3)+.016*np.sin(x*14+y*3)
    field=grain(15,H)*18+grain(64,87)*10+grain(16,12)*6+grit*13+grit2*8
    aspect=W/H
    for _ in range(3 if W>640 else 1):
        u0,v0=rng.uniform(.086,.92),rng.uniform(.19,.8)
        a=x-u0;b=y-v0
        r=np.hypot(aspect*a*.72,b)+chip*.004
        v+=b*np.exp(-(r/.31)**2)*1.45
        field+=np.cos(r*119)*np.exp(-(r/.18)**2)*34-69*np.exp(-(r/.074)**2)
    field+=np.sin(v*104)*11-33*np.exp(-((np.sin(v*151)-.84)/.097)**2)
    for _ in range(13):
        length=rng.uniform(.048,.3)
        mid=rng.uniform(0,1)
        d=v-rng.uniform(.05,.95)
        field-=rng.uniform(42,86)*np.exp(-(d/.009)**2-((x-mid)/length)**4)
    fade=np.minimum(y,1-y)
    field+=24*np.exp(-((fade-.067)/.038)**2)-48*np.exp(-(fade/.022)**2)
    if k.startswith('leg'):
        field-=74*np.exp(-(x/.113)**2)+31*np.exp(-((1-x)/.047)**2)
    if k=='beam':
        for u in [-.66+.19*i for i in range(8)]:
            field-=83*np.exp(-((x*1.98-.99-u)/.063)**4-((y-.322)/.44)**4)
    if k in ('peg','across'):
        field-=58*np.exp(-((abs(x-.5)-.18)/.073)**2)
    dark=42 if k=='shade' else 25 if k in ('peg','across') else 0
    out=tone((146,109,71),field-dark)
    wear=np.clip((chip-1.21)*.47+.55*np.exp(-((fade-.06)/.036)**2),0,.71)
    out=mix(out,tone((173,155,132),grit*19+field*.38),wear)
    if k.startswith('leg'):out=stud(out,.391,.5,.108,12.72)
    if k.startswith('rail'):
        for u in [.033,.967]:out=stud(out,u,.5,.121,16.45)
    return out

if __name__=='__main__':
    WORK.mkdir(exist_ok=True,parents=True)
    rng=np.random.default_rng(33)
    atlas=np.zeros((SIZE,SIZE,3),dtype='uint8')
    for k,(u,v,w,h) in CHART.items():
        make(w,h)
        atlas[v:v+h,u:u+w]=np.clip(bake(k),4,252).astype('uint8')
    Image.fromarray(atlas[::-1]).save(WORK/'skirack.jpg',quality=92,subsampling=2,optimize=True)
