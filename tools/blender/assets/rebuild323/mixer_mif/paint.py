"""UV sheets for a portable mixer, with wear concentrated at the lip and bearings."""
from pathlib import Path
import numpy as np
from PIL import Image
dest=Path.home()/'ssd/tmp/ironflare-mif-065'
dest.mkdir(exist_ok=True,parents=True)
rng=np.random.default_rng(902)
gold=(255,161,1)
def start(w,h,rgb):
    global W,H,x,y,img,sand,pore,blot,r
    W,H=w,h
    y,x=np.indices((H,W),'f');x=(x+.5)/W;y=1-(y+.5)/H
    img=np.broadcast_to(np.array(rgb,'f'),(H,W,3)).copy()
    sand=noise(W,H);pore=noise(W//3,H//3);blot=noise(W//12,H//12)
    r=np.hypot(x-.5,y-.5)
def noise(w,h):
    return np.array(Image.fromarray(rng.normal(size=(h,w)).astype('f')).resize((W,H),Image.Resampling.BICUBIC))
def put(a,c):
    img[:]+=(np.array(c)-img)*np.clip(a,0,1)[:,:,None]
def add(a):img[:]+=a[:,:,None]
def g(x,w):return np.exp(-(x/w)**2)
def save(name):
    Image.fromarray(np.uint8(np.clip(img,1,254))).save(dest/(name+'.jpg'),quality=93,subsampling=0,optimize=True)
def bolt(cx,cy,r):
    d=np.hypot((x-cx)*W,(y-cy)*H)/r
    put(g(d,1.5),(64,43,28));put(d<1,(153,141,125))
    add(43*g(d-.84,.14)-47*g(d-.55,.17)-29*g(d,.31)+sand*4*g(d,.85))
def worn(factor=0):
    add(5*sand+5*pore+2*blot)
    chip=pore*.69+blot*.31+sand*.4+factor
    put((chip-1.25)*3,(128,91,45))
    put((chip-1.53)*3,(94,89,83))
    put((chip-1.81)*4,(192,185,171))
    put((sand*.84+pore*.46+blot*.29-1.82)*1.7,(218,213,197))
start(1024,512,gold)
edge=np.exp(-13*(1-y))
img[(y>.478),0]-=8
img[(y>.478),1]-=8
add(-20*g(y-.478,.033)-17*g(y-.011,.023)-10*g(y-.247,.009))
seam=((x*8+.5)%1)-.5+noise(62,84)*.003
add(-28*g(seam,.005)+34*g(seam-.006,.005))
put(g(seam,.007)*(.62+.6*pore),(190,179,148))
put(edge*(.73+noise(255,9)*.35+.21*blot),(125,105,80))
worn(edge*.75+g(seam,.008)*.48+.25*g(y-.249,.01))
save('Bowl')
start(384,240,[175,159,140])
add(10*sand+11*pore+7*blot+noise(149,6)*4)
img[:]*=(.65+.46*y)[:,:,None]
put((pore+.5*sand-1.22)*g(1-y,.2),(182,168,145))
save('Bore')
start(384,72,(103,95,84))
add(31*g(y-.08,.053)-31*g(y-.17,.039)-25*g(y-.88,.033)+35*g(y-.94,.031))
worn(.21)
bolt(.5,.5,5)
save('Band')
start(160,160,gold)
worn(.21)
add(-39*g(r-.46,.014)+27*g(r-.44,.009)-28*g(.5-r,.022))
for a in np.arange(8)*np.pi/4:bolt(.5+.394*np.cos(a),.5+.394*np.sin(a),4.5)
save('Plate')
start(256,176,gold)
worn(g(np.minimum.reduce([x,1-x,y,1-y]),.036)*.51)
save('Ochre')
start(224,224,gold)
for j in range(5):
    v=y-(.241+.13*j)
    d=np.hypot(np.maximum(abs(x-.5)-.28,0),v)
    put(g(d,.066),[109,66,16]);put(d<.052,[47,40,36])
    put((d<.041)&(v>-.013),gold);add(g(v-.024,.008)*52*(d<.04))
for i in [.095,.905]:
    for j in [.092,.908]:bolt(i,j,6)
worn(.08)
save('Cooling')
start(256,80,[87,82,79])
add(31*g(y-.037,.015)-18*g(y-.086,.025)+21*g(y-.964,.023))
worn(.17+g(y,.075)*.45+g(1-y,.06)*.25)
save('Frame')
start(256,144,[58,53,47])
d=np.abs((x*8+.5)%1-.5)
add(-22*g(y-.5,.027)-17*g(y-.27,.019)-17*g(y-.73,.019))
add(-23*g(d,.078)*((y<.46)|(y>.54))+10*g(d-.097,.052))
add(8*sand+7*pore+5*blot)
save('Rubber')
start(320,320,[59,53,48])
theta=np.arctan2(y-.5,x-.5)
add(13*g(r-.443,.018)-13*g(r-.42,.019)+8*g(r-.31,.011))
add(-19*g(np.sin(21*theta),.29)*g(r-.47,.036))
put(r<.294,[114,99,83])
put(r<.253,[72,64,58])
add(39*g(r-.266,.009)-38*g(r-.25,.015)+25*g(r-.20,.011))
for a in np.arange(4)*np.pi/2:bolt(.5+.146*np.cos(a),.5+.146*np.sin(a),8)
bolt(.5,.5,32)
add(sand*9+pore*6+blot*3)
save('Wheel')
