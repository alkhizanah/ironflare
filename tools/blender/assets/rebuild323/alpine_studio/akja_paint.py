"""UV paints for the Akja. Only the albedo maps are needed at draw time."""
palette = {
    'Fire enamel':('bd4414','enamel'), 'Folded lip':('d95220','lip'),
    'Oiled canvas':('883c28','canvas'), 'Seat belt':('39373c','belt'),
    'Buckle':('aaa69f','buckle'), 'Runner':('303138','runner'),
    'Mount':('39383b','mount'), 'Strut':('302f31','steel'),
    'Hand grip':('cd521f','paint'), 'Frost':('e9f1ff','snow')
}

def texture(key):
    color,kind=palette[key]
    color=np.array(list(bytes.fromhex(color)))/255
    R=np.random.default_rng(3203+sum(map(ord,key)))
    width,height={
        'enamel':(1024,256),'lip':(768,96),'runner':(768,80),'belt':(640,96),
        'canvas':(768,384),'buckle':(128,128),'mount':(128,160)
    }.get(kind,(128,128))
    v,u=np.mgrid[:height,:width]
    u=u/width; v=v/height
    def noise(a,b=None):
        b=b or max(2,round(a*height/width))
        grid=R.normal(size=(b,a))
        x=u*a;y=v*b;i=x.astype(int);j=y.astype(int)
        x-=i;y-=j
        return ((1-x)*grid[j,i]+x*grid[j,(i+1)%a])*(1-y)+y*((1-x)*grid[(j+1)%b,i]+x*grid[(j+1)%b,(i+1)%a])
    grit=R.standard_normal(u.shape)
    vol=noise(9)*.48+noise(18)*.35+noise(45)*.28+noise(80)*.23+noise(154)*.19
    rgb=(1+.055*grit+.122*vol)[:,:,None]*color
    def mix(tint,mask):
        a=np.clip(mask,0,1)[:,:,None]
        rgb[:]=rgb*(1-a)+a*tint
    def stains():
        # Grit, iron oxide and fine paint splinters. Slashes vary in length and rake.
        wear=noise(59)*.41+noise(153)*.44+grit*.42+vol*.84
        mix([.27,.141,.093],(wear-.99)*1.61)
        mix([.72,.632,.55],(wear-1.86)*3)
        for i in range(max(10,width//7)):
            y=v-R.uniform(.04,.96); x=u-R.random()+y*R.uniform(-.12,.12)
            dist=np.abs(x)/(R.uniform(.74,1.79)/width)+np.abs(y)/(R.uniform(.012,.21))
            mix([.266,.141,.091],(1-dist+grit*.11)*.72)
    def bolt(x,y,r):
        d=np.hypot((u-x)*width/height,v-y)/r
        mix([.063,.064,.071],(1.31-d)*5)
        mix([.51,.432,.354],(1-d)*6)
        mix([.836,.729,.584],(1-d)*6*np.maximum(0,(v-y)/r))
        mix([.136,.126,.117],(np.abs(v-y+(u-x)*.5)<r*.089)*(d<.68))
    if kind in ('enamel','lip','paint'):
        stains()
        if kind=='enamel':
            rgb*=(.44+.599*np.sin(v*pi*.70)-.285*np.exp(-(1-v)*17))[:,:,None]
            # Corners around the rolled edge lose more of the orange topcoat.
            mix([.9,.55,.32],(v>.952)*.52)
            mix([.35,.15,.078],(v>.99)*.55)
        if kind=='lip':
            rgb*=(.754+.306*np.sin(pi*v))[:,:,None]
            mix([.99,.72,.54],np.exp(-((v-.435)/.049)**2)*.61)
            mix([.27,.125,.084],(v<.093)*.73)
            frost=.23*noise(13)+.34*noise(57)+.26*grit+.34*vol+1.75*v-1.112
            mix([.94,.966,1],frost*3.89*(v>.494))
    if kind=='canvas':
        # Warp/weft flecks and an elliptical cord sewn into the shaped cushion.
        x=abs(v-.5)*2.01;y=abs(u-.5)*2.01
        d=1-np.hypot(np.maximum(0,x-.717),np.maximum(0,y-.874)*2.06)/.283
        warp=np.cos(v*2*pi*82);weft=np.cos(u*2*pi*168)
        rgb*=(.979+.224*warp+.21*weft+.143*np.sin(556*u+269*v)+grit*.118+.1*noise(103))[:,:,None]
        rgb*=(.68+.365*np.clip(d*2.9,0,1))[:,:,None]
        mix([.235,.097,.081],np.exp(-((d-.218)/.057)**2)*.76)
        mix([.92,.517,.362],np.exp(-((d-.292)/.044)**2)*.67)
        seam=(np.sin(483*u+204*v)>.04)*(abs(d-.337)<.023)
        mix([.898,.60,.422],seam*.75)
        for j in (.295,.665):
            rgb*=(1-.343*np.exp(-((u-j)/.046)**2))[:,:,None]
    if kind=='belt':
        rgb*=(.98+.16*np.sin(1301*u)*np.sin(297*v)+.105*np.sin(162*v))[:,:,None]
        for edge in (.076,.925):
            mix([.066,.064,.075],abs(v-edge)<.029)
            mix([.532,.492,.447],(abs(v-edge)<.015)*(np.sin(423*u)>.05)*.69)
        for j in (.226,.463,.837):
            x=(u-j)*9;y=v-.5
            seam=np.minimum(abs(abs(x)-abs(y)),abs(np.maximum(abs(x),abs(y))-.357))
            mix([.061,.058,.065],(seam<.039)*(np.maximum(abs(x),abs(y))<.38))
            mix([.42,.403,.359],(seam<.017)*(np.maximum(abs(x),abs(y))<.38)*(.61+.36*np.sin(v*86)))
    if kind=='buckle':
        rgb*=np.clip(.95+.091*noise(6,120)+.157*np.cos((u+v)*8),.67,1.28)[:,:,None]
        gap=(abs(u-.5)<.364)&(abs(v-.5)<.348)
        mix([.091,.084,.081],gap)
        mix([.22,.215,.235],gap&(abs(u-.5)<.301))
        mix([.825,.788,.72],gap&(abs(u-.5)<.076))
        mix([.968,.951,.91],((v>.938)|(u<.059))*.84)
        mix([.296,.279,.269],(v<.072)|(u>.94))
    if kind=='runner':
        stains()
        rgb*=(.864+.135*np.cos(7*v))[:,:,None]
        mix([.53,.547,.555],(v<.1)*.86)
        mix([.69,.69,.688],(v>.931)*.71)
        icy=.28*noise(27)+.14*noise(100)+.227*grit+.127*vol-(v*.63+.075)
        mix([.801,.829,.881],np.clip(icy*4,0,.91))
    if kind=='mount':
        stains()
        rgb*=(.71+.29*np.sin(v*pi))[:,:,None]
        mix([.55,.54,.515],(u<.045)|(v>.966))
        for x in (.29,.71):bolt(x,.251,.085)
    if kind=='snow':
        rgb=(1+.023*vol+.026*grit)[:,:,None]*color
    px=np.ones((height,width,4),dtype=np.float32)
    px[:,:,:3]=np.clip(rgb,.01,1)
    img=bpy.data.images.new('Akja '+key,width,height,alpha=False)
    img.pixels.foreach_set(px.ravel());img.pack()
    mat=bpy.data.materials.new(key);mat.use_nodes=True
    nodes=mat.node_tree.nodes;bs=nodes.get('Principled BSDF')
    tx=nodes.new('ShaderNodeTexImage');tx.location=(-432,186);tx.image=img
    mat.node_tree.links.new(tx.outputs[0],bs.inputs['Base Color'])
    bs.inputs['Roughness'].default_value={'enamel':.49,'lip':.39,'buckle':.33,'runner':.55,'mount':.5}.get(kind,.82)
    if kind in ('buckle','runner','mount','steel'):bs.inputs['Metallic'].default_value=.38
    return mat
