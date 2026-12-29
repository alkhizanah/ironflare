"""Spangled zinc, clinch plates, granular recycled rubber and amber lenses."""
from pathlib import Path
import os
import numpy as np
from PIL import Image,ImageDraw
rng=np.random.default_rng(55017)
dst=Path(os.environ['TMPDIR'])/'construction_fence_mif'
dst.mkdir(exist_ok=True)
def noise(w,h,n,m):
    return np.array(Image.fromarray(rng.standard_normal((m,n)).astype('f')).resize((w,h),Image.Resampling.BICUBIC))
def im(d):
    return Image.fromarray(np.clip(d,1,255).astype('B'))
def bump(d,s):
    return np.exp(-(d/s)**2)
def zinc(w,h,c):
    # Sloping compressed facets of hot-dip spangle, then abrasion and dust.
    y,x=np.mgrid[0:h,0:w]
    best=np.full((h,w),1e9)
    a=np.zeros((h,w))
    for s,weight in [(6,10),(13,6)]:
        cols=w//s+4;rows=h//s+4
        pts=rng.uniform(.03,.97,(rows,cols,2))
        bright=rng.standard_normal((rows,cols))
        slope=rng.standard_normal((rows,cols,2))
        field=np.zeros_like(a)
        best.fill(1e9)
        for u in (-1,0,1):
            for v in (-1,0,1):
                i=y//s+v+1;j=x//s+u+1
                dx=x/s-(j-1)-pts[i,j,0];dy=y/s-(i-1)-pts[i,j,1]
                d=dx**2+dy**2
                field=np.where(d<best,bright[i,j]+(dx*slope[i,j,0]+dy*slope[i,j,1])*.74,field)
                best=np.minimum(d,best)
        a+=weight*field
    a+=7*noise(w,h,w,h)+9*noise(w,h,w//3,h//3)+5*noise(w,h,w//12,h//12)
    return a[:,:,None]+np.asarray(c)
metal=Image.new('RGB',(512,512))
y,x=np.mgrid[:512,:64]
for i,c in enumerate([(155,162,164),(161,167,169),(137,141,141),(61,65,64)]):
    surface=zinc(64,512,c)
    edge=np.minimum(x,63-x)
    fade=-65*bump(edge-2,2.8)+18*bump(edge-5,2.3)-34*bump(y-506,4)-38*bump(y-5,4)
    if i<2:fade-=18*bump(y-505,42)
    surface+=fade[:,:,None]
    if i<2:
        surface-=bump(y-505,28)[:,:,None]*[1,7,16]
    board=im(surface)
    draw=ImageDraw.Draw(board)
    for _ in range(32):
        ox,oy=rng.integers(4,57),rng.integers(9,501)
        draw.line((ox,oy,ox+rng.integers(-3,3),oy+rng.integers(1,17)),fill='#a89e8b' if rng.random()<.25 else '#c1c2bc')
    metal.paste(board,(64*i,0))
def stud(d,x,y,r):
    for dx,dy,size,color in [(0,4,1.28,'#4a4135'),(0,0,1.19,'#d8d6cd'),(0,0,1.11,'#777774')]:
        d.ellipse((x+dx-r*size,y+dy-r*size,x+dx+r*size,y+dy+r*size),fill=color)
    d.regular_polygon((x,y,r),6,rotation=12,fill='#91908a',outline='#e3e2d7',width=3)
    d.regular_polygon((x,y,r-4),6,rotation=12,fill='#9d9e9b',outline='#767774',width=2)
    d.ellipse((x-6,y-6,x+6,y+6),fill='#b1aea4',outline='#6c6962',width=1)
for i,base in enumerate([(160,162,154),(139,146,148),(166,170,171),(90,98,103)]):
    data=zinc(256,128,base)
    y,x=np.mgrid[:128,:256]
    d=np.minimum.reduce([x,y,127-y,255-x])
    data+=(-57*bump(d-3,4)+22*bump(d-9,3)-11*bump(y-112,12))[:,:,None]
    a=im(data)
    pen=ImageDraw.Draw(a)
    if i==0:
        for xx in (64,192):stud(pen,xx,64,25)
    if i==1:
        for xx in (33,223):stud(pen,xx,64,16)
    if i==2:
        pen.line((5,108,250,108),fill='#514f49',width=6)
        pen.line((4,113,250,113),fill='#e1ded4',width=4)
    if i==3:stud(pen,65,63,44)
    metal.paste(a,(256,128*i))
metal.save(dst/'Welded zinc.png')
# One full-width side and one top share the same dark rubber granulate.
y,x=np.mgrid[:128,:512]
rubber=Image.new('RGB',(512,256))
for i in range(2):
    noise_a=noise(512,128,512,128)
    n=4*noise(512,128,18,6)+6*noise(512,128,149,47)+10*noise_a+16*(noise_a>1.8)
    n-=9*bump(y-125,15)
    n+=12*bump(y-7,2)
    a=im(n[:,:,None]+([38,37,34] if i==0 else [46,43,38]))
    pen=ImageDraw.Draw(a)
    if not i:
        for pos in (112,400):
            pen.rounded_rectangle((pos-33,58,pos+33,86),4,fill='#1e1d1a',outline='#5b5344',width=2)
            pen.rounded_rectangle((pos-29,62,pos+29,82),2,fill='#8c5a1e',outline='#643904',width=2)
            for u in range(pos-26,pos+26,3):
                pen.line((u,78,u+3,65),fill='#a06c22')
            pen.line((pos-26,64,pos+26,64),fill='#ca8a39',width=2)
    rubber.paste(a,(0,i*128))
rubber.save(dst/'Ballast rubber.png')
