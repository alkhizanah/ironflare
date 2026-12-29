"""Procedural alpine timber atlas. Every board has a separate split-grain strip."""
from functools import cache
import numpy as np
import bpy

STRIPS = 18
WIDTH = 84
HEIGHT = 1408
CENTRES = [round(-.76+.152*i,3) for i in range(11)]
PICKET_TOPS = [1.523,1.509,1.493,1.482,1.470,1.451,1.469,1.448,1.473,1.492,1.482]
END = .927
RAIL = 1.00121


def uv(strip, a, t):
    return ((strip+.018+.964*a)/STRIPS,.003+.994*t)


def weather(strip):
    rng = np.random.default_rng(14471+strip)
    w,h = WIDTH, HEIGHT
    y,x = np.indices((h,w),dtype='f')
    x = ((x+.5)/w-.018)/.964
    y = ((y+.5)/h-.003)/.994
    grain = rng.standard_normal((h,w),dtype='f')

    def noise(a, b, s=x, t=y):
        g = rng.standard_normal((b,a),dtype='f')
        u,v = s*a,t*b
        k,l = np.floor(u).astype('i'), np.floor(v).astype('i')
        u,v = u-k,v-l
        return ((1-u)*(1-v)*g[l%b,k%a]+u*(1-v)*g[l%b,(k+1)%a]+
                (1-u)*v*g[(l+1)%b,k%a]+u*v*g[(l+1)%b,(k+1)%a]).astype('f')

    def spot(d,r):
        return np.exp(-(d/r)**2)

    def mix(rgb,target,weight):
        return rgb+(np.array(target,'f')-rgb)*np.clip(weight,0,1)[:,:,None]

    picket, post, brace, rail = strip<11, strip in (11,12), strip in (13,14), strip in (15,16)
    if strip == 17:
        a = np.hypot((x-.21),((y*11)%1-.71))
        annual = np.sin(100*a+noise(12,205)*.65)
        return np.array((122,103,84),'f')+(16*annual+10*grain+9*noise(9,114))[:,:,None]

    rgb0 = (94,88,82) if picket else (102,97,92) if post else (123,101,81) if brace else (103,67,16)
    u = x+.033*noise(3,5)+.009*noise(6,19)+.003*noise(17,120)
    knots = np.zeros_like(x)
    for j in range(2 if strip%3 else 3):
        cx,cy = rng.uniform(.1,.9), (j+rng.uniform(.26,.83))/3.2
        radius = rng.uniform(.043,.118)
        dx,dy = x-cx,(y-cy)*13
        r = np.hypot(dx,dy*.42)
        u -= dx*spot(r,2.04*radius)*.94
        eye = np.hypot(dx+.029*noise(4,89),dy*.63)
        knots += (-51*spot(eye,radius*.68)+19*spot(eye-radius,.19*radius)
                  -31*spot(eye-.84*radius,.14*radius)+17*np.sin(eye*98)*spot(eye,1.64*radius))

    fibres, streak, curl = noise(53,32,u), noise(19,5,u), noise(8,8,u)
    furrow = np.sin(u*171+2.2*curl+noise(6,51)*.69)
    value = 14*streak+12*curl+16*fibres+15*grain+7*furrow+knots
    value += 12*noise(29,163,u)+13*noise(73,310,u)
    value += 7*(fibres-np.roll(fibres,1,1))
    value -= 27*np.maximum(0,noise(64,13,u)-.90)
    # Split several differently sized grain checks, including hairline tip cracks.
    for j in range(8):
        loc,cy = rng.uniform(.047,.953),rng.uniform(.07,.95)
        if j < 2:
            cy = float(j)
        line = u-loc+.003*noise(1,154)
        rx = rng.uniform(.004,.014)
        value += (17*spot(line+rx*1.6,rx)-69*spot(line,rx))*spot(y-cy,rng.uniform(.045,.21))
    value += 21*spot(x-.04,.015)+10*spot(x-.958,.019)
    value -= 30*spot(x,.027)+29*spot(x-1,.027)
    value -= 28*spot(y,.026)+23*spot(y-1,.016)
    if not rail:
        value -= 22*np.maximum(1-y*6,0)
    if picket:
        value += [-3,3,1,-7,4,1,-2,-7,3,0,1][strip]
        for join in (.36,.737):
            value -= 12*spot(y-join,.052)
    if rail:
        value *= .77
        value -= 23*spot(x-.065,.055)+19*spot(x-.95,.052)

    rgb = np.array(rgb0,'f')+value[:,:,None]
    sap = np.clip(noise(12,7,u)+.4*noise(37,93,u)-.29,0,1)
    rgb += sap[:,:,None]*np.array((12,3,-8),'f')
    if picket:
        # Oxide and nail ends on the back. The front is behind the actual rails.
        for station in (.62,1.14):
            dx = (x-.5)*.092
            dy = y*(PICKET_TOPS[strip]-.111)+.111-station
            r = np.hypot(dx,dy)
            rgb -= (54*spot(r,.012)+21*spot(dx,.005)*spot(dy+.013,.019))[:,:,None]
            tip = 57+66*spot(r,.003)+51*spot(dy-.002,.0014)+grain*5
            rgb = mix(rgb,np.array((5,3,0),'f')+tip[:,:,None],(.006-r)*960)
    if rail:
        fringe = x-.966+.013*noise(3,61)+.009*grain+.008*noise(15,421)
        rgb = mix(rgb,(211,220,232),np.clip(fringe*66,0,1))
        # Each iron nail has a discoloured halo, rim, dome and small bright glint.
        # Higher tiers also have actual projecting nail heads.
        for station in [*CENTRES,-END,END]:
            big = abs(station)>.8
            dx,dy = (y-.5)*(2*RAIL)-station, (x-.5)*.126
            rad = .025 if big else .0118
            r = np.hypot(dx,dy)
            rgb -= (61*spot(r,rad*1.44)+28*spot(r-rad,.002))[:,:,None]
            rgb += (spot(dx,rad*.8)*spot(dy+.017,rad*1.8))[:,:,None]*np.array((16,-3,-11),'f')
            metal = 40+29*spot(r,.74*rad)+62*spot(r-rad*.77,rad*.105)
            metal += 79*spot(np.hypot(dx+.26*rad,dy-.32*rad),rad*.27)+grain*9
            rgb = mix(rgb,np.array((5,3,0),'f')+metal[:,:,None],(1.07-r/rad)*10)
    return rgb


@cache
def atlas(name):
    if name=='timber':
        rgb = np.hstack([weather(i) for i in range(STRIPS)])
    else:
        n = 256 if name=='snow' else 96
        y,x = np.indices((n,n),dtype='f')
        rng = np.random.default_rng(39)
        grit = rng.standard_normal((n,n),dtype='f')
        if name=='snow':
            relief = np.zeros_like(grit)
            for size,amplitude in ((4,5),(11,6),(31,7),(97,7)):
                grid = rng.standard_normal((size,size),dtype='f')
                i,j = x*size/n,y*size/n
                u,v = i.astype('i'),j.astype('i')
                i,j = i-u,j-v
                relief += amplitude*((1-i)*(1-j)*grid[v,u]+(1-i)*j*grid[(v+1)%size,u]+
                           i*j*grid[(v+1)%size,(u+1)%size]+i*(1-j)*grid[v,(u+1)%size])
            rgb = np.array((242,245,255),'f')+(10*grit+relief)[:,:,None]
        else:
            r = np.hypot(x-n/2,y-n/2)/(n*.47)
            light = 121+11*grit-51*np.exp(-((r-.72)/.079)**2)+46*np.exp(-((r-.895)/.04)**2)
            light -= 45*np.clip((r-.91)*10,0,1)
            light += 58*np.exp(-((x/n-.376)**2+(y/n-.61)**2)/.009)
            light -= 29*np.clip((.57-y/n)*3.7,0,1)
            rgb = np.array((4,1,-4),'f')+light[:,:,None]
    rgba = np.ones((*rgb.shape[:2],4),dtype='f')
    rgba[:,:,:3] = np.clip(rgb,6,255)/255
    return rgba


def material(name):
    pixels = atlas(name)
    h,w = pixels.shape[:2]
    image = bpy.data.images.new('Pass · '+name,w,h,alpha=False)
    image.pixels.foreach_set(pixels.ravel())
    image.pack()
    mat = bpy.data.materials.new('Fence '+name)
    nodes = mat.node_tree.nodes
    bs = next(n for n in nodes if n.type=='BSDF_PRINCIPLED')
    tex = nodes.new('ShaderNodeTexImage')
    tex.image = image
    tex.location = (-510,250)
    mat.node_tree.links.new(tex.outputs['Color'],bs.inputs['Base Color'])
    bs.inputs['Metallic'].default_value = .76 if name=='iron' else 0
    bs.inputs['Roughness'].default_value = .49 if name=='iron' else .84
    return mat
