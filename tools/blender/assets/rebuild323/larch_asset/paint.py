"""A custom 2k by 1k larch atlas. No photography or reference samples are embedded."""
from pathlib import Path
import math,random,os
from PIL import Image,ImageDraw
import numpy as np

TMP=Path(os.environ['TMPDIR'])/'larch_asset'
TMP.mkdir(exist_ok=True)
atlas=Image.new('RGBA',(2048,1024),(85,94,49,0))
rng=np.random.default_rng(190678)

def bark():
    # Interlocking plates separate along older ochre phloem. Several fracture
    # scales are required to carry the pattern down to a 14-pixel-wide trunk.
    w,h=512,1024
    def grain(i,j):
        m=rng.normal(size=(j,i)).astype('f')
        return np.asarray(Image.fromarray(m).resize((w,h),Image.Resampling.BICUBIC))
    def tint(a,b,f):
        return a+(np.float32(b)-a)*np.clip(f,0,1)[...,None]
    fy,fx=np.mgrid[:h,:w].astype('f')
    x=fx/w;y=fy/h
    rough=grain(330,500)
    grit=grain(w,h)
    a=x+.014*grain(12,9)+.004*grain(55,68)+.0018*rough
    b=y+.006*grain(19,44)+.0021*grain(56,109)+.001*grit
    def plates(nx,ny):
        cell=rng.uniform(.08,.92,(ny+8,nx+8,3)).astype('f')
        u=a*nx;v=b*ny
        i=np.floor(u).astype(int);j=np.floor(v).astype(int)
        d=np.zeros_like(u)+10;e=d.copy();shade=d.copy()
        for di in (-1,0,1):
            for dj in (-1,0,1):
                q=cell[(j+dj)%ny,(i+di)%nx]
                d2=((u-(i+di+q[...,0]))**2+(v-(j+dj+q[...,1]))**2)**.5
                e=np.minimum(e,np.maximum(d2,d))
                shade=np.where(d2<d,q[...,2],shade)
                d=np.minimum(d,d2)
        return np.float32(e-d),shade.astype('f')
    cracks,age=plates(12,26)
    checks,chip=plates(39,59)
    base=tint(np.float32([121,101,89]),(193,177,162),.22+.56*age+.2*chip+.17*grain(41,78))
    base=tint(base,(200,120,63),1.1-.89*age+grain(8,15)*.41-cracks*2.8)
    base=tint(base,(88,56,37),1.34-10.3*cracks)
    base=tint(base,(49,37,32),.98-cracks*21+.19*grain(39,54))
    dy,dx=np.gradient(np.minimum(cracks,.18))
    light=1+np.clip((dy-dx)*3,-.36,.44)+.126*grit+.094*rough-.24*(checks<.066)
    light+=.095*grain(101,207)+.09*grain(27,19)
    base*=light[...,None]
    base=tint(base,(206,202,173),.92*grain(25,47)+.45*rough-1.58)
    base=tint(base,(82,86,49),.62*grain(28,41)+.18*grit+np.maximum(0,(y-.933)*14)-1.39)
    # Subtle branchwood strip has smaller, smoother flaking than the bole.
    base[:,398:,:]=.65*base[:,398:,:]+.35*np.float32([123,69,41])
    base*=np.float32([.774,.756,.744])
    base[:,398:,:]*=.89
    base=tint(base,(73,76,43),np.clip((y-.881)*7.5,0,.83)*(.86+.32*rough))
    return Image.fromarray(np.uint8(np.clip(base,0,255))).convert('RGBA')

def needles(variant):
    rand=random.Random(7309+variant*41)
    u=rand.uniform
    S=2
    im=Image.new('RGBA',(384*S,512*S))
    draw=ImageDraw.Draw(im)
    def line(a,b,color,width):
        draw.line((a[0]*S,a[1]*S,b[0]*S,b[1]*S),color,max(1,int(width*S)))
    def ink(rgb,k):
        return tuple(max(1,min(255,round(c*k))) for c in rgb)
    def rosette(x,y,a,r,light):
        # Short, soft, radially arranged needles emerge from each spur.
        hue=u(-6,8)
        for _ in range(rand.randint(12,19)):
            t=a+u(-1.94,1.94)
            l=r*u(.61,1.134)
            dx=math.sin(t)*l
            dy=-math.cos(t)*l
            base=(x,y);k=u(.64,1.25)*light
            tip=(x+dx,y+dy)
            c=(102+hue,120,65-hue*.48)
            w=u(2.37,4.51)
            line(base,tip,ink(c,k*.82),w)
            line((x+dx*.45,y+dy*.45),tip,ink(c,k*1.19),w*.60)
    def axis(t):
        return (192+math.sin(4.5*t+variant)*10*t+math.sin(19*t)*2.8*t,507-466*t)
    def rib(start,end,thickness):
        line(start,end,(89,56,35),thickness)
        line((start[0]-1,start[1]),(end[0]-1,end[1]),(148,89,46),thickness*.42)
    for i in range(25):
        rib(axis(i/25),axis((i+1)/25),7.8-i*.167)
    tint=(.80,.87,.94,.99,1.045,1.125,1.198,1.27)[variant]
    for i in range(13+variant%3):
        f=.113+i*.053+u(-.022,.022)
        sx,sy=axis(f)
        sign=(-1)**(i+variant)
        reach=u(84,159)*(1-.56*f**2)
        rise=min(u(54,152)*(1-.26*f),sy-42)
        hook=u(8,29)
        def p(t):
            return (sx+sign*(reach*t+4*math.sin(t*8.5)),
                    sy-rise*t+hook*math.sin(math.pi*t)+3*math.sin(t*11))
        steps=rand.randint(7,12)
        level=tint*u(.79,1.11)*(.82+.32*f)
        for j in range(steps):
            t=(j+1)/steps
            a,b=p(j/steps),p(t)
            rib(a,b,4.2-2.55*t)
            rosette(*b,sign*u(.31,1.04),u(15,28),level*(.88+.24*t))
            if j==3 or (j==5 and i%3):
                x,y=b
                for q in range(1,6):
                    if y<54:break
                    new=(x+sign*u(-3,6),y-u(10,18))
                    rib((x,y),new,2.8-q*.23)
                    rosette(*new,sign*.24,u(13,24),level*1.05)
                    x,y=new
    for i in range(30):
        t=.148+i*.0292
        rosette(*axis(t),0,u(15,29),tint*(.72+.45*t))
    # The basal rachis is aligned to the wood anchor at bottom centre.
    im=im.resize((384,512),Image.Resampling.LANCZOS)
    px=np.array(im)
    px[:4,:,3]=0;px[:,:4,3]=0;px[:,-4:,3]=0
    px[px[:,:,3]==0,:3]=(81,93,47)
    return Image.fromarray(px)
atlas.paste(bark(),(0,0))
for j in range(8):
    atlas.paste(needles(j),(512+(j%4)*384,(j//4)*512))
atlas.save(TMP/'Larix.png',compress_level=4)
