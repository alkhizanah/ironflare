import json
import os
import shutil
import sys

import numpy as np
from PIL import Image, ImageFilter

src, dst = sys.argv[1], sys.argv[2]

if os.path.exists(dst):
    shutil.rmtree(dst)

shutil.copytree(src, dst)


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)

    return t * t * (3 - 2 * t)


img = Image.open(os.path.join(dst, "textures", "mat_0_baseColor.jpeg")).convert("RGB")
c = np.asarray(img).astype(np.float32) / 255
lum = c @ np.array([0.2126, 0.7152, 0.0722], np.float32)
sat = (c.max(-1) - c.min(-1)) / np.maximum(c.max(-1), 1e-3)
orange = smooth(0.4, 0.6, sat) * smooth(0.18, 0.3, c[..., 0]) * (c[..., 0] > c[..., 2] + 0.15)
near = np.asarray(Image.fromarray((orange * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(41))).astype(np.float32) / 255
white = smooth(0.55, 0.75, lum) * (1 - smooth(0.12, 0.25, sat)) * near
paint = np.maximum(orange, white)
grey = (1 - smooth(0.15, 0.3, sat)) * (1 - paint)
bright = smooth(0.18, 0.45, lum) * grey
mid = smooth(0.07, 0.16, lum) * (1 - smooth(0.18, 0.45, lum)) * grey
gold = smooth(0.25, 0.45, sat) * (c[..., 0] > c[..., 2] + 0.08) * (1 - orange) * smooth(0.15, 0.3, lum)
dark = 1 - np.clip(paint + bright + mid + gold, 0, 1)
shine = smooth(0.5, 0.85, lum)
rough = paint * 0.06 + bright * (0.24 - 0.12 * shine) + mid * 0.38 + gold * 0.3 + dark * 0.45
metal = paint * 0.08 + bright * 0.88 + mid * 0.55 + gold * 0.8 + dark * 0.0
mr = np.stack([np.ones_like(rough), np.clip(rough, 0, 1), np.clip(metal, 0, 1)], -1)
Image.fromarray((mr * 255 + 0.5).astype(np.uint8)).save(os.path.join(dst, "textures", "mat_0_mr.png"))
path = os.path.join(dst, "scene.gltf")
g = json.load(open(path))
g["images"].append({"uri": "textures/mat_0_mr.png"})
g["textures"].append({"sampler": 0, "source": len(g["images"]) - 1})
pbr = g["materials"][0]["pbrMetallicRoughness"]
pbr["metallicFactor"] = 1.0
pbr["roughnessFactor"] = 1.0
pbr["metallicRoughnessTexture"] = {"index": len(g["textures"]) - 1}
g["materials"][0].pop("extensions", None)
beta = -float(os.environ.get("PITCH", "0.02638"))
g["nodes"].append({"name": "pitch", "rotation": [float(np.sin(beta / 2)), 0.0, 0.0, float(np.cos(beta / 2))], "children": list(g["scenes"][0]["nodes"])})
g["scenes"][0]["nodes"] = [len(g["nodes"]) - 1]
json.dump(g, open(path, "w"))
print("PRE paint", float(paint.mean()), "bright", float(bright.mean()), "mid", float(mid.mean()), "gold", float(gold.mean()))
