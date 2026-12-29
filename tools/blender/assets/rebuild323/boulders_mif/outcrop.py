"""Rebuild 007 with the MifBlender mesh operator. Coordinates are Z-up metres."""
import json
import os
import sys
sys.dont_write_bytecode=True
from pathlib import Path
import bpy
sys.path[:0] = [str(Path(__file__).resolve().parent),
               '/home/siduck/ssd/ironflare/mif-test/blender-user/scripts/addons']
from MifBlender.ops_create import op_create_mesh
from palette import CHARTS, BORDER, SIZE
from terrain import compose

BASE = Path.home()/'ssd/ironflare/rebuild323'
SPEC = json.loads((BASE/'spec.json').read_text())['007']
OUT = BASE/'mif'
PAINT = Path(os.environ['TMPDIR'])/'boulders_mif'

def material():
    mat=bpy.data.materials.new('Alpine | Shattered feldspar and windpack')
    mat.use_nodes=True
    nodes=mat.node_tree.nodes
    link=mat.node_tree.links.new
    bs=nodes.get('Principled BSDF')
    bs.inputs['Roughness'].default_value=.83
    bs.inputs['Specular IOR Level'].default_value=.18
    def tex(name,y):
        t=nodes.new('ShaderNodeTexImage')
        t.image=bpy.data.images.load(str(PAINT/name))
        t.location=(-720,y)
        t.image.pack()
        return t
    stone=tex('Feldspar.jpg',360)
    link(stone.outputs['Color'],bs.inputs['Base Color'])
    norm=tex('Ice and feldspar relief.jpg',0)
    norm.image.colorspace_settings.name='Non-Color'
    detail=nodes.new('ShaderNodeNormalMap')
    detail.location=(-352,-30)
    detail.inputs['Strength'].default_value=.91
    link(norm.outputs['Color'],detail.inputs['Color'])
    link(detail.outputs['Normal'],bs.inputs['Normal'])
    return mat

def poly(points,chart,coords):
    indices=[]
    for p in points:
        key=tuple(p)
        if key not in keys:
            keys[key]=len(verts)
            verts.append(p)
        indices.append(keys[key])
    x,y,w,h=CHARTS[chart]
    uvs.append([((x+BORDER+(w-2*BORDER)*u)/SIZE,(y+BORDER+(h-2*BORDER)*v)/SIZE)
                for u,v in coords])
    faces.append(indices)
    smooth.append(True)

def build(key,tier):
    global keys,verts,faces,uvs,smooth
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    keys,verts,faces,uvs,smooth={},[],[],[],[]
    compose(tier,poly)
    lo,hi=[list(map(fn,zip(*verts))) for fn in (min,max)]
    scaled=[[SPEC['lo'][j]+(v-lo[j])*(SPEC['hi'][j]-SPEC['lo'][j])/(hi[j]-lo[j])
             for j,v in enumerate(p)] for p in verts]
    res=op_create_mesh(dict(name='Alpine / Snow saddle',vertices=scaled,faces=faces,
        materials=[material().name],materialIndices=[0]*len(faces),
        uvs={'Weathering':uvs},smooth=smooth))
    assert not res.get('zeroAreaFaces'),res
    mesh=bpy.data.objects[res['name']].data
    mesh.calc_loop_triangles()
    count=len(mesh.loop_triangles)
    print(key,'triangles',count,flush=True)
    assert count<=[777,1165,1554][tier]
    assert all(i.packed_file for i in bpy.data.images if i.source=='FILE')
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(key+'.blend')),compress=True)
    bpy.ops.export_scene.gltf(filepath=str(OUT/(key+'.glb')),export_format='GLB',
                              export_yup=True,export_image_format='AUTO',export_animations=False)

for name in sys.argv[sys.argv.index('--')+1:]:
    build(name,['007','007-medium','007-high'].index(name))
