"""From repository root run paint.py in Python, then blender -b -P build.py -- 059 059-medium 059-high."""
from pathlib import Path
import bpy
import json
import sys

sys.path.insert(0, str(Path.cwd() / "zig-out/environment-review/studio-trials/studio/repo/src/blender_studio/blender"))
from studio.ops import scene


def run(source, number):
    path = Path(source).resolve().parent
    output = Path.home() / "ssd/ironflare/rebuild323/studio"
    spec = json.loads((output.parent / "spec.json").read_text())[number]
    code = (path.parent / "alpine_studio/workshop.py").read_text()
    code += "\n" + (Path(__file__).parent / "materials.py").read_text()
    code += "\n" + (path / "model.py").read_text()
    for name in sys.argv[sys.argv.index("--") + 1:]:
        tier = [number, number+"-medium", number+"-high"].index(name)
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.context.preferences.filepaths.save_version = 0
        scene.new_scene()
        limits = dict(spec, cap=spec["cap"] * (2+tier)//2)
        init = f"number={int(number)}\ntier={tier}\nspec={limits!r}\n"
        print(scene.run_python(init + code + "\nresult=finish()"), flush=True)
        print(scene.scene_info()["bounds"], flush=True)
        obj, = bpy.context.scene.objects
        assert not obj.data.validate()
        assert obj.matrix_world.is_identity
        assert all(i.packed_file for i in bpy.data.images if i.source == "FILE")
        scene.save_blend(str(output / (name + ".blend")))
        bpy.ops.export_scene.gltf(filepath=str(output / (name + ".glb")), export_format="GLB",
                                  export_image_format="AUTO", export_yup=True, export_animations=False)


if __name__ == "__main__":
    run(__file__, "059")
