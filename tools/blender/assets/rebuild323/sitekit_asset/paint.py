"""Local material recipes. Studio images are only used for comparisons."""
from pathlib import Path
import os,json,sys
import numpy as np
from PIL import Image
rng=np.random.default_rng(706832)
tmp=Path(os.environ['TMPDIR'])/'sitekit_asset'
stem=sys.argv[1]
charts={};palette=[];images=[]
def atlas(name,size,rough,metal=0):
    images.append(Image.new('RGB',size));palette.append((name,rough,metal))
def noise(w,h):
    return np.array(Image.fromarray(rng.standard_normal((max(1,int(h)),max(1,int(w)))).astype('f')).resize((W,H),Image.Resampling.BICUBIC))
def start(w,h,color):
    global W,H,x,y,a,fine,grit,patch
    W,H=w,h
    y,x=np.mgrid[:h,:w].astype('f')
    y=1-y/(h-1);x=x/(w-1)
    fine=noise(w,h);grit=noise(w/3,h/3);patch=noise(w/19,h/19)
    a=np.zeros((h,w,3),dtype='f')+np.array(color,dtype='f')
def add(q,c=(1,1,1)):
    a[:]+=np.asarray(q)[...,None]*np.asarray(c,dtype='f')
def blend(mask,color):
    a[:]+=(np.clip(mask,0,1)[...,None]*(np.asarray(color,dtype='f')-a))
def band(d,w):
    return np.exp(-np.square(d/w))
def edges(w=.012):
    return band(np.minimum.reduce([x,y,1-x,1-y]),w)
def surface(dust=.4):
    add(5*fine+3*grit+2*patch)
    add(edges()*12)
    wear=(.66*fine+.8*grit+.7*patch+edges()*1.3-2.05)*dust
    blend(wear,[185,157,121])
def end(name,l,t):
    im=images[-1]
    tile=Image.fromarray(np.minimum(255,np.maximum(0,a)).astype('uint8'))
    assert t+H<=im.height and l+W<=im.width
    charts[name]=(len(images)-1,(l+2)/im.width,1-(t+H-2)/im.height,(W-4)/im.width,(H-4)/im.height)
    im.paste(tile,(l,t))
def swatches(items,w=256,h=128,cols=4,offset=0):
    for i,(k,c) in enumerate(items.items()):
        start(w,h,c);surface();end(k,(i%cols)*w,offset+i//cols*h)
def bolt(xc,yc,r,ratio=1):
    u=(x-xc)/r;v=(y-yc)/r/ratio
    d=np.hypot(u,v)
    add(-70*band(d,1.4)+32*band(d-1,.12))
    blend(np.clip((1-d)*7,0,1),[98,89,78])
    add((v-u)*50*band(d-.76,.2)+fine*3*band(d,.8))
    add(-65*band(u-.3*v,.115)*band(d,.62))
def yellow(w,h,c,base=1.0):
    """Powder coat, exposed steel at folds, clay splash concentrated near base."""
    start(w,h,c)
    add(2.4*fine+1.8*patch+2*grit+1.2*noise(10,10))
    hem=np.minimum.reduce([x,1-x,y,1-y])
    add(17*band(hem-.006,.004)-22*band(hem-.014,.005))
    erosion=band(hem,.02)+.39*band(hem,.055)
    dirt=(.7*patch+grit*.32+fine*.52+noise(130,16)*.36+1.7)*base*band(y,.084)
    blend(dirt*.215,[99,67,28])
    abrasion=noise(w/5,h/5)*.84+noise(w/2,h/2)*.51+patch*.23+.25*fine+erosion*1.02+dirt*.54
    blend((abrasion-1.95)*1.15,[152,79,26])
    blend((abrasion-2.18)*2.8,[92,75,64])
    blend((abrasion-2.53)*3.6,[137,126,118])
    add(9*band(1-y,.08))
def zinc(w,h,c,sleeve=False):
    start(w,h,c)
    add(9*fine+9*grit+6*patch+4*noise(w/7,h/7)+noise(w/8,6)*3)
    rust=.47*patch+.51*grit+.25*fine+band(y,.026)*.65
    blend((rust-1.33)*1.4,[116,71,39])
    add(-22*band(1-y,.031)-20*band(y,.025))
    if sleeve:
        add(15*band(x-.16,.045)-20*band(x-.22,.032)-14*band(x-.65,.036))
    else:
        add(-14*band(x,.041)+24*band(x-.032,.014)-32*band(1-x,.05)+17*band(x-.967,.013))
exec((Path(__file__).parent/('paint_'+stem+'.py')).read_text())
for i,im in enumerate(images):
    if im.mode=='RGBA':im.save(tmp/f'{stem}-{i}.png')
    else:im.save(tmp/f'{stem}-{i}.jpg',quality=88,subsampling=0,optimize=True)
(tmp/f'{stem}.json').write_text(json.dumps((palette,charts)))
