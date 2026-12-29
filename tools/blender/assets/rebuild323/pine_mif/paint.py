"""Winter pine. Individual needle fans and drifts on the tops of boughs."""
from random import Random
from math import cos,sin,hypot,atan2,pi
from PIL import Image, ImageDraw
import numpy as np
from pathlib import Path
import os

root=Path(os.environ['TMPDIR'])/'pine_mif'
root.mkdir(exist_ok=True)
rng=Random(2701)
u=rng.uniform
nr=np.random.default_rng(822)
def shade(col,k,add=0):
    return tuple(max(0,min(255,round(v*k+add))) for v in col)

def shoot(tile):
    canvas=Image.new('RGBA',(1024,512))
    draw=ImageDraw.Draw(canvas)
    palette=[(68,75,54),(80,85,50),(62,73,55),(81,86,59),(71,79,49)]
    base=np.array(palette[tile])+np.array([-1,-6,5])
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
        num=round(n/u(3,5))
        for j in range(num):
            t=j/num
            if t<(.067 if order else .14):continue
            a=axis(t)
            b=axis(t+.007)
            yaw=atan2(b[1]-a[1],b[0]-a[0])
            for orientation in (-1,1):
                theta=yaw+orientation*(u(.68,1.62)-.42*t)
                length=u(22,46)*(1.13-.10*order)*(1-.50*t**6)
                tip=(a[0]+length*cos(theta),a[1]+length*sin(theta))
                if not(6<tip[0]<1017 and 6<tip[1]<505):continue
                w=u(1.58,3.46)
                k=light*u(.70,1.23)*(.73+.43*t-.16*sin(theta))
                c=shade(base,k,3)
                draw.polygon([(a[0]+sin(theta)*w,a[1]-cos(theta)*w),
                              (a[0]-sin(theta)*w,a[1]+cos(theta)*w),tip],c)
                draw.line([a,tip],shade(c,1.16),width=2)
        x,y=q
        draw.ellipse([x-5,y-6,x+5,y+6],(135,95,42))
        draw.ellipse([x-4,y-6,x+3,y],(176,150,94))
        return axis
    stem=twig((2,256),(977,u(196,307)),24,u(-38,42),u(.83,1.02),0)
    for sign in (-1,1):
        N=rng.randint(7,10)
        for i in range(N):
            f=.064+(i+u(0,.6))*.855/N
            a=stem(f)
            span=u(126,218)*(1-.69*f*f)
            b=(min(968,a[0]+u(163,262)*(1-.33*f)),max(47,min(462,a[1]+sign*span)))
            light=u(.9,1.21)*(.87+.24*f)
            arm=twig(a,b,10,-sign*u(4,28),light,1)
            for k in range(3 if f<.55 else 2):
                t=u(.07,.23)+k*.236
                a=arm(t)
                x=min(960,a[0]+u(70,142))
                y=max(36,min(472,a[1]+span*sign*(u(.27,.59) if k%2==0 else u(-.23,.10))))
                twig(a,(x,y),6,sign*u(-14,16),light*u(.84,1.18),2)
    return canvas.resize((512,256),Image.Resampling.LANCZOS)

def powder(tile):
    """Weighted central ridge with fingers flowing down the forked sprays."""
    y,x=np.indices((256,512),dtype='f')
    def noise(nx,ny):
        return np.array(Image.fromarray(nr.normal(0,1,(ny,nx)).astype('f')).resize((512,256),Image.Resampling.BICUBIC))
    grains=noise(512,256)
    undulate=noise(12,8)
    a=x+noise(28,15)*4+noise(132,66)*1.4+grains*.9
    b=y+noise(20,10)*4+noise(130,65)*1.2
    ridge=1-((a-233)/213)**2-((b-127-6*np.sin(x*.034))/(58 if tile==5 else 49))**2
    for sign in (-1,1):
        N=11 if tile==5 else 9
        for j in range(N):
            f=(j+u(.12,.81))/N
            x0=25+f*375
            y0=128+sign*u(12,25)
            run=u(38,103)*(1-.23*f)
            rise=sign*u(38,92)*(.61+.39*sin(f*pi))
            # Uneven runs and widths separate the scallops and preserve gaps.
            width=u(15,31) if tile!=7 else u(13,24)
            t=np.clip(((a-x0)*run+(b-y0)*rise)/(run**2+rise**2),0,1)
            dist=((a-x0-run*t)**2+(b-y0-rise*t)**2)/(width*(1-.54*t))**2
            ridge=np.maximum(ridge,1-dist)
    # Crumbled deposits and needle points breaking through the windward edges.
    ridge+=.18*undulate+.13*grains+noise(45,25)*.20+noise(129,64)*.16
    ridge-=np.clip(noise(18,11)-1.13,0,1)*1.46
    rim=np.clip(1-ridge*1.33,0,1)
    v=245+noise(9,4)*8+grains*5-11*np.abs(y-128)/128-rim*23
    col=np.stack([v-5,v,v+12,np.clip(ridge*740+133,0,255)],axis=-1)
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
    Image.fromarray(arr).save(root/'Needles and powder.png')
    print('Tile coverage', [round(float((arr[(i//2)*256:(i//2+1)*256,(i%2)*512:(i%2+1)*512,3]>88).mean()),3) for i in range(8)])

def bark():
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
    yoff=noise(20,33)*12+noise(93,119)*5+noise(183,315)*2
    plate,hue=voronoi(32,98)
    chip,rust=voronoi(15,30)
    grain=noise(156,99)
    fine=noise(512,1024)
    patina=noise(55,67)
    cracks=(np.exp(-plate*12)*.67+np.exp(-chip*25)*.34)
    val=(.815+hue*.30+rust*.15+grain*.078+fine*.086+patina*.078-cracks)
    val+=np.clip((np.roll(plate,2,1)-plate)*1.24,-.20,.18)
    ochre=np.clip((rust*.68+hue*.42+patina*.14-.44)*3.9+fine*.1,0,1)
    c=np.array([128,117,102])+ochre[:,:,None]*np.array([39,-3,-21])
    c*=val[:,:,None]
    lichen=noise(23,41)+noise(122,243)*.48+fine*.29
    c=np.where((lichen>1.48)[:,:,None],(157+fine*19)[:,:,None]*np.array([1.02,1,.86]),c)
    c=np.where((lichen<-1.63)[:,:,None],c*np.array([.75,.91,.79]),c)
    c*=np.array([.747,.849,.924])
    # The bottom 15 cm hold darker, green-grey lichen and traces of soil.
    soil=np.clip((y/h-.848)*7+patina*.114+grain*.06,0,1)
    c*=1-soil[:,:,None]*np.array([.52,.35,.45])
    Image.fromarray(c.clip(15,245).astype('uint8')).save(root/'Pine plates.png')

atlas()
bark()
