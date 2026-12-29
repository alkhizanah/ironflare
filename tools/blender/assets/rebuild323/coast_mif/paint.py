"""Bake trowel relief, salty plaster, stains and woodwork to a single UV atlas."""
from layout import *
import sys
import numpy as np
from PIL import Image
def set_grid(w,h):
    global W,H,x,y
    W,H=w,h
    y,x=np.mgrid[0:h,0:w].astype('f')
    x=(x+.5)/w
    y=1-(y+.5)/h

def noise(u,v=None):
    v=v or u
    data=rng.normal(size=(int(v),int(u))).astype('f')
    return np.asarray(Image.fromarray(data).resize((W,H),Image.Resampling.BICUBIC))
def sat(v):return np.clip(v,0,1)
def c(q):return np.asarray(q,dtype='f')
def blend(rgb,col,mask):
    rgb+= (c(col)-rgb)*mask[...,None]
def rgb(base,l):
    return c(base)+np.broadcast_to(l,(H,W))[...,None]
def trowel():
    h=.95*noise(W/6,H/6)+.48*noise(W/2,H/2)+.19*noise(W,H)
    dy,dx=np.gradient(h)
    return (dy-dx)*12+noise(W,H)*2.8+noise(W/20,H/18)*3.1+noise(9,8)*3.2

def facade_paint(k,i):
    span,_,h,ops=facade(k,i)
    X=(2*x-1)*span
    Z=y*h
    fine=noise(W,H)
    rough=noise(45,34)+.75*noise(110,97)+.42*fine
    grad=noise(11,12)+rough*.22
    wall=rgb((228,218,198) if k in (219,215) else (229,224,215),trowel())
    wall-=c([18,25,33])*sat(.48-.95*Z+.04*grad)[...,None]
    # Pocks along the soft foot, isolated salt blooms and exposed stone.
    near=span-np.abs(X)
    damp=(Z-.075-.13*grad-.03*rough+.18*near)
    damp=np.minimum(damp,((X-rng.uniform(-1.8,1.8))/.41)**2+((Z-.09)/.24)**2-1+.41*rough)
    edge=sat(-damp*16)
    rock=rgb((170,150,121),fine*10+rough*7+grad*6)
    joints=np.minimum((Z+.03+rough*.006)%.16,(X+np.floor((Z+.03)/.16)*.2+.008*rough)%.32)
    rock-=28*sat((.016-joints)*120)[...,None]
    blend(wall,rock,edge*.87)
    wall-=sat(.051-abs(damp))[:,:,None]*360
    if k in [213,216,218,210]:
        blend(wall,rgb((67,109,131),trowel()+grad*4),sat((.23-Z+rough*.009)*98)*(1-edge*.80))
    elif k==206:
        level=.59+.1*noise(13,2)+rough*.052+.13*np.exp(-near*3)
        blend(wall,rgb((111,126,116),rough*8+fine*9),sat((level+.21-Z)*5.3))
        blend(wall,rgb((42,78,92),rough*8+grad*6),sat((level-Z)*14))
        wall-=sat((.36-Z)*2.5)[...,None]*29
    shade=1-.14*np.exp((Z-h)*15)-.06*np.exp(-near*13)
    runoff=noise(95,7)+rough*.3
    for u in drains(k,i):
        d=h-Z
        t=sat((1.53-d)*.86+.08*grad)*np.exp(-abs(X-u+.007*rough)*8)
        wall-=c([36,42,46])*(t*sat(.8+runoff*.31))[...,None]
    # Painted contact shade for the reveals, lifted leaves and sills.
    for typ,u,v,w,b,r in ops:
        dx=abs(X-u)-w*.5
        dz=abs(Z-v-b*.5)-b*.5
        d=np.maximum(dx,dz)
        shade-=.155*np.exp(-abs(d)*24)
        if typ=='w':
            sh=np.maximum(abs(dx-.25)-.2,dz)
            shade-=.24*np.exp(-np.maximum(0,sh)*14)
        shade-=.27*np.exp(-abs(Z-v+.075)*13)*np.exp(-np.maximum(0,dx-.09)*18)
        if v>.5:
            stain=np.exp(-abs(dx-.056)*15)*np.exp(-abs(Z-v)*2.2)*(Z<v)*sat(.65+.18*runoff)
            wall-=c([24,31,34])*stain[...,None]
    return wall*shade[...,None]

def surface(k,tag):
    paint=c(variants[k][2])
    lime=trowel()
    edge=np.minimum(np.minimum(x,1-x),np.minimum(y,1-y))
    coarse=noise(9,8)
    grit=noise(W,H)
    minerals={'lime':(224,219,208),'trim':(232,225,211),'recess':(169,157,142),
      'sandstone':(193,175,148),'clay':(174,85,50),'vault':(204,198,183),
      'tar':(38,36,33),'blue':(39,85,142),'landing':(180,164,142)}
    if tag in minerals:
        return rgb(minerals[tag],lime*(.55 if tag=='tar' else 1)+coarse*3.5)
    if tag in ('paint','stile','door','panel','timber','slat'):
        grain=noise(102,4)+.62*noise(200,12)+.33*grit
        if tag=='slat': grain=grain.T
        base={'paint':paint*.87,'door':paint*.87,'stile':paint,'slat':paint*1.05,
              'panel':paint*.96,'timber':(140,102,69)}[tag]
        out=rgb(base,grain*6+coarse*6+grit*2.4)
        # Scraped edges and occasional grain-aligned brush streaks.
        d=.022-edge+.009*grain+.007*coarse
        blend(out,(196,161,113),sat(d*48)*.73+sat(grain-2.5)*.31)
        if tag=='door':
            a=x*7%1
            out-=sat((.038-a)*54)[...,None]*34
            out+=sat((.032-abs(a-.965))*49)[...,None]*15
            out*=(.95-.25*np.exp(-y*9)-.32*np.exp((y-1)*11))[...,None]
        if tag=='panel':out*= (.66+.34*sat(edge*13))[...,None]
        if tag=='slat':out*= (.94+.17*np.exp(-y*25)-.42*y**3-.27*np.exp(-edge*38))[...,None]
        if tag=='timber':out-=sat(grain-1.4)[...,None]*32
        return out
    if tag in ('iron','gold','hinge'):
        out=rgb((198,143,68) if tag=='gold' else (63,56,48),lime*.96+coarse*11+grit*3)
        blend(out,(146,85,48),sat(coarse*.62+grit*.31-.5)*.59)
        if tag=='hinge':
            for u in (.18,.73):
                r=((x-u)**2+((y-.5)*.28)**2)**.5
                out+=((sat((.051-r)*180)*(y-.5)*178)-sat((.013-abs(r-.054))*110)*38)[...,None]
        return out
    if tag=='glass':
        out=rgb((28,39,45),grit*1.5+coarse*2)
        sky=sat((y-.52-.08*noise(9,2)-.022*noise(65,3))*14)
        blend(out,rgb((84,105,128),coarse*4+noise(7,24)*2),sky*.78)
        blend(out,(149,137,105),sat((.022-abs(x-.68))*65)*.45)
        return out*(.63+.37*sat(edge*8))[...,None]
    if tag=='lamp':return rgb((246,200,125),coarse*3-58*np.exp(-edge*18))
    if tag=='grille':return rgb((42,49,51),lime*.3+16*np.sin(y*37))
    if tag in ('green','pink'):
        return rgb((77,102,40) if tag=='green' else (196,24,87),coarse*14+grit*7+45*y-22)
    seam=np.minimum((x*6)%1,(y*6)%1)
    return rgb((194,181,161),lime+coarse*5-37*sat((.028-seam)*49)-26*np.exp(-edge*20))

def save(k):
    global rng
    rng=np.random.default_rng(18711+k)
    atlas=Image.new('RGB',(2048,1024))
    def put(a,u,v):
        atlas.paste(Image.fromarray(np.clip(a,0,255).astype('uint8')),(u,v))
    set_grid(512,512)
    for i in range(4):put(facade_paint(k,i),512*(i%2),512*(i//2))
    set_grid(256,256)
    for i,m in enumerate(tiles):put(surface(k,m),1024+256*(i%3),256*(i//3)) if i<12 else None
    # Use the last two columns for the smaller hardware and roof swatches.
    set_grid(128,128)
    for i,m in enumerate(tiles[12:]):put(surface(k,m),1792+128*(i%2),128*(i//2))
    atlas.save(TMP/f'{k}.png',compress_level=1)
if __name__=='__main__':
    TMP.mkdir(parents=True,exist_ok=True)
    for a in sys.argv[1:]:save(int(a))
