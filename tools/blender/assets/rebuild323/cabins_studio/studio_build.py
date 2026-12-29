"""Shared Blender Studio export for the construction office, traffic cone and wall."""

import sys
import json
from pathlib import Path
import bpy

here = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(
    0,
    str(Path.cwd() / "zig-out/environment-review/studio-trials/studio/repo/src/blender_studio/blender"),
)
from studio.ops import scene


def build(number, source, caps):
    root = Path.home() / "ssd/ironflare/rebuild323"
    out = root / "studio"
    spec = json.loads((root / "spec.json").read_text())[number]
    code = (here / "surfaces.py").read_text() + "\n" + Path(source).with_name("model.py").read_text()
    for tier, suffix in enumerate(("", "-medium", "-high")):
        name = number + suffix
        if "--" in sys.argv and name not in sys.argv[sys.argv.index("--") + 1 :]:
            continue
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.context.preferences.filepaths.save_version = 0
        scene.new_scene()
        header = f"number={number!r}\ntier={tier}\nspec={spec!r}\nlimit={caps[tier]}\n"
        print(
            scene.run_python(header + code + "\nresult=finish()"),
            scene.scene_info()["bounds"],
            flush=True,
        )
        scene.save_blend(str(out / (name + ".blend")))
        bpy.ops.export_scene.gltf(
            filepath=str(out / (name + ".glb")),
            export_format="GLB",
            export_image_format="AUTO",
            export_texcoords=True,
            export_normals=True,
        )
