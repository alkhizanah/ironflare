"""Procedural sawn fir, end grain, snow crystals and ironwork."""
import bpy
import numpy as np
from functools import cache
from PIL import Image

sizes={'faces':(640,768),'shaft':(384,1024),'end':(160,192),'snow':(384,384),
       'boot':(160,240),'saddle':(256,72),'washer':(96,96),'iron':(96,96),'nickel':(96,96)}

def field(x,y,w,h,rng):
    def noise(u,v):
        a=rng.standard_normal((v,u),dtype='f')
        return np.asarray(Image.fromarray(a).resize((w,h),Image.Resampling.BICUBIC))
    return noise

def bell(t):
    return np.exp(-t*t)

def grain(i,w,h,post=False):
    rng=np.random.default_rng(142+i+60*post)
    y,x=(np.indices((h,w),dtype='f')+.5)/np.array((h,w),'f')[:,None,None]
    noise=field(x,y,w,h,rng)
    fuzz=noise(w,h)
    bark=noise(14,89)
    u=y+.016*noise(4,3)+.006*noise(15,9)+.004*noise(33,21)
    knot=np.zeros_like(y)
    for j in range(2):
        cx=(.155,.236,.691,.358,.754,.27)[i] if not j else rng.uniform(.56,.93)
        cy=rng.uniform(.232,.826)
        dx=(x-cx)*(9.7 if post else 4.6)
        dy=y-cy
        r=rng.uniform(.062,.115)
        dist=np.hypot(dx*.76,dy+.005*bark)
        u-=dy*bell(dist/(r*1.65))*.92
        knot+=(-63*bell(dist/(.36*r))+19*np.sin(dist*130)*bell(dist/(1.6*r))
               -32*bell((dist-.75*r)/(.18*r)))
    phase=2*np.pi*21*u+noise(7,11)*.54
    rings=11*np.sin(phase)+14*np.cos(phase*.48)-24*bell((np.cos(phase)-1)/.19)
    f=18*fuzz+9*noise(46,84)+16*noise(9,66)+10*noise(6,12)+rings+knot
    for j in range(9):
        lx=rng.uniform(.06,.95)
        loc=rng.uniform(.04,.95)
        f-=67*bell((u-loc+.009*noise(13,3))/.007)*bell((x-lx)/rng.uniform(.07,.38))
    if post:
        col=[(76,51,31),(90,63,40),(68,44,24),(101,69,44)][i]
        f*=.72
        f-=30*bell(np.minimum(y,1-y)/.094)
        f+=16*bell((np.minimum(y,1-y)-.10)/.013)
    else:
        col=[(114,80,46),(112,78,42),(125,88,47),(104,80,57),(93,70,50),(101,75,52)][i]
        if i>2: f*=.79
        near=np.minimum(y,1-y)
        f-=58*bell((near-.026)/.020)
        f+=32*bell((near-.057)/.014)
        for side in [-1,1]:
            offset=[.415,.62998,.36][i%3]
            d=(x-.006)/.988*[.95822,1.14,.84][i%3]-offset-side*.124
            f-=52*bell(d/.062)*bell((y-.453)/.214)
            f-=25*bell(d/.011)*bell((y-.326)/.181)
        # A few ragged crystals over the top arris of each plank.
        flecks=(y>.943+.016*fuzz+.015*noise(71,2))&(noise(49,2)>.38)
    rgb=np.array(col,'f')+f[:,:,None]*np.array((1.075,.89,.62),'f')
    if not post: rgb[flecks]=[215,224,236]
    return rgb

@cache
def texture(key):
    w,h=sizes[key]
    rng=np.random.default_rng(770+sum(map(ord,key)))
    y,x=(np.indices((h,w),dtype='f')+.5)/np.array((h,w),'f')[:,None,None]
    noise=field(x,y,w,h,rng)
    grit=noise(w,h)
    if key=='shaft':
        rgb=np.hstack([grain(i,h,w//4,True).transpose(1,0,2) for i in range(4)])
    elif key=='faces':
        rgb=np.vstack([grain(i,w,h//6) for i in range(6)])
    elif key=='end':
        d=np.hypot(x-.87,y-.11)+.008*noise(5,6)
        rings=15*np.cos(d*113)+15*grit-51*bell((y-.60*x-.226+.02*noise(8,8))/.016)
        rgb=np.float32([145,97,49])+rings[:,:,None]
    elif key=='snow':
        lumps=abs(noise(33,33)+.53*noise(69,69)+.19*noise(132,132))
        dy,dx=np.gradient(lumps)
        f=107*(dy-.79*dx)+24*grit+19*noise(11,13)+13*noise(63,59)-24*bell(lumps/.25)
        rgb=np.float32([230,245,271])+f[:,:,None]
    else:
        c={'boot':68,'saddle':86,'washer':54,'iron':58,'nickel':131}[key]
        edge=np.minimum(np.minimum(x,1-x),np.minimum(y,1-y))
        f=c+13*noise(15,14)+20*grit+9*noise(5,6)+48*bell((edge-.039)/.022)-37*bell(edge/.019)
        if key in ('boot','saddle','washer'):
            if key=='boot':
                a,b=x-.5,(y-.715)*1.52
                r=.116
                f-=21*bell((y-.385)/.078)
            elif key=='saddle':
                a,b=(np.abs(x-.5)-.124/.343)*3.77,y-.5
                r=.253
            else:
                a,b=x-.5,y-.5
                r=.263
            d=np.hypot(a,b)/r
            f-=41*bell((d-1.19)/.21)
            f+=49*bell((d-1.04)/.077)
            f=np.where(d<.92,116+65*(b-a)/r+19*grit+18*noise(15,13),f)
            f+=47*bell((d-.786)/.077)
        rgb=f[:,:,None]+np.float32([-4,0,4])
    rgba=np.ones((h,w,4),'f')
    rgba[:,:,:3]=np.clip(rgb,5,255)/255
    return rgba
def material(name):
    pixels = texture(name)
    h,w = pixels.shape[:2]
    image = bpy.data.images.new('wayfinder · '+name,w,h,alpha=False)
    image.pixels.foreach_set(pixels.ravel())
    image.pack()
    mat = bpy.data.materials.new('Wayfinder '+name)
    nodes = mat.node_tree.nodes
    bs = next(n for n in nodes if n.type=='BSDF_PRINCIPLED')
    tex = nodes.new('ShaderNodeTexImage')
    tex.image = image
    tex.location = (-510,250)
    mat.node_tree.links.new(tex.outputs['Color'],bs.inputs['Base Color'])
    bs.inputs['Roughness'].default_value,bs.inputs['Metallic'].default_value = (.59,.26) if name in ('boot','iron','nickel','washer','saddle') else (.93,0)
    return mat
