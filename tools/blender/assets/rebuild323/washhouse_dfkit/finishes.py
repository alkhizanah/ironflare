"""Larch board courses, punched zinc and overlapping winter boot tracks."""
import sys
from pathlib import Path
import bpy,numpy as np
here=Path(__file__).resolve().parent
sys.path[:0]=[str(here.parent/'cabin_dfkit'),str(here.parent/'alpine_dfkit')]
import paint

swatch=paint.swatch
swatch.update({
    'Bench':('80624e','oak',1.67,384),
    'Posts':('66462f','pine',2.74,512),
    'Reveal':('483220','oak',2.1,384),
    'Oak':('926842','oak',2.66,512),
    'Shutter':('765239','pine',2.83,576),
    'Weatherboard':('68472e','cladding',1.88,512),
    'Side planks':('83644a','pine',3.5,768),
    'Charcoal':('2a2826','iron',.52,128),
    'Slot':('110d0a','iron',.73,64),
    'Plate':('898d93','steel',.39,128),
    'Zinc':('4a4a50','steel',2.73,256),
    'Lens':('778e81','window',.55,128),
    'Bedrock':('484445','granite',3.42,512),
    'Powder':('e4eaf6','ice',2.87,384),
    'Track':('d4dcec','ice',2.1,512),
})


def bake(key):
    v,kind,w,n=swatch[key]
    a=paint.bake(key)*255
    rng=np.random.default_rng(941+sum(map(ord,key)))
    y,x=(np.indices((n,n),dtype='f')+.5)/n
    grit=rng.standard_normal(x.shape,dtype='f')
    def noise(nx,ny=None):
        ny=ny or nx
        b=rng.standard_normal((ny,nx),dtype='f')
        u,v=x*nx,y*ny
        i,j=u.astype('i'),v.astype('i')
        r,s=(i+1)%nx,(j+1)%ny
        p,q=u-i,v-j
        return ((b[j,i]*(1-p)+b[j,r]*p)*(1-q)+(b[s,i]*(1-p)+b[s,r]*p)*q).astype('f')
    def peak(v,r):
        return np.exp(-(v/r)**2)
    def m(v):
        return np.clip(v,0,1)
    if kind in ('pine','oak','cladding'):
        a+=(8*noise(152,8)+11*noise(255,22)+6*grit)[...,None]
        if key in ('Side planks','Shutter'):
            # The outer fibres bleach at corners while the joins stay dark.
            a+=(13*noise(49,5)+8*grit)[...,None]
            damp=m((.35-y+.02*noise(33,6))/.28)
            a=a*(1-.46*damp[...,None])+damp[...,None]*[20,18,20]
            a+=(7*noise(36,3)+9*noise(82,18))[...,None]
        for j in range(32):
            dx=x-rng.random()+.0015*noise(11,9)
            v=peak(y-rng.random(),.124)
            a+=(v*(-70*peak(dx,.0023)+27*peak(dx-.0026,.002)))[...,None]
    if key=='Track':
        slush=noise(31,13)+.46*noise(84,35)+.44*grit
        worn=m(2.5*(.64-abs(2*x-1)+slush*.14))*m(2*y-.24)
        a=a*(1-worn[...,None])+worn[...,None]*([94,75,60]+(11*grit+17*slush)[...,None])
        # Independent tread blocks, central groove, toe and separate heel.
        for j in range(17):
            theta=rng.uniform(-1.8,1.3)
            px,py=(x-rng.uniform(.06,.94))*2.1,(y-rng.uniform(.23,.82))*.55
            u=px*np.cos(theta)+py*np.sin(theta)+.003*grit
            v=py*np.cos(theta)-px*np.sin(theta)+.003*grit
            d=np.minimum(np.hypot(u/.068,(v-.063)/.113),np.hypot(u/.057,(v+.094)/.063))
            body=m((1-d)*11)
            lugs=(abs(np.sin((v+.46*abs(u))*109))>.61)*(abs(u)>.008)
            a-=body[...,None]*np.array([63,62,58])*(.58+.84*lugs)[...,None]
            a+=peak(d-1.14,.119)[...,None]*24
        a+=(12*grit+8*noise(148,72))[...,None]
    return np.clip(a,5,255)/255


def material(key):
    n=swatch[key][-1]
    rgba=np.ones((n,n,4),dtype='f')
    rgba[:,:,:3]=bake(key)
    im=bpy.data.images.new('Washhouse • '+key,n,n,alpha=False)
    im.pixels.foreach_set(rgba.ravel())
    im.pack()
    mat=bpy.data.materials.new(key)
    mat.use_nodes=True
    nodes,link=mat.node_tree.nodes,mat.node_tree.links.new
    p=nodes.get('Principled BSDF')
    tex=nodes.new('ShaderNodeTexImage')
    tex.location=(-530,230)
    tex.image=im
    link(tex.outputs['Color'],p.inputs['Base Color'])
    p.inputs['Roughness'].default_value={'Lens':.28,'Zinc':.66,'Plate':.46}.get(key,.83)
    if key in ('Charcoal','Zinc','Plate'):
        p.inputs['Metallic'].default_value=.38
    return mat
