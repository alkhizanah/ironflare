"""Reopen staged files in Blender and compare packed maps to the byte-verified GLBs."""
from pathlib import Path
import bpy
import sys
import hashlib
import json

root = Path.home() / 'ssd/ironflare/rebuild323/asset'
for key in sys.argv[sys.argv.index('--') + 1:]:
    bpy.ops.wm.open_mainfile(filepath=str(root / (key + '.blend')), load_ui=False, use_scripts=False)
    obj, = bpy.context.scene.objects
    assert obj.type == 'MESH' and obj.matrix_world.is_identity and not obj.modifiers
    mesh = obj.data
    assert len(mesh.uv_layers) == 1 and mesh.uv_layers.active
    assert not mesh.validate(verbose=True)
    mesh.calc_loop_triangles()
    assert all(len(t.loops) == 3 and t.area > 1e-10 for t in mesh.loop_triangles)
    assert all(abs(loop.vector.length - 1) < .0001 for loop in mesh.corner_normals)
    source = {}
    for mat in mesh.materials:
        node = mat.node_tree.nodes.get('Principled BSDF')
        tex = node.inputs['Base Color'].links[0].from_node
        assert tex.image.packed_file
        source[mat.name] = hashlib.sha256(tex.image.packed_file.data).hexdigest()
        assert node.inputs['Alpha'].default_value == 1.
    glb = (root / (key + '.glb')).read_bytes()
    size = int.from_bytes(glb[12:16], 'little')
    data = json.loads(glb[20:20+size])
    exported = {}
    for mat in data['materials']:
        tex = mat['pbrMetallicRoughness']['baseColorTexture']['index']
        image = data['images'][data['textures'][tex]['source']]
        view = data['bufferViews'][image['bufferView']]
        start = 28 + size + view.get('byteOffset', 0)
        exported[mat['name']] = hashlib.sha256(glb[start:start + view['byteLength']]).hexdigest()
    assert exported == source
    print(key, len(mesh.loop_triangles), 'triangles,', len(source), 'matching packed maps')
