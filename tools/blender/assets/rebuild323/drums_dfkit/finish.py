"""Procedural drums materials."""
import bpy
import numpy as np
from functools import cache
from PIL import Image

def field(x,y,w,h,rng):
    def noise(u,v):
        a=rng.standard_normal((v,u),dtype='f')
        return np.asarray(Image.fromarray(a).resize((w,h),Image.Resampling.BICUBIC))
    return noise

def bell(t):
    return np.exp(-t*t)

base={'red':(108,46,32),'blue':(56,81,102),'yellow':(224,148,3),'grey':(123,119,110)}
props={k:(.62,.19) for k in base}
props.update({k+'_lid':(.55,.20) for k in base})
props.update({k:(.92,0) for k in ['pine0','pine1','pine2','end','runner','side','cut']})
props['bung']=(.45,.55)
@cache
def texture(key):
    w,h=(512,256) if key in base else (192,192)
    if key.startswith('pine'):w,h=144,480
    if key=='runner':w,h=768,64
    if key=='side':w,h=384,64
    rng=np.random.default_rng(3200+sum((i+3)*ord(c) for i,c in enumerate(key)))
    y,x=(np.indices((h,w),dtype='f')+.5)/np.array((h,w),'f')[:,None,None]
    noise=field(x,y,w,h,rng)
    grit=noise(w,h)
    if key in base or key.endswith('_lid'):
        c=base[key.split('_')[0]]
        f=4*grit+3*noise(19,11)+3*noise(10,8)+2*noise(64,93)
        if key in base:
            z=.1497+.8613*y
            seam=.781+.0006*noise(2,17)
            f-=17*bell((x-seam)/.0027)
            f+=24*bell((x-seam-.004)/.0025)
            edge=np.minimum(y,1-y)
            worn=bell(edge/.028)
            # Narrow wear is local to the raised chimes and ribs.
            f+=43*bell((edge-.011)/.004)-48*bell(edge/.007)-20*bell((edge-.018)/.006)
            for middle in [.434,.718]:
                a=(z-middle+.00061*noise(31,1))/.018
                f+=28*bell((a-.4)/.38)-31*bell((a+.45)/.33)
                worn+=bell(a/.67)
            for j in range(21):
                u=rng.uniform(.05,.98)
                t=rng.choice([1,.66,.33])
                length=rng.uniform(.024,.28)
                run=bell((x-u+noise(2,19)*.00072)/rng.uniform(.00085,.0034))*np.exp(-abs(y-t)/length)
                f-=run*rng.uniform(12,44)*(y<t)
        else:
            r=2*np.hypot(x-.5,y-.5)
            f-=35*bell((r-.92)/.019)
            f+=36*bell((r-.97)/.019)
            worn=bell((r-.97)/.048)
            for x0,r0 in [(.835,.157),(.141,.094)]:
                q=2*np.hypot(x-x0,y-.5)
                f-=56*bell((q-r0)/.019)
                f+=39*bell((q-r0-.028)/.017)
        rgb=np.float32(c)+f[:,:,None]
        pits=.69*grit+.8*noise(w//2,h//2)+.47*noise(64,33)
        speck=pits>3.33-1.35*worn
        rust=pits<-3.12+1.46*worn
        rgb[speck]=np.float32([174,161,143])+f[speck,None]
        rgb[rust]=np.float32([77,45,28])+f[rust,None]
    elif key=='bung':
        r=np.hypot(x-.5,y-.5)
        f=131+25*grit+14*noise(12,9)-75*bell((r-.345)/.042)+70*bell((r-.39)/.034)
        f-=61*bell((y-.5)/.036)*bell(((x-.5)/.255)**4)
        rgb=f[:,:,None]+np.float32([6,1,-7])
    else:
        deck=key.startswith('pine')
        u,v=(x,y) if deck else (y,x)
        a,b=noise(9,4),noise(31,16)
        if key=='runner':a,b=noise(15,4),noise(44,14)
        p=u+.013*a+.006*b
        knot=0
        if deck:
            q=u-rng.uniform(.16,.84)
            r=np.hypot(q,(v-rng.uniform(.18,.82))*3.7)
            p-=q*bell(r/.294)*.86
            knot=32*np.sin(r*91)*bell(r/.23)-64*bell(r/.11)
        if key in ('end','cut'):
            p=np.hypot(.83*x+.19,.54*y-.31)+.009*a+.006*b
        grain=9*np.sin(119*p)+11*np.cos(49*p)-26*bell((np.cos(119*p)-1)/.28)
        f=18*grit+10*a+13*b+grain+knot
        edge=np.minimum(np.minimum(x,1-x),np.minimum(y,1-y))
        f+=21*bell((edge-.017)/.009)-44*bell(edge/.012)
        if deck:
            for x0 in (.21,.79):
                for y0 in (.067,.5,.933):
                    r=np.hypot(x-x0,(y-y0)*3.6)
                    f-=128*bell(r/.045)
                    f+=74*bell((r-.022)/.008)
            c=[(139,105,68),(155,120,83),(123,91,54)][int(key[-1])]
        else:
            c={'runner':(105,81,57),'side':(142,105,68),'end':(135,96,60),'cut':(136,103,72)}[key]
        rgb=np.float32(c)+f[:,:,None]*np.float32([1,.89,.72])
        if key=='cut':rgb*=.79
    rgba=np.ones((h,w,4),'f')
    rgba[:,:,:3]=np.clip(rgb,2,255)/255
    return rgba

def material(name):
    pixels = texture(name)
    h,w = pixels.shape[:2]
    image = bpy.data.images.new('drums · '+name,w,h,alpha=False)
    image.pixels.foreach_set(pixels.ravel())
    image.pack()
    mat = bpy.data.materials.new('Drums '+name)
    nodes = mat.node_tree.nodes
    bs = next(n for n in nodes if n.type=='BSDF_PRINCIPLED')
    tex = nodes.new('ShaderNodeTexImage')
    tex.image = image
    tex.location = (-510,250)
    mat.node_tree.links.new(tex.outputs['Color'],bs.inputs['Base Color'])
    bs.inputs['Specular IOR Level'].default_value = (.028 if name=='yellow' else .205) if name in base else .38
    bs.inputs['Roughness'].default_value,bs.inputs['Metallic'].default_value = props[name]
    return mat
