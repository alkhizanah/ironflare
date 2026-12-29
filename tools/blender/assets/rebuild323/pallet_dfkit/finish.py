"""Compact, padded finish atlases. Each layer has its own physical scale."""
import bpy
import numpy as np
from functools import cache
from PIL import Image

def bell(t):
    return np.exp(-t*t)


@cache
def atlas(name):
    gutter=5
    width=max(w for w,h in layout[name].values())+gutter*2
    regions={}
    x=y=row=0
    for key,(w,h) in layout[name].items():
        if x+w+2*gutter>width:
            y+=row
            row=x=0
        regions[key]=(x+gutter,y+gutter,w,h)
        x+=w+2*gutter
        row=max(row,h+2*gutter)
    rgba=np.ones((y+row,width,4),'f')
    for key,(x,y,w,h) in regions.items():
        layer=surface(key,w,h)
        rgba[y-gutter:y+h+gutter,x-gutter:x+w+gutter,:3]=np.pad(layer,((gutter,gutter),(gutter,gutter),(0,0)),'edge')
    return rgba,regions


def atlas_uv(key,uv):
    pixels,regions=atlas(group[key])
    a,b,w,h=regions[key]
    u,v=uv
    return ((a+.5+u*(w-1))/pixels.shape[1],(b+.5+v*(h-1))/pixels.shape[0])


def material(name):
    pixels=atlas(name)[0]
    h,w=pixels.shape[:2]
    image=bpy.data.images.new('Pallet · '+name,w,h,alpha=False)
    image.pixels.foreach_set(pixels.ravel())
    image.pack()
    mat=bpy.data.materials.new('Pallet '+name)
    nodes=mat.node_tree.nodes
    bs=next(n for n in nodes if n.type=='BSDF_PRINCIPLED')
    tex=nodes.new('ShaderNodeTexImage')
    tex.image=image
    tex.location=(-510,250)
    mat.node_tree.links.new(tex.outputs['Color'],bs.inputs['Base Color'])
    bs.inputs['Specular IOR Level'].default_value={'paper':.13,'wood':.16,'straps':.16}[name]
    bs.inputs['Roughness'].default_value,bs.inputs['Metallic'].default_value={'paper':(.89,0),'wood':(.91,0),'straps':(.79,.04)}[name]
    return mat

layout={'paper':{**{'long'+str(i):(460,112) for i in range(3)},**{'fold'+str(i):(174,112) for i in range(3)},'top0':(372,128),'top1':(372,128)},
        'wood':{'shoe':(532,64),'heel':(532,64),'cut':(56,62),'end':(132,36),'deck0':(98,398),'deck1':(98,398),'edge':(390,26)},
        'straps':{'weave':(24,768),'weave_edge':(28,58),'buckle':(56,36)}}
group={k:g for g,d in layout.items() for k in d}

def surface(key,w,h):
    y,x=(np.indices((h,w),dtype='f')+.5)/np.array((h,w),'f')[:,None,None]
    rng=np.random.default_rng(sum((j+1)*ord(a) for j,a in enumerate(key)))
    def n(a,b):
        return np.asarray(Image.fromarray(rng.standard_normal((b,a),dtype='f')).resize((w,h),Image.Resampling.BICUBIC))
    grit=n(w,h)
    rough=n(w//2,h//2)
    wide=n(11,7)
    u=np.minimum(x,1-x)
    v=np.minimum(y,1-y)
    edge=np.minimum(u,v)
    f=6*grit+3*rough+2*wide
    if group[key]=='paper':
        c=[(154,87,46),(169,96,50),(188,111,61)][int(key[-1])]
        # Grain and fibrous shimmer follow the creased wrapping paper.
        f+=2*n(73,9)+2*n(11,27)+2*n(57,25)
        side=key.startswith('long')
        top=key.startswith('top')
        a=u*w/h
        shade=np.minimum(a,v)
        f+=19*bell((shade-.080)/.045)-46*bell(shade/.052)
        if not top:
            f-=18*bell(y/.129)
            f+=12*bell((1-y)/.25)
        if key.startswith('fold'):
            # Overlapping paper triangles at both short ends, with small
            # changes of pitch between courses and twin diagonal tuck lines.
            curve=rng.uniform(.26,.35)
            seam=v-curve+np.maximum(curve-a,0)*.94+.006*n(10,8)
            lap=bell(a/.394)
            f+=(32*bell((seam-.015)/.018)-48*bell(seam/.013))*lap
            d=a-.25+.32*(y-.46)**2+.005*n(4,6)
            f+=bell((y-.5)/.294)*(22*bell((d-.012)/.018)-25*bell(d/.017))
            f-=9*(d<0)*(seam>0)
            if key[-1] in ('1','2'):
                d=y-.265-.462*x+.004*n(9,8)
                f+=bell((x-.5)/.43)*(22*bell((d-.013)/.017)-38*bell(d/.012))
        for i in range(12):
            # Short crease fans radiate from folded or compressed corners.
            t=rng.uniform(.02,.93)
            d=x*w/h-t+rng.uniform(-.75,.75)*v+.006*n(2,17)
            amp=bell(v/.195)*(18+19*rng.random())
            f+=amp*(bell((d-.012)/.012)-bell(d/.011))
        f+=13*(grit>1.72)
        rgb=np.float32(c)+f[:,:,None]*np.float32([1,.86,.69])
    elif group[key]=='wood':
        deck=key.startswith('deck')
        along,across=(y,x) if deck else (x,y)
        q=across+.017*wide+.009*n(30,9)
        if key in ('cut','end'):
            q=np.hypot(.89*x+.31,.55*y-.25)+.013*wide
        f+=9*n(21,9)+9*grit+4*rough+11*np.sin(97*q)+7*np.sin(141*q)-33*bell((np.cos(97*q)-1)/.23)
        if deck:
            d=np.hypot(x-.41,4*(y-.59))
            f+=27*np.sin(d*110)*bell(d/.21)-56*bell(d/.085)
            for s in (.23,.77):
                for t in (.059,.5,.941):
                    d=np.hypot(x-s,4*(y-t))
                    f-=113*bell(d/.033)
                    f+=52*bell((d-.018)/.009)
        if key in ('heel','shoe'):
            f-=22*bell((y-.27)/.061)+16*bell((y-.98)/.16)
        f-=31*bell(edge/.023)
        c=(158,119,80) if key=="shoe" else (189,150,105) if key=="heel" else (137,102,71) if key=="cut" else (157,115,75)
        rgb=np.float32(c)+f[:,:,None]*np.float32([1,.86,.72])
    else:
        f*=.6
        f+=10*np.sin(x*42+np.sin(663*y))+7*np.cos(y*1041)+10*bell((u-.076)/.048)
        c=(54,52,50)
        if key=='buckle':
            c=(143,139,129)
            f+=36*bell((v-.15)/.072)-48*bell((v-.25)/.062)+34*np.sin(10*y)
        if key=='weave':
            # Small steel seals printed on the baseline strap and covered by
            # the folded metal ferrules on the taller two tiers.
            clamp=abs(y-(1.39-.320)/2.86-.008)
            f+=84*bell((clamp/.008)**4)+38*bell((clamp-.006)/.0016)
        rgb=np.float32(c)+f[:,:,None]
    return np.clip(rgb,2,255)/255
