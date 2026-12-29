"""Studio pipeline for alpine/pine. Run in Blender with -- 027 027-medium 027-high."""
import sys, json
from pathlib import Path
import bpy

here=Path(__file__).resolve().parent
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path.cwd()/'zig-out/environment-review/studio-trials/studio/repo/src/blender_studio/blender'))
from studio.ops import scene

out=Path.home()/'ssd/ironflare/rebuild323/studio'
spec=json.loads((out.parent/'spec.json').read_text())['027']
maximum=spec['cap']
for name in sys.argv[sys.argv.index('--')+1:]:
    tier=['027','027-medium','027-high'].index(name)
    spec['cap']=maximum*(2+tier)//2
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    scene.new_scene()
    script=f'number=27\ntier={tier}\nspec={spec!r}\n'
    for path in (here.parent/'alpine_studio/workshop.py',here.parent/'larch_studio/foliage.py',here.parent/'larch_studio/growth.py',here/'winter.py',here/'pine.py'):
        script+=path.read_text()+'\n'
    print(scene.run_python(script+'\ngrow()\nresult=finish()'))
    print(scene.scene_info()['bounds'])
    print(scene.save_blend(str(out/(name+'.blend'))))
    bpy.ops.export_scene.gltf(filepath=str(out/(name+'.glb')),export_format='GLB',
                              export_image_format='JPEG',export_image_quality=92)
