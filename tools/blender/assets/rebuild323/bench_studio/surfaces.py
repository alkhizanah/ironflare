"""Offline paint for six individually weathered planks and their hardware."""
palette = {
    'Mountain larch':('916032','timber'), 'Quarter sawn ends':('906239','ends'),
    'Bush hammered granite':('423d36','stone'), 'Blued steel':('403b35','steel'),
    'Nickel rivets':('817972','steel'), 'Compacted snow':('eaf1ff','snow')
}

def texture(key):
    base,kind=palette[key]
    color=np.array(list(bytes.fromhex(base)))/255
    R=np.random.default_rng(3701+sum(map(ord,key)))
    w,h={'timber':(1280,768),'ends':(256,256),'stone':(384,384),
         'snow':(256,256),'steel':(128,256)}[kind]
    v,u=np.mgrid[:h,:w]
    u=u/w;v=v/h
    def noise(a,b=None):
        b=b or a
        table=R.standard_normal((b,a))
        x=u*a;y=v*b
        i=x.astype(int);j=y.astype(int)
        x-=i;y-=j
        return ((1-x)*table[j,i]+x*table[j,(i+1)%a])*(1-y)+y*((1-x)*table[(j+1)%b,i]+x*table[(j+1)%b,(i+1)%a])
    grit=R.standard_normal(u.shape)
    cloud=.54*noise(6)+.38*noise(12)+.26*noise(24)+.20*noise(48)+.14*noise(96)
    rgb=(1+.086*grit+.195*cloud)[:,:,None]*color
    def glaze(tint,weight):
        a=np.clip(weight,0,1)[:,:,None]
        rgb[:]=rgb*(1-a)+a*tint
    if kind=='timber':
        row=np.floor(v*6).astype(int)
        y=v*6-row
        rgb*=np.array([1,.923,.98,.88,1,.941])[row,None]
        # Growth lines bend around the knot shoulders, with short black checks in dry grain.
        g=v+.00267*noise(5,29)+.0016*noise(11,73)+.00063*noise(22,148)
        for j in range(6):
            area=slice(j*h//6,(j+1)*h//6)
            for i in range(5):
                a=R.uniform(.025,.975);b=R.uniform(.1,.9)
                x=(u[area]-a)*R.uniform(8,14)
                dy=(y[area]-b)
                r=np.sqrt(x*x+1.55*dy*dy)
                knot=R.uniform(.081,.18)
                g[area]+=dy*.124*np.exp(-r*r*14)
                grain=.46*np.exp(-(r/knot)**2)+.225*np.cos(r*86)*np.exp(-r*r*16)
                rgb[area]*=(1-grain)[:,:,None]
            for i in range(20):
                a=R.uniform(.02,.98)
                fracture=np.abs(g[area]*6-j-R.uniform(.04,.96))
                stripe=fracture/(.005+R.uniform(.003,.014))+abs(u[area]-a)/R.uniform(.015,.119)
                rgb[area]*=(1-.81*np.clip((1-stripe)*2.3,0,1))[:,:,None]
        p=2*pi*g
        streak=np.sin(97*p+noise(7,39)*2.3)
        fiber=.173*streak+.105*np.sin(317*p)+.128*noise(7,247)+.108*noise(49,549)
        rgb*=np.clip(.97+fiber-.25*(streak>.93),.28,1.55)[:,:,None]
        edge=np.minimum(y,1-y)
        glaze([.66,.60,.505],.098+.173*noise(6,98)+.112*cloud+.25*np.exp(-edge*21))
        glaze([.94,.79,.563],(edge<.027)*(.38+.15*grit))
        glaze([.255,.172,.116],(np.sin(412*p)>.93)*.27)
        # Oxidation halos around the steel washers, then a wet edge below the snow.
        x=(u-.5)*1.98
        radial=np.hypot(abs(x)-.76,(y-.5)*np.where(row<3,.16,.11))
        rgb*=(1-.51*np.exp(-(radial/.027)**2))[:,:,None]
        rgb*=(1-.315*(row==5)*np.exp(-(1-y)*18))[:,:,None]
        glaze([.179,.128,.078],np.clip(noise(58,145)*.42+cloud*.31+grit*.21-.569,0,.78))
        glaze([.831,.764,.65],np.clip(noise(88,192)*.28+grit*.21-.527,0,.8))
        disk=(radial<.0148)&(row<3)
        glaze([.224,.208,.174],disk)
        glaze([.615,.595,.55],disk&(radial<.011))
        glaze([.839,.795,.713],disk&(radial<.009)&(y>.518))
        f=.0031*noise(17,91)+.0032*noise(58,275)+.0023*grit
        sy=-.33+np.minimum(row,2)*.18+y*.16
        main=1-np.hypot((x+.695)/.29,(sy+.07)/.227)
        rear=1-np.hypot((x+.16)/.56,(sy-.145-.014*np.sin(17*x))/.058)
        right=1-np.hypot((x-.715)/.178,(sy+.262)/.049)
        mask=np.maximum.reduce([main,rear,right])
        glaze([.145,.102,.078],(row<3)*np.clip(.52+mask,0,.47))
        snow=(mask+.094*cloud+.104*grit+.25*noise(73,196))*.9
        # Streaks taper toward the clear hand-swept section. Wet wood remains between them.
        drag=1-np.abs((sy+.117+.032*np.cos(x*9)+f)/.046)
        drag*=np.maximum(0,1-np.abs((x+.245)/.68))
        trail=np.maximum(drag*.83+noise(12,408)*.74+grit*.29-1.54,0)
        joint=(edge<.084)*np.maximum(.04,.77-np.abs(x+.18))
        flecks=(row<3)*np.maximum.reduce([snow*5,trail*1.65,joint*(cloud+grit*.64)*1.41])
        glaze([.895,.921,.986],flecks)
        glaze([.867,.886,.946],(row==5)*(y>.929)*(cloud+.45*grit-.206))
    elif kind=='ends':
        x=u-.19;y=v-.155
        d=np.hypot(x,.72*y)+.008*cloud
        a=np.arctan2(y,x)
        rgb*=(1+.165*np.sin(85*d)+.092*np.sin(172*d)-.31*(np.cos(85*d)>.657))[:,:,None]
        glaze([.235,.143,.073],(np.abs(np.cos(a*9+.037*cloud))<.043)*(d>.18)*.93)
        glaze([.744,.647,.509],np.minimum.reduce((u,1-u,v,1-v))<.038)
    elif kind=='stone':
        aggregate=.126*noise(89)+.143*noise(177)+.14*grit+.078*noise(31)
        rgb*=np.clip(.949+aggregate-.115*cloud,.35,1.66)[:,:,None]
        glaze([.584,.549,.489],(aggregate>.425)*.54)
        glaze([.166,.155,.147],(aggregate<-.412)*.83)
        glaze([.193,.159,.118],np.exp(-v*7)*.83)
        rgb*=(1-.46*np.exp(-(1-v)*9))[:,:,None]
    elif kind=='snow':
        rgb=(1+.022*cloud+.026*grit)[:,:,None]*color
    else:
        rgb*=np.clip(.965+.092*noise(69,8)+.07*grit,.34,1.64)[:,:,None]
        glaze([.386,.237,.139],(cloud+grit*.37>1.125)*.57)
    data=np.ones((h,w,4),dtype=np.float32)
    data[:,:,:3]=np.clip(rgb,.01,1)
    image=bpy.data.images.new('Bench '+key,w,h,alpha=False)
    image.pixels.foreach_set(data.ravel());image.pack()
    material=bpy.data.materials.new(key);material.use_nodes=True
    nodes=material.node_tree.nodes
    bs=nodes.get('Principled BSDF')
    tex=nodes.new('ShaderNodeTexImage');tex.location=(-435,169);tex.image=image
    material.node_tree.links.new(tex.outputs[0],bs.inputs['Base Color'])
    bs.inputs['Roughness'].default_value={'steel':.47,'stone':.93,'timber':.62}.get(kind,.82)
    if kind=='steel':bs.inputs['Metallic'].default_value=.49
    return material
