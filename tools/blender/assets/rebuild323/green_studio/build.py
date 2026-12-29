"""Run from the repo root in Blender with -- followed by the three digit IDs."""
from pathlib import Path
import os
import subprocess
import sys

import bpy

src = Path(__file__).resolve().parent
trial = Path('zig-out/environment-review/studio-trials/studio/repo')
sys.path.insert(0, str((trial/'src/blender_studio/blender').resolve()))
from studio.ops import scene

assets = Path('/home/siduck/ssd/ironflare/rebuild323')
directory = assets/'studio'
directory.mkdir(exist_ok=True)
work = Path(os.environ['TMPDIR'])/'green_studio'
work.mkdir(exist_ok=True)
subjects = sys.argv[sys.argv.index('--')+1:]
subprocess.run(['/usr/bin/python',str(src/'paint.py'),str(work),*subjects],check=True)
for number in subjects:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    scene.new_scene()
    script = (src/'model.py').read_text()
    context = dict(subject=number,work=str(work),base=str(assets))
    print(scene.run_python(f'globals().update({context!r})\n'+script))
    print(scene.scene_info()['bounds'])
    scene.save_blend(str(directory/f'{number}.blend'))
