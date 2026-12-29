"""Alpine woodpile bakes. Each end-grain cell contains its own pith and checks."""
from math import tau
import bpy
import numpy as np

# Values in sRGB. UV v follows the fibres on the longitudinal wood bakes.
PALETTE = {
    'Saw cuts': (768, (131, 94, 66), .83, 0),
    'Fir bark': (512, (105, 89, 75), .92, 0),
    'Oak': (512, (86, 65, 49), .87, 0),
    'Brace': (256, (122, 93, 74), .81, 0),
    'Snow': (256, (242, 248, 255), .84, 0),
    'Strap': (256, (65, 62, 61), .65, .36),
    'Zinc': (64, (162, 161, 155), .48, .55),
}


def peak(x, w):
    return np.exp(-(x/w)**2)


def bake(key, size, tint, seed):
    rng = np.random.default_rng(seed)
    y,x = (np.indices((size,size), dtype='f') + .5) / size
    def noise(nx,ny=None):
        ny = ny or nx
        sample = rng.normal(size=(ny,nx)).astype('f')
        u,v = x*nx, y*ny
        i,j = u.astype('i'), v.astype('i')
        a,b = u-i,v-j
        k,l = (i+1)%nx,(j+1)%ny
        return ((sample[j,i]*(1-a)+sample[j,k]*a)*(1-b)+(sample[l,i]*(1-a)+sample[l,k]*a)*b).astype('f')
    fine = rng.normal(size=x.shape).astype('f')
    mist,patch,detail = noise(6),noise(21),noise(72)
    col = np.zeros((size,size,3),dtype='f') + np.array(tint,dtype='f')
    def shade(lum):
        col[:] += lum[...,None]
    def mix(rgb,w):
        col[:] += (np.asarray(rgb)-col)*np.clip(w,0,1)[...,None]

    if key == 'Saw cuts':
        # A milled face with real radial cracks. Vary each living circumference
        # independently of the pith. A flaking outer sleeve keeps even far cuts dark.
        px,py = 2*x-1,2*y-1
        dx,dy = px-rng.uniform(-.17,.17),py-rng.uniform(-.15,.15)
        d,a = np.hypot(dx,dy),np.arctan2(dy,dx)
        r = 1.105*np.hypot(px,py)+.016*mist+.012*patch+.007*detail+.009*fine
        rings = d*(1+.032*np.sin(3*a+seed)+.011*np.cos(7*a))+.009*mist+.003*patch+.0018*detail
        rings = rings*rng.uniform(12,21)+.35*np.sin(17*d+seed)
        line = (rings+.5)%1-.5
        shade(7*mist + 9*patch + 8*detail + 10*fine - 35*peak(line,.13)+10*peak(line-.21,.13))
        shade(6*np.sin(240*x+53*y+seed+patch*.28)-27*peak(d,.08)+14*peak(r-.72,.121))
        shade(-23*peak(r-.81,.055))
        for i in range(rng.integers(3,7)):
            angle = rng.uniform(0,tau)
            da = a-angle
            u,v = d*np.cos(da),d*np.sin(da)
            start,end = rng.choice([.01,.05,.29,.44,.56]),rng.uniform(.75,1.22)
            width = rng.uniform(.005,.015)*(1.1+u*.34)
            v += .004*detail + .009*patch + .021*mist*u
            shadow = peak(v,width)*np.clip((u-start)*24,0,1)*np.clip((end-u)*35,0,1)
            shade(-111*shadow + 33*peak(v-width*1.4,width*.63)*(u>start))
            branch = peak(v+.31*(u-.43),.007)*(u>.43)*(u<.75)
            shade(-61*branch)
        bark = np.array([50,37,28])+(14*patch+16*detail+15*fine+9*mist)[...,None]
        mix(bark,(r-.812)*52)
        shade(-32*peak(r-.83,.019)+20*peak(r-.882,.031))
    elif key in ('Oak','Brace','Fir bark'):
        bark = key=='Fir bark'
        # Crazing, dark channels and bleached raised fibres.
        flow = x+.008*noise(8,3)+.0035*noise(25,7)+.0018*detail
        for _ in range(8):
            dx,dy=x-rng.random(),y-rng.random()
            radius = np.hypot(dx,dy*.53)
            flow += .88*dx*peak(radius,.033)
            shade(23*peak(radius,.02)*np.sin(radius*890)-47*peak(radius,.011))
        g = np.sin(430*flow+mist)
        sep = noise(74,12)+.44*noise(117,33)+.25*detail
        shade(8*mist+9*detail+15*fine+12*noise(129,21)+15*noise(67,7))
        shade(8*np.sin(940*flow+.21*patch)-20*peak(g,.23))
        shade(-53*np.maximum(0,sep-.74)+26*np.maximum(0,-sep-1.13))
        if bark:
            lobe = noise(34,11)+.45*noise(65,13)+.26*patch
            shade(13*noise(65,5)+9*noise(128,19)+13*noise(19,6)-32*peak(lobe,.21)+15*peak(lobe+.35,.15))
            mix((203,198,198),(patch+.57*detail+.78*fine-1.34)*.75)
        else:
            shade(12*noise(45,6)+11*noise(210,13))
            mix((164,152,142),(.38*mist+.46*patch+.35*fine-.89)*.54)
    elif key=='Snow':
        shade(5*mist+6*patch+9*detail+8*fine)
    elif key=='Strap':
        shade(4*mist+7*patch+7*fine+5*detail)
        mix((149,81,47),(mist*.36+patch*.42+fine*.55-.8)*.68)
        # Side plate is just under half a metre wide. Small heads are baked
        # into the far mesh and covered by separate hardware on the near meshes.
        shade(34*peak(y-.967,.015)-26*peak(y-.028,.018))
        for u in (.081,.919):
            dx,dy=(x-u)*6.25,y-.5
            d=np.hypot(dx,dy)
            mix((26,21,19),(.325-d)*42)
            mix((128,123,113),(.26-d)*43)
            shade(peak(d,.22)*(163*dy-106*dx))
            shade(-50*peak(d-.212,.022))
    else:
        shade(16*patch+13*fine+6*mist)
    return np.clip(col,5,255)/255


def material(key):
    size,tint,rough,metal=PALETTE[key]
    rgba=np.ones((size,size,4),dtype='f')
    if key=='Saw cuts':
        w=size//4
        for i,offset in enumerate([21,-22,9,5,-8,17,-19,3,12,-12,0,7,-7,-14,18,-1]):
            base=np.array(tint)+offset*np.array((1,.97,.82))
            x,y=i%4*w,i//4*w
            rgba[y:y+w,x:x+w,:3]=bake(key,w,base,88+i)
    else:
        rgba[:,:,:3]=bake(key,size,tint,87+sum(map(ord,key)))
    im=bpy.data.images.new('Cordwood 012 • '+key,size,size,alpha=False)
    im.pixels.foreach_set(rgba.ravel())
    im.pack()
    mat=bpy.data.materials.new(key)
    mat.use_nodes=True
    nt=mat.node_tree
    p=nt.nodes.get('Principled BSDF')
    tex=nt.nodes.new('ShaderNodeTexImage')
    tex.image=im
    tex.location=(-550,260)
    nt.links.new(tex.outputs['Color'],p.inputs['Base Color'])
    p.inputs['Roughness'].default_value=rough
    p.inputs['Metallic'].default_value=metal
    return mat
