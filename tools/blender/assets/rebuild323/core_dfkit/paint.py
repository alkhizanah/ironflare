import bpy
import numpy as np


# sRGB tint, texture period, texels
palette = {
    'Plywood face': ((160,156,132),4.,1024),
    'Fair face': ((170,164,155),4.,1024),
    'Arris': ((163,157,142),1.,512),
    'Crown': ((157,151,142),.87,192),
    'Socket': ((103,95,83),1.,128),
    'Ochre': ((173,128,85),1.,192),
    'Oxide': ((109,63,35),.176,192),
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
    if role in ('Plywood face','Fair face','Arris','Crown'):
        side = role=='Arris'
        x = (u-.006)/.988*4-2
        z = (v-.005)/.99*6.4
        streaks = noise(32 if side else 121,8)
        wash = noise(47 if side else 266,32)
        grain = noise(61 if side else 347,101)
        pale = .019*coarse+.024*mid+.028*fine+.094*grit+.023*streaks+.023*wash+.031*grain
        color = tone(base,1+pale)
        pits = np.clip((.42*mid+.31*coarse+.47*fine+.62*grit+.35*grain-1.72)*2.23,0,1)
        color *= (1-.47*pits+.219*np.roll(pits,-1,axis=0))[:,:,None]
        if role!='Crown':
            # Irregular air pockets in the face against the shutter.
            for _ in range(85 if side else 285):
                i,j = rng.integers(5,n-5,size=2)
                rx,ry = rng.uniform(1,2.4),rng.uniform(.75,1.5)
                yy,xx = np.mgrid[-4:5,-4:5]
                pocket = np.exp(-((xx/rx)**2+(yy/ry)**2))
                shadow = pocket*rng.uniform(.33,.77)
                color[i-4:i+5,j-4:j+5] *= (1-shadow+.38*np.roll(shadow,-1,axis=0))[:,:,None]
            col = np.floor(x).clip(-2,1).astype('i')+2
            rows = np.array([(.982,1.004,.988,1.009),(1.010,.991,1.008,.998)],dtype='f')
            if role=='Fair face':
                rows = rows[:,::-1]
            if not side:
                color *= rows[(z>3.28).astype('i'),col][:,:,None]
            # A lightly raised paste ridge on the far side of every scored joint.
            dx = x+.0021*streaks+.0015*fine+.0018*grit+.0021*coarse
            seam = ((dx+.5)%1)-.5
            dz = z-3.28+.0015*grit+.0027*mid+.0015*fine
            profile = 1-.345*spot(dz,.01)+.17*spot(dz+.016,.008)-.082*spot(dz,.04)
            if not side:
                profile *= 1-.385*spot(seam,.0085)+.203*spot(seam-.014,.0075)-.072*spot(seam,.032)
                profile *= 1-.066*spot((x*4+.5)%1-.5,.015)
                for i in range(-4,5):
                    drip = x-i*.45425+.0038*fine+.0031*mid
                    stain = np.clip(.71+.33*wash+.21*coarse+.34*streaks+.3*grit,0,1)
                    color = mix(color,(119,68,34),.54*stain*spot(drip,.026)*spot(6.4-z,.287))
            else:
                profile *= 1-.33*spot(np.minimum(u,1-u),.05)
            color *= profile[:,:,None]
            soil = .33*noise(61,13)+.27*fine+.42*grit+.48*mid
            color = mix(color,(108,82,58),(.46+.48*soil)*np.exp(-np.maximum(0,z)*6.8))
            color = mix(color,(83,69,57),np.clip(.72*soil+1.07*np.exp(-np.maximum(0,z)*4.1)-1.45,0,1))
            color *= (1-.13*spot(z-6.4,.056)-.17*spot(z,.05))[:,:,None]
    elif role=='Socket':
        r = np.hypot(u-.5,v-.5)*2
        color = tone(base,.77+.24*field-.52*(v-.5)+.33*spot(r-.93,.082)-.31*spot(r-.76,.14))
    elif role=='Ochre':
        color = tone(base,1+.076*mid+.121*grit+.082*fine+.041*coarse)
        color *= (1-.41*spot(edge,.034)+.18*spot(edge-.048,.016))[:,:,None]
        color = mix(color,(133,82,47),(.5*grit+.7*mid+.61*fine-1.17)*.89)
    else:
        phase = (v*11+u*1.54+.036*fine)%1
        color = tone(base,field+.138*fine+.176*mid+.17*coarse+.43*spot(phase-.47,.116)-.51*spot(phase-.25,.13))
    return np.clip(color,4,254)/255


def material(key):
    if key in cache:
        return cache[key]
    n = palette[key][2]
    image = bpy.data.images.new('core / '+key,n,n,alpha=False)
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
    bs.inputs['Roughness'].default_value = .72 if key=='Oxide' else .91
    bs.inputs['Specular IOR Level'].default_value = .15
    bs.inputs['Metallic'].default_value = .38 if key=='Oxide' else 0
    cache[key] = mat
    return mat
