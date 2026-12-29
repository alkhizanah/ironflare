"""Studio recipes for adzed wood, bloom on iron and wind-packed winter snow."""
palette={'Chestnut':('85522d','timber'),'Old ties':('483325','timber'),'Checked ends':('70462d','rings'),
         'Wet heart':('452d21','timber'),'Zinc':('908d8b','iron'),'Gunmetal':('363437','iron'),
         'snow':('e9efff','snow'),'Spring':('526167','pool')}
WOOD,OLD,END,WET,ZINC,METAL,SNOW,WATER=palette
def painted(key,pixels,cut=False):
    h,w=pixels.shape[:2]
    img=bpy.data.images.new(key,w,h,alpha=cut)
    img.pixels.foreach_set(np.clip(pixels,0,1).astype('f').ravel());img.pack()
    m=bpy.data.materials.new(key)
    m.use_nodes=True
    nd=m.node_tree.nodes;ln=m.node_tree.links
    bs=nd.get('Principled BSDF')
    im=nd.new('ShaderNodeTexImage');im.image=img;im.location=(-577,80)
    ln.new(im.outputs[0],bs.inputs['Base Color'])
    if cut:
        m.use_backface_culling=False
        gate=nd.new('ShaderNodeMath');gate.operation='GREATER_THAN';gate.inputs[1].default_value=.44;gate.location=(-267,-140)
        ln.new(im.outputs[1],gate.inputs[0]);ln.new(gate.outputs[0],bs.inputs['Alpha'])
        bs.inputs['Specular IOR Level'].default_value=.15
    bs.inputs['Metallic'].default_value=.57 if palette[key][1]=='iron' else 0.
    bs.inputs['Roughness'].default_value={'iron':.46,'pool':.315,'snow':.89}.get(palette[key][1],.42 if key==WET else .72)
    return m
def texture(key):
    base,kind=palette[key]
    R=np.random.default_rng(3159+sum(map(ord,key)))
    w,h={'timber':(1024,512) if key==WOOD else (768,384),'rings':(512,384),'iron':(192,192),'snow':(192,192)}.get(kind,(256,256))
    v,u=np.mgrid[:h,:w]
    u=u/w;v=v/h
    def noise(a,b=None):
        b=b or a
        table=R.standard_normal((b,a))
        x=u*a;y=v*b
        i=x.astype(int);j=y.astype(int)
        x-=i;y-=j
        return ((1-x)*table[j,i]+x*table[j,(i+1)%a])*(1-y)+y*((1-x)*table[(j+1)%b,i]+x*table[(j+1)%b,(i+1)%a])
    g=R.standard_normal(u.shape)
    c=noise(4,6)*.52+noise(9,14)*.32+noise(26,32)*.23+noise(72,128)*.16
    col=np.array(list(bytes.fromhex(base)))/255
    rgb=(1+.118*g+.194*c)[:,:,None]*col
    def glaze(tint,mask):
        a=np.clip(mask,0,1)[:,:,None]
        rgb[:]=rgb*(1-a)+a*tint
    if kind=='timber':
        y=v+.006*noise(4,14)+.002*noise(9,45)+.0007*noise(32,168)
        for i in range(9):
            a,b=(.328,.23) if i==0 else R.uniform(.09,.91,2)
            x=(u-a)*2.0;dy=v-b
            wide=R.uniform(.031,.061)
            distance=np.sqrt(x*x+dy*dy*1.26)
            df=distance/wide
            y+=dy*np.exp(-df*df*.32)*.88
            rgb*=(1-.43*np.exp(-df*df)+.238*np.sin(df*14)*np.exp(-df*df*.49))[:,:,None]
        fiber=.124*noise(13,212)+.131*noise(38,315)+.094*noise(6,69)
        rings=np.sin(y*433+2*noise(9,53))
        rgb*=np.clip(.98+fiber+.14*rings+.086*np.cos(y*1190)-.193*(rings>.83),.24,1.65)[:,:,None]
        for row in range(14):
            section=slice(row*h//14,(row+1)*h//14)
            for i in range(3):
                a=R.uniform(.01,.97)
                dy=np.abs(y[section]-(row+R.uniform(.03,.94))/14)
                grain=np.clip((1-dy/R.uniform(.0017,.005)-abs(u[section]-a)/R.uniform(.029,.194))*2.9,0,1)
                rgb[section]*=(1-.714*grain)[:,:,None]
        glaze([.667,.592,.496],np.clip(.038+.071*noise(4,151)+.062*g+.065*c,0,.21))
        glaze([.861,.691,.482],.39*(g+noise(75,205)>.2+2.02))
        glaze([.156,.107,.068],.54*(g+noise(67,256)<-2.17))
        if key==WOOD and number==40:
            rgb*=np.clip(1.216-1.17*np.sin(v*pi)**2,.32,1.27)[:,:,None]
        if key=='Powdered ledge':
            cx=.45+.165*np.sin(u*18)+.11*noise(21,4)
            sy=.234+.158*np.sin(23*u+.51)+.17*noise(38,9)+.12*c+.071*g
            glaze([.88,.911,.963],np.clip((sy-np.abs(v-cx))*7,0,1))
        if key==WET:rgb*=.73
    elif kind=='rings':
        x=u-.507+.008*c;y=(v-.805)*.626+.008*c
        d=np.hypot(x,y)+.009*noise(8)+.003*noise(34)
        rings=np.cos(275*d+.27*noise(95))
        rgb*=np.clip(.92+.199*rings-.413*(rings>.67)+.12*np.sin(93*d)+.107*g,.19,1.6)[:,:,None]
        angle=np.arctan2(y,x)
        for j in range(9):
            a=R.uniform(-pi,0)
            segment=abs(np.sin(angle-a+.034*c+.005*g+.063*np.sin(d*21+j)))
            glaze([.118,.068,.039],(segment*d<.0032)*(d>R.uniform(.045,.397))*.91)
        glaze([.126,.09,.067],.38*np.exp(-v*5))
    elif kind=='iron':
        glaze([.449,.241,.109],np.clip((c+g*.53-1.16)*.72,0,.8))
        rgb*=np.clip(1+.087*noise(28)+.153*noise(61,15),.5,1.44)[:,:,None]
    elif kind=='snow':rgb=(1+.029*c+.02*g)[:,:,None]*col
    else:
        d=np.hypot((u-.5)*.27,v-.091)+.007*c
        rgb=(.69+.075*c+.105*np.sin(d*229)*np.exp(-d*20))[:,:,None]*col
    a=np.ones((h,w,4),'f');a[:,:,:3]=rgb
    return painted(key,a)

def octagon(a,b,r):
    return [(-a+r,-b),(a-r,-b),(a,-b+r),(a,b-r),(a-r,b),(-a+r,b),(-a,b-r),(-a,-b+r)]
def prism(center,d1,d2,d3,section,length,m,ends=None,skip=()):
    c=V(center)
    start=[c+d1*x+d2*y-d3*length*.5 for x,y in section]
    end=[p+d3*length for p in start]
    solid(start,end,m,d3,ends=ends,skip=skip)
def stud(base,n,r,m=ZINC,depth=.006,sides=None):
    k=sides or (5,7,9)[tier]
    n=V(n);x=n.cross(Z if abs(n.z)<.82 else Y).normalized();y=n.cross(x)
    rim=[base+r*(x*cos(i*tau/k)+y*sin(i*tau/k)) for i in range(k)]
    for j in range(k):
        face([rim[j-1],rim[j],base+n*depth],m,soft=True)
def fit():
    a=V(tuple(map(min,zip(*verts))));b=V(tuple(map(max,zip(*verts))))
    for p in verts:
        for i in range(3):
            if p[i]>0:p[i]*=spec['hi'][i]/b[i]
            elif p[i]<0:p[i]*=spec['lo'][i]/a[i]
