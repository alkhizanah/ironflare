"""MifBlender wood fern. Run via fern106.sh from the repository root."""
import json
import os
from pathlib import Path
from math import pi, sin, cos, radians
import sys
import bpy
from mathutils import Vector as V

sys.path.insert(0, '/home/siduck/ssd/ironflare/mif-test/blender-user/scripts/addons')
from MifBlender.ops_create import op_create_mesh

ROOT = Path.home() / 'ssd/ironflare/rebuild323'
OUT = ROOT / 'mif'
SPEC = json.loads((ROOT / 'spec.json').read_text())['106']
ATLAS = Path(os.environ['TMPDIR']) / 'green_mif/Wood fern.png'
Z = V((0,0,1))

# Tip position, parabolic rise above chord, half-width, age, roll, lateral sweep.
# The long old stipe runs left. New growth leans from the center toward the light.
FRONDS = [
    (-.91,-.145,.017,.262,.164,0, -54, .057),
    ( .74,-.095,.042,.238,.154,3,  51,-.057),
    (-.62, .415,.072,.202,.136,3, 53, .030),
    ( .43, .562,.104,.231,.155,1, -47, .042),
    (-.43,-.532,.043,.164,.143,1,  15, .033),
    ( .38,-.563,.068,.177,.142,0, -19,-.046),
    (-.73, .135,.335,.221,.161,1,  40, .017),
    ( .56, .148,.443,.196,.158,0, -43,-.040),
    ( .62,-.316,.180,.217,.158,1,  20, .016),
    (-.31, .519,.490,.172,.163,3,  -12, .034),
    (-.071,-.422,.353,.161,.146,3, 11, .029),
    (-.49,-.123,.737,.136,.144,1, 42, .015),
    ( .315, .089,.588,.138,.143,3, 52,-.018),
    ( .087, .274,.604,.142,.115,1, 20, .025),
    (-.101,-.075,.691,.109,.121,2, 42, .010),
    (-.325,-.248,.031,.085,.076,3, 14,-.018),
    ( .280,-.270,.035,.086,.069,1,-15, .022),
    ( .092,-.163,.564,.093,.101,2, 14, .017),
]

def material():
    m = bpy.data.materials.new('Dryopteris • rachis and pinnules')
    m.use_nodes = True
    m.use_backface_culling = False
    nodes = m.node_tree.nodes
    link = m.node_tree.links.new
    image = bpy.data.images.load(str(ATLAS))
    image.pack()
    tex = nodes.new('ShaderNodeTexImage')
    tex.location = (-670,220)
    tex.image = image
    tex.extension = 'EXTEND'
    bs = nodes.get('Principled BSDF')
    bs.inputs['Roughness'].default_value = .78
    bs.inputs['Specular IOR Level'].default_value = .12
    link(tex.outputs['Color'], bs.inputs['Base Color'])
    clip = nodes.new('ShaderNodeMath')
    clip.operation = 'GREATER_THAN'
    clip.inputs[1].default_value = .385
    clip.location = (-325,-60)
    link(tex.outputs['Alpha'], clip.inputs[0])
    link(clip.outputs[0], bs.inputs['Alpha'])
    return m

def build(name,tier):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    verts, faces, uvs = [], [], []
    def ribbon(rows):
        start = len(verts)
        for left,right,l,r,v in rows:
            verts.extend([left,right])
        for i, (p,q) in enumerate(zip(rows,rows[1:])):
            a = start+i*2
            faces.append([a+1,a,a+2,a+3])
            uvs.append([(p[3],p[4]),(p[2],p[4]),(q[2],q[4]),(q[3],q[4])])

    for i,(x,y,h,rise,width,tile,roll,sweep) in enumerate(FRONDS):
        end = V((x,y,0))
        side = Z.cross(end).normalized()
        foot = end.normalized() * (.018 if i<11 else .009)
        # Spend the extra subdivisions where the rachis changes direction fastest.
        subdivisions = [
            (5,5, 4,4,4,4, 4,4,3,3,3, 3,3,2,2, 2,2,2),
            (6,6, 5,5,5,5, 5,5,5,4,4, 5,4,3,3, 3,3,3),
            (8,8, 7,7,7,7, 6,6,6,6,6, 6,5,5,5, 4,4,4),
        ]
        n = subdivisions[tier][i]
        folded = i<2 and tier>0
        rows, midribs = [], []
        for j in range(n+1):
            t = j/n
            arch = 4*t*(1-t)
            p = foot.lerp(end,t*(.70+.30*t)) + Z*(h*t+rise*arch) + side*(sweep*arch)
            tangent = ((end-foot)*(.7+.6*t) + (Z*rise+side*sweep)*(4-8*t) + Z*h).normalized()
            normal = tangent.cross(side).normalized()
            lateral = normal.cross(tangent).normalized()
            twist = radians(roll*(.37+.63*sin(t*2.3)) + 9*sin(pi*2*t+i))
            # Cropped UV trapezoids avoid transparent corners touching the soil.
            # The narrow foot also keeps the rhizome motif out of the blade UVs.
            extent = min(.99, .085+5.45*t, .21+2.72*(1-t))
            if j==0 and n<4:
                extent=.49
                # Never tilt the transparent margins of a stipe below ground.
                twist=0
                lateral=side
            d = (lateral*cos(twist) + normal*sin(twist))*width*extent
            if j==0:
                d = side*width*extent
            midribs.append(p)
            # Droop both sides of the large pinnae around the raised rachis.
            fold = (normal*cos(twist)-lateral*sin(twist))*width*.44*sin(pi*t)**.64
            if folded:
                p = p-fold
            rows.append((p-d,p+d,(tile+.5-.5*extent)/4,(tile+.5+.5*extent)/4,.001+.996*t))
        if folded:
            ribbon([(a,c,l,(l+r)/2,v) for (a,b,l,r,v),c in zip(rows,midribs)])
            ribbon([(c,b,(l+r)/2,r,v) for (a,b,l,r,v),c in zip(rows,midribs)])
        else:
            ribbon(rows)
    for i in range(5):
        angle = i*2.39996
        axis = V((cos(angle),sin(angle),0))
        side = Z.cross(axis)
        # Overlap the foot of each husk across the center of the rhizome.
        a = -axis*.019
        b = axis*(.064+.012*sin(i*7)) + Z*(.059+.015*cos(i*4))
        d = side*(.047+.009*sin(i*2))
        ribbon([(a-d,a+d,.001,.061,.001),(b-d,b+d,.001,.061,.129)])

    lo,hi = [list(map(fn,zip(*verts))) for fn in (min,max)]
    scaled = [[SPEC['lo'][j]+(v-lo[j])*(SPEC['hi'][j]-SPEC['lo'][j])/(hi[j]-lo[j])
               for j,v in enumerate(p)] for p in verts]
    result = op_create_mesh(dict(name='Forest / Wood fern', vertices=scaled, faces=faces,
                         uvs={'Frond atlas':uvs}, materials=[material().name],
                         materialIndices=[0]*len(faces), smooth=True))
    assert not result.get('zeroAreaFaces'),result
    mesh = bpy.data.objects[result['name']].data
    mesh.calc_loop_triangles()
    count = len(mesh.loop_triangles)
    print(name, 'triangles',count, flush=True)
    assert count <= SPEC['cap']*(1+tier*.5)
    assert len(bpy.context.scene.objects)==1
    assert all(i.packed_file for i in bpy.data.images if i.source=='FILE')
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(name+'.blend')),compress=True)
    bpy.ops.export_scene.gltf(filepath=str(OUT/(name+'.glb')),export_format='GLB',
            export_yup=True,export_image_format='AUTO',export_animations=False)

tiers = ['106','106-medium','106-high']
for name in sys.argv[sys.argv.index('--')+1:]:
    build(name,tiers.index(name))
