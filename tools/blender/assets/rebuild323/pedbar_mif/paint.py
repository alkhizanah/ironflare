"""Orange retroreflective sheet, coated steel, earth deposits and dipped rubber."""
import numpy as np
from pathlib import Path
from PIL import Image
dest=Path.home()/'ssd/tmp/ironflare-mif-067'
dest.mkdir(parents=True,exist_ok=True)
rng=np.random.default_rng(6722)
def noise(w,h):
    return np.array(Image.fromarray(rng.standard_normal((h,w)).astype('f')).resize((W,H),Image.Resampling.BICUBIC))
def canvas(w,h,rgb):
    global W,H,x,y,img,fine,mid,fields
    W,H=w,h
    y,x=np.indices((H,W),'f');x=(x+.5)/W;y=1-(y+.5)/H
    img=np.broadcast_to(np.array(rgb,'f'),(H,W,3)).copy()
    fine=noise(W,H);mid=noise(W//3,H//3);fields=noise(W//11,H//10)
def put(a,c):img[:]+=(np.array(c)-img)*np.clip(a,0,1)[:,:,None]
def add(a):img[:]+=a[:,:,None]
def g(a,r):return np.exp(-(a/r)**2)
def save(m):Image.fromarray(np.uint8(np.clip(img,1,254))).save(dest/(m+'.jpg'),quality=95,subsampling=0,optimize=True)
def dirt(k):
    flecks=fine*.5+mid*.72+fields*.46
    put((flecks+k-2.27)*1.8,[124,88,57])
    put((flecks+k-2.70)*1.8,[85,58,36])
canvas(1152,228,[212,201,189])
a=x*5-.403*y
put(((a%1)<.494)&(y>.016)&(y<.984)&(x>.009)&(x<.991),[226,52,2])
add(5*fine+2*mid+2*np.sin(551*x)*np.cos(103*y)-25*g(y,.025)+24*g(1-y,.011))
for q in [.056,.345,.816,.925]:
    stain=g(x-q,.025)*g(y-.142,.117)
    put(stain*(.38+.15*fine+.22*mid+.32*fields),[114,91,69])
dirt(.09+.55*g(y,.243))
save('Chevron')
for i in range(2):
    canvas(64,640,[232,222,210])
    add(3.5*fine+2*mid-30*g(x,.04)-12*g(1-x,.04))
    dirt(.03+1.67*g(y,.16+.031*i)+.66*g(y,.038))
    put(g(y,.052)*(.47+mid*.33),[107,76,44])
    save('Post'+str(i))
canvas(768,48,[233,225,215])
add(4*fine+3*mid-34*g(y,.071)+17*g(y-.907,.038))
dirt(.16+.7*g(x-.09,.046)+.79*g(x-.8,.057));save('Tube')
canvas(88,256,[222,211,199])
add(-42*g(y,.043)-49*g(1-y,.072)+4*fine-11*g(x,.129));dirt(.03)
save('Picket')
canvas(230,82,[54,50,49])
add(13*fine+7*mid+4*fields+15*g(y-.81,.06))
put(g(y,.19)*np.maximum(0,fine*.41+mid*.63+fields*.33+.21),[176,136,92]);save('Ballast')
canvas(144,148,[124,112,98]);add(15*fine+13*mid-19*g(y,.1)-20*g(1-y,.14));dirt(.93)
save('Socket')
canvas(160,124,[130,125,119]);r=np.hypot((x-.5)*1.28,y-.5)
q=np.arctan2(y-.5,(x-.5)*1.28)
hexagon=r*np.cos((q+np.pi/6)%(np.pi/3)-np.pi/6)
add(fine*11+mid*5+47*(y-.5)-37*g(y,.043)-19*g(x,.04)+31*g(y-.922,.039)-72*g(r-.362,.039)+43*g(r-.321,.024))
put(hexagon<.252,[162,159,153]);add(38*g(hexagon-.217,.023)-37*g(hexagon-.263,.022)+6*fine-26*g(r,.076));save('Clip')
canvas(96,96,[157,154,148]);add(fine*9+mid*7+47*(y-.5)-43*g(np.hypot(x-.5,y-.5)-.39,.03));save('Steel')
