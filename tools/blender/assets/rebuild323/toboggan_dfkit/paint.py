"""Varnished ash, steam-bent chestnut, wet edges and twisted hemp."""
import bpy
import numpy as np

MATS = {
    'Slats': (768,.62,0), 'Runner': (512,.68,0), 'Rail': (512,.65,0),
    'Side rail': (512,.69,0), 'Cleat': (512,.63,0), 'Post': (384,.7,0), 'Spindle': (384,.59,0),
    'Cut': (192,.79,0), 'Heartwood': (192,.79,0), 'Steel': (128,.44,.37),
    'Cord': (256,.88,0), 'Snow': (128,.78,0),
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
    if key in ('Side rail','Slats','Runner','Rail','Cleat','Post','Spindle'):
        tint={'Side rail':(80,47,30),'Slats':(172,89,35),'Runner':(58,35,23),'Rail':(85,55,37),
              'Cleat':(156,103,68),'Post':(98,50,24),'Spindle':(118,69,36)}[key]
        rgb=g.wood(tint,.38 if key=='Slats' else .63)
        scars=.49*N(57,177)+.27*grain+.44*N(23,194)+.21*N(11,91)
        edge=np.minimum(y,1-y)
        loss=np.maximum(0,scars+.65*peak(edge,.14)-.797)
        rgb+=tone((111,84,52),loss)
        rgb+=tone((35,24,14),peak(edge-.052,.031)-.97*peak(edge,.035))
        if key in ('Runner','Side rail','Post'):
            wear=.67*N(37,161)+.44*grain+.52*N(6,49)
            rgb += tone((93,58,27),np.maximum(0,wear-1.11))
            rgb *= (1-.25*peak(edge,.037)+.37*peak(edge-.05,.027))[:,:,None]
        if key=='Runner':
            rgb+=tone((33,22,11),N(23,41)*.36+N(86,209)*.46)
            # The wear band runs along the sole and fades as it curls above the snow.
            band=peak(y-.044,.026)*np.clip((.703-x)*22,0,1)
            rgb=mix(rgb,tone((169,166,162),1+.122*grain+.064*fine),band)
            rgb*= (1-.38*peak(y-.094,.02))[:,:,None]
        if key in ('Rail','Side rail','Cleat'):
            fasteners=(.159,.828) if key in ('Rail','Side rail') else (.041,.155,.328,.5,.672,.845,.959)
            for loc in fasteners:
                x1=(x-loc)*(20.2 if key in ('Rail','Side rail') else 11.9)
                y1=y-.5
                r=np.hypot(x1,y1)
                rgb*= (1-.73*peak(r,.218)+.35*peak(r-.226,.029))[:,:,None]
                head=tone((82,77,72),1+.28*np.sin(np.arctan2(y1,x1))+.27*fine+.127*grain+.53*peak(r-.131,.023))
                rgb=mix(rgb,head,(.15-r)*96)
        if key=='Rail':
            deposit=.22*N(44,68)+.26*N(191,38)+.19*grain+.16*fine-.95
            for a,b,w in ((.224,.31,.037),(.29,.6,.066),(.535,.869,.033),(.812,.181,.027),(.961,.589,.031)):
                deposit+=1.218*peak(x-a,w)*peak(y-b,.362)
            rgb=mix(rgb,tone((231,234,245),1+.065*grain+.05*fine),deposit*3.97)
        if key=='Slats':
            rgb+=tone((30,20,12),N(22,147)*.37+.291*N(9,22))
            rgb+=tone((22,13,6),N(6,88))
            rgb*= (1-.41*peak(edge,.043)+.27*peak(edge-.041,.016))[:,:,None]
    elif key=='Cord':
        # The three plies spiral around a swept tube, with finer yarn following the twist.
        angle=(x*8+y*3+.073*cloud+.043*fine)%1
        line=1+.154*np.sin(angle*6.283)+.129*np.sin(angle*43.982)+.13*grain+.089*N(77,133)
        line-=.474*peak(angle-.789,.083)
        rgb=tone((194,150,102),line)
    elif key=='Steel':
        rgb=tone((141,137,132),1+.134*grain+.097*cloud+.142*fine)
    elif key in ('Cut','Heartwood'):
        base = (118,68,40) if key=='Cut' else (83,47,29)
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
    else:
        rgb = tone((217,227,247),1+.065*grain+.046*cloud+.051*fine)
    return np.clip(rgb,3,255)/255


def material(key):
    if key not in cache:
        n,rough,metal = MATS[key]
        im = bpy.data.images.new('Toboggan / '+key,n,n,alpha=False)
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
        bs.inputs['Specular IOR Level'].default_value = .072 if key=='Slats' else .185
        cache[key] = mat
    return cache[key]
