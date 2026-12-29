"""Bake enamel chips, worn steel, fasteners and the dark perforated radiator core."""
from pathlib import Path
import os

import numpy as np
from PIL import Image, ImageDraw

D=Path(os.environ['TMPDIR'])/'mif-site059'
D.mkdir(exist_ok=True)
rng=np.random.default_rng(783)

def noise(n,m=0):
    return np.asarray(Image.fromarray(rng.standard_normal((m or n,n)).astype('f')).resize((w,h),Image.Resampling.BICUBIC))


def paint(key,base,dim=(256,128),metal=False):
    global w,h
    w,h=dim
    y,x=np.indices((h,w),dtype='f')
    x=(x+.5)/w
    y=(y+.5)/h
    n=rng.standard_normal((h,w)).astype('f')
    rust=metal or key=='Sill'
    wear=noise(w//4,h//4)*.68+noise(w//13,h//13)*.25+1.08*n
    margin=np.minimum(np.minimum(x,1-x)*w,np.minimum(y,1-y)*h)
    near=np.exp(-margin/8)
    dust=y**6
    field=2.7*noise(9)+1.65*noise(42,8)+1.9*noise(43)+n*4.5
    if metal:field*=1.67
    pic=base+(field-12*near-5*dust)[:,:,None]
    scars=(wear+2.1*near+.46*dust> (2.87 if rust else 3.3))
    if key in ('Roof','DoorA','DoorB','Paint','Sill','Lip','Edge','Silver','Pan','Pipe','Skid'):
        # Isolated chips have a slightly bright edge where enamel has curled.
        iron=[128,83,50] if metal else [76,59,37]
        mask=Image.new('L',dim,0)
        brush=ImageDraw.Draw(mask)
        for i in range(int(w*h*(.00145 if rust else .00075))):
            a,b=rng.uniform(0,w),rng.uniform(0,h)
            if i%3==0:b=rng.choice([0,h])+rng.normal()*6
            size=rng.exponential(.83)+.38
            brush.ellipse([a-size,b-size*.7,a+size,b+size*.7],fill=255)
            if i%6==0:
                brush.line([a,b,a+size*rng.uniform(1,6),b+rng.normal()*size],fill=174)
        weight=np.maximum(scars*.61,np.asarray(mask)/270*(.71+.12*n))
        pic+=np.maximum(np.roll(weight,1,axis=0)-weight,0)[:,:,None]*43
        pic+=weight[:,:,None]*(iron-pic)
    if key in ('Lip','Silver'):
        # The return at the top of each blade lies in the shadow of the grille.
        pic*=(1-.31*y**3+.24*np.exp(-((y-.065)/.044)**2))[:,:,None]
    if key in ('DoorA','DoorB','Paint','Sill','Roof','Edge'):
        pic*=(1-.10*near-.13*dust+.15*np.exp(-((margin-5)/1.8)**2))[:,:,None]
    if key=='Mesh':
        # Staggered small perforations catch a crescent of light at the rim.
        yy=y*48
        xx=x*41+.5*np.floor(yy)
        r=((xx%1-.5)**2+(yy%1-.5)**2)**.5
        pic=np.array([40,33,29])+(field*.6+13*np.sin(6.283*yy)-38*(r<.395))[:,:,None]
    if key in ('Hinge','Controls','Catch'):
        d=np.minimum.reduce([x,1-x,y,1-y])
        pic-=32*np.exp(-d*70)[:,:,None]
        if key=='Hinge':
            pic+=(36*np.exp(-((x-.47)/.045)**2)-48*np.exp(-((x-.55)/.026)**2)-34*np.exp(-((x-.40)/.018)**2))[:,:,None]
        for u in ([.17,.83] if key=='Hinge' else [.057,.943] if key=='Controls' else [.5]):
            for v in ([.19,.81] if key=='Hinge' else [.08,.92] if key=='Controls' else [.8]):
                dx,dy=(x-u)*w,(y-v)*h
                r=np.hypot(dx,dy)/(7 if key=='Controls' else 10)
                pic-=np.exp(-r*r*.7)[:,:,None]*99
                shade=115+field-4*dy-2*dx
                pic[r<.81]=np.stack([shade+7,shade,shade-8],axis=-1)[r<.81]
                pic[(np.abs(dy-.4*dx)<1)&(r<.6)]*=.35
    if key=='Display':
        box=np.minimum(np.minimum(x,1-x)*w,np.minimum(y,1-y)*h)
        pic=np.where((box>8)[:,:,None],np.array([77,94,102])+(13*y+field*.19+8*np.exp(-((x-.75+y*.16)/.12)**2))[:,:,None],pic)
        pic[(box>4)&(box<6)]+=55
    if key in ('Amber','Ivory','Green'):
        pic[np.minimum.reduce([x,1-x,y,1-y])<.10]*=.26
    Image.fromarray(np.clip(pic,2,255).astype('uint8')).save(D/(key+'.jpg'),quality=91,subsampling=0,optimize=True)


for key,dim in [('Paint',(768,448)), ('DoorA',(420,544)),('DoorB',(420,544)),('Roof',(896,384)),('Edge',(912,48)),('Sill',(960,96)),('Lip',(480,64))]:
    paint(key,{'Lip':[255,188,43],'Sill':[249,165,0],'Roof':[238,175,64]}.get(key,[255,173,1]),dim)
for key,base,dim in [('Skid',[72,64,57],(976,68)),('Pan',[71,64,60],(720,52)),('Pipe',[65,60,55],(240,152)),('Zinc',[152,140,124],(128,96)),('Silver',[177,166,155],(440,64)),('Hinge',[141,128,113],(112,96)),('Catch',[134,121,111],(96,136)),('Controls',[124,121,115],(288,200))]:
    paint(key,base,dim,True)
for key,base,dim in [('Rubber',[19,15,13],(96,96)),('Mesh',[55,47,42],(560,640)),('Bezel',[55,47,43],(320,48)),('Amber',[226,139,1],(48,48)),('Green',[96,110,96],(48,48)),('Ivory',[215,196,173],(48,48)),('Display',[30,28,24],(256,80))]:
    paint(key,base,dim)

# Share one atlas per surface finish. Leave extrapolated margins for minification.
from json import dumps
def pack(name,groups):
    width=1536
    x=y=height=0
    layout={}
    for key in groups:
        tile=Image.open(D/(key+'.jpg'))
        w,h=tile.size
        if x+w+12>width:
            y+=height
            height=x=0
        layout[key]=[x+6,y+6,w,h]
        x+=w+12
        height=max(height,h+12)
    height=(y+height+15)//16*16
    atlas=Image.new('RGB',(width,height))
    for key,(x,y,w,h) in layout.items():
        tile=Image.open(D/(key+'.jpg'))
        margin=np.pad(np.asarray(tile),((6,6),(6,6),(0,0)),mode='edge')
        atlas.paste(Image.fromarray(margin),(x-6,y-6))
        layout[key]=[name,x/width,1-(y+h)/height,w/width,h/height]
    atlas.save(D/(name+'.jpg'),quality=91,subsampling=0,optimize=True)
    return layout

mapping = pack('Enamel',['Roof','DoorA','DoorB','Paint','Sill','Edge','Lip','Amber','Green','Ivory'])
mapping.update(pack('Steel',['Mesh','Skid','Pan','Pipe','Zinc','Silver','Hinge','Catch','Controls','Bezel','Rubber','Display']))
(D/'map.json').write_text(dumps(mapping))
