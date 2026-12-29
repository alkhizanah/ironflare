"""Long-grain ash, lacquer, bruised saddle leather, forged heel plates, old nickel and frost."""
import bpy
import numpy as np
from math import tau

# sRGB tint, texture period, texels
palette = {
    'Ash': ((178,116,54),1.,512),
    'Cider': ((194,126,49),1.,512),
    'Honey': ((180,123,50),1.,512),
    'Running surface': ((184,126,62),1.,512),
    'Lamination': ((124,82,44),1.,256),
    'Toe': ((74,52,40),1.,192),
    'Heel': ((71,61,52),1.,192),
    'Strap': ((101,66,47),1.,256),
    'Hoop': ((52,43,37),1.,128),
    'Grip': ((55,49,46),1.,192),
    'Nickel': ((125,121,114),1.,256),
    'Snow': ((218,223,240),.14,256),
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
    if role in ('Ash','Cider','Honey','Running surface'):
        # The spoon, waist and tail all follow the same continuous grain.
        phase = (u+.014*noise(5,5)+.009*noise(8,15)+.003*mid)
        knot = np.hypot((u-.38)*.92,(v-.376)*3.1)
        phase += (u-.38)*spot(knot,.095)*.92
        lines=np.sin(phase*59+.48*noise(9,6))
        scratches = np.maximum(0,noise(96,11)+.51*grit-1.09)
        value = .94+.108*noise(21,3)+.109*noise(47,8)+.089*noise(141,47)+.045*mid+.053*lines+.086*grit
        value -= .27*spot(lines,.161)+.38*spot(knot,.029)
        value += .146*spot(v-.76,.29)-.23*spot(v-.14,.223)
        if role=='Honey': value-=.086*spot(v-.174,.242)
        if role=='Cider': value-=.039*spot(v-.174,.242)
        side = np.minimum(u,1-u)
        value -= .53*spot(side-.038,.027)+.22*spot(side,.064)
        value += .24*spot(side-.064,.012)
        color = tone(base,value)+tone((57,64,74),scratches)
        # Fine laminations and a milled longitudinal track on every sole.
        center=abs(u-.5)
        if role=='Running surface':
            color *= (1-.76*spot(center,.029)+.39*spot(u-.536,.015))[:,:,None]
        else:
            color *= (1-.22*spot(center,.013)-.19*spot(center-.312,.007))[:,:,None]
        snow = .38*noise(46,112)+.38*noise(19,85)+.29*grit+.22*mid+.18*coarse
        snow += .67*spot(v-.836,.061)+.52*spot(v-.485,.122)+.46*spot(side,.096)+.54*spot(v-.965,.037)-1.17
        if role=='Running surface': snow-=.27
        color=mix(color,tone((236,238,245),1+.057*grit+.041*fine),snow*4)
    elif role=='Lamination':
        color=tone(base,field+.29*np.cos(tau*u*3)+.15*noise(82,8))
    elif role=='Snow':
        color=tone(base,1+.087*coarse+.099*mid+.067*fine+.144*grit+.078*noise(88,64))
    elif role in ('Toe','Heel','Strap','Grip'):
        stain = noise(9,5)+.49*noise(17,19)+.49*mid
        color=tone(base,field+.11*stain+.07*noise(67,11))
        color += tone((59,47,31),spot(edge-.051,.028)+np.maximum(0,.75*grit+.64*mid-1))
        color *= (1-.45*spot(edge,.031))[:,:,None]
        if role=='Strap':
            color+=tone((110,94,72),spot(abs(v-.5)-.389,.014)*(u*25%1<.56))
        if role=='Grip':
            color *= (1-.26*spot(v-.937,.027)-.29*spot(v-.081,.029)+.11*spot(v-.9,.018))[:,:,None]
        rivets = {'Toe':[(.5,.918),(.5,.073)],'Heel':[(.213,.53),(.787,.53)],'Strap':[(.081,.5),(.919,.5)]}.get(role,[])
        for x,y in rivets:
            a,b = u-x,(v-y)*{'Toe':4.3,'Heel':.86,'Strap':.47}[role]
            r=np.hypot(a,b)
            radius = .127 if role!='Strap' else .035
            color=mix(color,(32,30,30),(1.36*radius-r)*144)
            color=mix(color,tone((158,159,157),1+.41*np.sin(np.arctan2(b,a))+.18*grit),(radius-r)*177)
            color+=tone((91,91,89),spot(r-radius*.82,radius*.18))
            color*= (1-.7*spot(r,radius*.48))[:,:,None]
        if role!='Grip':
            crust=.5*grit+.42*mid+.34*coarse+.27*fine-1.46+1.128*spot(1-v,.108)
            color=mix(color,(227,227,231),crust*3.4)
    else:
        value = field+.11*noise(72,11)+.116*noise(62,18)-.38*spot(v-.899,.031)
        color=tone(base,value)
        color=mix(color,(88,60,46),(mid*.49+.63*coarse+.45*grit-1.07)*1.37)
    return np.clip(color,4,254)/255
def material(key):
    if key in cache:
        return cache[key]
    n = palette[key][2]
    image = bpy.data.images.new('Skis / '+key,n,n,alpha=False)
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
    metallic = key in ('Nickel','Heel','Hoop')
    bs.inputs['Roughness'].default_value = .39 if key in ('Ash','Cider','Honey') else .57 if metallic else .83
    bs.inputs['Specular IOR Level'].default_value = .2
    bs.inputs['Metallic'].default_value = .31 if metallic else 0
    cache[key] = mat
    return mat
