"""Paint folded strips, cold-rolled paneling, seals and glazing in local coordinates."""
from pathlib import Path
import numpy as np
from PIL import Image
dest=Path.home()/'ssd/tmp/ironflare-mif-050'
dest.mkdir(exist_ok=True,parents=True)
rng=np.random.default_rng(8364)
def noise(nx,ny):
    return np.asarray(Image.fromarray(rng.normal(size=(ny,nx)).astype('f')).resize((w,h),Image.Resampling.BICUBIC))
def canvas(width,height,rgb):
    global w,h,x,y,img
    w,h=width,height
    y,x=np.indices((h,w),dtype='f')
    x=(x+.5)/w;y=(y+.5)/h
    img=np.zeros((h,w,3),'f')+np.array(rgb,'f')
def shade(value):
    img[:]+=value[:,:,None]
def g(q,r):
    return np.exp(-(q/r)**2)
def save(name):
    Image.fromarray(np.uint8(np.clip(img,3,253))).save(dest/(name+'.jpg'),quality=94,subsampling=0,optimize=True)
def bolt(xx,yy,r,level=1):
    d=np.hypot((x-xx)*w,(y-yy)*h)
    shade(level*(55*g(d-r*.72,.16*r)-55*g(d-r,.15*r)-20*g(d,r*.5)+22*g(d-r*.5,r*.27)))
def chips(scale=1):
    p=noise(w//4,h//4)*.6+noise(w,h)*.35+noise(35,19)*.24
    wear=(p>1.57)*np.maximum(0,1-5*np.minimum.reduce([x,1-x,y,1-y]))
    shade(-scale*wear*62)
canvas(768,640,[197,196,196])
img[y>.748]=[82,100,111]
shade(noise(13,6)*2+noise(220,6)*2.3+noise(w,h)*2.5+noise(420,35)*1.3)
# Folded standing seams and narrower intermediate creases with drip stains.
for n in (6,12):
    d=(x*n+.5)%1-.5
    strength=1 if n==6 else .67
    shade(strength*(44*g(d+.014,.017)-41*g(d-.009,.014)-13*g(d-.026,.028)))
for i in range(1,6):
    for j in [.035,.714,.965]:bolt(i/6+.011,j,3,.66)
shade(-43*g(y,.031)-17*g(y,.10)-40*g(1-y,.028)-16*g(1-y,.07)-21*g(np.minimum(x,1-x),.029))
shade(-np.maximum(0,noise(118,8)-.6)*g(y-.03,.13)*11)
chips();save('Folded_panels')
for name,col,grain in [('Column',[61,65,69],8),('Zinc',[103,109,113],14),('Sky_trim',[117,148,166],8),('Safety',[255,189,3],6),('Enamel',[234,234,228],3),('Seal',[36,41,45],3),('Latch',[168,165,155],12)]:
    canvas(256,128,col)
    shade(noise(9,4)*grain*.45+noise(57,36)*grain*.6+noise(w,h)*grain)
    shade(22*g(y-.035,.025)-19*g(y-.94,.06)-12*g(x,.04)-10*g(1-x,.04))
    if name=='Sky_trim':
        shade(-25*g(y-.43,.045)+29*g(y-.37,.03)-14*g(y-.1,.03))
        for xx in [.025,.25,.5,.75,.975]:bolt(xx,.64,2.5)
    if name=='Zinc':
        shade(-22*g(y-.78,.06)+14*g(y-.85,.034))
        for xx in [.025,.975]:
            for yy in [.22,.65]:bolt(xx,yy,3)
    if name=='Safety':shade(-26*g(1-y,.23)+12*g(y-.22,.13))
    chips(1.55 if name=='Safety' else 1);save(name)
canvas(320,320,[99,114,120])
shade(14*(.5-y)+noise(7,5)*3+noise(18,14)*1.1+noise(2,2)*5)
shade(np.interp(y,[0,.16,.28,.6,.88,1],[9,5,-2,-6,1,6]))
for x1,x2,y1 in [(.015,.38,.34),(.38,.47,.49),(.55,.87,.42),(.87,1,.24)]:
    shade(-6*((x>=x1)&(x<x2)&(y>=y1)&(y<.895)))
shade(-23*g(np.minimum.reduce([x,1-x,y,1-y]),.035)+noise(w,h)*1.25)
save('Smoke_glass')
canvas(256,512,[115,135,147])
shade(3*noise(11,32)+noise(w,h)*2-25*g(y,.09)-21*g(1-y,.028)-13*g(np.minimum(x,1-x),.06))
for t in [.075,.5,.894]:
    a=(x<.034)&(abs(y-t)<.032)
    img[a]=[84,88,91]
    shade(a*(21*np.cos((y-t)*210)+47*g(x-.02,.005)))
for t in [.49,.548]:bolt(.889,t,3.3)
chips();save('Door')
canvas(480,384,[113,118,121])
shade(5*noise(11,9)+noise(w,h)*14)
shade(28*g((y*23+.5)%1-.5,.09)-39*g((y*23+.32)%1-.5,.11)-21*g((x*39+.5)%1-.5,.14))
save('Tread')
