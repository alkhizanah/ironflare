"""Studio fixed-grip carrier. Blender -P build.py [-- low medium high]."""
from pathlib import Path
import json
import os
import subprocess
import sys
import bpy

here=Path(__file__).resolve().parent
sys.path.insert(0,str(Path.cwd()/'zig-out/environment-review/studio-trials/studio/repo/src/blender_studio/blender'))
from studio.ops import scene

out=Path.home()/'ssd/ironflare/rebuild323/studio'
out.mkdir(exist_ok=True)
spec=json.loads((out.parent/'spec.json').read_text())['010']
work=Path(os.environ['TMPDIR'])/'chair_studio'
work.mkdir(exist_ok=True)
subprocess.run(['/usr/bin/python',str(here/'finish.py'),str(work)],check=True)
requested=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
for tier,quality in enumerate(('low','medium','high')):
    if requested and quality not in requested:continue
    name='010' if not tier else '010-'+quality
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    scene.new_scene()
    context=dict(tier=tier,work=str(work),spec=spec)
    code=f'globals().update({context!r})\n'+(here/'bending.py').read_text()+'\n'+(here/'chair.py').read_text()
    print(scene.run_python(code))
    print(scene.scene_info()['bounds'])
    print(scene.save_blend(str(out/(name+'.blend'))))
    bpy.ops.export_scene.gltf(filepath=str(out/(name+'.glb')),export_format='GLB',
                              export_image_format='AUTO',export_texcoords=True,
                              export_normals=True,export_materials='EXPORT')
