"""Run via Blender from the repo root, with IDs after --."""
import sys, json, bpy
from pathlib import Path
here = Path(__file__).resolve().parent
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path.cwd()/'zig-out/environment-review/studio-trials/studio/repo/src/blender_studio/blender'))
from studio.ops import scene
out=Path.home()/'ssd/ironflare/rebuild323/studio'
out.mkdir(exist_ok=True,parents=True)
spec=json.loads((out.parent/'spec.json').read_text())
for arg in sys.argv[sys.argv.index('--')+1:]:
    key='001'
    tier=['001','001-medium','001-high'].index(arg)
    spec[key]['cap']=[925,1387,1850][tier]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    scene.new_scene()
    code='tier='+str(tier)+'\nspec='+repr(spec[key])+'\nnumber='+str(int(key))+'\n'
    for file in ('workshop','buildings','surface'):
        if (p:=here/(file+'.py')).exists():
            code+=p.read_text()+'\n'
    print(scene.run_python(code+'\nrecipes[number]()\nresult=finish()'))
    print(scene.scene_info()['bounds'])
    print(scene.save_blend(str(out/(arg+'.blend'))))
    bpy.ops.export_scene.gltf(filepath=str(out/(arg+'.glb')),export_format='GLB',
                              export_image_format='JPEG',export_image_quality=91)
