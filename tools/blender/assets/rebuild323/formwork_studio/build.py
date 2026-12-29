"""Compile construction 056 with Studio using Blender -P build.py [-- low medium high]."""
from pathlib import Path
import json
import os
import subprocess
import sys
import bpy

root = Path(__file__).resolve().parent
sys.path[:0] = [str(root),
                str(Path.cwd()/'zig-out/environment-review/studio-trials/studio/repo/src/blender_studio/blender')]
from studio.ops import scene

work = Path(os.environ['TMPDIR'])/'formwork_studio'
work.mkdir(exist_ok=True)
base = Path.home()/'ssd/ironflare/rebuild323'
out = base/'studio'
out.mkdir(exist_ok=True)
spec = json.loads((base/'spec.json').read_text())['056']
requested = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
subprocess.run(['/usr/bin/python', str(root/'palette.py'), str(work)], check=True)
for tier, quality in enumerate(('low', 'medium', 'high')):
    if requested and quality not in requested:
        continue
    name = '056' if tier == 0 else '056-'+quality
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    scene.new_scene()
    import workshop
    workshop.vertices.clear(); workshop.polys.clear(); workshop.texcoords.clear(); workshop.soft.clear()
    inputs = dict(tier=tier, spec=spec, work=str(work))
    print(scene.run_python(f'globals().update({inputs!r})\n'+(root/'formwork.py').read_text()))
    print(scene.scene_info()['bounds'])
    print(scene.save_blend(str(out/(name+'.blend'))))
    bpy.ops.export_scene.gltf(filepath=str(out/(name+'.glb')), export_format='GLB',
                              export_image_format='AUTO', export_texcoords=True,
                              export_normals=True, export_materials='EXPORT')
