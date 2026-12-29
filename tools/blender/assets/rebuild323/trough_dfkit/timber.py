"""Longitudinal fibres, dark splash zones and radial drying checks."""
import sys
from pathlib import Path
import bpy
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'cordwood_dfkit'))
import woodgrain

# The two axes in the log bake represent distance around and along the stem.
swatch = {
    'Hewn fir':((96,68,44),'Oak',1.64,768),
    'Wet cut':((71,45,28),'cut',.7,512),
    'Inside':((94,75,57),'Oak',1.1,384),
    'Lip':((112,71,40),'Brace',.93,512),
    'Butt':((46,37,30),'cut',.58,384),
    'Sleeper':((52,41,32),'Oak',.63,384),
    'Snow':((229,234,249),'Snow',.32,192),
    'Zinc':((109,110,116),'Zinc',.21,192),
    'Stud':((141,146,151),'Zinc',.08,128),
    'Iron':((49,48,48),'Zinc',.17,128),
    'Spring':((66,65,62),'water',.5,128),
}


def bake(key):
    tint,kind,scale,n=swatch[key]
    rng=np.random.default_rng(401+sum(map(ord,key)))
    y,x=(np.indices((n,n),dtype='f')+.5)/n
    peak=woodgrain.peak
    fine=rng.standard_normal(x.shape,dtype='f')
    def noise(nx,ny):
        a=rng.standard_normal((ny,nx),dtype='f')
        u,v=x*nx,y*ny
        i,j=u.astype('i'),v.astype('i')
        p,q=u-i,v-j
        k,l=(i+1)%nx,(j+1)%ny
        return ((a[j,i]*(1-p)+a[j,k]*p)*(1-q)+(a[l,i]*(1-p)+a[l,k]*p)*q).astype('f')
    if kind=='cut':
        dx,dz=x-.5,y-.5
        a,d=np.arctan2(dz,dx),np.hypot(dx,dz)
        r=d*(1+.027*np.sin(5*a)+.018*np.cos(8*a))+.0016*noise(35,35)+.0011*fine
        rr=(r*69+.33*np.sin(68*r)+.5)%1-.5
        shade=12*noise(20,20)+12*noise(84,24)+13*fine-40*peak(rr,.125)+17*peak(rr-.22,.19)
        shade+=6*np.sin(940*x+9*y)+8*np.cos(171*a)+17*(.15-d)
        for j in range(24):
            angle=j*np.pi/12+rng.uniform(-.12,.12)
            v=d*np.sin(a-angle)+.0019*noise(50,50)+.014*d*noise(9,9)
            start=rng.uniform(.125,.38) if j%3 else rng.uniform(.007,.126)
            width=rng.uniform(.0014,.004)
            shade-=np.clip((d*np.cos(a-angle)-start)*40,0,1)*(121*peak(v,width)+24*peak(v,width*2))
        shade-=50*peak(d,.022)+34*np.clip((d-.398)*13,0,1)
        if key=='Butt':
            shade*=.77
            for i in range(7):
                v=x-rng.random()+.004*noise(3,17)+.013*noise(6,4)
                shade-=64*peak(v,.004)
        col=np.array(tint,dtype='f')+shade[...,None]
    elif kind=='water':
        col=np.array(tint,dtype='f')+(7*noise(17,12)+9*noise(66,54)+4*fine+
                13*np.sin(132*y+6*noise(16,17)))[...,None]
    else:
        col=woodgrain.bake(kind,n,tint,124+sum(map(ord,key)))*255
        if kind in ('Brace','Oak'):
            v=10*noise(153,15)+13*noise(92,6)+9*noise(39,7)
            for i in range(26):
                dx=x-rng.random()+.003*noise(10,6)+.0008*fine
                dy=y-rng.random()
                v+=peak(dy,.193)*(-72*peak(dx,.0029)+27*peak(dx+.004,.0021))
            col+=v[...,None]
            col+=(7*noise(175,121)+12*noise(249,46)+10*fine)[...,None]
            if key=='Hewn fir':
                for cx,cy in ((.176,.344),(.873,.682)):
                    d=np.hypot((x-cx)*.81,(y-cy))
                    col+=(peak(d,.041)*(-48+38*np.sin(d*870))-36*peak(d,.016))[...,None]
                col*=(.48+.63*np.clip((abs(x-.5)-.12)*3.87,0,1))[...,None]
            if key=='Sleeper':
                col*=.91
                col-=np.maximum(0,noise(21,36)-.8)[...,None]*44
    return np.clip(col,3,255)/255


def material(key):
    n=swatch[key][-1]
    im=bpy.data.images.new('Alpine trough • '+key,n,n,alpha=False)
    pixels=np.ones((n,n,4),dtype='f')
    pixels[:,:,:3]=bake(key)
    im.pixels.foreach_set(pixels.ravel())
    im.pack()
    mat=bpy.data.materials.new(key)
    mat.use_nodes=True
    nodes,link=mat.node_tree.nodes,mat.node_tree.links.new
    p=nodes.get('Principled BSDF')
    tex=nodes.new('ShaderNodeTexImage')
    tex.image=im
    tex.location=(-520,260)
    link(tex.outputs['Color'],p.inputs['Base Color'])
    p.inputs['Roughness'].default_value={'Zinc':.56,'Wet cut':.5,'Spring':.16,'Inside':.43,'Iron':.57}.get(key,.81)
    if key in ('Zinc','Iron','Stud'):
        p.inputs['Metallic'].default_value=.45
    return mat
