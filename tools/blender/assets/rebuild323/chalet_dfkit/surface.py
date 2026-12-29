"""Fieldstone, carved timber, winter shutters and pine reflections, painted from seed."""
import math
import numpy as np
from PIL import Image,ImageDraw,ImageFilter
from layout011 import WORK,W,D,TOP,TILES,apertures

def chart(w,h):
    global X,Y,N,M
    N,M=w,h
    Y,X=np.indices((h,w),dtype='f')
    X/=N-1;Y/=M-1

def noise(n,m=None):
    a=rng.normal(0,1,(m or n,n)).astype('f')
    return np.asarray(Image.fromarray(a).resize((N,M),Image.Resampling.BICUBIC))

def rgb(c,v):
    return np.array(c,dtype='f')+v[:,:,None]

def mix(a,b,t):
    return a+(b-a)*np.clip(t,0,1)[:,:,None]

def bump(h,k=1):
    return .7*(np.roll(h,-k,1)-np.roll(h,k,1))+.87*(np.roll(h,k,0)-np.roll(h,-k,0))

def tag(i,j):
    return np.mod(np.sin(i*61.741+j*37.119+321.42)*1975.432,1.)

def granite(w,h,quoin=True):
    # Distorted, lightly coursed fieldstone. A weighted distance to the
    # two nearest sites creates one continuous irregular network of joints.
    fine=noise(N,M)
    grit=.79*noise(N//2,M//2)+.44*fine+noise(97,83)*.38
    sand=grit*.47+noise(61,43)*.26+noise(21)*.34
    x=(X*w+.022*noise(56,33)+.009*grit+.032*noise(11,9))/.635
    y=(Y*h+.012*noise(49,33)+.006*grit+.041*noise(9,12))/.383
    best=np.full_like(x,9);second=best.copy()
    a=np.zeros_like(x);b=a.copy()
    for dx in (-1,0,1):
        for dy in (-1,0,1):
            i=np.floor(x)+dx;j=np.floor(y)+dy
            u=abs(x-i-.5-(tag(i,j)-.5)*.52-.091*np.cos(j*1.63))
            v=abs(y-j-.5-(tag(j,i+9)-.5)*.392)
            metric=(u**2.67+v**2.67)**(1/2.67)
            mask=metric<best
            a=np.where(mask,i,a);b=np.where(mask,j,b)
            second=np.where(mask,best,np.minimum(metric,second))
            best=np.where(mask,metric,best)
    gap=(second-best)*.5
    seam=np.minimum(gap,.577-best*.85)
    delta=.037
    if quoin:
        row=Y*h/.461+.015*grit+.01*noise(45)
        width=.60+.206*(np.floor(row)%2)
        dist=abs(np.minimum(X,1-X)*w)-.006*grit
        seam=np.where(dist<width,np.minimum((width-dist)/.44,np.minimum(row%1,1-row%1)),seam)
        seam=np.where((dist>=width)&(dist<width+.024),.006,seam)
        a=np.where(dist<width,73,a);b=np.where(dist<width,np.floor(row),b)
    t1=tag(a+4,b);t2=tag(a,b+23)
    core=139+37*t1+6*noise(38)+18*sand+16*fine
    material=np.stack((core+8*t2,core-9*t2-3,core-21*t2-16),axis=-1)
    material+=((grit>1.28)*19-(fine<-1.72)*23)[:,:,None]
    # Lime mortar is slightly cooler than the ochre faces. A hollow seam
    # and a separate pale ledge keep the stone readable at oblique angles.
    mortar=rgb((123,115,106),sand*11+fine*13)
    r=seam-delta
    raised=np.clip((r+.011)*18,0,1)
    mixin=mix(mortar,material,np.clip(raised*2,0,1))
    light=bump(raised,2)*21+bump(raised)*26-26*np.exp(-(r/.018)**2)+10*np.exp(-((r-.046)/.021)**2)
    return mixin+light[:,:,None]

def timber(x,y,w,h,color,knots=8):
    # Deflect the grain and checks at live knots, fibre shadows below eaves.
    along=x*w
    across=y*h
    phase=across+.005*noise(14,11)+.002*noise(61,17)
    value=noise(17,11)*7+noise(93,M)*8+noise(22,M)*7+noise(N,M)*10
    for n in range(knots):
        dx=along-rng.uniform(.03,.98)*w;dy=across-rng.random()*h
        r=rng.uniform(.015,.041)
        d=np.hypot(dx*.58,dy+.001*noise(16,13))
        phase+=dy*.95*np.exp(-(np.hypot(dx*.195,dy)/(1.7*r))**2)
        value+=np.exp(-(d/(r*1.6))**2)*19*np.sin(d*477)-68*np.exp(-(d/(r*.72))**2)
        value-=33*np.exp(-((d-r)*187)**2)
    lines=np.sin(phase*334+2.7*np.sin(phase*38))
    value+=lines*5-16*np.exp(-((lines-.881)/.17)**2)
    value-=38*np.maximum(0,noise(14,M)+.45*noise(91,M)-1.34)
    return rgb(color,value)

def siding(w,h):
    line=Y*h/.32+.005*noise(39,16)
    row=np.floor(line)
    boards=timber(X,Y,w,h,(129,91,62),20)
    joint=line%1
    offset=24*(tag(row,47)-.51)+11*np.cos(row*7.9)
    tone=offset-62*np.exp(-(np.minimum(joint,1-joint)*13)**2)+22*np.exp(-((joint-.095)/.034)**2)
    tone-=12*np.exp(-((joint-.9)/.17)**2)
    return boards+tone[:,:,None]

def elevation(side):
    w=2*(D if side%2 else W)
    x=(X-.5)*w;z=Y*TOP
    stone=granite(w,TOP)
    if not side%2:
        stone=mix(stone,siding(w,TOP),z>3.38)
    shade=.17*np.exp(-z*2.7)+.15*np.exp(-abs(z-3.404)*5.6)
    shade+=.28*np.exp(-abs(z-TOP)*2.9)
    shade+=.11*np.exp(-np.minimum(X,1-X)*29)
    for typ,c,b,span,h in apertures(side):
        u=abs(x-c)-span*.5-(.676 if typ=='win' else .08)
        v=abs(z-b-h*.5+.031)-h*.5
        shade+=.31*np.exp(-10*np.hypot(np.maximum(0,u),np.maximum(0,v)))
        if typ=='win':
            shade+=.23*np.exp(-14*abs(z-b+.054))*np.clip(6*(span*.5+.21-abs(x-c)),0,1)
    if not side:shade+=.24*np.exp(-abs(z-3.32)*1.7)
    return stone*np.clip(1-shade,.38,1.)[:,:,None]

def ironhead(src,x,y,r,aspect):
    d=np.hypot((X-x)*aspect,Y-y)/r
    a=src*(1-.59*np.exp(-(d/1.32)**2))[:,:,None]
    return mix(a,rgb((75,67,58),noise(N,M)*9+28*(Y-y)/r+53*np.exp(-((d-.7)/.13)**2)),(1-d)*13)

def frost():
    rough=noise(N,M)*3+noise(213)*3+noise(56)*2.3
    wind=noise(9,21)*.29+noise(27,34)*.26+noise(63,77)*.17
    drift=wind+.091*noise(140,154)+.043*noise(267,336)
    return rgb((216,225,241),rough+10*wind+26*bump(drift,3)-20*np.maximum(-drift,0))

def pineglass():
    a=rgb((99,110,132),noise(7,11)*8+noise(41,45)*3+16*Y)
    # Draw glass reflections in the shape of an irregular treeline, behind
    # the four real sash openings. No photographed environment pixels.
    mask=Image.new('L',(N,M),0)
    pen=ImageDraw.Draw(mask)
    for k in range(19):
        u=rng.uniform(-26,N+26)
        h=rng.uniform(.423,.892)*M
        tone=int(rng.uniform(105,238))
        pen.line((u,0,u,h),fill=tone,width=2)
        for j in range(43):
            z=h*(1-(j+1)/46)
            r=rng.uniform(10,62)*(1-z/h)**.68
            for s in [-1,1]:
                p=(u+s*r,z-r*.59)
                pen.polygon([(u,z+8),p,(u+s*r*.48,z-r*.61),(u,z-6)],fill=tone)
    woods=np.asarray(mask.filter(ImageFilter.GaussianBlur(1.4))).astype('f')/255
    a=mix(a,rgb((20,28,36),noise(N,M)*4),woods)
    a+=np.clip(.6-Y,0,1)[:,:,None]*np.array([6,-5,-10])
    a*=np.clip(.71+.35*Y,.54,1.)[:,:,None]
    edge=np.minimum(np.minimum(X,1-X),np.minimum(Y,1-Y))
    a*=np.clip(.52+edge*6,.4,1.)[:,:,None]
    join=np.minimum(abs(X-.5),abs(Y-.5))
    oak=rgb((138,88,48),noise(N,M)*9+noise(9,17)*7)
    a=mix(a,oak*(.65+.43*np.exp(-((join-.012)/.004)**2))[:,:,None],join<.022)
    a=mix(a,oak*(.74+.33*np.exp(-((edge-.037)/.009)**2))[:,:,None],edge<.054)
    return a

def trim(key):
    edge=np.minimum(X,1-X)
    rim=np.minimum(edge,np.minimum(Y,1-Y))
    if key in ('pane','other'):return pineglass()
    if key=='ashlar':return granite(1.63,2.04,False)
    if key=='boards':return siding(3.17,9.94)
    if key=='snow':return frost()
    if key in ('post','pierced'):
        a=timber(Y,X,1.46,.39,(148,108,73) if key=='pierced' else (135,92,58),4)
        t=20*np.exp(-((edge-.073)/.045)**2)-26*np.exp(-edge*33)-44*np.exp(-np.minimum(Y,1-Y)*12)
        a+=t[:,:,None]
        if key=='post':
            for y in (.081,.916):
                a=ironhead(a,.5,y,.023,.179)
        return a
    if key in ('grain','oiled'):
        base=(139,95,61) if key=='grain' else (91,56,35)
        a=timber(X,Y,4.32,.38,base)
        d=np.minimum(Y,1-Y)
        return a+(-31*np.exp(-d*28)+18*np.exp(-((d-.063)/.028)**2))[:,:,None]
    if key=='end':
        d=np.hypot(X-.287,Y-.738)+noise(13)*.009+noise(51)*.002
        return rgb((120,80,47),noise(N)*9+np.sin(d*113)*15+np.sin(d*268)*6)
    if key in ('metal','pin'):
        a=rgb((59,52,47),noise(N,M)*8+noise(9)*6+noise(57,9)*5)
        if key=='pin':
            for p in (.085,.32,.91):a=ironhead(a,p,.5,.164,3.7)
        return a
    if key=='door':
        joint=(X*7+.003*noise(33,9))%1
        a=timber(Y,X,2.64,1.49,(133,86,49),12)
        a+=((tag(np.floor(X*7),13)-.5)*24-54*(joint<.053)+24*((joint>.053)&(joint<.089)))[:,:,None]
        return a*(1-.23*np.exp(-Y*7)-.31*np.exp(-edge*37))[:,:,None]
    if key=='leaf':
        a=rgb((58,78,46),noise(9,M)*6+noise(N,M)*6+noise(18,21)*3)
        v=abs(Y-.5)
        slat=((v-.037)/.4*11)%1
        slat=np.where(Y<.5,1-slat,slat)
        inner=np.minimum(edge-.107,np.minimum(v-.037,.438-v))
        shade=np.where(inner>0,.62+.54*(1-slat)-.49*(slat>.84)+.38*(slat<.125),1.)
        shade-=.33*np.exp(-abs(inner)*135)
        shade+=.17*np.exp(-abs(inner+.014)*222)
        wear=noise(71,77)+noise(N,M)*.36+.71*np.exp(-rim*56)>2.65
        res=mix(a*shade[:,:,None],rgb((155,123,79),noise(N,M)*7),wear)
        for b in (.093,.91):
            res=ironhead(res,.055,b,.011,.402)
        return res
    raise KeyError(key)

def save(a,name):
    Image.fromarray(np.clip(a[::-1],0,255).astype('uint8')).save(WORK/name,quality=91,subsampling=0)

if __name__=='__main__':
    WORK.mkdir(exist_ok=True,parents=True)
    walls=np.zeros((2048,2048,3),dtype='uint8')
    chart(1024,1024)
    for s in range(4):
        rng=np.random.default_rng(5330+s)
        a,b=s%2*1024,s//2*1024
        walls[b:b+1024,a:a+1024]=np.clip(elevation(s),0,255)
    save(walls,'walls.jpg')
    trim_map=np.zeros((1536,1536,3),dtype='uint8')
    for k,(name,(a,b,w,h)) in enumerate(TILES.items()):
        rng=np.random.default_rng(9273+k)
        chart(w,h)
        trim_map[b:b+h,a:a+w]=np.clip(trim(name),0,255)
    save(trim_map,'finish.jpg')
