import bpy
import numpy as np


# sRGB tint, texture period, texels
palette = {
    'PVC': ((240,64,6),1,768),
    'Pearl': ((245,239,234),1,512),
    'Pad': ((60,57,56),1,384),
    'Edge': ((50,46,43),1,384),
    'Bore': ((38,28,22),1,96),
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
    if role=='PVC':
        color = tone(base,1+.03*coarse+.022*mid+.021*grit+.015*noise(71,13))
        parting = (u*2+.5)%1-.5
        color *= (1-.13*spot(parting,.004)+.09*spot(parting-.006,.003))[:,:,None]
        mud = .32*noise(53)+.37*noise(177)+.28*coarse+.34*grit+.31*noise(226,97)
        coat = np.clip(.39+.131*coarse+.32*mid+.5*fine+.53*grit,0,1)*spot(v,.095)
        color = mix(color,(99,71,46),.64*coat+.23*spot(v,.037))
        color = mix(color,(104,71,48),(mud+.83*spot(v,.133)+.44*spot(v,.06)-1.84)*2.8)
        color = mix(color,(210,175,145),(.56*fine-.72*grit+.4*mid+.66*spot(v,.12)-2.12)*2)
        color += tone((25,82,69),np.clip(.55*noise(224,123)+.54*grit+.15*coarse-1.38,0,1))
        # Each abrasion gets its own tilt, center, length and interrupted edges.
        for _ in range(32):
            x,y = rng.uniform(0,1),rng.uniform(.03,.97)
            w = rng.uniform(.009,.053)
            slope = rng.uniform(-.67,.67)
            du = (u-x+.5)%1-.5
            score = spot(v-y-slope*du-.0022*mid,.001)*spot(du,w)
            score *= np.clip(.55+.32*fine+.42*grit,0,1)
            color = mix(color,(251,196,144),score)
        color *= (.99-.19*spot(v-.343,.003)-.13*spot(v-.632,.0025)-.125*spot(v,.018))[:,:,None]
    elif role=='Pearl':
        # Narrow, slightly raised lap and prismatic glass-bead film.
        x,y = u*98,v*33
        dot = np.hypot((x+.5*(np.floor(y)%2))%1-.5,y%1-.5)
        color = tone(base,1+.163*grit+.019*mid+.116*fine+.013*coarse+.179*spot(dot,.255))
        color = mix(color,(159,133,115),(.48*mid+.42*grit+.24*coarse-1.31)*2.13)
        color *= (1-.35*spot(u-.256,.0029)+.12*spot(u-.252,.003)+.028*((u>.218)&(u<.256))
                  -.19*spot(v,.012)-.12*spot(v-1,.008))[:,:,None]
    elif role=='Bore':
        color = tone(base,field*(.29+.7*v*v))
    else:
        # Porous recycled crumb rubber shows its aggregate first at the shoulders.
        if role=='Edge':
            shoulder = spot(v-.805,.136)+.29*spot(v,.088)
            soil = .61*spot(v,.143)
        else:
            r = np.hypot(u-.5,v-.5)
            shoulder = spot(edge-.053,.045)+.31*spot(r-.38,.042)
            soil = spot(r-.34,.046)
        grain = noise(149,32 if role=='Edge' else 147)
        color = tone(base,field+.24*grit+.14*grain+.084*noise(83,11))
        color += tone((38,29,24),shoulder*(1+.31*mid+.51*grit))
        color = mix(color,(154,123,98),.29*soil*(.72+.46*fine+.55*grit))
        color = mix(color,(196,179,159),(.72*grit+.51*grain+.34*mid+.72*shoulder-1.54)*.94)
    return np.clip(color,3,254)/255


def material(key):
    if key in cache:
        return cache[key]
    n = palette[key][2]
    image = bpy.data.images.new('cone / '+key,n,n,alpha=False)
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
    bs.inputs['Roughness'].default_value = {'Pearl':.24,'PVC':.43,'Bore':.71,'Edge':.87,'Pad':.86}[key]
    bs.inputs['Specular IOR Level'].default_value = {'Pearl':.49,'PVC':.093}.get(key,.14)
    bs.inputs['Metallic'].default_value = .08 if key=='Pearl' else .085 if key=='PVC' else 0
    cache[key] = mat
    return mat
