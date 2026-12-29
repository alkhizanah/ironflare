"""Z-up, metre-scale MifBlender mesh recipes. Run via build.sh."""
import bpy, sys, json, os, random
from pathlib import Path
from mathutils import Vector as V
from math import pi, tau, sin, cos
from random import uniform as U, randrange, choice
sys.path.insert(0, '/home/siduck/ssd/ironflare/mif-test/blender-user/scripts/addons')
from MifBlender.ops_create import op_create_mesh

TMP=Path(os.environ['TMPDIR'])/'green_mif'
ROOT=Path('/home/siduck/ssd/ironflare/rebuild323')
SPECS=json.loads((ROOT/'spec.json').read_text())
Z=V((0,0,1))
Y=V((0,1,0))
X=V((1,0,0))

def radial(t):
    return V((cos(t),sin(t),0))

def material(name,alpha=False,glow=0,bump=0):
    m=bpy.data.materials.new(name)
    m.use_nodes=True
    tree=m.node_tree
    tex=tree.nodes.new('ShaderNodeTexImage')
    im=bpy.data.images.load(str(TMP/(name+'.png')))
    im.pack()
    tex.image=im
    tex.location=(-580,290)
    bs=tree.nodes.get('Principled BSDF')
    bs.inputs['Roughness'].default_value=.74
    bs.inputs['Specular IOR Level'].default_value=.16
    tree.links.new(tex.outputs[0],bs.inputs['Base Color'])
    if alpha:
        tree.links.new(tex.outputs['Alpha'],bs.inputs['Alpha'])
    if glow:
        bs.inputs['Emission Strength'].default_value=glow
        tree.links.new(tex.outputs[0],bs.inputs['Emission Color'])
    if bump:
        relief=tree.nodes.new('ShaderNodeBump')
        relief.location=(-282,-152)
        relief.inputs['Strength'].default_value=.33
        relief.inputs['Distance'].default_value=bump
        tree.links.new(tex.outputs[0],relief.inputs['Height'])
        tree.links.new(relief.outputs[0],bs.inputs['Normal'])
    materials.append(m.name)
    return len(materials)-1

def face(points,uv,mat=0,smooth=True):
    indices=[]
    for p in points:
        key=tuple(p)
        if key not in keys:
            keys[key]=len(verts)
            verts.append(key)
        indices.append(keys[key])
    polys.append(indices)
    maps.append(uv)
    slots.append(mat)
    smoothing.append(smooth)

def strip(pairs,tile=0,cols=4,mat=0):
    l,r=(tile+.002)/cols,(tile+.998)/cols
    for (a,b,v),(c,d,w) in zip(pairs,pairs[1:]):
        face([b,a,c,d],[(r,v),(l,v),(l,w),(r,w)],mat)
        
def fern():
    material('Lady fern',True,.178)
    for i in range(17):
        t=i*2.39996+U(-.19,.19)
        D,S=radial(t),radial(t+pi/2)
        a=D*U(.013,.057)
        if i<6:
            reach,height,bow,width=U(.71,.89),U(.06,.23),U(.20,.32),U(.106,.133)
            k=choice([0,3])
        elif i<13:
            reach,height,bow,width=U(.47,.71),U(.33,.51),U(.18,.24),U(.103,.135)
            k=choice([0,1,1,2])
        else:
            reach,height,bow,width=U(.12,.34),U(.62,.77),U(.052,.128),U(.076,.099)
            k=choice([1,2])
        bend=U(-.124,.124)
        tilt=U(-.53,.53)
        steps=4 if i<13 else 3
        pairs=[]
        for j in range(steps+1):
            f=j/steps
            p=a+D*(reach*f*(.54+.46*f))+Z*(height*f+4*bow*f*(1-f))+S*(bend*f*f)
            tangent=D*(reach*(.54+.92*f))+Z*(height+4*bow*(1-2*f))+S*(bend*2*f)
            normal=tangent.cross(S).normalized()
            w=(S+normal*tilt*f).normalized()*width
            pairs.append((p-w,p+w,.001+f*.998))
        strip(pairs,k)

recipes={'106':fern}
for n in sys.argv[sys.argv.index('--')+1:]:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    random.seed(int(n)+500)
    spec=SPECS[n]
    verts,polys,maps,slots,smoothing,materials,keys=[],[],[],[],[],[],{}
    recipes[n]()
    low,high=[list(map(fn,zip(*verts))) for fn in (min,max)]
    points=[[spec['lo'][i]+(x-low[i])/(high[i]-low[i])*(spec['hi'][i]-spec['lo'][i]) for i,x in enumerate(p)] for p in verts]
    res=op_create_mesh(dict(name=spec['asset'],vertices=points,faces=polys,
        uvs={'Garden':maps},materials=materials,materialIndices=slots,smooth=smoothing))
    assert not res.get('zeroAreaFaces'),res
    mesh=bpy.data.objects[res['name']].data
    mesh.calc_loop_triangles()
    count=len(mesh.loop_triangles)
    print(n,spec['asset'],count,'/',spec['cap'],flush=True)
    assert count<=spec['cap']
    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'mif'/(n+'.blend')),compress=True)
