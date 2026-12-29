"""Wood fern, 106. Run from project root in Blender with -- low medium high.

No external artwork. The atlas describes three ages of bipinnate frond and the
last winter's broken scales at the crown. All tiers use the same landmarks.
"""
from pathlib import Path
from math import sin, cos, pi, radians, hypot
from random import Random
import sys, json, hashlib, struct
import numpy as np
import bpy
from PIL import Image, ImageDraw, ImageFilter
from mathutils import Vector as V

sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parents[3]/'kit'))
import dfkit as kit

ROOT=Path.home()/'ssd/ironflare/rebuild323'
OUT=ROOT/'dfkit'
TMP=Path.home()/'ssd/tmp/green_dfkit'
SPEC=json.loads((ROOT/'spec.json').read_text())['106']
Z=V((0,0,1))
S=3
W,H=320,944

def ink(col, k):
    return tuple(max(0,min(255,round(i*k))) for i in col)

def mix(a,b,t):
    return tuple(round(x*(1-t)+y*t) for x,y in zip(a,b))

def paint_frond(age):
    """Alternate pinnate branches. Each pinnule has a folded face and a light costa."""
    rng=Random(1106+age)
    u=rng.uniform
    im=Image.new('RGBA',(W*S,H*S))
    draw=ImageDraw.Draw(im)
    def line(points,c,w):
        draw.line([(S*x,S*y) for x,y in points],fill=c,width=max(1,round(S*w)),joint='curve')
    def rachis(t):
        return (160+sin(pi*t)*sin(5*t+.95*age)*[4,7,5][age],H-2-t*(H-7))
    greens=[(81,105,41),(74,115,43),(156,184,52)]
    rib=[(157,157,65),(162,175,75),(199,205,74)][age]
    for j in range(128):
        t=j/128
        a,b=rachis(t),rachis(t+1/128)
        color=mix((91,66,35),rib,min(1,t*3.9))
        w=14*(1-t)**.91+1.35
        for x,k,v in [(0,1,.55),(-.06,.79,.88),(-.22,.28,1.26),(.13,.12,1.08)]:
            line([(a[0]+x*w,a[1]),(b[0]+x*w,b[1])],ink(color,v),w*k)
    for i in range(65):
        t=u(.005,.19)
        x,y=rachis(t)
        x+=u(-4.5,4.5)
        line([(x,y),(x+u(-1,1),y-u(1,8))],ink((166,121,58),u(.42,1.18)),u(.3,1.2))

    def pinna(a,dx,dy,bend,width,col):
        length=hypot(dx,dy)
        nx,ny=-dy/length,dx/length
        def point(t,z=0):
            d=bend*sin(t*pi)+z
            return (a[0]+dx*t+d*nx,a[1]+dy*t+d*ny)
        count=max(4,round(length/10.7))
        # Lobes start out separate on the proximal end and fuse near the point.
        for j in range(count):
            for side in (-1,1):
                t=(j+.58+side*.13)/count
                extent=width*(1-t**1.8)**.69*min(1,.59+4*t)*u(.86,1.13)
                fwd=min(.985-t,(.27+.47*t)*extent/length)
                hw=.51/count*u(.85,1.16)
                def rim(b,k):
                    v=t+fwd*b+hw*k
                    return tuple(S*z for z in point(v,side*extent*b))
                left=[rim(0,-.45),rim(.27,-1),rim(.55,-.86),rim(.68,-.93),
                      rim(.77,-.59),rim(.88,-.61),rim(1,.03)]
                right=[rim(0,.52),rim(.32,.97),rim(.58,.95),rim(.62,.76),
                       rim(.72,.79),rim(.78,.58),rim(.9,.45),rim(1,.03)]
                c=ink(col,(1+.094*side)*u(.86,1.16)*(.88+.23*t))
                draw.polygon(left+right[::-1],fill=ink(c,.75))
                draw.polygon(left+[rim(.43,.01),rim(.02,-.05)],fill=ink(c,1.12))
                draw.line(left[2:],fill=ink(c,1.31),width=1)
                draw.line([rim(0,0),rim(.44,0),rim(.83,.04)],fill=ink(c,1.29),width=1)
        mid=[point(i/13) for i in range(14)]
        line(mid,ink(col,.71),2.8)
        line(mid,mix(col,rib,.57),1.17)

    pairs=[18,19,17][age]
    for j in range(pairs):
        for side in (-1,1):
            t=.207+.758*(j+.20*side+u(-.08,.08))/pairs
            f=(t-.18)/.82
            extent=(1-f**1.78)**.91 * (.70+.35*min(1,f*5))
            length=140*extent*u(.91,1.04)
            width=(19.5-6*f)*min(1,length/45+.36)
            x,y=rachis(t)
            hue=mix(greens[age],(181,163,65) if age==0 else (171,195,68),f**4*.81)
            color=ink(hue,u(.88,1.14)*(.8+.31*f+.145*sin(pi*f)))
            pinna((x,y),length*side,-length*(.047+.30*f+u(-.04,.075))-5,side*u(-.18,.94)*width,width,color)
    x,y=rachis(.942)
    pinna((x,y),160-x,7-y,2,8,mix(greens[age],rib,.3))
    return im.resize((W,H),Image.Resampling.LANCZOS)

def paint_atlas(path):
    im=Image.new('RGBA',(960,1024))
    for i in range(3):im.paste(paint_frond(i),(i*W,0))
    r=Random(163)
    u=r.uniform
    pen=ImageDraw.Draw(im)
    for j in range(2):
        off=96+j*240
        for i in range(190):
            x=u(-55,55)
            a=(off+x*.57,1023)
            b=(off+x*1.5+u(-7,7),1023-u(.34,1)*(72-.64*abs(x)))
            c=ink((98,60,34),u(.47,1.46))
            span=u(1,6)
            pen.polygon([a,(a[0]+span,a[1]),b],fill=c)
            pen.line([a,b],fill=ink(c,1.59))
    data=np.array(im)
    rgb=data[:,:,:3].astype('f')
    noise=np.random.default_rng(673).normal(1,.033,(1024,960,1)).astype('f')
    data[:,:,:3]=np.clip(rgb*noise,0,255)
    # Dilate RGB past the cutout so minified alpha edges retain green, not black.
    bleed=Image.fromarray(data[:,:,:3]).filter(ImageFilter.MaxFilter(5))
    mask=data[:,:,3]<40
    data[mask,:3]=np.array(bleed)[mask]
    data[data[:,:,3]==0,:3]=np.where((np.array(bleed)[data[:,:,3]==0].max(axis=1)>0)[:,None],
                                       data[data[:,:,3]==0,:3],(82,110,44))
    data[:,:,3]=np.where(data[:,:,3]<28,0,data[:,:,3])
    # Reuse the small painted palette across all three meshes.
    Image.fromarray(data).quantize(colors=256,method=Image.Quantize.FASTOCTREE,
                                    dither=Image.Dither.NONE).save(path,compress_level=9)

# Bearing, reach, tip height, sagitta, roll at top, twist, lateral drift,
# full width of texture in metres, age. Bearing zero points to the right.
FRONDS=[
 (188,.925,.017,.234, -47,-15, .035,.249,0),
 (  2,.764,.035,.218,  39, 21,-.034,.232,0),
 (260,.563,.080,.164, -27, 27, .037,.247,0),
 (117,.646,.120,.214,  42,-15,-.055,.224,1),
 (225,.704,.194,.211,  42, 17, .075,.243,1),
 (327,.695,.173,.212, -39,-35,-.032,.240,0),
 ( 52,.734,.208,.194,  49,-21,-.054,.245,1),
 (163,.768,.354,.201, -40,-15, .064,.227,1),
 ( 19,.637,.437,.182,  46, 31,-.069,.229,1),
 (294,.505,.309,.155,  28, 12,-.058,.218,1),
 ( 87,.398,.494,.170, -22, 21, .046,.211,0),
 (206,.555,.516,.137, -33,-28, .035,.214,1),
 (151,.513,.739,.083, -34, 25,-.038,.224,1),
 ( 36,.350,.621,.113,  14, 16, .030,.207,1),
 (230,.151,.715,.049, -32,  8,-.010,.178,2),
]

def geom(tier):
    verts=[]; faces=[]; uv=[]
    def vert(p,x,y):
        verts.append(p)
        uv.append((x/960,1-y/1024))
        return len(verts)-1
    for idx,(az,reach,z,arch,roll,twist,sway,width,age) in enumerate(FRONDS):
        d=V((cos(radians(az)),sin(radians(az)),0))
        side=Z.cross(d)
        width*=1.29
        folded=tier==2 and idx in (0,1,3,4,5,7,8,12)
        sections=5 if folded else [4,6,6][tier]
        for j in range(sections+1):
            t=j/sections
            center=d*(.014+reach*t**1.16)+Z*(z*t+4*arch*t*(1-t))+side*(sway*sin(t*pi))
            tangent=(d*(reach*1.16*t**.16)+Z*(z+4*arch*(1-2*t))+side*(pi*sway*cos(t*pi))).normalized()
            lat=(side-tangent*side.dot(tangent)).normalized()
            a=radians(roll+twist*(t-.5)+6*sin(t*5+idx))
            axis=lat*cos(a)+tangent.cross(lat)*sin(a)
            # Trim the unused area around the tip and stipe, retaining painted UV scale.
            extent=min(1,.08+5.65*t,.145+(1-t)*2.28)
            cols=(-1,0,1) if folded else (-1,1)
            for k,s in enumerate(cols):
                p=center+axis*(width*.5*s*extent)
                if folded and s:
                    p-=tangent.cross(axis)*(.146*width*extent)
                q=vert(p,age*W+W*.5+s*extent*(W*.5-1),H-2-t*(H-6))
                if j and k:faces.append((q-1-len(cols),q-len(cols),q,q-1))
    for i in range(4+2*min(tier,1)):
        bearing=i*2.4
        out=V((cos(bearing),sin(bearing),0))
        span=Z.cross(out)*(.079+.012*sin(i))
        a=out*.013
        b=out*.055+Z*(.051+.017*cos(i*1.8))
        center=96+i%2*240
        faces.append(tuple(vert(v,center+x,y) for v,x,y in [
            (a-span,-91,1023.5),(a+span,91,1023.5),(b+span,91,946),(b-span,-91,946)]))
    for k,(lo,hi) in enumerate(zip(SPEC['lo'],SPEC['hi'])):
        a,b=min(p[k] for p in verts),max(p[k] for p in verts)
        for p in verts:p[k]=lo+(p[k]-a)/(b-a)*(hi-lo)
    return verts,faces,uv

def build(tier,path):
    name='106'+['','-medium','-high'][tier]
    cap=int(SPEC['cap']*(1+tier*.5))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    bpy.context.preferences.filepaths.temporary_directory=str(TMP)
    verts,faces,coords=geom(tier)
    shell=kit.lpm._object('Dryopteris',kit.lpm._bm_from(verts,faces),kit.c('white'))
    mesh=shell.data
    mapping=mesh.attributes.new('Rachis','FLOAT_VECTOR','POINT')
    for i,(u,v) in enumerate(coords):mapping.data[i].vector=(u,v,0)
    ob=kit.finish('Wood fern '+name,[shell],budget=cap,ground=False,center=False)
    uv=mesh.uv_layers.new(name='Pinnae')
    for p in mesh.polygons:
        p.use_smooth=True
        for li in p.loop_indices:
            vi=mesh.loops[li].vertex_index
            uv.data[li].uv=mesh.attributes['Rachis'].data[vi].vector[:2]
    mesh.attributes.remove(mesh.attributes['Rachis'])
    mesh.color_attributes.remove(mesh.color_attributes['Col'])
    mat=mesh.materials[0]; mat.name='Dryopteris • pinnules and stipes'
    mat.use_backface_culling=False
    nodes=mat.node_tree.nodes; link=mat.node_tree.links.new
    p=nodes.get('Principled BSDF')
    p.inputs['Roughness'].default_value=.78
    p.inputs['Specular IOR Level'].default_value=.11
    tex=nodes.new('ShaderNodeTexImage');tex.location=(-780,365)
    tex.image=bpy.data.images.load(str(path));tex.image.pack()
    link(tex.outputs['Color'],p.inputs['Base Color'])
    alpha=nodes.new('ShaderNodeMath');alpha.operation='GREATER_THAN'
    alpha.location=(-366,30);alpha.inputs[1].default_value=.36
    link(tex.outputs['Alpha'],alpha.inputs[0]);link(alpha.outputs[0],p.inputs['Alpha'])
    bpy.context.view_layer.update()
    print('STATS',kit.stats(ob))
    assert kit.stats(ob)['tris']<=cap
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(name+'.blend')),compress=True)
    bpy.ops.export_scene.gltf(filepath=str(OUT/(name+'.glb')),export_format='GLB',
        export_image_format='AUTO',export_animations=False,export_yup=True)
    blob=(OUT/(name+'.glb')).read_bytes()
    length=struct.unpack_from('<I',blob,12)[0]
    doc=json.loads(blob[20:20+length])
    material=doc['materials'][0]
    assert material['alphaMode']=='MASK',material
    assert 'baseColorTexture' in material['pbrMetallicRoughness']
    assert material['doubleSided']
    view=doc['bufferViews'][doc['images'][0]['bufferView']]
    start=28+length+view.get('byteOffset',0)
    print('ALBEDO',hashlib.sha256(blob[start:start+view['byteLength']]).hexdigest(),flush=True)

if __name__=='__main__':
    TMP.mkdir(exist_ok=True)
    atlas=TMP/'wood_fern106.png'
    paint_atlas(atlas)
    try:
        for arg in sys.argv[sys.argv.index('--')+1:]:
            build(['low','medium','high'].index(arg),atlas)
    finally:
        atlas.unlink(missing_ok=True)
