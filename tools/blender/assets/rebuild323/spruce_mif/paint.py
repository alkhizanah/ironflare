"""Norway spruce. Individual needle fans and drifts on the tops of boughs."""
from random import Random
from math import cos,sin,hypot,atan2,pi
from PIL import Image, ImageDraw
import numpy as np
from pathlib import Path
import os

root=Path(os.environ['TMPDIR'])/'spruce_mif'
root.mkdir(exist_ok=True)
rng=Random(3601)
u=rng.uniform
nr=np.random.default_rng(3642)
def shade(col,k,add=0):
    return tuple(max(0,min(255,round(v*k+add))) for v in col)

def shoot(tile):
    canvas=Image.new('RGBA',(1024,512))
    draw=ImageDraw.Draw(canvas)
    palette=[(63,80,47),(75,90,51),(58,75,49),(76,85,54),(74,86,52)]
    base=np.array(palette[tile])+np.array([-4,-13,1])
    def twig(p,q,r,curve,light,order):
        dx,dy=q[0]-p[0],q[1]-p[1]
        n=hypot(dx,dy)
        def axis(f):
            a=curve*4*f*(1-f)+sin(13*f)*n*.007
            return p[0]+dx*f-a*dy/n,p[1]+dy*f+a*dx/n
        N=max(8,round(n/18))
        for j in range(N):
            w=r*(1-.78*j/N)
            a,b=axis(j/N),axis((j+1)/N)
            draw.line((a,b),shade((83,56,34),u(.72,1.32)),width=round(w))
            draw.line(((a[0],a[1]-w*.32),(b[0],b[1]-w*.32)),(126,90,52),width=max(1,round(w*.19)))
        num=round(n/u(2.6,4.1))
        for j in range(num):
            t=j/num
            if t<(.067 if order else .14):continue
            a=axis(t)
            b=axis(t+.007)
            yaw=atan2(b[1]-a[1],b[0]-a[0])
            for orientation in (-1,1):
                theta=yaw+orientation*(u(.72,1.64)-.33*t)
                length=u(21,39)*(1.08-.045*order)*(1-.27*t**8)
                tip=(a[0]+length*cos(theta),a[1]+length*sin(theta))
                if not(6<tip[0]<1017 and 6<tip[1]<505):continue
                w=u(2.25,4.6)
                k=light*u(.70,1.23)*(.73+.43*t-.16*sin(theta))
                c=shade(base,k,3)
                draw.polygon([(a[0]+sin(theta)*w,a[1]-cos(theta)*w),
                              (a[0]-sin(theta)*w,a[1]+cos(theta)*w),tip],c)
                draw.line([a,tip],shade(c,1.16),width=2)
        x,y=q
        draw.ellipse([x-5,y-6,x+5,y+6],(135,95,42))
        draw.ellipse([x-4,y-6,x+3,y],(176,150,94))
        return axis
    # A pendant has a bare elbow at the parent branch. Three or four
    # long sprays hang from each side before the last extension. The short
    # side buds all turn toward the distal end, rather than fanning outward.
    pendulous=tile<3
    stem=twig((2,256),(974,u(233,269)),20,u(-18,21),u(.93,1.04),0)
    for sign in (-1,1):
        N=[3,3,4,6,5][tile]
        for i in range(N):
            f=.052+(i+u(.01,.40))*(.672 if pendulous else .781)/N
            a=stem(f)
            if pendulous:
                span=(220-i*43)*u(.87,1.07)
                reach=u(305,523)*(1-.25*f)
                bend=sign*u(16,37)
            else:
                span=u(139,210)*(1-.58*f)
                reach=u(138,246)*(1-.18*f)
                bend=-sign*u(6,20)
            x=min(978,a[0]+reach)
            y=max(47,min(465,a[1]+sign*span))
            light=u(.90,1.21)*(.88+.23*f)
            arm=twig(a,(x,y),12,bend,light,1)
            # Little opposed growth buds, at intervals on the older wood.
            count=(3 if i<2 else 1) if pendulous else int(tile==3)+1
            for k in range(count):
                t=u(.16,.28)+k*.147
                p=arm(t)
                x=min(957,p[0]+u(74,164))
                y=max(44,min(468,p[1]+sign*(u(36,73) if k%2==0 else u(-42,-15))))
                twig(p,(x,y),5,sign*u(-11,7),light*u(.82,1.13),2)
    return canvas.resize((512,256),Image.Resampling.LANCZOS)

def powder(tile):
    """Weighted central ridge with fingers flowing down the forked sprays."""
    y,x=np.indices((256,512),dtype='f')
    def noise(nx,ny):
        return np.array(Image.fromarray(nr.normal(0,1,(ny,nx)).astype('f')).resize((512,256),Image.Resampling.BICUBIC))
    grains=noise(512,256)
    # Joined lobes of powder with one intact spine. Round off the little
    # overhanging folds without cutting holes through its upper surface.
    a=x+noise(19,11)*2.6+noise(78,35)*.96+grains*.56
    b=y+noise(15,9)*2.1+noise(61,30)*1.23
    width=[54,42,46][tile-5]
    spine=127+6*np.sin(x*.022+tile)+4*np.sin(x*.043)
    ridge=1-((a-245)/230)**2-((b-spine)/width)**2
    for sign in (-1,1):
        for j in range(7):
            f=(j+u(.22,.76))/7
            run=u(31,73)
            reach=sign*u(39,87)*(.59+.41*sin(f*pi))
            x0=24+f*374
            dx=a-x0
            dy=b-spine-sign*9
            t=np.clip((dx*run+dy*reach)/(run**2+reach**2),0,1)
            radius=u(24,38)*(1-.40*t)
            lobe=1-((dx-run*t)**2+(dy-reach*t)**2)/(radius*radius)
            blend=np.clip(.5+.5*(lobe-ridge)/.55,0,1)
            ridge=ridge*(1-blend)+lobe*blend+.55*blend*(1-blend)
    ridge+=.076*noise(11,7)+noise(52,26)*.042+noise(123,61)*.044+.036*grains
    rim=np.clip(1-ridge*1.33,0,1)
    v=253+noise(9,4)*6+grains*4-11*np.abs(y-128)/128-rim*17
    col=np.stack([v-3,v,v+6,np.clip(ridge*740+133,0,255)],axis=-1)
    alpha=col[:,:,3]
    alpha*=np.clip((np.minimum.reduce([x,511-x,y,255-y])-3)/6,0,1)
    return Image.fromarray(np.uint8(col.clip(0,255)))

def atlas():
    a=Image.new('RGBA',(1024,1024))
    for i in range(8):
        a.paste(shoot(i) if i<5 else powder(i),((i%2)*512,(i//2)*256))
    arr=np.array(a)
    albedo=arr[:,:,:3]
    full=arr[:,:,3]>36
    for _ in range(5):
        for axis,d in [(0,1),(1,1),(0,-1),(1,-1)]:
            fill=np.roll(full,d,axis)&~full
            albedo[fill]=np.roll(albedo,d,axis)[fill]
            full|=fill
    albedo[~full]=(64,73,48)
    Image.fromarray(arr).save(root/'Pendulous spruce.png')
    print('Tile coverage', [round(float((arr[(i//2)*256:(i//2+1)*256,(i%2)*512:(i%2+1)*512,3]>88).mean()),3) for i in range(8)])

def bark():
    # Isolate the bark stream at the original offset. Changes to the
    # snow atlas must never shift the trunk's mineral flecks or fissures.
    nr=np.random.default_rng(3642)
    nr.normal(size=3*sum([512*256,12*8,28*15,132*66,20*10,130*65,45*25,129*64,18*11,9*4]))
    h,w=1024,512
    y,x=np.indices((h,w),dtype='f')
    def noise(nx,ny):
        a=nr.normal(0,1,(ny,nx)).astype('f')
        return np.asarray(Image.fromarray(a).resize((w,h),Image.Resampling.BICUBIC))
    def voronoi(gx,gy):
        X=(x+xoff)/gx
        Y=(y+yoff)/gy
        ix=np.floor(X).astype('i')
        iy=np.floor(Y).astype('i')
        rmat=nr.random((3,128,128)).astype('f')
        best=np.full_like(x,1e6)
        second=best.copy()
        val=np.zeros_like(x)
        for du in (-1,0,1):
            for dv in (-1,0,1):
                a=ix+du
                b=iy+dv
                rx,ry,rv=rmat[:,a%128,b%128]
                ds=((a+.1+.8*rx-X)**2+(.1+b+.8*ry-Y)**2)
                second=np.where(ds<best,best,np.minimum(ds,second))
                val=np.where(ds<best,rv,val)
                best=np.minimum(ds,best)
        return np.sqrt(second)-np.sqrt(best),val
    xoff=noise(11,15)*7+noise(55,70)*2+noise(121,225)*1.7+noise(287,484)
    yoff=noise(20,33)*9+noise(93,119)*5+noise(183,315)*2
    plate,hue=voronoi(30,69)
    chip,rust=voronoi(12,24)
    grain=noise(156,99)
    fine=noise(512,1024)
    patina=noise(55,67)
    cracks=(np.exp(-plate*12)*.67+np.exp(-chip*25)*.34)
    val=(.815+hue*.30+rust*.15+grain*.078+fine*.086+patina*.078-cracks)
    val+=np.clip((np.roll(plate,2,1)-plate)*1.24,-.20,.18)
    ochre=np.clip((rust*.68+hue*.42+patina*.14-.44)*3.9+fine*.1,0,1)
    c=np.array([128,117,102])+ochre[:,:,None]*np.array([28,-2,-16])
    c*=val[:,:,None]
    lichen=noise(23,41)+noise(122,243)*.48+fine*.29
    c=np.where((lichen>1.48)[:,:,None],(157+fine*19)[:,:,None]*np.array([1.02,1,.86]),c)
    c=np.where((lichen<-1.63)[:,:,None],c*np.array([.75,.91,.79]),c)
    c*=np.array([.704,.793,.856])
    # The bottom 15 cm hold darker, green-grey lichen and traces of soil.
    soil=np.clip((y/h-.848)*7+patina*.114+grain*.06,0,1)
    c*=1-soil[:,:,None]*np.array([.19,.19,.29])
    Image.fromarray(c.clip(15,245).astype('uint8')).save(root/'Spruce scales.png')

atlas()
bark()
