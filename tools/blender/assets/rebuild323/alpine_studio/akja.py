"""Blender Studio Akja trial. Run with -- 002 002-medium 002-high."""
import bpy
import json
import sys
from pathlib import Path

here = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path.cwd()/'zig-out/environment-review/studio-trials/studio/repo/src/blender_studio/blender'))
from studio.ops import scene
out = Path.home() / 'ssd/ironflare/rebuild323/studio'
spec = json.loads((out.parent/'spec.json').read_text())['002']
cap = spec['cap']
for name in sys.argv[sys.argv.index('--')+1:]:
    tier = ['002','002-medium','002-high'].index(name)
    spec['cap'] = (2+tier)*cap//2
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    scene.new_scene()
    code = f'number=2\ntier={tier}\nspec={spec!r}\n'
    for source in ('workshop','akja_paint','akja_model'):
        code += (here/(source+'.py')).read_text()+'\n'
    print(scene.run_python(code+'\nmake_sled()\nresult=finish()'))
    print(scene.scene_info()['bounds'])
    print(scene.save_blend(str(out/(name+'.blend'))))
    bpy.ops.export_scene.gltf(filepath=str(out/(name+'.glb')), export_format='GLB',
                              export_image_format='JPEG',export_image_quality=93)
