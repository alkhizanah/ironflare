"""Run paint053.py with Python, then Blender -P build053.py -- 053 053-medium 053-high."""

import json, sys
from pathlib import Path
import bpy

folder = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(folder))
sys.path.insert(
    0, str(Path.cwd() / "zig-out/environment-review/studio-trials/studio/repo/src/blender_studio/blender")
)
from studio.ops import scene

output = Path.home() / "ssd/ironflare/rebuild323/studio"
output.mkdir(parents=True, exist_ok=True)
spec = json.loads((output.parent / "spec.json").read_text())["053"]
for arg in sys.argv[sys.argv.index("--") + 1 :]:
    tier = ["053", "053-medium", "053-high"].index(arg)
    limit = int(min(4880, spec["cap"]) * (1 + tier * 0.5))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    scene.new_scene()
    code = f"tier={tier}\nlimit={limit}\nspec={spec!r}\n" + (folder / "crane053.py").read_text()
    print(scene.run_python(code), scene.scene_info()["bounds"])
    scene.save_blend(str(output / (arg + ".blend")))
    bpy.ops.export_scene.gltf(
        filepath=str(output / (arg + ".glb")),
        export_format="GLB",
        export_image_format="AUTO",
        export_normals=True,
        export_texcoords=True,
    )
