import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import gltfscan

parser = argparse.ArgumentParser()
parser.add_argument("source")
parser.add_argument("scale", type=float)
parser.add_argument("out")
args = parser.parse_args()
parts, textures, centre = gltfscan.normalized(args.source, args.scale)
data = {}

for i, p in enumerate(parts):
    data[f"pos{i}"] = p["pos"]
    data[f"uv{i}"] = p["uv"]
    data[f"idx{i}"] = p["idx"].astype(np.uint32)
    data[f"mat{i}"] = np.array([p["material"]])

np.savez(args.out, **data)
Path(args.out).with_suffix(".json").write_text(json.dumps({"parts": len(parts), "textures": [str(t) for t in textures], "centre": centre.tolist(), "scale": args.scale}))
