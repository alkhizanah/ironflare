import json
from pathlib import Path

import numpy as np


def append(work, tex_path, pos, uv, nrm, idx):
    work = Path(work)
    tex_path = str(Path(tex_path).resolve())
    data = dict(np.load(work / "clean.npz"))
    meta = json.loads((work / "clean.json").read_text())
    textures = meta["textures"]

    if tex_path not in textures:
        textures.append(tex_path)

    tex_i = textures.index(tex_path)
    keys = ("pos", "uv", "idx", "mat", "nrm", "road")
    keep = [i for i in range(meta["parts"]) if int(data[f"mat{i}"][0]) != tex_i]
    out = {}

    for n, i in enumerate(keep):
        for key in keys:
            if f"{key}{i}" in data:
                out[f"{key}{n}"] = data[f"{key}{i}"]

    p = len(keep)
    out[f"pos{p}"] = np.asarray(pos, np.float32)
    out[f"uv{p}"] = np.asarray(uv, np.float32)
    out[f"nrm{p}"] = np.asarray(nrm, np.float32)
    out[f"idx{p}"] = np.asarray(idx, np.uint32)
    out[f"mat{p}"] = np.array([tex_i])
    np.savez(work / "clean.npz", **out)
    repeat = meta.get("repeat", [])
    repeat = (repeat + [False] * len(textures))[:len(textures)]
    repeat[tex_i] = True
    meta["parts"] = p + 1
    meta["textures"] = textures
    meta["repeat"] = repeat
    (work / "clean.json").write_text(json.dumps(meta))

    return tex_i
