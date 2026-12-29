"""Baked alpine materials, with axial grain and independent radial cuts on the pine logs."""
import numpy as np
import bpy
import surface

swatch = {
    'Fir': ('8b6546', 'pine', 2.18, 512),
    'Heartwood': ('664329','oak',2.04,512),
    'Siding': ('80593a','cladding',2.36,512),
    'Walkway': ('956648','deck',2.03,512),
    'Oxide red': ('883b32','cladding',1.67,512),
    'Sash': ('926745','pine',1.31,512),
    'Turned pine': ('875b37','timber',3.25,768),
    'Aged pine': ('70472b','timber',3.12,768),
    'Cut ends': ('ae7f54','rings',1,256),
    'Granite': ('736d62','granite',2.37,768),
    'Smoke stone': ('68625a','granite',1.98,512),
    'Galvanized lead': ('555961','steel',.84,256),
    'Iron': ('373338','iron',.67,256),
    'Shake': ('544439','shake',1.96,512),
    'Reflection': ('2f3844','window',1,512),
    'Rime': ('d2ddeb','ice',3.61,768),
    'Frost lip': ('b6c8df','ice',1.14,256),
}
cache = {}


def bake(key):
    colour, kind, period, n = swatch[key]
    base = np.array(list(bytes.fromhex(colour)),dtype='f')
    rng = np.random.default_rng(223+sum(map(ord,key)))
    v,u = np.indices((n,n),dtype='f')/n
    def noise(a,b=None):
        b = b or a
        cells = rng.normal(size=(b,a)).astype('f')
        x,y = u*a,v*b
        i,j = x.astype('i'),y.astype('i')
        h,k = (i+1)%a,(j+1)%b
        p,q = x-i,y-j
        return ((cells[j,i]*(1-p)+cells[j,h]*p)*(1-q)+(cells[k,i]*(1-p)+cells[k,h]*p)*q).astype('f')
    def rim(d,w):
        return np.exp(-np.square(d/w))
    grit = rng.normal(size=u.shape).astype('f')
    broad = noise(8)
    chips = noise(97)
    height = 4*broad+5*chips+4*grit
    if kind in surface.paints:
        tile = surface.pixels(kind,n)*255
        offset = np.array(list(bytes.fromhex(surface.paints[kind][0])),dtype='f')
        tile += base-offset
        if key=='Oxide red':
            wear = np.clip((.56*grit+.78*noise(95,18)+.34*broad-1.12)*3,0,1)
            tile += wear[:,:,None]*[19,48,36]
        return np.clip(tile,5,249)/255
    if kind=='timber':
        # u wraps the trunk and v runs down its length. Distort the earlywood around knots.
        field = u+.005*noise(6,3)+.0017*noise(27,8)
        for i in range(14):
            dx,dy = u-rng.uniform(.04,.96),v-rng.uniform(.03,.97)
            radial = np.hypot(dx,dy*rng.uniform(1.15,2.1))
            field += dx*rim(radial,.045)
            height += 39*rim(radial,.036)*np.sin(radial*725)-57*rim(radial,.016)
        height += 20*noise(69,5)+15*noise(216,26)+9*grit+9*noise(32,5)
        height += 8*np.sin(field*640)-35*rim(np.sin(field*302),.142)
        height -= 53*np.maximum(noise(177,9)-1.04,0)
        # Dry sapwood and intermittent weather checks, with shade near the notched joint.
        height += 16*np.maximum(0,noise(41,8)+.3*grit-.7)
        height -= 38*rim(np.cos(2*np.pi*u),.41)
    elif kind=='rings':
        x,y = u-.51,v-.533
        d = np.hypot(x,y)+.005*broad+.002*noise(26)
        ang = np.arctan2(y,x)
        height += 10*grit+10*noise(25)+16*np.sin(185*d)-34*rim(np.sin(78*d),.211)
        height -= 45*rim(d-.468,.038)
        for theta,end in [(.46,.18),(2.67,.33),(-1.24,.08),(-2.95,.37)]:
            r = abs(ang-theta+.017*noise(16)+.022*np.sin(38*d))
            height -= 131*rim(r,.027+.082*d)*np.clip((d-end)*12,0,1)
    elif kind=='granite':
        j = (v+.013*broad+.0035*noise(43))*7
        rows = np.floor(j).astype('i')%7
        x = (u+.014*noise(11)+.004*noise(56))*4+rng.uniform(0,1,7)[rows]
        d = np.minimum(.5-abs(j%1-.5),.86-1.72*abs(x%1-.5))
        base = base + rng.normal(0,1,(7,4,3))[rows,np.floor(x).astype('i')%4]*[2.5,2.2,2.1]
        height += rng.uniform(-17,16,(7,4))[rows,np.floor(x).astype('i')%4]
        height += 14*noise(42)+11*grit+12*noise(112)+9*noise(16)
        height += -56*rim(d,.069)+22*rim(d-.097,.047)+6*rim(d-.185,.081)
        height += 25*np.maximum(.4*grit+noise(54)-1,0)
    elif kind=='ice':
        height = 6*noise(10,14)+9*noise(34)+9*chips+8*grit+3*noise(226)
        height += 5*np.sin(22*v+2*broad)
    elif kind=='shake':
        row = np.floor(v*8).astype('i')
        x = (u+.001*chips)*11+.5*row
        height += rng.uniform(-14,14,(8,11))[row,np.floor(x).astype('i')%11]
        height += 7*noise(206,8)-48*rim((v*8+.5)%1-.5,.031)
        height += 13*rim((v*8+.47)%1-.5,.027)-36*rim((x+.5)%1-.5,.052)
    return np.clip(base+height[:,:,None],4,252)/255


def material(key):
    if key in cache:
        return cache[key]
    n = swatch[key][-1]
    image = bpy.data.images.new('Cabin • '+key,n,n,alpha=False)
    tile = np.ones((n,n,4),dtype='f')
    tile[:,:,:3] = bake(key)
    image.pixels.foreach_set(tile.ravel())
    image.pack()
    mat = bpy.data.materials.new(key)
    mat.use_nodes = True
    nt = mat.node_tree
    bs = nt.nodes.get('Principled BSDF')
    tex = nt.nodes.new('ShaderNodeTexImage')
    tex.location = (-520,240)
    tex.image = image
    nt.links.new(tex.outputs['Color'],bs.inputs['Base Color'])
    bs.inputs['Roughness'].default_value = {'Reflection':.26,'Iron':.48,'Galvanized lead':.49}.get(key,.84)
    if key in ('Iron','Galvanized lead'):
        bs.inputs['Metallic'].default_value = .38
    cache[key] = mat
    return mat
