"""Baked larch, rubbed steel, snow and wet planks for the alpine picnic table."""
import bpy
import numpy as np

# Axes of each board, followed by the powder tongue centre, length and
# maximum depth. The same descriptions drive the mesh and albedo masks.
BOARD = [
    (-.32, .144, .84, [(-.545,.242,.027)]),
    (-.16, .144, .84, [(-.504,.415,.051),(.758,.113,.020)]),
    (0., .144, .84, [(-.426,.523,.06126),(.786,.198,.032)]),
    (.16, .144, .84, [(-.421,.386,.043),(.828,.183,.036)]),
    (.32, .144, .84, [(-.41,.426,.031),(.88,.177,.047)]),
    (-.78, .16, .5, [(-.688,.364,.038)]),
    (-.60, .16, .5, [(-.76,.277,.042)]),
    (.60, .16, .5, [(-.031,.302,.018),(.727,.205,.012)]),
    (.78, .16, .5, [(-.229,.245,.024),(.691,.312,.015)]),
]
# Size, roughness, metal.
MATS = {
    'Larch': (512,.77,0), 'Cleats': (384,.83,0), 'Stays': (256,.85,0),
    'Leg': (384,.84,0), 'Cut': (256,.77,0), 'Heartwood': (256,.79,0),
    'Thaw': (1280,.81,0), 'Zinc': (128,.43,.51), 'Snow': (192,.77,0),
}
cache = {}


class Texture:
    def __init__(self,size,seed):
        self.rng = np.random.default_rng(seed)
        self.n = size
        self.y,self.x = (np.indices((size,size),dtype='f')+.5)/size

    def noise(self,n,m=None):
        m = m or n
        a = self.rng.normal(size=(m,n)).astype('f')
        u,v = self.x*n,self.y*m
        i,j = u.astype('i'),v.astype('i')
        k,l = (i+1)%n,(j+1)%m
        q,p = u-i,v-j
        return ((a[j,i]*(1-q)+a[j,k]*q)*(1-p)+(a[l,i]*(1-q)+a[l,k]*q)*p).astype('f')

    def wood(self,color,weather=1):
        x,y,rng,N = self.x,self.y,self.rng,self.noise
        t = y+.0028*N(4,7)+.0009*N(22,46)+.00038*N(49,109)
        knots = np.zeros_like(y)
        for _ in range(self.n//23):
            a,b = rng.uniform(.013,.987,2)
            dx,dy = (x-a)/rng.uniform(.011,.036),(y-b)/rng.uniform(.005,.014)
            r = np.hypot(dx,dy)
            t += .006*dy*np.exp(-r*r*.24)
            knots += (-.44+.32*np.cos(r*15))*np.exp(-r*r*.77)
        fibres = N(8,162)
        ring = np.sin(t*793+.49*fibres)
        fissure = N(13,307)+.47*N(34,164)+.34*N(self.n)
        scalar = 1+.087*N(3,17)+.093*N(9,47)+.111*fibres+.054*ring+.057*np.sin(t*2370)
        scalar += .086*N(self.n)+.053*N(70,376)+knots-.31*np.maximum(0,fissure-1.29)
        rgb = tone(color,scalar)
        silver = .104*weather+.226*N(9,35)+.138*N(29,72)+.11*N(self.n)
        rgb = mix(rgb,tone((1.07,1.,.95),rgb.mean(2)*1.10),silver*weather)
        return rgb


def mix(a,b,t):
    return a+(np.float32(b)-a)*np.clip(t,0,1)[:,:,None]


def tone(c,f):
    return np.float32(c)*f[:,:,None]


def peak(d,w):
    return np.exp(-np.square(d/w))


def bake(key):
    n = MATS[key][0]
    g = Texture(n, 617+sum(map(ord,key)))
    x,y,N = g.x,g.y,g.noise
    grain = N(n)
    fine = N(119)
    cloud = N(14)
    if key in ('Larch','Cleats','Stays','Leg'):
        color = {'Larch':(112,74,40),'Cleats':(84,57,31),'Stays':(87,62,49),'Leg':(73,56,45)}[key]
        rgb = g.wood(color,1.27)
        if key=='Larch':
            abrasions = N(44,233)*.63+N(18,121)*.57+.58*grain
            rgb += tone((22,17,13),N(12,43)) + tone((26,24,22),abrasions)
            for cx,cy in ((.303,.457),(.821,.649),(.457,.788),(.672,.251)):
                r = np.hypot((x-cx)*1.58,y-cy)
                rgb += tone((1,1,1),peak(r,.047)*(32*np.cos(436*r)-37))
        
        # Rolled edges, wet upper groove, old checks and frost at each foot.
        edge = np.minimum(y,1-y)
        rgb += tone((47,43,38),peak(edge-.052,.033)-1.09*peak(edge,.02))
        rgb *= (1-.175*peak(y-.91,.115))[:,:,None]
        if key=='Leg':
            foot = x
            flakes = .62*grain+.49*N(113)+.27*cloud+.61*peak(y,.28)-foot*12.5-.56
            rgb = mix(rgb,tone((222,231,247),1+.062*grain),flakes*3.07)
    elif key in ('Cut','Heartwood'):
        base = (89,62,37) if key=='Cut' else (101,70,45)
        a,b = x-.39,(y-.624)*.61
        r = np.hypot(a,b)+.004*N(21)+.0017*N(84)+.011*cloud
        rings = 1+.162*np.sin(279*r)+.086*np.sin(151*r)+.197*grain+.097*cloud+.16*fine
        for ang in (-2.824,-1.342,.473,1.915):
            d = a*np.sin(ang)-b*np.cos(ang)+.005*N(16)+.002*N(63)
            w = .0023+np.maximum(0,r-.141)*.017
            active = np.clip((a*np.cos(ang)+b*np.sin(ang)-.021)*16,0,1)
            rings -= active*(.83*peak(d,w)-.244*peak(d+w*1.9,.004))
        rgb = tone(base,rings)
        edge = np.minimum.reduce([x,y,1-x,1-y])
        rgb *= (1-.33*peak(edge,.066)+.172*peak(edge-.055,.013))[:,:,None]
        dust = (grain+.52*cloud+.48*fine-1.19)*1.4
        rgb = mix(rgb,(224,230,244),dust*peak(1-y,.182))
    elif key=='Thaw':
        # One UV field for the bare wood AND all raised powder surfaces. Fine,
        # stretched grains around the margins are independent on each board.
        xx,yy = (x-.5)*2.18,(y-.5)*1.8
        rgb = g.wood((115,77,45),1.36)
        edge = np.zeros_like(x)
        cover = np.full_like(x,-9.)
        for i,(axis,width,height,patches) in enumerate(BOARD):
            v = (yy-axis)/(.5*width)
            mask = abs(v)<1.116
            edge[mask] = abs(v[mask])
            # Crests flattened by repeated wiping along each bench.
            for xc,span,depth in patches:
                u = (xx-xc)/span
                core = 1.-np.abs(u)**1.48-.42*v*v+.115*np.sin(16*u+i)+.088*np.sin(11*v+i)
                if i>=5:
                    core -= .142+.131*np.sin(7*v+.003*xx)
                cover = np.where(mask,np.maximum(cover,core),cover)
            # Thin catches beside, and parallel to, the open drainage gaps.
            residue = .51*peak(abs(v)-.763,.262)+.093*np.cos(v*17+i)
            if i>=5:
                # Compressed linear streaks and the irregular trail of a hand wipe.
                residue += .19+.16*np.sin(v*11+i)+.098*np.sin(xx*12+v)+.083*np.cos(xx*20)
                residue += .075*peak(xx-.244,.27)
            elif i==0:
                residue += .082
            cover = np.where(mask,np.maximum(cover,residue-.63),cover)
        dust = N(188,218)*.159+grain*.153+N(42,74)*.101+N(71,344)*.124
        wind = N(7,95)*.166+N(9,202)*.106+N(23,42)*.115
        cover += dust+wind+.083*N(12)+.073*cloud
        cover -= .13*peak(edge-.906,.077)
        rgb *= (1-.48*peak(edge-.901,.064))[:,:,None]
        # Dark moisture halo at the melt line, silver bevels and scuff marks.
        rgb *= (1.-.27*peak(cover+.013,.24)+.16*peak(edge-.814,.082))[:,:,None]
        rgb = mix(rgb,(179,158,137),.28*N(8,198)+.19*grain-.18)
        frost = 1+.048*N(21)+.072*N(111)+.063*N(334)+.074*grain-.159*peak(cover,.16)
        snow = tone((225,232,252),frost)
        rgb = mix(rgb,snow,cover*5.6+.17)
    elif key=='Zinc':
        r = np.hypot(x-.5,y-.5)
        rgb = tone((138,133,128),1+.178*y+.113*grain+.081*fine+.12*cloud
                   -.66*peak(r-.334,.04)+.54*peak(r-.417,.015)-.72*peak(r-.494,.018))
    else:
        rgb = tone((217,227,247),1+.065*grain+.046*cloud+.051*fine)
    return np.clip(rgb,3,255)/255


def material(key):
    if key not in cache:
        n,rough,metal = MATS[key]
        im = bpy.data.images.new('Larch / '+key,n,n,alpha=False)
        rgba = np.ones((n,n,4),dtype='f')
        rgba[:,:,:3] = bake(key)
        im.pixels.foreach_set(rgba.ravel())
        im.pack()
        mat = bpy.data.materials.new(key)
        tree = mat.node_tree
        bs = tree.nodes['Principled BSDF']
        tex = tree.nodes.new('ShaderNodeTexImage')
        tex.image = im
        tex.location = (-410,240)
        tree.links.new(tex.outputs[0],bs.inputs['Base Color'])
        bs.inputs['Roughness'].default_value = rough
        bs.inputs['Metallic'].default_value = metal
        bs.inputs['Specular IOR Level'].default_value = .21
        cache[key] = mat
    return cache[key]
