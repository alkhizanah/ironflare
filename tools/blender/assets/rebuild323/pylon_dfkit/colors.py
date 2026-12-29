"""Generate the Twin bank tower atlas from local surface coordinates."""
import numpy as np
from PIL import Image
from layout029 import CHART,SIZE,WORK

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
    grain1=grain(W,H)
    peen=grain1*8+grain(W//4,H//4)*5+grain(54,15)*3+grain(16,7)*3
    edge=np.minimum(np.minimum(x,1-x),np.minimum(y,1-y))
    damage=grain1*.4+grain(61,24)*.82+grain(W//5,H//5)*.34
    if k=='snow':return tone((225,233,241),peen*.78)
    if k=='rubber':return tone((31,33,35),peen*.7)
    if k=='rim':return tone((56,75,91),peen)
    if k=='dish':
        r=np.hypot(x-.5,y-.5)*2
        a=np.arctan2(y-.5,x-.5)
        base=tone((87,106,129),peen*.7+np.cos(a+1.4)*26-48*(1-r))
        base=mix(base,tone((29,36,41),peen),(.38-r)*34)
        base=mix(base,tone((28,32,38),peen),(r-.841)*48)
        base+=((61*np.exp(-((r-.78)/.038)**2))[:,:,None])
        return stud(base,.5,.5,.156)
    if k=='grate':
        band=((x*22)%1<.23)|((y*14)%1<.13)
        return tone((40,43,41),peen+band*97)
    if k in ('plate','yellow'):
        a=tone((164,118,43),peen-86*np.exp(-((edge-.042)/.016)**2))
        if k=='plate':
            for u in [.1,.9]:
                for v in [.09,.91]:a=stud(a,u,v,.04)
        return a
    if k in ('slab','stone'):
        dirt=grain(43,23)*.51+grain(12,8)*.42+grain(160,61)*.6+grain1*.46
        runoff=np.maximum(0,grain(128,4)-.5)*13
        val=21*dirt+1.1*peen-15*runoff/12
        if k=='stone':val+=-42*(1-y)**3+23*np.exp(-((y-.9)/.041)**2)
        else:val-=59*np.exp(-((x-.5)**2+(y-.5)**2)/.17)
        for a in (.215,.613,.873):
            val-=56*np.exp(-((x-a+grain(24,9)*.006+dirt*.002)/.003)**2)
        return tone((88,78,65),val)
    if k=='zinc':return tone((158,156,151),peen+damage*8)
    if k=='rail':return tone((129,133,124),peen+damage*7)
    if k=='shaft':
        val=peen+grain(50,130)*4+grain(9,137)*3.5
        for z in (.58,3.57,6.47,7.24,9.1):
            dz=abs(x*8.63+.54-z)
            val-=33*np.exp(-(dz/.175)**2)
        a=tone((36,43,32),val)
        return mix(a,tone((112,111,99),peen),np.maximum(damage-1.58,0))
    if k=='splice':
        a=tone((52,63,55),peen-44*np.exp(-((x-.5)/.072)**2)+23*(abs(x-.5)>.413))
        for b in np.arange(.0625,1,.125):a=stud(a,.5,b,.015,1/18)
        return a
    a=tone((44,52,42),peen+damage*3)
    a=mix(a,tone((147,146,131),peen),(.046-edge)*18*np.maximum(0,damage+1.2))
    if k in ('bogie','fascia'):
        for u in ([.133,.377,.623,.867] if k=='bogie' else [.05,.94]):
            a=stud(a,u,.54,.15,7)
    return a

if __name__=='__main__':
    WORK.mkdir(exist_ok=True,parents=True)
    rng=np.random.default_rng(29)
    atlas=np.zeros((SIZE,SIZE,3),dtype='uint8')
    for k,(u,v,w,h) in CHART.items():
        make(w,h)
        atlas[v:v+h,u:u+w]=np.clip(bake(k),4,252).astype('uint8')
    Image.fromarray(atlas[::-1]).save(WORK/'pylon.jpg',quality=90,subsampling=2,optimize=True)
