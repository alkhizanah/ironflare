"""Build the 106 wood fern tiers from the Ironflare root via Blender -P fern.py."""
import json
import os
from pathlib import Path
import subprocess
import sys

import bpy

here=Path(__file__).resolve().parent
sys.path.insert(0,str(Path.cwd()/'zig-out/environment-review/studio-trials/studio/repo/src/blender_studio/blender'))
from studio.ops import scene

base=Path.home()/'ssd/ironflare/rebuild323'
out=base/'studio'
out.mkdir(exist_ok=True)
work=Path(os.environ['TMPDIR'])/'green_studio'
work.mkdir(exist_ok=True)
subprocess.run(['/usr/bin/python',str(here/'fern_atlas.py'),str(work)],check=True)
for tier,stem in enumerate(('106','106-medium','106-high')):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    scene.new_scene()
    namespace=dict(subject='106',tier=tier,work=str(work),base=str(base))
    code=f'globals().update({namespace!r})\n'+(here/'model.py').read_text()
    print(scene.run_python(code+'\n'+(here/'rosette.py').read_text()))
    print(scene.scene_info()['bounds'])
    print(scene.save_blend(str(out/(stem+'.blend'))))
    bpy.ops.export_scene.gltf(filepath=str(out/(stem+'.glb')),export_format='GLB',
                              export_image_format='AUTO',export_texcoords=True,
                              export_normals=True,export_materials='EXPORT')

# Verify the serialized artifact, including exporter mask recognition and atlas reuse.
def check_glb(path, limit):
    data = path.read_bytes()
    length = int.from_bytes(data[12:16], 'little')
    gltf = json.loads(data[20:20+length])
    node, = gltf['nodes']
    assert set(node) == {'name', 'mesh'}
    mesh, = gltf['meshes']
    primitive, = mesh['primitives']
    assert {'POSITION', 'NORMAL', 'TEXCOORD_0'} <= set(primitive['attributes'])
    assert gltf['accessors'][primitive['indices']]['count'] <= 3*limit
    material, = gltf['materials']
    assert material['doubleSided'] and material['alphaMode'] == 'MASK'
    assert material['pbrMetallicRoughness']['baseColorTexture']['index'] == 0
    image, = gltf['images']
    view = gltf['bufferViews'][image['bufferView']]
    offset = 28 + length + view.get('byteOffset', 0)
    return material['name'], data[offset:offset + view['byteLength']]

reference = check_glb(out/'106.glb', 128)
assert check_glb(out/'106-medium.glb', 192) == reference
assert check_glb(out/'106-high.glb', 256) == reference
