"""Build the three reference-led Spring Trough levels in Blender Studio."""
import json
import sys
from pathlib import Path
import bpy

sys.dont_write_bytecode = True
root = Path(__file__).resolve().parent
sys.path.insert(0,str(Path.cwd() / 'zig-out/environment-review/studio-trials/studio/repo/src/blender_studio/blender'))
from studio.ops import scene
out = Path.home() / 'ssd/ironflare/rebuild323/studio'
tag='040'
spec=json.loads((out.parent/'spec.json').read_text())[tag]
limit=spec['cap']
for name in sys.argv[sys.argv.index('--')+1:]:
    tier=(tag,tag+'-medium',tag+'-high').index(name)
    spec['cap']=limit*(2+tier)//2 if tier else min(limit,json.loads((out.parent/'before'/(tag+'.stats.json')).read_text())['triangles'])
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    scene.new_scene()
    code=f'tier={tier}\nnumber={int(tag)}\nspec={spec!r}\n'
    for src in [root.parent/'alpine_studio/workshop.py',root.parent/'trough_studio/workshop.py',root/'model.py']:
        code+=src.read_text()+'\n'
    print(scene.run_python(code+'create()\nresult=finish()'))
    print(scene.scene_info()['bounds'])
    print(scene.save_blend(str(out/(name+'.blend'))))
    bpy.ops.export_scene.gltf(filepath=str(out/(name+'.glb')),export_format='GLB',export_image_format='JPEG',export_image_quality=92)
