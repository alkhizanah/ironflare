"""Baked roll marks, zinc spangle, dark tubular interiors and worn edge guards."""
import sys
from pathlib import Path
from PIL import Image
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'scaffold_mif'))
from materials import Bake,np

b=Bake('075')
x,y=b.tile(1024,116)
metals=[]
for i in range(5):
    patina=9*b.noise(128,9)+5*b.noise(18,32)+7*b.noise(256,18)
    d=np.minimum(x,1-x)
    patina+=50*np.exp(-d*620)-31*np.exp(-((d-.008)/.0018)**2)
    patina-=19*np.exp(-((np.abs(x-.5)-.383)/.009)**2)
    level=(145,136,157,139,150)[i]
    metals.append(b.metal([level+6,level,level-10])+patina[:,:,None])
b.save('Zinc',np.vstack(metals))
x,y=b.tile(448,128)
d=np.minimum(x,1-x)
intensity=11+103*np.exp(-d*75)+10*b.noise(17,32)*np.exp(-d*28)+4*b.noise(384,61)
b.save('Bore',np.stack([intensity*1.11,intensity,intensity*.84],axis=-1))
# The end washer is cut through. Both cylindrical surfaces continue to the
# opposite end, including the dark inner wall right behind the rolled rim.
x,y=b.tile(192,192)
r=np.hypot(x-.5,y-.5)*2
g=139+48*np.exp(-((r-.938)/.024)**2)-91*np.exp(-((r-.856)/.017)**2)+21*b.noise(164)+15*b.noise(21)
rim=np.clip(np.stack([g+11,g+3,g-9],axis=-1),1,255)
mask=(r<.965)&(r>.834)
Image.fromarray(np.dstack([rim,mask*255]).astype('uint8')).save(b.out/'Rim.png')
x,y=b.tile(512,96)
d=np.minimum(np.minimum(x,1-x)*512,np.minimum(y,1-y)*96)
steel=b.metal([84,80,78])+(-19*np.exp(-d/8)+45*np.exp(-((d-2.5)/1.72)**2))[:,:,None]
b.save('Channels',steel)
x,y=b.tile(112,192)
d=np.minimum(x,1-x)
b.save('Strap',b.metal([67,62,60])+(75*np.exp(-((d-.042)/.026)**2))[:,:,None])
x,y=b.tile(256,96)
ends=[]
for i in range(5):
    timber=b.wood([150,110,68],True)
    band=b.metal([157,144,127])
    rad=np.hypot((x-.913)*256,(np.abs(y-.5)-.30)*96)
    band+=((rad<4)*-87+(rad<2)*99-42*np.exp(-((x-.833)*248)**2))[:,:,None]
    ends.append(np.where((x>.831)[:,:,None],band,timber))
b.save('Endgrain',np.vstack(ends))
x,y=b.tile(1152,112)
boards=[]
for i in range(5):
    d=np.minimum(x,1-x)
    veneer=b.wood([[158,120,84],[150,115,80],[164,124,83],[151,112,76],[160,122,82]][i])
    edge=np.minimum(y,1-y)
    veneer+=(22*np.exp(-((edge-.069)/.015)**2)-69*np.exp(-edge*21))[:,:,None]
    guard=b.metal([155,144,135])+(32*np.exp(-((d-.026)/.0017)**2))[:,:,None]
    boards.append(np.where((d<.028)[:,:,None],guard,veneer))
b.save('Timber',np.vstack(boards))
