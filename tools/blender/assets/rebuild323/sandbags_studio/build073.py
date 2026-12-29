"""Run paint073.py with Python, then Blender -P build073.py -- 073 073-medium 073-high."""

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
spec = json.loads((output.parent / "spec.json").read_text())["073"]
for arg in sys.argv[sys.argv.index("--") + 1 :]:
    tier = ["073", "073-medium", "073-high"].index(arg)
    limit = int(min(1216, spec["cap"]) * (1 + tier * 0.5))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    scene.new_scene()
    code = f"tier={tier}\nlimit={limit}\nspec={spec!r}\n" + (folder / "sandbags073.py").read_text()
    print(scene.run_python(code), scene.scene_info()["bounds"])
    scene.save_blend(str(output / (arg + ".blend")))
    bpy.ops.export_scene.gltf(
        filepath=str(output / (arg + ".glb")),
        export_format="GLB",
        export_image_format="AUTO",
        export_normals=True,
        export_texcoords=True,
    )
