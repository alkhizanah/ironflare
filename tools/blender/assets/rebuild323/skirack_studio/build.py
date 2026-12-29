"""From repo root run Blender 5 in background with -- 033 033-medium 033-high."""

import json
import sys
from pathlib import Path

import bpy

here = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(
    0, str(Path.cwd() / "zig-out/environment-review/studio-trials/studio/repo/src/blender_studio/blender")
)
from studio.ops import scene

out = Path.home() / "ssd/ironflare/rebuild323/studio"
spec = json.loads((out.parent / "spec.json").read_text())["033"]
helpers = here.parent / "alpine_studio"
source = "\n".join(
    p.read_text()
    for p in [helpers / "workshop.py", helpers / "surface.py", here / "paint.py", here / "skirack.py"]
)
for name in sys.argv[sys.argv.index("--") + 1 :]:
    tier = ["033", "033-medium", "033-high"].index(name)
    spec["cap"] = (578, 867, 1156)[tier]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    scene.new_scene()
    code = f"number=33\ntier={tier}\nspec={spec!r}\n" + source
    print(scene.run_python(code + "\nskirack()\nresult=finish()"), flush=True)
    print(scene.scene_info()["bounds"], flush=True)
    scene.save_blend(str(out / (name + ".blend")))
    bpy.ops.export_scene.gltf(
        filepath=str(out / (name + ".glb")),
        export_format="GLB",
        export_image_format="JPEG",
        export_image_quality=92,
        export_yup=True,
    )
