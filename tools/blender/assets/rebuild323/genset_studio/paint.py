"""Synthetic rolled steel, enamel, screen and working hardware. All paints are built in sRGB."""
from pathlib import Path
from PIL import Image, ImageDraw
import os
import numpy as np

out = Path(os.environ["TMPDIR"]) / "genset_studio"
out.mkdir(exist_ok=True)
r = np.random.default_rng(684)
def field(w,h):
    global x,y,W,H,grain
    W,H = w,h
    y,x = np.mgrid[0:h,0:w].astype("f")
    y /= h
    x /= w
    grain = r.standard_normal((H,W)).astype('f')
def noise(w,h=None):
    a = r.standard_normal((h or w,w)).astype('f')
    return np.array(Image.fromarray(a).resize((W,H),Image.Resampling.BICUBIC))
def dye(rgb,a):
    return np.float32(rgb)*a[:,:,None]
def mix(c,d,a):
    return c+(np.float32(d)-c)*np.clip(a,0,1)[:,:,None]
def store(name,c):
    Image.fromarray(np.clip(c,0,255).astype('uint8')).save(out/(name+'.png'))

def coat(key,color,heavy=False):
    f = 1+.025*noise(5)+.018*noise(23)+.022*grain+.009*noise(153,34)
    edge = np.minimum.reduce([x,y,1-x,1-y])
    at = np.exp(-edge*70)
    wear = noise(W//5,H//5)+.39*noise(W//12,H//12)+.23*grain
    scratches = np.abs(noise(W//24,H//29))-.028
    wear = np.maximum(wear,(noise(18)+1.24)*(scratches<0))
    scuff = wear+at*1.37+(.38 if heavy else 0)
    c = dye(color,f+.11*np.exp(-edge*158))
    c = mix(c,dye((216,149,70),1+.12*grain),.34*at+.23*noise(18,7)-.13)
    c = mix(c,(254,220,163),(np.roll(scuff,1,axis=0)-2.29)*3.6)
    c = mix(c,dye((88,63,43),1+.18*grain+.16*noise(34)),(scuff-2.34)*4.5)
    c = mix(c,dye((73,72,70),1+.2*grain),(scuff-2.65)*3)
    store(key,c)
field(768,640)
coat('Shell',(254,169,0))
field(512,640)
coat('Doors',(254,168,0))
field(512,128)
coat('Blade',(248,164,0))
coat('Rail',(253,163,0),True)
field(384,256)
for key,base,col in [('Black',(63,59,55),(117,70,37)),('Skid',(64,56,48),(115,75,47)),
                     ('Zinc',(149,139,126),(126,82,48)),('Face',(103,97,90),(62,47,40))]:
    mottling = .06*noise(15)+.063*noise(45)+.093*grain+.031*noise(84,7)
    edge = np.minimum.reduce([x,y,1-x,1-y])
    wear = noise(85,46)+.5*noise(27)+.48*grain+np.exp(-edge*19)*1.36
    c = dye(base,1+mottling+.44*np.exp(-130*edge))
    c = mix(c,dye(col,1+.27*grain),np.clip(wear-1.91,0,1))
    store(key,c)
field(384,384)
u,v=x*28,y*32
d=np.hypot((u+(np.floor(v)%2)*.5)%1-.5, (v%1-.5)*.88)
ring=1-.78*np.clip((.426-d)*28,0,1)+.51*np.exp(-((d-.444)/.038)**2)*(v%1>.5)
store('Screen',dye((59,53,47),ring*(1+.21*grain+.09*noise(17))))
store('Seal',dye((22,18,16),1+.11*grain))
field(256,256)
store('Display',dye((68,80,87),.9+.15*y+.04*grain+.041*noise(4,28)+.26*(x+.8*y<.52)))
for k,col in [('Amber',(229,125,0)),('Green',(72,89,73)),('Ivory',(212,183,156))]:
    store(k,dye(col,1+.043*noise(7)+.034*grain))
# Raised heads, pressed slots and shadows in the small hinge and keeper textures.
def screw(draw,x,y,r):
    for ox,oy,k,c in [(1,2,1.17,'#36291c'),(0,0,1,'#68635c'),(-1,-2,.85,'#e0d7c8'),(0,2,.7,'#a49a8f'),(0,0,.45,'#49423b')]:
        d=r*k
        draw.ellipse((x+ox-d,y+oy-d,x+ox+d,y+oy+d),fill=c)
    draw.line((x-r*.46,y+r*.24,x+r*.46,y-r*.24),fill='#302921',width=3)
for key,image in [('Hinge','Zinc'),('Plate','Face'),('Latch','Zinc')]:
    im=Image.open(out/(image+'.png')).resize((384,256))
    draw=ImageDraw.Draw(im)
    if key=='Hinge':
        draw.rectangle((150,0,230,255),fill='#56483a')
        for i in (0,87,174):
            for a,b,c in [(155,225,'#a1927f'),(162,218,'#b9afa0'),(175,190,'#ece5d5')]:
                draw.rectangle((a,i+2,b,i+83),fill=c)
        for u in (77,307):
            for v in (60,196):screw(draw,u,v,30)
    elif key=='Plate':
        for u in (16,368):
            for v in (17,239):screw(draw,u,v,10)
    else:
        screw(draw,195,189,39)
        screw(draw,194,66,34)
    if key in ('Hinge','Latch'):
        im=im.point(lambda q:round(q*.79))
    im.save(out/(key+'.png'))
im=Image.open(out/'Zinc.png').resize((256,90))
im=im.point(lambda q:round(q*.83))
d=ImageDraw.Draw(im)
d.rounded_rectangle((3,3,252,86),12,outline='#786958',width=6)
d.line((20,10,222,10),fill='#d5c7b5',width=5)
screw(d,202,45,29)
im.save(out/'Grip.png')
