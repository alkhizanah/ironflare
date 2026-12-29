"""Timber, copper-free ironwork and winter surface bakes for the single-room cabin."""
from pathlib import Path
import sys

import bpy
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE.parent/pkg) for pkg in ('cabin_dfkit','cordwood_dfkit','alpine_dfkit')]
import paint as kit
import woodgrain

# Reuse the alpine timber, rough-cut board and masonry generators, with a
# lower value range for the darker aged log building and a separate end atlas.
swatch=kit.swatch
swatch.update({
    'Turned pine':('5b4534','timber',3.12,512),
    'Aged pine':('4c3d33','timber',3.36,512),
    'Saw ends':('745440','rings',1,384),
    'Siding':('614e40','cladding',2.87,512),
    'Door planks':('8e6d50','cladding',1.90,512),
    'Fir':('75543b','pine',2.62,512),
    'Heartwood':('4a3326','oak',2.68,384),
    'Sash':('8b6346','pine',2.03,384),
    'Sill':('966f52','pine',1.89,384),
    'Lintel':('7d614b','pine',1.77,384),
    'Iron':('292732','iron',.46,128),
    'Galvanized lead':('6a6c77','steel',.93,128),
    'Granite':('352f2b','granite',1.81,512),
    'Rime':('cbd6fa','ice',3.64,512),
    'Frost lip':('acbdd9','ice',1.18,192),
    'Reflection':('27303d','window',1,384),
})
cache=kit.cache


def bake(key):
    rgb,kind,period,n=swatch[key]
    base=np.array(list(bytes.fromhex(rgb)),dtype='f')
    if key=='Saw ends':
        panel=np.empty((n,n,3),dtype='f')
        for i,value in enumerate([1,-1,4,-8]):
            # Keep the caps close to the log bodies. The short, sheltered
            # tails have deeper stain than the longer projecting tails.
            x,y=i%2*n//2,i//2*n//2
            panel[y:y+n//2,x:x+n//2]=woodgrain.bake('Saw cuts',n//2,base+value,180+i)
        return panel
    colour=kit.bake(key)*255
    rng=np.random.default_rng(20+sum(map(ord,key)))
    v,u=np.indices((n,n),dtype='f')/n
    def noise(a,b=None):
        b=b or a
        cells=rng.normal(size=(b,a)).astype('f')
        x,y=u*a,v*b
        i,j=x.astype('i'),y.astype('i')
        h,k=(i+1)%a,(j+1)%b
        p,q=x-i,y-j
        return ((cells[j,i]*(1-p)+cells[j,h]*p)*(1-q)+(cells[k,i]*(1-p)+cells[k,h]*p)*q).astype('f')
    def shade(a):
        colour[:]+=a[...,None]
    def smear(d,w):
        return np.exp(-(d/w)**2)
    coarse=noise(12)
    fine=noise(71)
    speck=rng.normal(size=u.shape)
    if kind=='timber':
        # Long checks, pale worn strips and smoke discolouration.
        weather=noise(38,7)+.65*noise(65,26)+.4*fine
        shade(9*noise(88,10)+8*noise(185,21)+14*np.maximum(weather-.8,0))
        for _ in range(22):
            d=u-rng.random()+.002*coarse+.001*fine+.0012*noise(6,19)
            w=smear(v-rng.random(),.075)
            shade((-78*smear(d,.0036)+39*smear(d-.004,.0023))*w)
        shade(-22*smear(np.cos(2*np.pi*u),.62))
    if key=='Siding':
        # Vertical deep-gable boarding with the darkened rake at both sides.
        colour=kit.bake(key)[(v*n).astype('i'),((u*2.16*n)%n).astype('i')]*255
        d=.99-v-2*abs(u-.5)
        shade(-39*smear(d,.28)+8*coarse+9*noise(105,9))
    if key=='Reflection':
        # Reflected tree line, with a small amount of cool sky left visible.
        colour=base[None,None,:]+(v*41-8+coarse*4+fine*3)[...,None]
        ridge=.57+noise(8,1)*.066+noise(42,1)*.018
        shade(-12*(v<ridge))
        for _ in range(12):
            x=rng.uniform(-.04,1.04)
            size=rng.uniform(.46,.981)
            crown=size-v
            dx=abs(u-x+.003*fine)
            within=(crown>0)&(dx<.195*crown*(.82+.13*np.sin(v*103)+.23*fine))
            shade(-rng.uniform(16,26)*within)
            shade(19*within*(u<x)*np.maximum(0,noise(50,84)))
        shade(-18*smear(np.minimum.reduce((u,1-u,v,1-v)),.072))
        colour+=6
    if kind=='ice':
        shade(9*noise(31)+11*noise(82)+7*speck-23*np.maximum(0,noise(39)+.46*speck-1.1))
    if key=='Door planks':
        shade(12*noise(65,5)-53*smear(np.sin(10*np.pi*(u+.0007*fine)),.05))
    return np.clip(colour,4,255)/255


def material(key):
    if key in cache:
        return cache[key]
    n=swatch[key][-1]
    image=bpy.data.images.new('Log house 020 • '+key,n,n,alpha=False)
    rgba=np.ones((n,n,4),dtype='f')
    rgba[:,:,:3]=bake(key)
    image.pixels.foreach_set(rgba.ravel())
    image.pack()
    mat=bpy.data.materials.new(key)
    mat.use_nodes=True
    nt=mat.node_tree
    bs=nt.nodes.get('Principled BSDF')
    tex=nt.nodes.new('ShaderNodeTexImage')
    tex.image=image
    tex.location=(-520,240)
    nt.links.new(tex.outputs['Color'],bs.inputs['Base Color'])
    bs.inputs['Roughness'].default_value={'Reflection':.48,'Iron':.48,'Galvanized lead':.49}.get(key,.84)
    if key=='Reflection':
        bs.inputs['Specular IOR Level'].default_value=.14
    if key in ('Iron','Galvanized lead'):
        bs.inputs['Metallic'].default_value=.37
    cache[key]=mat
    return mat
