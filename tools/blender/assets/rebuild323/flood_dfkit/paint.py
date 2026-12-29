"""Baked metal, fluted optics and snow for the two piste lights, in sRGB."""
import bpy
import numpy as np

# sRGB, roughness, metallic, albedo resolution, projection width in metres
surfaces = {
    'Mast': ((74,73,74), .64, .28, 384, 1.02),
    'Casting': ((76,76,77), .51, .36, 256, .62),
    'Shield': ((13,12,12), .82, .02, 192, .67),
    'Back': ((61,60,61), .58, .31, 384, .63),
    'Face': ((65,64,63), .61, .36, 256, .65),
    'Pivot': ((134,128,119), .42, .46, 128, .17),
    'Zinc': ((130,129,128), .47, .44, 192, .56),
    'Ring': ((141,139,140), .43, .4, 256, .6),
    'Optic': ((151,153,159), .25, .17, 384, .45),
    'Strap': ((139,138,138), .47, .37, 256, .67),
    'Door': ((118,117,114), .67, .27, 256, .53),
    'Panel': ((105,105,104), .69, .29, 256, .57),
    'Cable': ((26,25,25), .59, .04, 64, .36),
    'Concrete': ((75,67,58), .83, 0, 384, 1.18),
    'Snow': ((229,234,252), .87, 0, 256, .71),
}
cache = {}


def bake(name):
    color, _, _, n, _ = surfaces[name]
    y,x = (np.indices((n,n),dtype=np.float32) + .5)/n
    rng = np.random.default_rng(721+sum(map(ord,name)))
    def rand(w,h=None):
        h = h or w
        a = rng.normal(size=(h,w)).astype('f')
        u,v = x*w,y*h
        i,j = u.astype('i'),v.astype('i')
        k,l = (i+1)%w,(j+1)%h
        s,t = u-i,v-j
        return ((a[j,i]*(1-s)+a[j,k]*s)*(1-t)+(a[l,i]*(1-s)+a[l,k]*s)*t).astype('f')
    def rim(a,s):
        return np.exp(-(a/s)**2)
    def paint(c,v):
        return np.array(c,dtype='f')*v[:,:,None]
    def overlay(old,new,f):
        return old+(np.float32(new)-old)*np.clip(f,0,1)[:,:,None]
    grit = rng.normal(size=x.shape).astype('f')
    pocks,scale,cloud = rand(128),rand(45),rand(10)
    corrosion = rand(76,132)+.56*grit+.72*scale+.45*cloud
    oxide = np.maximum(0,corrosion-1.86)
    # Zinc crystal bloom, scuffs and intermittent iron oxide in the lowest recesses.
    grain = .086*cloud+.105*scale+.104*pocks+.113*grit+.062*rand(27,4)
    rgb = paint(color,1+grain)
    rgb += paint((74,59,45), oxide)
    rgb -= paint((30,29,28), np.maximum(0,-corrosion-1.95))
    edge = np.minimum.reduce([x,1-x,y,1-y])
    if name=='Snow':
        d = .255+.17*rand(8,5)+.16*rand(42,24)+.16*rand(80,51)+.095*grit
        rgb = overlay(paint((255,254,255),1+.02*grit), (163,182,224), d)
    elif name=='Cable':
        rgb = paint(color,1+.056*grit+.09*rand(34,5))
    elif name=='Concrete':
        rgb += paint((11,11,11),rand(68)+1.16*grit+rand(178)) + paint((8,10,13),rand(119))
        rgb = overlay(rgb,(216,224,237),np.maximum(0,.44*cloud+.42*grit+.45*scale-1.1))
    elif name=='Mast':
        rgb = .79*rgb + .21*np.float32(color)
        rgb += paint((15,15,15), .37*rand(123,5)+.25*rand(264,52)+.67*oxide)
        rgb *= (1-.24*rim((x*4)%1-.1,.011))[:,:,None]
    elif name in ('Face','Door','Panel','Back','Shield'):
        # Recessed door seam, rubber gasket, bright exposed cast-edge lips.
        d = edge-.002*scale
        rgb += paint((1,1,1),-27*rim(d-.031,.012)+41*rim(d-.048,.007)
                     +21*rim(d-.011,.007)-22*rim(d-.065,.022))
        if name=='Shield':
            rgb *= .41
        if name=='Back':
            a = ((x-.5)*10.5+.5)%1
            ribs = -27*rim(a-.28,.115)+85*rim(a-.46,.091)+21*rim(a-.55,.07)
            f = np.clip((d-.072)*60,0,1)
            gland = np.hypot(x-.5,y-.173)
            rgb += paint((1,1,1),ribs*f*np.clip((gland-.094)*38,0,1))
            rgb = overlay(rgb,(25,23,22),np.clip((.091-gland)*160,0,1))
            rgb += paint((136,133,124),rim(gland-.067,.013)+.65*rim(gland-.036,.01))
        if name=='Door':
            for h in (.24,.74):
                rgb = overlay(rgb,(51,48,44),np.clip((.027-abs(x-.055))*320,0,1)*np.clip((.103-abs(y-h))*132,0,1))
            latch = np.maximum(abs(x-.84)*.67,abs(y-.52))
            rgb = overlay(rgb,(43,44,44),np.clip((.081-latch)*172,0,1))
            rgb += paint((115,111,103),rim(latch-.064,.008)+.97*rim(latch-.024,.014))
        if name!='Shield':
            # Four captive screws with recessed cross slots and polished shoulders.
            for cx in (.084,.916):
                for cy in (.094,.906):
                    r = np.hypot(x-cx,y-cy)
                    rgb = overlay(rgb,(35,32,26),np.clip((.042-r)*195,0,1))
                    rgb += paint((183,173,157),rim(r-.029,.007)+.88*rim(r,.018))
                    rgb -= paint((77,76,76),np.maximum(rim(x-cx,.003),rim(y-cy,.003))*rim(r,.015))
    elif name=='Strap':
        field = y+.003*scale
        rgb *= (.82+.23*field-.48*rim(field-.054,.047)-.55*rim(field-.945,.029)
                +.47*rim(field-.095,.026)+.34*rim(field-.893,.036))[:,:,None]
        s = (x*6)%1-.5
        bolt = np.hypot(s,(y-.5)*.72)
        rgb += paint((1,1,1),-63*rim(bolt-.121,.048)+73*rim(bolt-.078,.027)
                     -52*rim(bolt,.042)+53*rim(bolt-.193,.014))
    elif name in ('Ring','Optic','Pivot'):
        a,b = (x-.5)*2,(y-.5)*2
        r,t = np.hypot(a,b),np.arctan2(b,a)
        if name=='Optic':
            # Mirror panels around the bulb, stepped Fresnel fluting and a broad
            # winter sky reflection. The deep gasket is in the surrounding ring.
            facet = np.floor(t*24/np.pi)*np.pi/24
            f = rng.uniform(-1,1,48).astype('f')[np.floor(t*24/np.pi).astype(int)%48]
            # Narrow vertical flutes over an offset crescent of reflected sky.
            light = 23*f*rim(r-.71,.38)+9*np.sin(facet*13+r*28)-34*b
            light -= 40*rim(r-.89,.034)+67*rim(r-1,.034)+38*rim(r-.364,.049)
            light += 24*rim(r-.74,.023)+41*rim(r-.216,.045)+30*rim(r,.16)
            light += 10*np.cos(79*r)+21*np.sin(55*a)+13*np.sin(112*a)+7*grit
            light -= 38*rim(b-.442,.246)*rim(a+.08,.650)
            glints = 110*rim(a+.39,.25)*rim(b+.151,.107)+79*rim(a-.35,.119)*rim(b-.32,.094)
            glints += 65*rim(b+.395-.301*a,.078)*rim(a-.1,.58)
            rgb = np.float32(color)+(light+glints)[:,:,None]
        elif name=='Ring':
            f = 57*np.sin(t*2+.3)+15*np.sin(7*t)+9*np.sin(27*t)
            rgb += (f+52*rim(r-.953,.019)-48*rim(r-.992,.016))[:,:,None]
            rgb = overlay(rgb,(28,28,29),(.846-r)*95)
            for i in range(6):
                ang = i*np.pi/3
                d = np.hypot(a-.913*np.cos(ang),b-.913*np.sin(ang))
                rgb += paint((1,1,1),-115*rim(d,.044)+135*rim(d-.03,.008))
        else:
            rgb += (23*b-65*rim(r-.695,.089)+56*rim(r-.874,.04)+33*rim(r-.531,.06))[:,:,None]
    return np.clip(rgb,3,255)/255


def material(name):
    if name not in cache:
        _,rough,metal,n,_ = surfaces[name]
        img = bpy.data.images.new('Floodlight / '+name,n,n,alpha=False)
        data = np.ones((n,n,4),dtype='f')
        data[:,:,:3] = bake(name)
        img.pixels.foreach_set(data.ravel())
        img.pack()
        mat = bpy.data.materials.new(name)
        bs = mat.node_tree.nodes['Principled BSDF']
        node = mat.node_tree.nodes.new('ShaderNodeTexImage')
        node.location = (-420,240)
        node.image = img
        mat.node_tree.links.new(node.outputs[0],bs.inputs['Base Color'])
        bs.inputs['Roughness'].default_value = rough
        bs.inputs['Metallic'].default_value = metal
        bs.inputs['Specular IOR Level'].default_value = .045 if name=='Shield' else .21
        cache[name] = mat
    return cache[name]
