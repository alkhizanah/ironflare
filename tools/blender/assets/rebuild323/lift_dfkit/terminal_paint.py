"""Baked station finishes. Reuse the project's Alpine wood, stone and snow bakes."""
from pathlib import Path
import sys

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'alpine_dfkit'))
import surface

# Grain goes along v. Plank width is a tenth of the period.
surface.paints.update({
    'Larch': ('935f38', 2.24, 'pine'),
    'Heartwood': ('6e4a33', 2.0, 'pine'),
    'Smoke boards': ('655c55', 2.36, 'boards'),
    'Slate boards': ('665f59', 2.64, 'boards'),
    'Frost': ('dbe5f1', 3.4, 'snow'),
    'Fieldstone': ('897e71', 2.5, 'brick'),
    'Mortar': ('918b82', 2.15, 'metal'),
})
# Width, height, period, RGB, roughness, metalness.
coats = {
    'Dipped zinc': (256,256,1.12,(153,159,161),.46,.59),
    'Roll steel': (256,256,1.26,(67,69,70),.53,.45),
    'Wheel': (256,256,.88,(85,113,135),.52,.37),
    'Groove': (128,128,.66,(29,32,35),.73,.18),
    'Plate': (128,128,1.,(76,74,71),.54,.52),
    'Glazing': (384,384,1.,(27,37,45),.32,.05),
    'Enamel': (512,128,1.,(47,80,123),.47,.08),
    'Tread': (256,256,1.35,(83,80,73),.71,.28),
}


def period(key):
    return coats[key][2] if key in coats else surface.paints[key][1]


def material(key):
    if key not in coats:
        mat=surface.material(key)
        if key=='Mortar':
            shader=mat.node_tree.nodes.get('Principled BSDF')
            shader.inputs['Metallic'].default_value=0
            shader.inputs['Roughness'].default_value=.86
        return mat
    w,h,_,base,rough,metal=coats[key]
    rng=np.random.default_rng(340+sum(map(ord,key)))
    y,x=np.indices((h,w),dtype='f')
    x,y=(x+.5)/w,(y+.5)/h

    def noise(nx,ny):
        v=rng.normal(size=(ny,nx)).astype('f')
        a,b=x*nx,y*ny
        i,j=a.astype('i'),b.astype('i')
        t,q=a-i,b-j
        r,s=(i+1)%nx,(j+1)%ny
        return (v[j,i]*(1-t)+v[j,r]*t)*(1-q)+(v[s,i]*(1-t)+v[s,r]*t)*q

    def peak(d,width):
        return np.exp(-(d/width)**2)

    fine=rng.normal(size=x.shape)
    patch=noise(8,7)
    mottle=noise(40,42)
    z=5*patch+6*mottle+6*fine+4*noise(83,12)
    col=np.asarray(base)+z[...,None]
    def shade(a):
        col[:] += a[...,None]
    def over(rgb,a):
        col[:] += (np.asarray(rgb)-col)*np.clip(a[...,None],0,1)
    def rivet(u,v,r,ratio=1.):
        dx,dy=(x-u)*ratio,y-v
        d=np.hypot(dx,dy)
        over((23,20,19),np.clip((r*1.36-d)*300,0,1))
        over((151,151,146),np.clip((r-d)*300,0,1))
        shade(peak(d,r*.8)*(500*dy-360*dx)-24*peak(d-r*.8,.008))

    if key=='Enamel':
        # Three asymmetric, snow-lit facets painted on a blue enamel field.
        for left,top,right,high in ((.025,.239,.424,.69),(.579,.802,.977,.68),(.241,.509,.763,.9)):
            m=np.minimum((x-left)/(top-left),(right-x)/(right-top))
            a=(m>0)&(y<.115+high*m*.85)&(y>.115)
            over((222,230,236),a)
            over((158,182,206),a&(x>top-(.84-y)*.046)&(y>.154))
        shade(-38*peak(np.minimum.reduce([x*4,4-4*x,y,1-y]),.072))
        for u in (.017,.983):
            for v in (.084,.916):
                rivet(u,v,.026,4)
    elif key=='Glazing':
        # Cold sky and trees sporadically reflected between rubbed glazing bars.
        valley=.51+.103*noise(6,1)+.026*noise(57,1)
        shade(26*(y-.47)+15*patch+8*mottle)
        over((20,25,29),np.clip((valley-y)*8,0,1)*.68)
        shade((15*mottle+6*fine+19)*peak(y-valley-.015,.057))
        d=np.minimum.reduce([x,y,1-x,1-y])
        for L in [d,np.minimum(abs(x-.5),abs(y-.49))]:
            over((34,27,23),L<.025)
            shade(33*peak(L-.021,.004)-12*peak(L-.029,.01))
        shade((23+11*fine)*peak(d-.06,.024))
    elif key=='Tread':
        # Raised lozenges on the boarding plate.
        a=(x+y)*10; b=(x-y)*10
        d=np.minimum(abs(a%1-.5),abs(b%1-.5))
        shade(30*peak(d-.09,.048)-27*peak(d,.042)+9*mottle)
    else:
        wear=.6*patch+.52*mottle+.3*fine+.37*noise(35,8)
        over((116,70,44),np.clip((wear-1.26)*2,0,.85))
        shade(5*noise(62,8)+5*noise(6,12)+18*np.maximum(0,wear-1.54))
        if key=='Dipped zinc':
            shade(10*noise(83,72))
        if key=='Plate':
            edge=np.minimum.reduce([x,1-x,y,1-y])
            shade(-32*peak(edge,.027)+25*peak(edge-.044,.014))
            for u in (.2,.8):
                for v in (.2,.8):rivet(u,v,.085)
    img=bpy.data.images.new('Terminal • '+key,w,h,alpha=False)
    pix=np.ones((h,w,4),dtype='f')
    pix[:,:,:3]=np.clip(col/255,.015,.995)
    img.pixels.foreach_set(pix.ravel())
    img.pack()
    mat=bpy.data.materials.new(key)
    mat.use_nodes=True
    nt=mat.node_tree
    bs=nt.nodes.get('Principled BSDF')
    bs.inputs['Metallic'].default_value=metal
    bs.inputs['Roughness'].default_value=rough
    tex=nt.nodes.new('ShaderNodeTexImage')
    tex.image=img
    tex.location=(-500,270)
    nt.links.new(tex.outputs['Color'],bs.inputs['Base Color'])
    return mat
