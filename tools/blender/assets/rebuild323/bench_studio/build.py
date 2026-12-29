"""Build isolated Studio bench variants with -- 005 005-medium 005-high."""
import json
import sys
from pathlib import Path
import bpy

sys.dont_write_bytecode = True
root = Path(__file__).resolve().parent
sys.path.insert(0,str(Path.cwd() / 'zig-out/environment-review/studio-trials/studio/repo/src/blender_studio/blender'))
from studio.ops import scene

out = Path.home() / 'ssd/ironflare/rebuild323/studio'
spec = json.loads((out.parent/'spec.json').read_text())['005']
limit = spec['cap']
for name in sys.argv[sys.argv.index('--')+1:]:
    tier = ['005','005-medium','005-high'].index(name)
    spec['cap'] = limit*(2+tier)//2
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    scene.new_scene()
    code = f'tier={tier}\nnumber=5\nspec={spec!r}\n'
    for source in (root.parent/'alpine_studio/workshop.py', root/'surfaces.py', root/'joinery.py'):
        code += source.read_text()+'\n'
    print(scene.run_python(code+'\nbench()\nresult=finish()'))
    print(scene.scene_info()['bounds'])
    print(scene.save_blend(str(out/(name+'.blend'))))
    bpy.ops.export_scene.gltf(filepath=str(out/(name+'.glb')), export_format='GLB',
                              export_image_format='JPEG', export_image_quality=92)
