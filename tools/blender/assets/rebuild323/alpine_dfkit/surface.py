"""Small, deterministic albedo bakes. UV distances are measured in metres."""
import bpy
import numpy as np

# sRGB, period, family
paints = {
    "cladding": ("916a4c", 1.92, "boards"),
    "deck": ("875f42", 2.25, "boards"),
    "pine": ("9e7048", 1.65, "pine"),
    "oak": ("67422e", 1.8, "pine"),
    "soot": ("402f27", 1.5, "pine"),
    "iron": ("373a3c", 1.25, "metal"),
    "steel": ("818b91", 1.4, "metal"),
    "roof": ("545961", 3.6, "roof"),
    "curtains": ("273441",1,"glass"),
    "snow": ("e2ecf6", 2.6, "snow"),
    "masonry": ("827667", 2.2, "brick"),
    "window": ("283443", 1, "glass"),
}
materials = {}


def reset():
    materials.clear()


def pixels(key, size):
    tint, _, kind = paints[key]
    color = np.array(list(bytes.fromhex(tint)), dtype='f')
    rng = np.random.default_rng(508 + sum(map(ord,key)))
    y,x = np.indices((size,size), dtype='f') / size

    def noise(nx,ny=None):
        ny = ny or nx
        a = rng.normal(size=(ny,nx)).astype('f')
        u,v = x*nx,y*ny
        i,j = u.astype('i'),v.astype('i')
        k,l = (i+1)%nx,(j+1)%ny
        s,t = u-i,v-j
        return ((a[j,i]*(1-s)+a[j,k]*s)*(1-t)+(a[l,i]*(1-s)+a[l,k]*s)*t).astype('f')

    def spot(d, w):
        return np.exp(-(d/w)**2)

    detail = rng.normal(size=x.shape).astype('f')
    coarse = noise(7)
    fine = noise(48)
    h = 4*coarse+4*fine+3*detail
    if kind in ('pine','boards'):
        line = x + noise(6,4)*.0024 + noise(25,8)*.0009
        for _ in range(10):
            dx,dy = x-rng.random(),y-rng.random()
            d = np.hypot(dx,dy*.42)
            line += dx*spot(d,.032)*.92
            h += spot(d,.021)*np.cos(d*880)*21 - 48*spot(d,.009)
        h += 16*noise(80,6)+9*noise(220,28)+9*detail + 6*noise(27,3)
        h += 7*np.sin(line*580+noise(15,6)*.6) - 18*spot(np.sin(line*482),.19)
        h -= np.maximum(0,noise(178,8)-1.1)*55
        h += 11*noise(43,7) + 26*np.maximum(0,noise(56,18)-1.4)
        if kind == 'boards':
            plank = (x+.0007*noise(20,12))*10
            h += rng.uniform(-29,22,10)[np.floor(plank).astype('i')%10]
            gap = (plank+.5)%1-.5
            h += 41*spot(gap-.054,.029)-81*spot(gap,.041)-18*spot(gap+.015,.1)
            for screw in (.125,.875):
                d = np.hypot((plank-screw+.5)%1-.5, ((y*2+.065)%1-.5)*5)
                h -= 72*spot(d,.038)
    elif kind == 'roof':
        # One bake per entire slope. u follows the ridge and v points uphill.
        d = (x*9+.5)%1-.5
        h += 4*noise(280,9) + 39*spot(d+.025,.013)-34*spot(d-.018,.018)-11*spot(d-.056,.056)
        h += 5*noise(23,4)+13*spot(np.hypot(d+.064,(y*8+.5)%1-.5),.021)
        h += rng.uniform(-8,7,9)[(x*9).astype('i')]
        h -= 34*spot(y-1,.055)
        # Wind-blown grains accumulate first in the lock and then in its lee.
        flakes = .36*detail+.43*noise(356)+.18*noise(131)+.09*noise(47)
        bank = (.94+.23*noise(13,6))*spot(d-.044,.031)+.37*spot(d-.082,.122)
        bank += .64*y*y*y+.66*spot(y,.089)+.72*spot(np.minimum(x,1-x),.032)
        bank += .19*noise(23,7)+.55*spot(y-.985,.02)+.58*spot(y,.02)
        snow = np.clip((bank+flakes*.65+.11*noise(86,118)-1.06)*4.2,0,1)
        return np.clip((color+h[:,:,None])*(1-snow[:,:,None]) +
                       (np.array([224,232,241])+detail[:,:,None]*7)*snow[:,:,None],8,255)/255
    elif kind == 'snow':
        h = 4*coarse + 6*fine + 7*detail + 6*noise(19,13)
    elif kind == 'brick':
        v = (y+coarse*.014+.003*fine)*10
        u = (x+noise(13)*.016)*4+np.floor(v)*.5
        d = np.minimum(.5-abs(v%1-.5),1-2*abs(u%1-.5))
        h += rng.normal(0,19,(10,4))[np.floor(v).astype('i')%10,np.floor(u).astype('i')%4]
        h += 7*noise(23)+7*detail-56*spot(d,.072)+20*spot(d-.091,.041)
    elif kind == 'glass':
        # Cold valley reflected in the sealed panes. Curtain hemming belongs to the back sash.
        sky = 17*noise(7,14)+9*noise(30,41)+4*fine
        h = -19 + y*39 + sky*1.22
        crest = .33 + .086*noise(9,1) + .026*noise(38,1) + .009*noise(128,1)
        valley = y-crest
        h = np.where(valley<0, -22+7*coarse+4*fine+3*detail+
                     (23+25*fine+24*detail)*spot(valley,.094),h)
        h -= 17*spot(np.minimum(x,1-x),.09)
        h -= 30*spot(np.minimum(y,1-y),.07)
        if key == "curtains":
            r = np.minimum(x,1-x)
            hem = .12+.12*abs(2*y-1)*np.sqrt(abs(2*y-1))+.008*coarse
            cloth = 166 + 28*np.sin(35*r/hem)+8*fine+6*detail-30*spot(y-.34,.04)
            fabric = np.array([1.07,1.01,.94])*cloth[:,:,None]
            return np.where((r<hem)[:,:,None],fabric,np.clip(color+h[:,:,None],7,245))/255
    elif kind == 'metal':
        h += 3*noise(100,8)+13*np.maximum(0,noise(38)+.6*detail-1.6)
    return np.clip(color+h[:,:,None],4,252)/255


def material(key):
    if key in materials:
        return materials[key]
    kind = paints[key][2]
    size = 1024 if kind=='roof' else 512 if kind in ('boards','brick','pine','glass') else 256
    image = bpy.data.images.new('Alpine • '+key,size,size,alpha=False)
    rgba = np.ones((size,size,4),dtype='f')
    rgba[:,:,:3] = pixels(key,size)
    image.pixels.foreach_set(rgba.ravel())
    image.pack()
    mat = bpy.data.materials.new(key)
    mat.use_nodes = True
    nt = mat.node_tree
    bs = nt.nodes.get('Principled BSDF')
    tex = nt.nodes.new('ShaderNodeTexImage')
    tex.image = image
    tex.location = (-550,260)
    nt.links.new(tex.outputs['Color'],bs.inputs['Base Color'])
    bs.inputs['Roughness'].default_value = {'glass':.21,'metal':.49,'roof':.54,'snow':.79}.get(kind,.85)
    if kind in ('metal','roof'):
        bs.inputs['Metallic'].default_value = .35
    materials[key] = mat
    return mat
