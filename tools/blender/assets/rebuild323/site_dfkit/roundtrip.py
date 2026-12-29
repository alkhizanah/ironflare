"""Blender round-trip comparison of mesh attributes and embedded albedo."""
import bpy
import hashlib,sys
from pathlib import Path
D=Path.home()/'ssd/ironflare/rebuild323/dfkit'

def evidence():
    assert len(bpy.context.scene.objects)==1
    ob=bpy.context.scene.objects[0]
    assert ob.type=='MESH' and ob.matrix_world.is_identity
    me=ob.data
    uv=me.uv_layers.active.data
    corners=set()
    for poly in me.polygons:
        mat=me.materials[poly.material_index].name
        for i in poly.loop_indices:
            pos=me.vertices[me.loops[i].vertex_index].co
            corners.add((mat,*pos,*uv[i].uv))
    images={}
    for material in me.materials:
        nodes=material.node_tree.nodes
        bs=next(n for n in nodes if n.type=='BSDF_PRINCIPLED')
        im=bs.inputs['Base Color'].links[0].from_node.image
        assert im.packed_file
        images[material.name]=(hashlib.sha256(im.packed_file.data).hexdigest(),
            round(bs.inputs['Roughness'].default_value,4),round(bs.inputs['Metallic'].default_value,4))
    return corners, images

for key in sys.argv[sys.argv.index('--')+1:]:
    bpy.ops.wm.open_mainfile(filepath=str(D/(key+'.blend')),load_ui=False,use_scripts=False)
    src=evidence()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(D/(key+'.glb')))
    export=evidence()
    assert src[1]==export[1]
    # glTF mirrors V at export and import. Compare unrounded coordinates
    # within the float32 precision of the two 1 - v operations.
    for a,b in [(src[0],export[0]),(export[0],src[0])]:
        by_position={}
        for row in b:by_position.setdefault(row[:4],[]).append(row[4:])
        for row in a-b:
            assert any(abs(row[4]-u)<1e-7 and abs(row[5]-v)<1e-7 for u,v in by_position[row[:4]]),row
    print('MATCH',key,len(src[0]),'unique position, UV and material combinations plus identical PBR factors and packed albedo')
