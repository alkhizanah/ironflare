"""Baked pressing profiles, individual chips, swaged edges, end grain and nailheads."""
from pathlib import Path
import os
from PIL import Image,ImageDraw
import numpy as np
out=Path(os.environ['TMPDIR'])/'drums_mif'
out.mkdir(exist_ok=True)
rng=np.random.default_rng(5407)
def field(w,h,n,m):
    return np.asarray(Image.fromarray(rng.normal(size=(m,n)).astype('f')).resize((w,h),Image.Resampling.BICUBIC))
def image(data):
    return Image.fromarray(np.clip(data,0,255).astype('B'))
def raised(a,s):
    return np.exp(-(a/s)**2)
def coating(i,base):
    width,height=640,256
    y,x=np.mgrid[:height,:width]
    z=1.02-(y-3)*.87/249
    noise=lambda n,m:field(width,height,n,m)
    fine,grain,shade=noise(640,256),noise(187,89),noise(17,8)
    drips=noise(199,4)
    grime=1.2*fine+1.4*grain+1.4*shade+1*drips
    for _ in range(64):
        xx=rng.uniform(0,width)
        yy=rng.choice([3,88,168,247])+rng.uniform(-3,3)
        dx=x-xx-noise(9,16)*.37
        grime-=rng.uniform(10,43)*raised(dx,rng.uniform(.45,1.35))*np.exp(-abs(y-yy)/rng.uniform(12,60))*(y>yy)
    seam=x-(72,225,377,524)[i]
    grime+=12*raised(seam-.9,.61)-23*raised(seam,.72)
    wear=0
    # Warm glancing edge, a fine occluded return and a softer shoulder.
    for zz,k in ((.161,.88),(.44,1.),(.725,1.),(1.013,.78)):
        d=(z-zz)/k
        grime+=36*raised(d-.004,.005)+9*raised(d-.015,.013)-31*raised(d+.008,.004)-18*raised(d+.014,.014)
        wear+=raised(d,.008)
    edge=raised(z-.15,.027)+raised(z-1.02,.022)
    grime-=edge*15
    color=np.array(base)[None,None,:]+grime[:,:,None]
    ox=np.clip((grain*.53+fine*.71+shade*.23+wear*.92+1.08*edge-2.28)*2,0,1)
    color=color*(1-ox[:,:,None])+np.array([85,51,32])[None,None,:]*ox[:,:,None]
    im=image(color)
    draw=ImageDraw.Draw(im)
    for _ in range(201):
        xx,yy=rng.integers(5,631),rng.integers(5,246)
        if rng.random()<.64:yy=int(rng.choice([5,86,169,248])+rng.normal()*1.15)
        ll=rng.choice([1,2,2,3,4])
        draw.line((xx-1,yy+1,xx+ll,yy),fill='#663a22',width=1)
        if rng.random()<.64:draw.line((xx,yy,xx+ll-1,yy-1),fill='#b9afa0',width=1)
    return im
def cover(i,c):
    y,x=np.mgrid[:256,:256]
    r=np.hypot(x-127.5,y-127.5)
    d=123-r
    a=field(256,256,256,256)*3+field(256,256,46,48)*2+field(256,256,9,9)*2
    a+=15*raised(d-7,2)-39*raised(d-1,3)-14*raised(d,8)+.9*np.cos(r)
    col=np.broadcast_to(np.array(c,dtype=float),(256,256,3)).copy()+a[:,:,None]
    im=image(col)
    draw=ImageDraw.Draw(im)
    for _ in range(67):
        px,py=rng.integers(3,253,2)
        draw.line((px,py,px+int(rng.choice([0,1,2])),py+1),fill='#72523b' if rng.random()<.5 else '#ada599')
    for xx,radius in [(42,20),(213,12)]:
        for u,v,r,fill in [(2,3,radius+3,'#523925'),(0,0,radius+1,'#baaa94'),(0,0,radius,'#534e44'),(0,0,radius-2,'#978b76')]:
            draw.ellipse((xx+u-r,128+v-r,xx+u+r,128+v+r),fill=fill)
        draw.regular_polygon((xx,128,radius-3),6,fill='#786f62',outline='#dfd5b9',width=1)
        draw.line((xx-radius*.45,128,xx+radius*.45,128),fill='#33291f',width=3)
    return im
atlas=Image.new('RGB',(1024,1024))
for i,base in enumerate([(118,57,40),(208,140,0),(67,93,112),(125,123,113)]):
    atlas.paste(coating(i,base),(0,256*i))
    atlas.paste(cover(i,base),(640,256*i))
y,x=np.mgrid[:128,:128]
r=np.hypot(x-63.5,y-63.5)
a=4*field(128,128,128,128)+6*field(128,128,24,24)+22*np.cos(r*.85)*raised(r-44,16)
a+=36*raised(r-47,3)-64*raised(r-41,3)-60*raised(r-53,1.5)-47*raised(y-64,6)*(abs(x-64)<24)
plug=image(np.array([146,134,118])+a[:,:,None])
draw=ImageDraw.Draw(plug)
draw.regular_polygon((64,64,40),6,fill='#786859',outline='#ddd3b8',width=7)
draw.regular_polygon((64,64,26),6,fill='#443d35',outline='#b3a290',width=4)
draw.line((39,64,88,64),fill='#d6c0a2',width=6)
atlas.paste(plug,(896,0))
a=5*field(128,128,128,128)+4*field(128,128,10,10)-50*raised(y-118,9)+42*raised(y-11,5)
atlas.paste(image(np.array([127,113,94])+a[:,:,None]),(896,128))
atlas.save(out/'Rolled enamel.png')

# Timber runs lengthwise along each photographed face. Distort individual
# bands around knots and ghost the dark earlywood around the fork openings.
timber=Image.new('RGB',(512,512))
for i in range(8):
    w,h=512,64
    y,x=np.mgrid[:h,:w]
    noise=lambda n,m:field(w,h,n,m)
    growth=y*1.65+noise(3,4)*1.55+noise(6,11)*.68
    value=7*noise(90,63)+8*noise(512,64)+6*noise(11,42)+5*noise(12,4)
    for _ in range(3):
        ax,ay=rng.uniform(0,w),rng.uniform(0,h)
        dx=x-ax;dy=y-ay
        k=np.hypot(dx/2,dy)
        growth+=10*np.exp(-k/16)
        value-=30*raised(k-7,1.9)+41*raised(k,5)
    value+=7*np.sin(growth)+6*np.sin(.58*growth)-22*raised(y-62,2)+20*raised(y-2,1.7)
    if i==7:
        k=np.hypot((x-20)*.28,y+42)
        value+=10*np.sin(k*2.4)+16*noise(288,60)+8*noise(32,12)
    color=[(157,119,84),(141,103,68),(166,131,93),(152,116,85),(136,97,64),(119,87,60),(98,70,44),(139,99,63)][i]
    if i<4:value-=25
    if i==7:value-=9
    im=image(np.array(color)+value[:,:,None])
    draw=ImageDraw.Draw(im)
    if i<4:
        for x0 in (35,256,477):
            for y0 in (11,55):
                xx,yy=x0+rng.integers(-4,5),y0+rng.integers(-1,2)
                draw.ellipse((xx-3,yy-2,xx+3,yy+2),fill='#644a31')
                draw.ellipse((xx-2,yy-2,xx+2,yy+1),fill='#423c33',outline='#968171')
    if i==7:
        for j in range(3):
            tile=np.asarray(im.crop((128*(1+j),0,128*(2+j),64))).astype(float)
            sy,sx=np.mgrid[:64,:128]
            rings=np.hypot(sx-rng.uniform(-15,155),.47*sy+28)
            ring=7*np.sin(.87*rings+noise(25,9)[:,:128]*.32)
            tile+=((1-j)*6+ring)[:,:,None]
            small=image(tile)
            pen=ImageDraw.Draw(small)
            for _ in range(10):
                px=rng.integers(3,121)
                length=rng.integers(4,36)
                y0=rng.choice([1,62])
                pen.line((px,y0,px+rng.integers(-3,4),length if y0==1 else 63-length),fill='#5b4029',width=1)
            im.paste(small,((j+1)*128,0))
        draw.line((1,14,122,14),fill='#44331e',width=2)
        draw.line((1,48,122,48),fill='#4a3323',width=2)
    timber.paste(im,(0,i*h))
# The ends of the nine bearing blocks are darker than the deck.
timber.save(out/'Pallet pine.png')
