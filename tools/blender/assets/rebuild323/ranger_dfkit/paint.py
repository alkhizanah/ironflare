"""Original baked swatches for the weathered spruce, ironwork, glazing and roof."""
import bpy
import numpy as np
import surface

# sRGB tint, texture period, texels
palette = {
    'Pole': ((112,83,60),1.94,384),
    'Sill': ((218,152,77),1.93,384),
    'Leg': ((131,87,52),1.52,384),
    'Brace': ((127,86,56),1.58,384),
    'Oak': ((145,96,49),1.69,384),
    'Battens': ((124,88,65),1.97,384),
    'Plank': ((114,87,66),2.4,768),
    'Red': ((195,94,72),1.74,384),
    'Door': ((142,110,78),1.7,512),
    'Flag': ((33,32,36),1.,384),
    'Zinc': ((156,159,172),1.14,256),
    'Sash': ((110,110,115),1.12,256),
    'Endgrain': ((148,107,78),.34,128),
    'Ice': ((229,236,249),1.43,192),
    'Roof': ((88,87,92),2.48,768),
    'Pier': ((105,97,88),1.15,512),
    'Tie iron': ((72,59,51),.58,192),
    'Plate': ((43,43,47),.43,192),
    'Pin': ((150,138,122),.24,128),
    'Sky': ((47,46,47),1.,256),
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
    if role in ('Pole','Sill','Leg','Brace','Oak','Battens','Plank','Red','Door'):
        kind = 'pine'
        src = surface.pixels(kind,n)*255
        ref = np.array(list(bytes.fromhex(surface.paints[kind][0])),dtype='f')
        color = base + (src-ref)*.63
        # Wet weather darkens the splits, bleaches the slip faces of the grain.
        fissures = np.maximum(0,.82*noise(238,15)+.41*noise(307,58)+.32*grit-1.22)
        dust = np.maximum(0,.67*noise(57,12)+.43*grit+.27*fine-.95)
        color += tone((41,52,62),dust)-tone((79,63,49),fissures)
        color += tone((10,9,8),noise(48,7))+tone((19,17,16),noise(149,31))
        weather = np.clip(.19+.21*noise(12,8)+.051*grit,0,.69)
        color = mix(color,tone((1.02,1,.966),color.mean(2)),weather)
        if role in ('Pole','Leg'):
            color += tone((33,29,26),noise(122,6))
        if role in ('Door','Plank'):
            board = u*12+.013*noise(12,8)+.009*grit
            groove = board%1
            color += tone((15,13,11),noise(12,2))
            color *= (1-.66*spot(groove,.04)-.48*spot(1-groove,.038)+.37*spot(groove-.06,.028))[:,:,None]
            for p in (.13,.867):
                d = np.hypot(((board-.47)%1-.5)*.083,v-p)
                color *= (1-.71*spot(d,.005)+.48*spot(d-.005,.0017))[:,:,None]
        if role=='Red':
            color = mix(color,(118,87,63),(noise(93,28)+.6*grit+.48*mid-1.17)*2.5)
    elif role=='Endgrain':
        d = np.hypot(u-.36,v-.48)+.009*mid+.013*coarse
        t = np.arctan2(u-.36,v-.48)
        color = tone(base,field+.13*np.sin(d*157)-.58*spot(np.sin(t*3.5+.041*fine),.053)*d)
    elif role=='Sky':
        # Pale snowfield under dark reflected cloud, within the window reveals.
        h = .245+.048*noise(7,2)+.015*noise(24,4)+.004*noise(97,5)
        cloud = noise(6)+.46*noise(22)+.32*fine
        color = tone(base,.85+.145*v+.057*cloud+.035*grit)
        color += tone((56,56,55),spot(v-h,.119)*(.44+.128*cloud+.18*noise(24,5)))
        color += tone((60,63,65),np.maximum(0,.38*noise(33,5)+.33*grit+.15*mid-.37)*spot(v-.22,.17))
        color *= (1-.57*spot(edge,.051)-.17*spot(1-v,.22))[:,:,None]
    elif role=='Flag':
        edge = np.minimum.reduce((v,1-v,.41*u,.41*(1-u)))
        color = tone(base,1+.085*mid+.125*grit+.052*noise(130,6))
        color = mix(color,tone((235,90,34),1+.062*mid+.082*grit+.049*coarse),(u>.227)&(u<.477))
        color *= (1-.47*spot(edge-.019,.005)+.37*spot(edge-.026,.004))[:,:,None]
        color += tone((111,103,88),spot(edge-.014,.0019)*((u*72+v*43)%1<.63))
    elif role=='Roof':
        # Staggered slate, split across glacial strata. V is one full shingle course.
        strip = (u*5+.013*noise(31,7)+.007*fine)%1
        vein = .148*noise(14,21)+.115*noise(41,51)+.108*grit+.105*noise(381,104)+.079*noise(71,281)
        color = tone(base,field+vein+.16*noise(5,3)+.15*spot(v-.03,.021))
        color *= (1-.74*spot(strip,.027)-.5*spot(1-strip,.016)+.42*spot(strip-.04,.021)-.36*spot(1-v,.14))[:,:,None]
        frost = .42*noise(34,9)+.35*noise(104,32)+.22*grit+.16*fine+.41*noise(9,3)
        frost += .92*spot(v-.14,.121)+.47*spot(strip-.92,.08)-0.775
        color = mix(color,tone((230,235,251),1+.051*mid+.064*grit),frost*3)
    elif role in ('Sash','Zinc'):
        color = tone(base,field+.08*noise(132,13)+.091*noise(31,6))
        if role=='Sash':
            t = v*6%1
            color *= (.72+.71*t-.45*spot(t,.056)+.41*spot(t-.95,.038))[:,:,None]
        else:
            color += tone((106,107,112),np.maximum(0,noise(69,9)+.7*grit-1.3))
    elif role=='Ice':
        color = tone(base,1+.035*coarse+.042*mid+.047*fine+.049*grit)
    elif role=='Pier':
        row = v*2+.049*noise(12,3)+.02*fine+.014*grit
        x = ((u*3+.51*np.floor(row)+.046*noise(9,4)+.018*fine)%1-.5)*2
        y = (row%1-.5)*2
        r = (abs(x)**3.4+abs(y)**3.4)**(1/3.4)
        rock = .142*noise(74)+.14*noise(18,5)+.108*noise(131,26)+.077*coarse
        color = tone(base,field+rock)
        color *= (.99+.17*y-.55*spot(r-1.037,.133)+.19*spot(r-.773,.086))[:,:,None]
        color = mix(color,(206,212,225),((v-.93)*17+.47*noise(18,4)+.35*grit)*2)
        color += tone((55,62,72),np.clip(.23*grit+.27*mid+v*1.39-.99,0,1))
    else:
        rust = np.maximum(0, .61*mid+.39*coarse+.52*grit+.4*fine-.84)
        color = tone(base,field)+tone((64,32,8),rust)
        color += tone((71,72,71),np.maximum(0,.65*noise(43,12)+.61*grit-1.14))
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
    image = bpy.data.images.new('Ranger / '+key,n,n,alpha=False)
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
    metallic = key in ('Zinc','Tie iron','Pin','Plate')
    bs.inputs['Roughness'].default_value = .245 if key=='Sky' else .57 if metallic else .83
    bs.inputs['Specular IOR Level'].default_value = .2
    bs.inputs['Metallic'].default_value = .31 if metallic else 0
    cache[key] = mat
    return mat
