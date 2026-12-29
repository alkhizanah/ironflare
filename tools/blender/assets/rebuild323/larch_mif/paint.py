"""Original atlas of eight Larix shoots, and flaking bark with grey lichen."""
import os
from pathlib import Path
from math import sin,cos,pi,hypot,atan2
from random import Random
import numpy as np
from PIL import Image, ImageDraw

root=Path(os.environ['TMPDIR'])/'larch_mif'
root.mkdir(exist_ok=True)
rng=Random(10843)
u=rng.uniform
nr=np.random.default_rng(721)

def shade(col,k,add=0):
    return tuple(max(0,min(255,round(v*k+add))) for v in col)

def sprays():
    atlas=Image.new('RGBA',(1024,1024))
    for tile in range(8):
        # Packs of short leaves radiate from individual spurs along fine twigs.
        panel=Image.new('RGBA',(1024,512))
        draw=ImageDraw.Draw(panel)
        green=[(92,111,53),(109,124,54),(82,104,48),(115,133,63),
               (99,119,56),(80,98,52),(116,139,61),(125,146,68)][tile]
        def shoot(p,q,curve,r,age,order):
            dx,dy=q[0]-p[0],q[1]-p[1]
            n=hypot(dx,dy)
            def axis(t):
                a=curve*t*(1-t)*4 + sin(10*t)*sin(pi*t)*n*.009
                return p[0]+t*dx-a*dy/n,p[1]+t*dy+a*dx/n
            pieces=max(6,round(n/23))
            for j in range(pieces):
                a=axis(j/pieces)
                b=axis((j+1)/pieces)
                w=r*(1-.76*j/pieces)
                draw.line([a,b],shade((116,75,44),u(.86,1.13)),width=round(w))
                draw.line([(a[0],a[1]-w*.28),(b[0],b[1]-w*.28)],
                          (168,117,64),width=max(1,round(w*.23)))
            num=round(n/u(15,24))
            for j in range(num+1):
                t=(j+u(-.25,.21))/num
                if t<(.13 if order==0 else .04) or t>1:continue
                a=axis(t)
                b=axis(t+.01)
                angle=atan2(b[1]-a[1],b[0]-a[0])
                colour=shade(green,.948*(.68+t*.39)*age*u(.84,1.15))
                scale=u(.7,1.28)*(1.03-.13*order)
                # Rosettes, with an ochre bud and fine pale-lit tips.
                for i in range(rng.randint(10,19)):
                    theta=angle+u(-2.25,2.25)
                    size=u(22,61)*scale
                    tip=(a[0]+cos(theta)*size,a[1]+sin(theta)*size)
                    if not(7<tip[0]<1016 and 7<tip[1]<504):continue
                    w=u(2.05,3.99)
                    rgb=shade(colour,u(.79,1.19)-sin(theta)*.18,5)
                    draw.polygon([(a[0]+sin(theta)*w,a[1]-cos(theta)*w),
                                  (a[0]-sin(theta)*w,a[1]+cos(theta)*w),tip],rgb)
                    draw.line([a,tip],shade(rgb,1.09),width=3)
                if rng.random()<.27:
                    draw.ellipse((a[0]-3,a[1]-4,a[0]+3,a[1]+3),(146,113,59))
            return axis

        axis=shoot((4,256),(958,u(187,318)),u(-45,45),16,.95,0)
        for side in [-1,1]:
            n=rng.randint(5,8)
            for j in range(n):
                f=(j+u(-.25,.24))/n
                t=.115+f*.82
                a=axis(t)
                span=(1-.66*f*f)*u(118,211)
                b=(min(953,a[0]+u(105,262)*(1-.3*f)),max(54,min(458,a[1]+side*span)))
                light=(1.12 if side==-1 else .92)*u(.87,1.17)
                stem=shoot(a,b,u(-29,29),9,light,1)
                if j<n*.74 and rng.random()<.55:
                    c=stem(u(.3,.55))
                    d=(min(c[0]+u(96,141),963),max(53,min(452,c[1]+u(-.18,.74)*side*span)))
                    shoot(c,d,u(-12,12),6,light,2)
        atlas.paste(panel.resize((512,256),Image.Resampling.LANCZOS),(512*(tile%2),256*(tile//2)))
    # Extrude RGB beyond the cutout. Alpha remains antialiased and is tested in the material.
    arr=np.array(atlas)
    arr[:,:,:3]=np.clip(arr[:,:,:3].astype(float)+np.array([10,6,13]),0,255)
    colour=arr[:,:,:3]
    full=arr[:,:,3]>37
    for _ in range(6):
        for axis,d in [(0,1),(1,1),(0,-1),(1,-1)]:
            fill=np.roll(full,d,axis)&~full
            colour[fill]=np.roll(colour,d,axis)[fill]
            full|=fill
    colour[~full]=(90,109,50)
    Image.fromarray(arr).save(root/'Larix summer shoots.png')
    print('alpha coverage',np.mean(arr[:,:,3]>90))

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
    plate,hue=voronoi(34,69)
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
    c*=np.array([.903,.964,1.014])
    # The bottom 15 cm hold darker, green-grey lichen and traces of soil.
    soil=np.clip((y/h-.848)*7+patina*.114+grain*.06,0,1)
    c*=1-soil[:,:,None]*np.array([.52,.35,.45])
    Image.fromarray(c.clip(15,245).astype('uint8')).save(root/'Larix scales.png')

sprays()
bark()
