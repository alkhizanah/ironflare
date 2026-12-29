"""Paint 027 in system Python. Six evergreen sprays and three lifted powder
masks. The top drifts grow along the same fork network as the branches below."""
from pathlib import Path
from random import Random
from math import cos,sin,pi,hypot
from PIL import Image,ImageDraw,ImageFilter
import numpy as np

TEMP=Path.home()/'ssd/tmp/pine_dfkit'
W,H,SS=384,640,2


def tile(idx):
    species=idx%3
    rng=Random(127040+species)
    u=rng.uniform
    r=np.random.default_rng(27330+idx)
    def noise(w,h):
        a=r.normal(0.,1.,(h,w)).astype('f')
        return np.asarray(Image.fromarray(a).resize((W,H),Image.Resampling.BICUBIC))
    ink=Image.new('RGBA',(W*SS,H*SS))
    pen=ImageDraw.Draw(ink)
    cap=Image.new('L',(W,H))
    brush=ImageDraw.Draw(cap)
    def pos(p):return (int(p[0]*SS),int((H-p[1]-1)*SS))
    def scale(c,s):return tuple(min(255,max(0,round(k*s))) for k in c)
    def stroke(a,b,w,c):pen.line((pos(a),pos(b)),fill=c,width=max(1,round(w*SS)))
    def deposit(a,b,w0,w1):
        L=max(3,int(hypot(a[0]-b[0],a[1]-b[1])*.65))
        for i in range(L):
            t=i/L
            x=a[0]+(b[0]-a[0])*t;y=H-a[1]-(b[1]-a[1])*t
            q=(w0+(w1-w0)*t)*(.95+.079*sin(x*.132+y*.15))
            brush.ellipse((x-q,y-q,x+q,y+q),fill=255)
    def spray(a,b,radius,tone):
        dx,dy=b[0]-a[0],b[1]-a[1];L=hypot(dx,dy)
        nx,ny=-dy/L,dx/L
        stroke(a,b,3.8,(67,48,29))
        stroke(a,b,1.6,(113,79,38))
        bend=u(-4,4)
        layers=max(9,int(L*.61))
        for j in range(layers):
            t=(j+u(0.,.93))/layers
            x=a[0]+dx*t+nx*bend*sin(pi*t);y=a[1]+dy*t+ny*bend*sin(pi*t)
            q=radius*u(.72,1.22)*(.4+.6*min(1,t*9))*(1-.25*t*t)
            c=scale(tone,u(.65,1.21)*(1+.33*t))
            for side in (-1,1):
                w=q*side*u(.66,1.05)
                f=q*u(.39,1.42)
                px=x+nx*w+dx*f/L;py=y+ny*w+dy*f/L
                cx=(x+px)*.5;cy=(y+py)*.5
                v=u(.68,1.37)
                if j%7==0:tint=(114,111,61)
                else:tint=c
                pen.polygon([pos((x,y)),pos((cx-nx*v,cy-ny*v)),pos((px,py)),
                             pos((cx+nx*v,cy+ny*v))],fill=scale(tint,u(.69,1.33)))
                if j%4==0:stroke((cx,cy),(px,py),.49,scale(tint,1.36))
            stroke((x,y),(x+nx*q*.33+dx*q*.57/L,y+ny*q*.33+dy*q*.57/L),1.52,scale(c,u(.67,1.47)))
        if u(0,1)<.38:
            x,y=pos(b)
            pen.ellipse((x-3,y-5,x+3,y+4),fill=scale((135,96,45),u(.57,1.12)))
    phase=u(-3.,3.)
    def wood(t):
        return (W*.5+(.68*sin(t*12.+phase)+.36*sin(t*18))*sin(pi*t)*17,2+t*(H-30))
    for j in range(36):
        t=j/36
        a=wood(t);b=wood(t+1/36)
        stroke(a,b,13.5-10*t,(63,42,25));stroke(a,b,8-6*t,(93,62,36))
        stroke(a,b,1.45,scale((149,103,67),u(.65,1.2)))
    shoots=[]
    for j in range(19+species):
        side=(-1)**j
        t=.021+j/(19+species)*.881+u(-.012,.012)
        base=wood(t)
        width=u(115,156)*(1-.77*t**2)
        length=min(u(93,179)*(1-.37*t),H-53-base[1])
        def fork(q):
            return (base[0]+side*width*(q+.062*sin(pi*q)),base[1]+length*(q*.69+q*q*.31))
        f0,f1,f2=base,fork(.4),fork(1.)
        stroke(f0,f1,5.4,(63,45,31));stroke(f1,f2,3.2,(98,66,38))
        shade=u(.73,1.08)*(1.+.23*t)
        dark=scale([(49,56,40),(55,57,45),(61,66,49)][species],shade)
        for k in range(7):
            q=u(.132,.24)+k*.102
            start=fork(q)
            dy=u(54.,94.)*(1-.36*q)
            if k%2:
                x=start[0]+side*u(-13.,13.)
                y=start[1]+dy
            else:
                x=start[0]+side*min(u(32.,75.),170-abs(start[0]-W*.5))
                y=start[1]+dy*u(.07,.66)
            end=(x,min(y,H-28))
            shoots.append((start,end,u(10.,16.),dark))
        shoots.append((fork(.15),f2,u(11.,15.),scale(dark,1.21)))
        if idx>=3:
            damp=(.5 if idx<6 else 1.)
            if (j*11+species)%7 not in ((0,1,3) if idx<6 else (0,)):
                t1=(.37+.258*sin(j*47.43+species)+.21*damp)
                f3=fork(t1)
                deposit(f0,f3,damp*(38-10*t),damp*(19-5*t))
    for a,b,radius,c in shoots:spray(a,b,radius,c)
    spray(wood(.795),wood(1.),16.,(66,71,40))
    rgb=np.asarray(ink.resize((W,H),Image.Resampling.LANCZOS)).copy()
    dry=rgb.copy()
    if idx>=3:
        fullness=(.55 if idx<6 else 1.)
        for k in range(33):
            t=k/33
            if t>.81 or (idx<6 and t<.08):continue
            size=fullness*(.73+.23*cos(t*17))*(55-25*t)*min(1,(1-t)*3.31)
            size*=min(1,(.026+t)*9.1)
            deposit(wood(t),wood(t+.043),size,size*.95)
        Y,X=np.indices((H,W))
        warp=noise(33,47)*2.43+noise(96,141)*1.71+noise(W,H)*.82
        yo=np.clip(np.rint(Y+warp).astype('i'),0,H-1)
        xo=np.clip(np.rint(X+np.roll(warp,17,0)).astype('i'),0,W-1)
        alpha=np.asarray(cap.filter(ImageFilter.GaussianBlur(1.7)))[yo,xo].copy()
        alpha[:4]=0;alpha[-4:]=0
        def blur(d):return np.asarray(Image.fromarray(alpha).filter(ImageFilter.GaussianBlur(d))).astype('f')/255.
        soft=blur(7.);shelf=blur(3.)
        dot=np.roll(soft,-3,0)-np.roll(soft,3,0)+.69*(np.roll(shelf,-2,1)-np.roll(shelf,2,1))
        level=6*noise(26,40)+6*noise(89,137)+5*noise(W,H)+57*dot-33*(1.-soft)
        snow=np.clip(np.array([240,247,255])+level[:,:,None],0,255).astype('uint8')
        if idx>=6:
            rgb[:,:,:3]=snow;rgb[:,:,3]=alpha
        else:
            rgb[:,:,:3]=np.where((alpha>96)[:,:,None],snow,dry[:,:,:3]*(1.-.45*soft[:,:,None]))
            rgb[:,:,3]=np.maximum(alpha,dry[:,:,3])
    if idx<6:rgb[rgb[:,:,3]<11,:3]=[51,59,41]
    return Image.fromarray(rgb)


def bark():
    w,h=448,2048
    rng=np.random.default_rng(78361)
    def noise(a,b):
        return np.asarray(Image.fromarray(rng.normal(0,1,(b,a)).astype('f')).resize((w,h),Image.Resampling.BICUBIC))
    Y,X=np.indices((h,w),dtype='f')
    X/=w;Y/=h
    grain=noise(w,h)
    patch=noise(95,144)
    warp=noise(13,29)*.12+noise(33,96)*.083+noise(133,511)*.052+.028*grain
    x=X*21+warp+.18*noise(7,14)
    y=Y*50+noise(42,105)*.056+.021*patch
    def code(i,j):return np.sin(i*378.47+j*752.13+84.)*3514.8%1.
    a=np.zeros_like(x);b=a.copy()
    f0=np.full_like(x,8.);f1=f0.copy()
    for i in [-1,0,1]:
        for j in [-1,0,1]:
            p=np.floor(x)+i;q=np.floor(y)+j
            d=(x-p-.5-.74*(code(p,q)-.5))**2+(y-q-.5-.91*(code(p+77,q)-.5))**2
            a=np.where(d<f0,p,a);b=np.where(d<f0,q,b)
            f1=np.where(d<f0,f0,np.minimum(d,f1));f0=np.minimum(d,f0)
    margin=np.sqrt(f1)-np.sqrt(f0)
    plate=np.clip((margin-.027)*9,0,1)
    cinnamon=code(a,b+5)*.47+.29*patch+.22*noise(78,122)
    dry=noise(32,68)*.44+.55*patch+.3*noise(144,346)
    flake=np.clip((dry-.51)*2,0,1)
    base=np.array([127,106,94])+np.array([21,-3,-13])*cinnamon[:,:,None]
    base+=(np.array([29,34,31])*flake[:,:,None])
    edge=np.roll(plate,-1,1)-np.roll(plate,1,1)
    k=24*edge+17*grain+10*noise(164,261)+12*patch+27*(code(a,b)-.5)+11*noise(311,139)
    k-=18*np.exp(-np.abs(np.sin((x*1.7+.12*noise(63,111))*pi))*9.)
    out=base*(.38+.62*plate)[:,:,None]+k[:,:,None]
    out+=(np.array([-7,4,-9])*np.exp(-Y*24)[:,:,None])
    return Image.fromarray(np.clip(out,0,255).astype('uint8')[::-1])



if __name__=='__main__':
    TEMP.mkdir(exist_ok=True,parents=True)
    atlas=Image.new('RGBA',(3*W,3*H))
    for i in range(9):
        patch=tile(i)
        print(i,round((np.asarray(patch)[:,:,3]>95).mean(),3),flush=True)
        atlas.paste(patch,(i%3*W,i//3*H))
    atlas.save(TEMP/'fans.png')
    bark().save(TEMP/'scales.jpg',quality=93,subsampling=0)
