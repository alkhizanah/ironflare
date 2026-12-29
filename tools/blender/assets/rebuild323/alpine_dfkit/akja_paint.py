"""Procedural textile, painted composite and metal albedos for the rescue akja."""
import bpy
import numpy as np

# width, height, sRGB base, metallic, roughness
SWATCHES = {
    'Vermilion gelcoat': (1536, 384, (187, 66, 21), .08, .62),
    'Rust twill': (512, 1024, (146, 62, 42), 0, .83),
    'Seat belt': (128, 768, (46, 47, 52), 0, .8),
    'Cam buckle': (256, 256, (150, 143, 132), .67, .36),
    'Ski steel': (1024, 128, (40, 40, 44), .42, .51),
    'Clevis plate': (256, 256, (42, 40, 42), .36, .56),
    'Tow grip': (256, 128, (201, 79, 37), .12, .56),
    'Wind crust': (128, 128, (222, 231, 244), 0, .91),
}


def paint(key):
    width, height, tint, metal, roughness = SWATCHES[key]
    rng = np.random.default_rng(804 + sum(map(ord, key)))
    y,x = np.indices((height,width),dtype='f')
    x = (x+.5)/width
    y = (y+.5)/height

    def noise(nx,ny):
        a = rng.normal(size=(ny,nx)).astype('f')
        u,v = x*nx,y*ny
        i,j = u.astype('i'),v.astype('i')
        k,l = (i+1)%nx,(j+1)%ny
        s,t = u-i,v-j
        return ((a[j,i]*(1-s)+a[j,k]*s)*(1-t)+(a[l,i]*(1-s)+a[l,k]*s)*t).astype('f')

    def peak(r,w):
        return np.exp(-np.square(r/w))

    def edge(d,s):
        return np.clip(.5+d/s,0,1)

    grain = rng.normal(size=x.shape).astype('f')
    mid = noise(max(8,width//24), max(6,height//24))
    fine = noise(width//5,height//5)
    chips = .48*grain + .62*fine + .25*mid
    base = np.array(tint,dtype='f')
    col = base+(mid*4 + fine*5 + grain*4)[...,None]

    def overlay(rgb,a):
        col[:] += (np.asarray(rgb,dtype='f')-col)*np.clip(a[...,None],0,1)

    def relief(h):
        col[:] += h[...,None]

    def rivet(u,v,r=.063):
        d = np.hypot(x-u,y-v)
        overlay((17,15,16),edge(r*1.28-d,.009))
        overlay((99,86,76),edge(r-d,.007))
        relief(peak(d-r*.76,.009)*20+peak(d,r*.94)*((y-v)*525-(x-u)*350+30))
        relief(-peak(d,.018)*45)

    if key == 'Vermilion gelcoat':
        # v traces the bowl cross-section from its underside across the rolled lip to the seat.
        relief(-47*peak(y,.16)-23*peak(y-.56,.024)+18*peak(y-.665,.025)
               -44*peak(y-.99,.096)+12*peak(y-.755,.034))
        relief(5*noise(220,12)+3*noise(32,8))
        wear = chips + .44*noise(100,35)+.42*peak(y-.19,.088)+.45*peak(y-.674,.058)
        overlay((92,44,32),edge(wear-1.39,.43)*.8)
        overlay((248,162,98),edge(wear-2.02,.25)*.75)
        # Fine scratches, with a lighter side to the exposed edge.
        for _ in range(316):
            u,v = rng.uniform(.01,.99),rng.uniform(.06,.96)
            du = rng.uniform(.0007,.0095)
            dv = rng.uniform(.002,.04)
            i,j = int(u*width),int(v*height)
            a,b = int(du*width+2),int(dv*height+2)
            sl = np.s_[max(0,j-b):j+b,max(0,i-a):i+a]
            line = (x[sl]-u)/du
            d = (y[sl]-v)/dv-rng.uniform(-1.25,1.25)*line
            h = (peak(d-.19,.11)*26-peak(d,.145)*86)*peak(line,.63)
            col[sl] += h[...,None]
        # Recessed webbing anchor slots in the pressed sides, including brushed retaining tabs.
        d = .245*.3/1.384
        for u in (.1225-d,.1225+d,.6225-d,.6225+d):
            dx = abs(x-u)
            def block(w,a,b):
                return edge(w-dx,.0012)*edge(y-a,.005)*edge(b-y,.005)
            overlay((67,36,25),block(.0096,.405,.57)*.82)
            overlay((44,43,46),block(.0086,.409,.574))
            overlay((121,115,106),block(.0076,.424,.551))
            relief(17*peak(dx-.0073,.0006)*block(.0086,.409,.566))
            overlay((192,183,171),block(.009,.405,.444))
            relief(38*peak(y-.444,.004)*edge(.0092-dx,.001))
        # Snow only in the windward pocket on the lip. Avoid printed all-around white trim.
        broad = noise(19,3)
        packed = .46*broad+.31*noise(80,5)+.17*grain+.12*fine
        amount = edge(.033+.045*packed-abs(y-.765),.033)
        amount *= edge(packed+.01,.72)
        overlay((226,235,244),amount)
    elif key == 'Rust twill':
        # Rounded piping and twin topstitch, with mild compression at both straps.
        xx = (x-.5)*.724
        yy = (y-.5)*1.584
        u,v = abs(xx)-.193,abs(yy)-.623
        d = .134-np.hypot(np.maximum(u,0),np.maximum(v,0))-np.minimum(0,np.maximum(u,v))
        wave = np.sin(x*2*np.pi*124)*np.cos(2*np.pi*y*279)
        relief(21*wave+6*np.sin(x*2*np.pi*63+y*2*np.pi*150)+6*grain+5*mid)
        relief(-42*peak(d+.015,.036)-23*peak(d-.008,.004)+33*peak(d,.005))
        relief(37*peak(d-.014,.0019)*((np.sin(2*np.pi*(xx+yy)*96)>.18)))
        for v in (-.315,.265):
            relief(-24*peak(yy-v,.059)-11*peak(yy-v,.102))
        relief(11*np.sin(yy*164+mid*1.52)*peak(d-.034,.041))
    elif key == 'Seat belt':
        rib = np.sin(2*np.pi*x*40+2*np.sin(2*np.pi*y*166))
        relief(7*rib+5*grain+5*np.cos(2*np.pi*y*241))
        r = np.minimum(x,1-x)
        relief(-21*peak(r,.051)+19*peak(r-.061,.014))
        relief(34*peak(r-.094,.0095)*(np.sin(y*2*np.pi*94)>-.21))
        # A box-X reinforcement at each fold of the webbing.
        for c in (.299,.607):
            a,b = abs(x-.5)/.352,abs(y-c)/.039
            d = np.minimum(abs(a-b),abs(np.maximum(a,b)-1))
            relief(-24*peak(d,.041)*(np.maximum(a,b)<1.04))
            relief(14*peak(d-.053,.022)*(np.maximum(a,b)<1.04))
    elif key == 'Cam buckle':
        relief(5*noise(220,9)+23*peak(y-.86,.079)-32*peak(y-.165,.045))
        slot = edge(.334-abs(x-.5),.008)*edge(.352-abs(y-.5),.01)
        overlay((23,25,26),slot)
        cloth = slot*edge(.298-abs(x-.5),.008)
        overlay((46,46,51),cloth)
        relief((6*np.sin(x*188)+5*grain)*cloth)
        bar = edge(.089-abs(y-.455),.01)
        overlay((135,134,126),bar)
        relief(39*peak(y-.535,.024)-37*peak(y-.365,.014))
        relief(31*peak(np.minimum(x,1-x)-.027,.013))
    elif key == 'Ski steel':
        relief(5*noise(38,3)+6*noise(20,74))
        relief(26*peak(y-.913,.036)+20*peak(y-.075,.021))
        rust = chips+.7*noise(46,7)
        overlay((117,65,40),edge(rust-1.35,.46)*.78)
        crust = .36*noise(64,13)+.33*chips+.16*noise(14,2)
        overlay((186,201,213),edge(crust-.22-y*.73,.5)*.9)
        relief(-15*peak(y,.05))
    elif key == 'Clevis plate':
        relief(5*noise(56,11)+13*peak(np.minimum(x,1-x)-.03,.012))
        overlay((106,69,53),edge(chips+.54*mid-1.65,.45))
        for u in (.292,.708):
            rivet(u,.291,.074)
        relief(-15*peak(y-1,.2))
    elif key == 'Tow grip':
        relief(6*noise(60,27)+3*grain-19*peak(np.minimum(x,1-x),.1))
        rivet(.5,.172,.042)
        relief(-14*peak(np.hypot(x-.5,y-.172)-.127,.008))
        overlay((86,54,43),edge(chips-1.11,.46))
    elif key == 'Wind crust':
        relief(5*grain+3.2*mid)

    image = bpy.data.images.new('Akja • '+key,width,height,alpha=False)
    rgba = np.ones((height,width,4),dtype='f')
    rgba[:,:,:3] = np.clip(col,3,253)/255
    image.pixels.foreach_set(rgba.ravel())
    image.pack()
    mat = bpy.data.materials.new(key)
    mat.use_nodes = True
    nt = mat.node_tree
    bs = nt.nodes.get('Principled BSDF')
    bs.inputs['Roughness'].default_value = roughness
    bs.inputs['Metallic'].default_value = metal
    tex = nt.nodes.new('ShaderNodeTexImage')
    tex.image = image
    tex.location = (-500,270)
    nt.links.new(tex.outputs['Color'],bs.inputs['Base Color'])
    return mat
