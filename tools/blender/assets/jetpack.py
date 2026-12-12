"""Fit the supplied Meshy jetpack GLB and create a textured combat LOD."""
import argparse
import io
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import charpack
from cars import faithful

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("source", type=Path)
parser.add_argument("destination", type=Path)
args = parser.parse_args()

document, blob = charpack.read(args.source)
mesh, = faithful.parts(document, blob)
assert len(mesh["idx"]) == 9000, "Expected the supplied 3,000-triangle Meshy pack"

# Rotate the decorated face outward and seat the flat panel against the
# harness. The nozzle centres in chest space match client/fx.zig.
rotation = np.array([-1, 1, -1], dtype=np.float32)
mesh["pos"] = np.ascontiguousarray(mesh["pos"] * rotation * .2394 + [0, 0, -.106], dtype=np.float32)
mesh["nrm"] = np.ascontiguousarray(mesh["nrm"] * rotation, dtype=np.float32)
mesh["uv"] = np.ascontiguousarray(mesh["uv"], dtype=np.float32)

material = document["materials"][mesh["material"]]
color = material["pbrMetallicRoughness"]["baseColorTexture"]["index"]
image_view = document["images"][document["textures"][color]["source"]]["bufferView"]
color_map = Image.open(io.BytesIO(charpack.view_bytes(document, blob, image_view))).convert("RGB")
color_map = color_map.resize((1024, 1024), Image.Resampling.LANCZOS)
material = {"pbrMetallicRoughness": {"metallicFactor": .28, "roughnessFactor": .66}}

args.destination.mkdir(parents=True, exist_ok=True)
full = faithful.write_glb(args.destination / "jetpack.glb", "Jetpack", mesh,
                          material, faithful.png_bytes(color_map))
charpack.etc(color_map, args.destination / "jetpack.m1.etc", 1024)

low_material = {"pbrMetallicRoughness": {"metallicFactor": .28, "roughnessFactor": .66}}
lod = faithful.write_glb(args.destination / "jetpack.lod.glb", "Jetpack LOD",
                         faithful.simplify(mesh, 1050), low_material)
print(f"{full} triangles close, {lod} at distance, one shared mipmapped atlas")
