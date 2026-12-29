"""Two through-running haul ropes, modelled in the span coordinates of alpinelift.zig."""
import os,json,sys,bpy
from math import sin,cos,tau
from pathlib import Path
sys.path.insert(0,'/home/siduck/ssd/ironflare/mif-test/blender-user/scripts/addons')
from MifBlender.ops_create import op_create_mesh
OUT=Path.home()/'ssd/ironflare/rebuild323/mif'
SPEC=json.loads((OUT.parent/'spec.json').read_text())['032']
END=6.01526
CENTRE=1.799
def material():
    m=bpy.data.materials.new('Galvanized haul rope')
    m.use_nodes=True
    tex=m.node_tree.nodes.new('ShaderNodeTexImage')
    tex.image=bpy.data.images.load(str(Path(os.environ['TMPDIR'])/'rope_mif'/(m.name+'.png')))
    tex.image.pack()
    tex.location=(-510,170)
    bs=m.node_tree.nodes['Principled BSDF']
    bs.inputs['Metallic'].default_value=.63
    bs.inputs['Roughness'].default_value=.505
    m.node_tree.links.new(tex.outputs['Color'],bs.inputs['Base Color'])
    return m

def build(name,tier):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    verts,faces,uvs,sm=[],[],[],[]
    # Quarter-span stations follow the shallow sag. Their 15.26 mm overlap
    # at the bearings is intentional. Never cut the ropes at the sleeves.
    def height(y):
        return .39992*((y/END)**2-1)
    def section(y):
        i=int((y+END)*4/END)
        a,b=(i-4)*END/4,(i-3)*END/4
        return height(a)+(height(b)-height(a))*(y-a)/(b-a)
    def surface(x,ys,n,sleeve=False):
        start=len(verts)
        offset=0 if x>0 or not sleeve else tau*.5
        ang=[offset+k*tau/n for k in range(n)]
        radius=.04466 if sleeve else .03139
        zrad=(.042 if sleeve else .02818)/max(sin(a) for a in ang)
        for y in ys:
            z=section(y) if sleeve else height(y)
            verts.extend([(x+radius*cos(a),y,z+zrad*sin(a)) for a in ang])
        for row in range(len(ys)-1):
            for k in range(n):
                a=start+row*n+k
                b=start+row*n+(k+1)%n
                faces.append([a,a+n,b+n,b])
                sm.append(True)
                def uv(j,t):
                    if sleeve:return ((3+j*329)/512,(248-241*t)/512)
                    return ((ys[j]+END)/.502,1-(4+247*t)/512)
                uvs.append([uv(row,k/n),uv(row+1,k/n),uv(row+1,(k+1)/n),uv(row,(k+1)/n)])
        for j in (0,len(ys)-1):
            cap=[start+n*j+k for k in range(n)]
            tex=[((424+79*cos(a))/512,1-(385+79*sin(a))/512) if not sleeve
                 else ((225+62*cos(a))/512,(123+63*sin(a))/512) for a in ang]
            faces.append(cap[::-1] if j else cap)
            uvs.append(tex[::-1] if j else tex)
            sm.append(False)
    for sign in (-1,1):
        x=sign*CENTRE
        surface(x,[(i-4)*END/4 for i in range(9)],(4,6,8)[tier])
        for y in (-5.195,5.195):
            surface(x,[y-.18,y+.18],(5,7,9)[tier],True)
    result=op_create_mesh(dict(name='Alpine / Paired haul ropes',vertices=verts,faces=faces,
        uvs={'Helical wire lay':uvs},materials=[material().name],materialIndices=[0]*len(faces),smooth=sm))
    assert not result.get('zeroAreaFaces'),result
    mesh=bpy.data.objects[result['name']].data
    mesh.calc_loop_triangles()
    count=len(mesh.loop_triangles)
    print(name,count,'triangles,',len(faces),'surfaces',flush=True)
    assert count<=int(SPEC['cap']*(1+tier*.5))
    assert len(bpy.context.scene.objects)==1
    assert all(i.packed_file for i in bpy.data.images if i.source=='FILE')
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(name+'.blend')),compress=True)
    bpy.ops.export_scene.gltf(filepath=str(OUT/(name+'.glb')),export_format='GLB',export_yup=True,
                              export_image_format='AUTO',export_animations=False)

tiers=['032','032-medium','032-high']
for name in sys.argv[sys.argv.index('--')+1:]:
    build(name,tiers.index(name))
