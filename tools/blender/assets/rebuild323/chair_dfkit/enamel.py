"""Bake the lift's zinc, cast iron, varnish, winter enamel and rubber into one atlas."""
import numpy as np
from PIL import Image
from layout010 import CHART,SIZE,WORK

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

def varnish(j):
    v=y+grain(13,7)*.009+grain(81,11)*.003
    value=grain(W,H)*11+grain(11,5)*8+grain(47,H)*12-10
    for _ in range(4):
        a,b=rng.uniform(.095,.905),rng.uniform(.08,.91)
        u=x-a;w=y-b
        d=np.hypot(6.3*u,w)+grain(162,21)*.003
        v+=w*np.exp(-(np.hypot(2*u,w)/.14)**2)
        value+=np.cos(d*175)*14*np.exp(-(d/.15)**2)-65*np.exp(-(d/.059)**2)
    growth=np.sin(v*212+np.sin(v*27)*3.6)
    value+=6*growth-18*np.exp(-((growth+.91)/.136)**2)
    value-=np.maximum(0,grain(28,77)-1.15)*32
    edge=np.minimum(y,1-y)
    value+=18*np.exp(-((edge-.123)/.034)**2)-77*np.exp(-(edge/.079)**2)
    out=tone([(157,95,43),(172,109,58),(163,98,51),(158,99,47)][j],value)
    for a in (.047,.953):out=stud(out,a,.5,.094,11.5)
    return out

def bake(k):
    if k.startswith('board'):return varnish(int(k[-1]))
    grit=grain(W,H)
    pits=grain(68,46)*.61+grit*.46+grain(27,11)*.45
    grainy=grit*7+grain(21,13)*5+grain(4,7)*3
    edge=np.minimum(np.minimum(x,1-x),np.minimum(y,1-y))
    if k=='snow':return tone((219,231,246),grit*8+grain(27,17)*3+grain(9)*4)
    if k=='braid':
        p=(y*9.4-3.2*x)%1
        return tone((118,116,109),grainy-63*np.exp(-((p-.21)/.135)**2)+49*np.exp(-((p-.58)/.155)**2)+9*np.sin(p*38))
    if k=='strand':
        d=np.hypot(x-.5,y-.5)
        wires=(np.hypot(((x*7)%1)-.5,((y*7+np.floor(x*7)*.5)%1)-.5)<.382)
        return tone((72,72,70),grainy+111*wires-60*(d>.442))
    if k=='pin':
        r=np.hypot(x-.5,y-.5)
        return tone((157,159,158),grainy*1.3+23*(y-x)+42*np.exp(-((r-.347)/.049)**2)-68*(r>.457))
    if k in ('sleeve','black','foot'):
        relief=14*np.sin(122*x) if k=='sleeve' else 7*np.sin(22*y)
        if k=='foot':relief=21*(np.cos(x*107)>.6)*np.exp(-((y-.5)/.46)**4)
        p=tone((33,33,38),relief+grainy*.68+24*np.exp(-((edge-.042)/.021)**2))
        if k=='foot':
            for u in [.081,.919]:p=stud(p,u,.5,.069,2.2)
        return p
    if k=='inset':
        t=tone((225,217,199),grainy*.77-21*np.exp(-edge*26)-15*np.maximum(0,pits-1.18))
        for u in (.051,.949):
            for v in (.119,.881):t=stud(t,u,v,.061,2.47,(143,137,124))
        return t
    if k=='pad':
        v=grainy*.56+grain(W,7)*3+grain(33,15)*3
        p=tone((33,48,43),v)
        p+=12*np.exp(-((edge-.02)/.015)**2)[:,:,None]
        f=y+.024*grain(134,9)+grit*.012
        return mix(p,tone((209,219,224),grainy),(f>.978)*.84)
    paint=k in ('fir','socket','strap')
    rgb=(41,65,55) if paint else (106,105,101) if k in ('iron','clamp') else (148,151,152)
    v=grainy*.74+grain(39,8)*3
    # Fine exposed-zinc specks, then ochre blooms in the deeper scratches.
    wear=pits+.23*grain(112,14)+.23*grain(43,63)
    v+=np.clip(wear-1.23,0,1)*17
    t=tone(rgb,v)
    t=mix(t,tone((164,153,130),grit*11),np.clip((wear-1.58)*4.6,0,1))
    t=mix(t,tone((125,75,43),grit*9),np.clip((wear-1.92)*5,0,1))
    if k=='iron':
        t+=(-33*np.exp(-edge*45)+33*np.exp(-((edge-.026)/.018)**2))[:,:,None]
    if k in ('clamp','socket','hinge','bracket','strap'):
        t+=(-35*np.exp(-edge*43)+27*np.exp(-((edge-.037)/.019)**2))[:,:,None]
        if k=='strap':
            for v in (.454,.882):t=stud(t,.5,v,.035,.153)
        elif k=='socket':
            for u in (.134,.866):t=stud(t,u,.535,.167,1.82)
        elif k=='clamp':
            t-=np.exp(-((y-.51)/.033)**2)[:,:,None]*62
            for u in (.2,.8):t=stud(t,u,.5,.21,1.94)
        else:t=stud(t,.5,.5,.234)
    return t

if __name__=='__main__':
    WORK.mkdir(exist_ok=True,parents=True)
    atlas=np.full((SIZE,SIZE,3),112,dtype='f')
    for i,(name,(u,v,w,h)) in enumerate(CHART.items()):
        rng=np.random.default_rng(670+i)
        make(w,h)
        atlas[v:v+h,u:u+w]=bake(name)
    Image.fromarray(np.clip(atlas[::-1],0,255).astype('uint8')).save(WORK/'lift.jpg',quality=94,subsampling=0)
