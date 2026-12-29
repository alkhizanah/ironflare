from pathlib import Path
import os
import numpy as np
from PIL import Image
rng=np.random.default_rng(202653)
def canvas(w,h=None):
    global W,H,x,y
    W,H=w,h or w
    y,x=np.mgrid[0:H,0:W].astype('f')
    x/=W;y/=H
def noise(w,h=None):
    a=rng.standard_normal((h or w,w),dtype=np.float32)
    return np.asarray(Image.fromarray(a).resize((W,H),Image.Resampling.BICUBIC))
def sat(a):return np.clip(a,0,1)
def color(rgb,f):return np.float32(rgb)*f[...,None]
def blend(a,b,f):return a+(np.float32(b)-a)*sat(f)[...,None]
def bell(a):return np.exp(-a*a)
def save(name,rgb):
    Image.fromarray(np.uint8(np.clip(rgb,0,255))).save(D/(name+'.jpg'),quality=93,subsampling=0)

D=Path(os.environ["TMPDIR"])/"bas-055-asset"
D.mkdir(exist_ok=True)
rng=np.random.default_rng(541055)

def spangle():
    if W>1000 or H>1000:
        plates=noise(W//10,H//10)+noise(W//4,H//4)*.63
        return 1+.038*noise(W//24,H//24)+.071*np.tanh(plates*7)+.075*noise(W//3,H//3)+.047*noise(W,H)
    plates=noise(18,53)+noise(34,94)*.6
    return 1+.043*noise(8,19)+.064*np.tanh(plates*6)+.073*noise(67,161)+.044*noise(W,H)

# The light on the mill radius and the oxide seam on either side of a rolled tube.
for name in ['Post','Rail']:
    canvas(96 if name=="Post" else 1536,1536 if name=="Post" else 96)
    edge=np.minimum(x,1-x) if name=='Post' else np.minimum(y,1-y)
    e=np.minimum(y,1-y) if name=='Post' else np.minimum(x,1-x)
    a=.94+.07*x-.51*bell(edge/.075)+.20*bell((edge-.109)/.034)
    a*=1-.37*bell(e/.005)-.12*bell(e/.023)
    a*=1-.055*bell(((x if name=="Post" else y)-.78)/.011)
    if name=='Post':
        for z in [.24,1.99]:
            a*=1-.13*bell((abs(1.979-1.862*y-z)-.0275)/.012)*bell(edge/.21)
    rgb=color([164,167,168] if name=="Post" else [169,172,173],spangle()*a)
    if name=='Post':
        rgb=blend(rgb,[81,72,59],sat(y*11-10)*(.5+.28*noise(8,48)))
    save(name,rgb)

canvas(144,144)
for name,tint in [('Cap',[183,186,189]),('Shank',[99,101,104]),('Nut',[155,157,155]),('Wire',[54,56,57])]:
    metal=color(tint,spangle())
    if name=='Cap':
        metal*= (1-.69*bell((1-y)/.108)+.11*bell((.92-y)/.03)-.20*bell(np.minimum(x,1-x)/.05))[...,None]
    save(name,metal)

def fastener(a,u,v,r):
    # washer, occlusion, radial wear and a hex bright edge on the head
    h=(x-u)/r
    k=(v-y)*(H/W)/r
    d=np.hypot(h,k)
    phi=np.arctan2(k,h)
    a*= (1-.56*bell((np.hypot(h+.045,k+.14))/.94))[...,None]
    a=blend(a,color([143,143,139],1+.28*k+.09*noise(W,H)-.3*bell((d-.93)/.06)),(1-d)*80)
    hdist=d*np.cos((phi+np.pi/6)%(np.pi/3)-np.pi/6)
    a=blend(a,color([141,141,139],1+.42*np.sin(phi)+.04*noise(W,H)),(.72-hdist)*60)
    a=blend(a,color([156,156,152],1+.1*k+noise(W,H)*.05),(.56-hdist)*60)
    return a
for name in ['Bridge','Shoe']:
    canvas(384,184 if name=='Bridge' else 112)
    e=np.minimum(1-y,y)
    shade=1-.27*bell(np.minimum(x,1-x)/.036)-.45*bell(e/.074)+.28*bell((y-.074)/.054)-.16*y
    a=color([179,183,184] if name=='Bridge' else [161,166,166],shade*spangle())
    for u in ([.23684,.76316] if name=='Bridge' else [.141,.859]):
        a=fastener(a,u,.5,.136 if name=='Bridge' else .062)
    save(name,a)
canvas(896,136)
grain=1+.10*noise(36,9)+.12*noise(186,27)+.17*noise(612,97)+.14*noise(W,H)
grain+=.63*sat((noise(380,82)-1.8)*2)
a=color([45,43,42],grain)
a*= (1+.36*bell((y-.053)/.036)-.29*bell((1-y)/.091)-.23*bell(np.minimum(x,1-x)/.008))[...,None]
for u in (.22,.78):
    dx,dy=abs(x-u),abs(y-.561)
    d=np.maximum(dx/.059,dy/.085)
    a=blend(a,[22,19,17],(1.23-d)*22)
    b=color([120,84,38],1+.08*noise(152,24)+.07*noise(W,H)+.26*bell((y-.493)/.021))
    a=blend(a,b,(1-d)*42)
save('Ballast',a)
canvas(256,384)
grain=1+.082*noise(24,24)+.18*noise(151,183)+.18*noise(W,H)+.51*sat((noise(130,197)-1.7)*2)
grain*=1-.14*bell(np.minimum(x,1-x)/.034)
save('Crumb',color([44,42,41],grain))

