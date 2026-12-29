"""From repo root run blender -b -t 1 --factory-startup -P this_file -- 064 064-medium 064-high."""

import json
import sys
from pathlib import Path

import bpy

sys.dont_write_bytecode = True
sys.path.insert(
    0, str(Path.cwd() / "zig-out/environment-review/studio-trials/studio/repo/src/blender_studio/blender")
)
from studio.ops import scene

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here))
out = Path.home() / "ssd/ironflare/rebuild323/studio"
spec = json.loads((out.parent / "spec.json").read_text())["064"]
for name in sys.argv[sys.argv.index("--") + 1 :]:
    tier = ["064", "064-medium", "064-high"].index(name)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.preferences.filepaths.temporary_directory = "/home/siduck/ssd/tmp"
    scene.new_scene()
    code = f"from lights import build\nresult=build({spec!r}, {tier})"
    print(scene.run_python(code), flush=True)
    print(scene.scene_info()["bounds"])
    scene.save_blend(str(out / (name + ".blend")))
    bpy.ops.export_scene.gltf(
        filepath=str(out / (name + ".glb")),
        export_format="GLB",
        export_image_format="JPEG",
        export_jpeg_quality=92,
        export_yup=True,
    )
