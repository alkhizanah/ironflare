import bpy
import numpy as np


# sRGB tint, texture period, texels
palette = {
    'Cladding': ((191,190,190),1.86,768),
    'Glass': ((71,82,87),1,256),
    'Profile': ((236,235,230),1,128),
    'Rubber': ((28,31,35),.8,128),
    'Door': ((109,131,142),.98,256),
    'Jamb': ((79,97,106),.82,128),
    'Roof': ((95,124,141),1.88,512),
    'Fold': ((112,139,154),1,256),
    'Paint': ((255,175,0),.84,256),
    'Deck': ((108,109,109),.96,256),
    'Zinc': ((137,138,136),.86,256),
    'Tie iron': ((64,66,68),.91,256),
    'Plate': ((117,118,120),.28,128),
    'Pin': ((169,166,152),.21,96),
}
cache = {}


def bake(role):
    tint,_,n = palette[role]
    rng = np.random.default_rng(1702+sum(map(ord,role)))
    v,u = (np.indices((n,n),dtype='f')+.5)/n
    def noise(a,b=None):
        b = b or a
        grid = rng.normal(size=(b,a)).astype('f')
        x,y = u*a,v*b
        i,j = x.astype('i'),y.astype('i')
        h,k = (i+1)%a,(j+1)%b
        p,q = x-i,y-j
        return ((grid[j,i]*(1-p)+grid[j,h]*p)*(1-q)+(grid[k,i]*(1-p)+grid[k,h]*p)*q).astype('f')
    def spot(x,r):
        return np.exp(-np.square(x/r))
    def tone(c,a):
        return np.float32(c)*a[:,:,None]
    def mix(a,b,q):
        return a+(np.float32(b)-a)*np.clip(q,0,1)[:,:,None]
    grit = rng.normal(size=u.shape).astype('f')
    coarse,mid,fine = noise(8),noise(32),noise(109)
    base = np.float32(tint)
    field = 1 + .053*coarse+.061*mid+.097*fine+.119*grit
    edge = np.minimum.reduce((u,v,1-u,1-v))
    if role=='Cladding':
        # Rolled ribs, compression lines, screws and water carried down the lap.
        x = (u*2+.5)%1-.5
        rib = (x*4+.5)%1-.5
        worn = noise(73,6)+.6*noise(168,11)+.65*grit
        color = mix(tone(base,1+.024*noise(13,3)),(79,96,108),v<.251)
        color *= (1+.044*grit+.04*noise(88,5)+.012*mid+.023*coarse
                  -.11*spot(v,.09)-.31*spot(1-v,.042)-.032*spot(1-v,.21)
                  -.29*spot(rib+.03,.05)+.17*spot(rib-.023,.049)
                  -.28*spot(x+.018,.009)+.28*spot(x,.011))[:,:,None]
        color = mix(color,(139,121,98),(.29*worn+.43*coarse+spot(v,.05)-1.11)*.79)
        for h in (.035,.965):
            r = np.hypot(x-.025,(v-h)*3)
            color *= (1-.69*spot(r,.014)+.81*spot(r-.014,.004))[:,:,None]
            color += tone((75,74,72),spot(r,.006))
    elif role=='Glass':
        ridge = .45+.054*noise(3,1)+.011*noise(27,5)
        color = tone(base,.94+.082*noise(4,5)+.035*grit+.069*noise(21,7)+.08*v)
        color += tone((14,17,18),np.clip((v-ridge)*42,0,1)+.43*noise(6))
        color *= (1-.37*spot(edge,.028)-.19*spot(1-v,.17))[:,:,None]
    elif role in ('Roof','Fold','Profile','Rubber','Door','Jamb','Paint','Deck'):
        color = tone(base,1+.039*coarse+.026*mid+.044*grit+.022*noise(29,5))
        chips = np.clip((.48*mid+.61*fine+.43*grit+.31*noise(31,9)-1.77)*3,0,1)
        color = mix(color,(85,76,60),chips)
        if role=='Roof':
            edge = (u*5+.5)%1-.5
            color *= (1-.31*spot(edge,.029)+.27*spot(edge-.043,.022))[:,:,None]
        if role=='Deck':
            x = ((u+v)*11)%1-.5
            y = ((u-v)*11)%1-.5
            color *= (.91+.19*grit-.37*spot(x,.129)+.21*spot(x-.16,.103)-.23*spot(y,.12))[:,:,None]
        if role=='Paint':
            color = mix(color,(80,72,60),np.clip((.51*mid+.4*fine+.33*grit+.57*coarse-1.38)*3,0,1))
    else:
        rust = np.maximum(0, .61*mid+.39*coarse+.52*grit+.4*fine-1.11)
        color = tone(base,field)+tone((42,22,9),rust)
        color += tone((71,72,71),np.maximum(0,.65*noise(43,12)+.61*grit-1.35))
        if role in ('Plate','Pin'):
            color *= (1-.71*spot(edge,.034)+.54*spot(edge-.051,.019))[:,:,None]
            pts = [(a,b) for a in (.23,.77) for b in (.226,.774)] if role=='Plate' else [(.5,.5)]
            for x,y in pts:
                a,b = (u-x),(v-y)
                scale = 1 if role=='Plate' else .25
                r = np.hypot(a,b)*scale
                angle = np.arctan2(b,a)
                hexrad = r*np.cos((angle+np.pi/6)%(np.pi/3)-np.pi/6)
                color = mix(color,(32,29,25),(.138-r)*210)
                color += tone((102,95,80),spot(r-.103,.015))
                bolt = tone((138,132,121),.95+.17*np.sin(angle)+.06*grit+.62*spot(hexrad-.056,.006))
                color = mix(color,bolt,(.065-hexrad)*347)
    return np.clip(color,4,254)/255


def material(key):
    if key in cache:
        return cache[key]
    n = palette[key][2]
    image = bpy.data.images.new('cabins / '+key,n,n,alpha=False)
    tile = np.ones((n,n,4),dtype='f')
    tile[:,:,:3] = bake(key)
    image.pixels.foreach_set(tile.ravel())
    image.pack()
    mat = bpy.data.materials.new(key)
    nt = mat.node_tree
    bs = nt.nodes['Principled BSDF']
    tex = nt.nodes.new('ShaderNodeTexImage')
    tex.location = (-520,240)
    tex.image = image
    nt.links.new(tex.outputs['Color'],bs.inputs['Base Color'])
    metallic = key in ('Deck','Zinc','Tie iron','Pin','Plate')
    bs.inputs['Roughness'].default_value = .245 if key=='Glass' else .57 if metallic else .83
    bs.inputs['Specular IOR Level'].default_value = .1 if key=='Paint' else .2
    bs.inputs['Metallic'].default_value = .31 if metallic else .31 if key=='Paint' else 0
    cache[key] = mat
    return mat
