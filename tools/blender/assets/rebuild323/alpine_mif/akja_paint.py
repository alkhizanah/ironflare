"""Paint the rescue sled's formed shell, winter hardware, webbing and upholstery."""
from pathlib import Path
import random
from PIL import Image, ImageDraw
import numpy as np

D = Path('/home/siduck/ssd/tmp/alpine_mif_akja')
D.mkdir(exist_ok=True)
R = np.random.default_rng(10971)
random.seed(6571)
U = random.uniform

def paper(w,h):
    global W,H,x,y
    W,H=w,h
    y,x=np.mgrid[0:h,0:w].astype('f')
    x/=w
    y/=h

def noise(w,h=None):
    a=R.normal(size=(h or w,w)).astype('f')
    return np.asarray(Image.fromarray(a).resize((W,H),Image.Resampling.BICUBIC))

def tint(c,a):
    return np.float32(c)*a[:,:,None]

def mix(c,d,f):
    return c+(np.float32(d)-c)*np.clip(f,0,1)[:,:,None]

def stain(q):
    return np.exp(-q*q)

def paint(name,p):
    Image.fromarray(np.clip(p,0,255).astype('uint8')).save(D/(name+'.jpg'),quality=94,subsampling=0)

def grazes(n):
    wear=Image.new('L',(W,H))
    d=ImageDraw.Draw(wear)
    for i in range(n):
        u,v=U(0,W),U(0,H)
        a=U(-.7,.7)+random.choice([0,0,0,1.1])
        size=U(1,7)**1.71
        dx,dy=np.cos(a)*size,np.sin(a)*size
        d.line([(u,v),(u+dx*.38,v+dy*.37+U(-1.3,1.3)),(u+dx,v+dy)],fill=random.randrange(40,230),width=random.choice([1,1,1,2]))
    return np.asarray(wear,dtype='f')/255.

def enamel():
    # UV follows from the belly over the lip into the wall. Each half includes
    # a long flank, both corner radii and one short flank.
    paper(1536,384)
    f=1+.041*noise(23,6)+.045*noise(107,31)+.025*noise(327,84)+.038*noise(W,H)
    scratches=grazes(1000)
    flake=noise(331,99)+.62*noise(785,213)+.35*noise(W,H)
    chipped=np.clip(flake-2.11,0,1)
    bottom=stain((y-.1)/.133)
    lip=stain((y-.505)/.032)
    f*=1-.42*bottom-.30*lip+.07*stain((y-.557)/.013)+.115*stain((y-.628)/.013)
    f*=1-.19*stain((y-.958)/.15)-.06*stain((y-.783)/.043)
    f*=1-.14*stain((y-.441)/.049)
    # Small scuffs follow the bend of the two shoulders.
    f*=1+.025*np.cos(y*270)+.027*noise(76,3)
    f*=1+.32*np.roll(scratches,1,0)
    # Iron oxide enamel darkens at compressed folds and edge returns.
    f*=1-.212*stain((y-.571)/.045)-.041*stain((y-.311)/.102)
    color=tint((180,77,41),f)
    fading=np.clip(.7*noise(22,6)+.41*noise(129,44)-.74,0,1)
    color=mix(color,tint((154,69,34),f),fading)
    wear=np.minimum(1,(.73+.41*bottom+.26*lip)*(chipped*2+scratches*1.34))
    color=mix(color,tint((63,36,27),f),wear)
    color=mix(color,tint((199,128,85),f),np.maximum(0,-flake-2.3)*.7)
    # Small windblown drifts cluster between the strap stays.
    grit=.010*noise(283,25)+.009*noise(W,H)+.007*noise(89,14)
    margin=.041+.027*noise(19,3)+.029*np.sin(42*x)+.018*noise(9,2)
    snow=np.clip((margin-np.abs(y-.680)+grit)*240,0,1)
    snow*=np.clip((y-.621)*85,0,1)*np.clip((.757-y+grit)*95,0,1)
    frost=1+.051*noise(188,47)+.045*noise(W,H)
    paint('Shell',mix(color,tint((230,240,250),frost),snow))

def canvas():
    # A sewn field of fine canvas over a soft, rounded pad.
    paper(512,1024)
    v=noise(13,21)*.031+noise(63,110)*.035+noise(W,H)*.059
    weave=.156*np.sin(x*705+y*121)*np.sin(y*1512-x*109)+.051*np.sin(y*1221)
    a,b=np.abs(x-.5)*.688,np.abs(y-.5)*1.576
    rx,ry=a-.176,b-.605
    r=np.hypot(np.maximum(rx,0),np.maximum(ry,0))+np.minimum(np.maximum(rx,ry),0)-.144
    f=1+v+weave+.063*np.sin(695*x+.4*np.sin(14*y))*np.cos(y*1374)
    f*=1-.17*np.clip((r+.062)*12,0,1)-.25*stain((r+.004)/.004)+.27*stain((r+.012)/.004)
    f*=1+.22*(np.cos((x+y)*484)>0)*stain((r+.022)/.0024)
    for p in [.5-.304/1.576,.5+.274/1.576]:
        f*=1-.54*stain((y-p)/.038)-.10*stain((y-p)/.071)
        f*=1+.055*np.sin(82*y+3*noise(8,12))*stain((y-p)/.067)
    paint('Canvas',tint((133,64,51),f))

def straps():
    paper(1024,128)
    f=1+.045*noise(75,17)+.095*noise(W,H)+.068*np.sin(x*1150)*np.cos(y*98)
    f*=1-.36*stain((y-.016)/.027)-.35*stain((y-.988)/.035)
    stitches=.59+.41*np.cos(559*x)
    f+=.60*stitches*(stain((y-.085)/.012)+stain((y-.915)/.012))
    for p in [.233,.715]:
        dx,dy=(x-p)/.033,(y-.5)/.34
        inside=(np.maximum(np.abs(dx),np.abs(dy))<1.06)
        cross=stain((np.abs(dx)-np.abs(dy))/.059)+stain((np.maximum(np.abs(dx),np.abs(dy))-1)/.053)
        f+=inside*cross*stitches*.49
    color=tint((58,58,63),f)
    paint('Harness',color)
    paper(192,160)
    d=np.minimum(np.minimum(x,1-x),np.minimum(y,1-y))
    steel=tint((177,173,165),1+.044*noise(92,7)+.044*noise(W,H)+.37*stain((d-.049)/.027)-.35*stain(d/.033))
    slot=(y>.173)&(y<.827)&(x>.147)&(x<.853)
    belt=tint((49,49,53),.87+.14*noise(W,H))
    paint('Clasp',mix(steel,belt,slot&(np.abs(x-.5)>.077)))

def hardware():
    paper(1024,96)
    v=noise(68,7)*.067+noise(W,H)*.09
    scratch=grazes(308)
    rust=np.clip(noise(132,11)+.6*noise(403,49)+noise(W,H)*.42-1.62,0,1)
    blade=mix(tint((37,38,41),1+v),tint((147,102,73),1+v),rust*.45+scratch*.53)
    frost=np.clip(noise(44,6)*.46+noise(160,31)*.67+noise(W,H)*.48+1.69*y**3-1.53,0,1)
    frost=np.clip(frost*1.75,0,1)
    blade=mix(blade,tint((200,206,216),1+v),frost)
    blade*= (1-.59*stain((y-.91)/.048))[:,:,None]
    blade+=tint((63,62,55),stain((y-.038)/.023)+stain((y-.949)/.035))
    paint('Runner',blade)
    paper(192,224)
    f=1+.084*noise(W,H)+.075*noise(21,27)
    k=np.minimum(x,1-x)
    plate=tint((51,52,54),f+.59*stain((k-.024)/.012))
    plate=mix(plate,tint((111,68,39),f),np.maximum(0,noise(32,28)+noise(W,H)*.43-1.65))
    for u,v in [(.27,.727),(.73,.727),(.5,.367)]:
        r=np.hypot(x-u,(y-v)*1.25)
        plate*=1-.71*stain(r/.17)[:,:,None]
        bolt=tint((128,113,93),f+.46*stain((y-v+.043)/.025)-.37*stain((y-v-.05)/.024))
        plate=mix(plate,bolt,(r<(.062 if v<.5 else .098)))
    paint('Rivet',plate)
    paper(192,192)
    f=1+.057*noise(13,6)+.071*noise(W,H)
    paint('Steel',tint((135,131,124),f))
    # Retaining clip, slot and darkened galvanized fold at the webbing ends.
    fold=tint((152,142,128),f*(1+.36*stain((y-.531)/.025)-.23*stain((y-.933)/.048)))
    belt=tint((50,48,45),f*(.78+.18*np.sin(x*283)))
    d=np.minimum(x,1-x)
    metal=mix(fold,belt,(d>.108)&(y<.474))
    paint('Retainer',metal)
    paint('Powder',tint((248,249,255),1+.064*noise(23)+.089*noise(W,H)))

if __name__=='__main__':
    enamel()
    canvas()
    straps()
    hardware()
