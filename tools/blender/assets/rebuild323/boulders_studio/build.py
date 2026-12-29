"""Build boulders 007 with Blender Studio. Optional -- low medium high, defaults to all."""
from pathlib import Path
import os
import sys
import json
import subprocess
import bpy

root = Path(__file__).resolve().parent
sys.path.insert(0, str(Path.cwd()/'zig-out/environment-review/studio-trials/studio/repo/src/blender_studio/blender'))
sys.path.insert(0, str(root))
from studio.ops import scene
work = Path(os.environ['TMPDIR'])/'boulders_studio'
work.mkdir(exist_ok=True)
base = Path.home()/'ssd/ironflare/rebuild323'
out = base/'studio'
out.mkdir(exist_ok=True)
spec = json.loads((base/'spec.json').read_text())['007']
requested = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
subprocess.run(['/usr/bin/python', str(root/'pigment.py'), str(work)], check=True)
for tier, quality in enumerate(('low', 'medium', 'high')):
    if requested and quality not in requested:
        continue
    name = '007' if tier == 0 else '007-'+quality
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    scene.new_scene()
    inputs = dict(tier=tier, spec=spec, texture=str(work/'outcrop.jpg'))
    print(scene.run_python(f'globals().update({inputs!r})\n'+(root/'sculpt.py').read_text()))
    print(scene.scene_info()['bounds'])
    print(scene.save_blend(str(out/(name+'.blend'))))
    bpy.ops.export_scene.gltf(filepath=str(out/(name+'.glb')), export_format='GLB',
                              export_image_format='AUTO', export_texcoords=True,
                              export_normals=True, export_materials='EXPORT')
