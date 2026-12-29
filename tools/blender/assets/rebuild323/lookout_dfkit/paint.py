"""Original baked swatches for the weathered spruce, ironwork, glazing and roof."""
import bpy
import numpy as np
import surface

# sRGB tint, texture period, texels
palette = {
    'Leg': ((129,68,34),2.23,512),
    'Girt': ((112,61,32),2.16,512),
    'Brace': ((106,62,32),1.88,384),
    'Girder': ((103,65,37),2.11,384),
    'Oak': ((125,90,65),1.91,384),
    'Battens': ((154,107,74),1.75,384),
    'Plank': ((129,101,80),2.23,512),
    'Tread': ((109,74,47),1.94,256),
    'Endgrain': ((148,107,78),.34,128),
    'Ice': ((229,236,249),1.43,192),
    'Roof': ((95,76,67),4.95,768),
    'Pier': ((126,106,85),.64,256),
    'Tie iron': ((72,59,51),.58,192),
    'Guardrail': ((71,43,29),.73,192),
    'Plate': ((43,43,47),.43,192),
    'Pin': ((150,138,122),.24,128),
    'Sky': ((74,82,91),1.,256),
    'Railing snow': ((106,77,58),1.7,192),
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
    if role in ('Leg','Girt','Brace','Girder','Oak','Battens','Plank','Tread'):
        kind = 'cladding' if role=='Plank' else 'pine'
        src = surface.pixels(kind,n)*255
        ref = np.array(list(bytes.fromhex(surface.paints[kind][0])),dtype='f')
        color = base + (src-ref)*.83
        # Wet weather darkens the splits, bleaches the slip faces of the grain.
        fissures = np.maximum(0,.82*noise(238,15)+.41*noise(307,58)+.32*grit-1.22)
        dust = np.maximum(0,.67*noise(57,12)+.43*grit+.27*fine-.95)
        color += tone((41,52,62),dust)-tone((79,63,49),fissures)
        color += tone((16,13,9),noise(32,7))+tone((17,16,15),noise(87,31))
        weather = np.clip(.19+.21*noise(12,8)+.051*grit,0,.69)
        color = mix(color,tone((1.02,1,.966),color.mean(2)),weather)
        if role=='Girt':
            # The girts are unwrapped independently, lengthwise along V.
            wear = .099*fine+.18*noise(15,45)-.48*spot(u,.066)-.35*spot(1-u,.073)+.29*spot(u-.091,.027)
            color *= (1+wear)[:,:,None]
            for longitudinal in (.096,.5,.904):
                r = np.hypot((v-longitudinal)*16,u-.5)
                color = mix(color,(66,61,55),(.208-r)*120)
                color += tone((1,1,1),85*spot(r-.148,.037)+70*spot(r,.079))
        if role=='Plank':
            color *= (1-.21*spot(v-.032,.073)-.36*spot(v-.99,.06))[:,:,None]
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
    elif role=='Roof':
        # Eroded paint at the hem and exposed standing folds between drifts.
        row = v*5+.017*noise(16,5)+.013*mid+.006*grit
        t = row%1
        pan = ((u-.5)*13+.007*noise(32))%1
        basecoat = tone(base,field+.32*spot(pan-.06,.04)-.49*spot(pan,.078))
        ridge = np.minimum(t,1-t)
        bare = .282*noise(35,18)+.29*fine+.28*grit+.16*noise(115,27)+.21*noise(324)
        cover = bare+.94+.21*coarse+.5*v-1.41*spot(ridge,.068)-1.61*spot(v,.133)
        cover -= .43*spot(pan,.063)+.69*spot(abs(u-.5)-.5*(1-v),.015)
        snow = tone((241,244,255),1+.037*mid+.039*fine+.054*grit+.042*noise(28,65))
        color = mix(basecoat,snow,cover*3)
    elif role=='Ice':
        color = tone(base,1+.035*coarse+.042*mid+.047*fine+.049*grit)
    elif role=='Pier':
        rock = .142*noise(74)+.14*noise(18,5)+.108*noise(131,26)+.077*coarse
        color = tone(base,field+rock)
        color *= (.77+.25*v+.21*spot(v-.912,.064))[:,:,None]
        color += tone((71,80,92),np.clip(.23*grit+.27*mid+v*1.39-.99,0,1))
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
        if role=='Railing snow':
            color = mix(color,(221,230,241),(.25*noise(5,22)+.18*grit+.24*mid+.24)*3.1)
    return np.clip(color,4,254)/255


def material(key):
    if key in cache:
        return cache[key]
    n = palette[key][2]
    image = bpy.data.images.new('Lookout / '+key,n,n,alpha=False)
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
    metallic = key in ('Guardrail','Tie iron','Pin','Plate')
    bs.inputs['Roughness'].default_value = .245 if key=='Sky' else .57 if metallic else .83
    bs.inputs['Specular IOR Level'].default_value = .2
    bs.inputs['Metallic'].default_value = .31 if metallic else 0
    cache[key] = mat
    return mat
