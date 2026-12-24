#!/usr/bin/env python3
import sys
from pathlib import Path

import numpy as np

from gunsplit import column, islands, read, write

CARS = {
    "strike_truck": {"skin": "Ural", "y": 0.58, "r": 0.58, "z": (-2.235, 1.215, 2.565)},
    "strike_apc": {"skin": "RrWheel1Mtl", "y": 0.615, "r": 0.615, "z": (-2.145, -0.665, 1.055, 2.405)},
}


def main(source, target):
    for car, rule in CARS.items():
        for level in ("", ".lod1"):
            doc, blob = read(Path(source) / car / f"body{level}.glb")
            body = []
            axles = [[] for _ in rule["z"]]

            for prim in doc["meshes"][0]["primitives"]:
                points = column(doc, blob, prim["attributes"]["POSITION"])
                tris = column(doc, blob, prim["indices"]).ravel().astype(int).reshape(-1, 3)
                island = islands(points, tris)
                owner = np.full(len(tris), -1)

                skin = doc["materials"][prim["material"]]["name"] == rule["skin"]

                for i in np.unique(island) if skin else ():
                    own = island == i
                    corners = points[tris[own].ravel()]

                    if np.abs(corners[:, 0]).min() < 0.9 or np.ptp(np.sign(corners[:, 0])):
                        continue

                    for k, z in enumerate(rule["z"]):
                        if np.hypot(corners[:, 1] - rule["y"], corners[:, 2] - z).max() < rule["r"] + 0.05:
                            owner[own] = k

                body.append((prim, tris[owner < 0]))

                for k, axle in enumerate(axles):
                    axle.append((prim, tris[owner == k]))

            out = Path(target) / car
            groups = [(axle, (0, rule["y"], z)) for axle, z in zip(axles, rule["z"])]
            write(out / f"body{level}.glb", doc, blob, [(body, (0, 0, 0))], f"body{level}", not level)
            write(out / f"wheels{level}.glb", doc, blob, groups, f"wheels{level}", False)
            print(car, level or "full", "body", sum(len(t) for _, t in body), "wheels", [sum(len(t) for _, t in a) for a in axles])

        (Path(target) / car / "wheels.txt").write_text(" ".join(f"{v:.4f}" for v in (rule["r"], rule["y"], *rule["z"])))


main(sys.argv[1], sys.argv[2])
