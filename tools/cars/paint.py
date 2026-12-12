import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import glbtint


def apply(root, spec):
    for name in ("body", "body.lod1", "body.lod2", "body.lod3"):
        path = f"{root}/{name}.glb"

        if not os.path.exists(path):
            continue

        doc, blob = glbtint.read(path)

        for index, rgb in spec.items():
            pbr = doc["materials"][index].setdefault("pbrMetallicRoughness", {})
            alpha = pbr.get("baseColorFactor", [1, 1, 1, 1])[3]
            pbr["baseColorFactor"] = [*rgb, alpha]

        glbtint.write(path, doc, blob)


def main():
    cars_dir = sys.argv[1]

    for line in open(sys.argv[2]):
        fields = line.split()

        if not fields or fields[0].startswith("#"):
            continue

        spec = {}

        for item in fields[1:]:
            index, rgb = item.split(":")
            spec[int(index)] = [float(v) for v in rgb.split(",")]

        apply(f"{cars_dir}/{fields[0]}", spec)
        print(fields[0], spec)


main()
