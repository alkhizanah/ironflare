"""Tileable cleavage, coarse mineral inclusions and windblown powder at field scale."""
import numpy as np
from PIL import Image
import bpy

ROCK = 'Feldspar and biotite'
SNOW = 'Windpack'
PERIOD = {ROCK: 2.11, SNOW: 1.03}


SIZE = 1152
BAND = 832


def atlas(v,stone):
    # The lower bank exposes the darker, denser intrusion.
    return (v*SIZE+(SIZE if stone in (1,2) else 0))/(SIZE+BAND)


def smooth(v):
    t = np.clip(v,0,1)
    return t*t*(3-2*t)


def bake(folder,key):
    snow = key==SNOW
    size = 320 if snow else SIZE
    rng = np.random.default_rng(214724)
    y,x = (np.indices((size,size),dtype='f')+.5)/size

    def field(a,b=None):
        b = b or a
        source = np.pad(rng.standard_normal((b,a),dtype='f'),2,mode='wrap')
        return np.asarray(Image.fromarray(source).resize((size,size),
                          Image.Resampling.BICUBIC,box=(2,2,a+2,b+2)))

    strata = field(5)
    vein = field(12)
    cloud = field(31)
    grit = field(132)
    flakes = field(290)
    sand = field(582)
    dust = rng.standard_normal(x.shape,dtype='f')
    if snow:
        flutes = np.sin(2*np.pi*(x+6*y)+1.7*strata+.39*cloud)
        shade = 9*strata+11*cloud+10*grit+15*dust+9*flutes+10*vein
        rgb = np.array([246,248,255],dtype='f')+shade[...,None]
        wind = smooth(.72*vein+.53*strata+.34*cloud-.11)
        rgb -= wind[...,None]*np.array([36,32,10],dtype='f')
        relief = 1.05*grit+.67*dust+2.75*flutes+.55*cloud
    else:
        # Folded quartz stringers and sparsely exposed hairlines. The
        # different mineral domains have their own crystal sizes and colours.
        tw = .62*strata+.23*vein+.12*cloud+.038*grit+.017*flakes
        schist = np.sin(2*np.pi*(4*x+5*y)+tw*3.2)
        shards = .62*grit+.72*flakes+.5*sand+.42*dust+.16*cloud
        mica = smooth(-1.71*shards-.51)
        feldspar = smooth(1.4*field(74)+.74*grit+.45*flakes-.76)
        quartz = smooth(1.51*shards-.72)
        matrix = 87+8.1*strata+9.2*vein+7*cloud+9.8*schist+8*grit+8*flakes+9*sand+12*dust
        matrix += 31*quartz-29*mica+9*feldspar
        relief = 2.7*strata+1.89*vein+1.54*cloud+.64*grit+.42*flakes+.19*sand+.095*dust
        for u,v,phase,amount in ((3,4,.3,1),(5,7,.04,.51),(3,-2,.159,.68)):
            t = (u*x+v*y+.134*tw+phase)%1-.5
            w = smooth(.58*field(10)+.23*cloud+.145*grit+.51)*amount
            dark = np.exp(-(t/.022)**2)
            light = np.exp(-((t-.038)/.04)**2)
            matrix += w*(-42*dark+24*light-13*np.exp(-((t+.02)/.08)**2))
            relief += w*(.55*light-1.05*dark)
        # Raised, broken lichen islands with pale scales and rust-stained rims.
        deposit = field(65)*.54+field(94)*.5+.43*cloud+.31*flakes+.25*sand
        iron = smooth(deposit*2.2-2.61)
        moss = smooth((field(42)*.77+.32*vein+.47*grit+.25*sand)*2.3-3.68)
        warm = 2.45+2.6*strata+2.1*cloud+10*feldspar
        rgb = np.stack([matrix+warm,matrix+.15*warm,matrix-.55*warm],axis=-1)
        for mask,col in ((iron,(165,121,72)),(moss,(151,156,95))):
            scale = mask[...,None]*.76
            rgb = rgb*(1-scale)+scale*(np.array(col,dtype='f')+(24*grit+12*dust)[...,None])
            relief += .34*mask
        # The base of the wall is damp and in the lee of the lip.
        bloom = .5+.5*np.cos((x-.56)*2*np.pi+.1*vein)
        rgb *= (1.12-.13*bloom)[...,None]
        h = 1-y+.011*cloud+.006*grit+.003*flakes
        rgb *= (.77+.23*smooth(h*3.85))[...,None]
        # Fine crystals cling a few centimetres above grade. Break the
        # margin around embedded corners and little wet patches of mica.
        high = .038+.006*vein+.005*strata+.009*cloud+.004*grit+.002*dust
        frost = smooth((high-(1-y))*142+.3)
        rgb = rgb*(1-frost[...,None])+frost[...,None]*(np.array([171,184,207],dtype='f')+
                            (13*cloud+9*grit+11*dust)[...,None])
        relief *= 1-.64*frost
        # Biotite is denser in the upright and the step than in the core.
        # Keep these walls in the same draw while retaining consistent grain.
        dense = rgb[-BAND:]*(.739+.035*vein[-BAND:])[...,None]
        rgb = np.vstack([dense,rgb])
        relief = np.vstack([relief[-BAND:],relief])
    filename = folder/('snow024.jpg' if snow else 'gneiss024.jpg')
    Image.fromarray(np.clip(rgb,14,255).astype('uint8')).save(filename,quality=90,subsampling=0)
    gy,gx = np.gradient(relief)
    depth = .63 if snow else .73
    normals = np.stack((-gx*depth,gy*depth,np.ones_like(gx)),axis=-1)
    normals /= np.linalg.norm(normals,axis=-1,keepdims=True)
    normalfile = filename.with_name('n-'+filename.name)
    Image.fromarray(np.clip(127.5+127.5*normals,0,255).astype('uint8')).save(
        normalfile,quality=82,subsampling=0)
    return filename,normalfile


def material(key,files):
    mat = bpy.data.materials.new(key)
    mat.use_nodes = True
    nodes,link = mat.node_tree.nodes,mat.node_tree.links.new
    p = nodes.get('Principled BSDF')
    p.inputs['Roughness'].default_value = .83 if key==ROCK else .72
    p.inputs['Specular IOR Level'].default_value = .24 if key==ROCK else .35
    for j,file in enumerate(files):
        tex = nodes.new('ShaderNodeTexImage')
        tex.location = (-770,260-415*j)
        tex.image = bpy.data.images.load(str(file))
        if j:
            tex.image.colorspace_settings.name = 'Non-Color'
            relief = nodes.new('ShaderNodeNormalMap')
            relief.location = (-334,-171)
            relief.inputs['Strength'].default_value = .78
            link(tex.outputs['Color'],relief.inputs['Color'])
            link(relief.outputs['Normal'],p.inputs['Normal'])
        else:
            link(tex.outputs['Color'],p.inputs['Base Color'])
        tex.image.pack()
    return mat
