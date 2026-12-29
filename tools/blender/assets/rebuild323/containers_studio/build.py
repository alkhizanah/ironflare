"""From repo root, run paint.py, then in Blender -P build.py -- 047 048 049."""
import json,sys
from pathlib import Path
import bpy

folder=Path(__file__).resolve().parent
sys.dont_write_bytecode=True
sys.path.insert(0,str(folder))
sys.path.insert(0,str(Path.cwd()/'zig-out/environment-review/studio-trials/studio/repo/src/blender_studio/blender'))
from studio.ops import scene
from charts import UNITS
output=Path.home()/'ssd/ironflare/rebuild323/studio'
specs=json.loads((output.parent/'spec.json').read_text())
for unit in sys.argv[sys.argv.index('--')+1:]:
    assert unit in UNITS
    for tier,suffix in enumerate(('', '-medium','-high')):
        name=unit+suffix
        spec=specs[unit]
        limit=spec["cap"]*(tier+2)//2
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.context.preferences.filepaths.save_version=0
        scene.new_scene()
        code=f'unit={unit!r}\ntier={tier}\nlimit={limit}\nspec={spec!r}\n'+(folder/'freight.py').read_text()
        print(scene.run_python(code),scene.scene_info()['bounds'])
        scene.save_blend(str(output/(name+'.blend')))
        bpy.ops.export_scene.gltf(filepath=str(output/(name+'.glb')), export_format='GLB',
                                  export_image_format='AUTO',export_normals=True,export_texcoords=True)
