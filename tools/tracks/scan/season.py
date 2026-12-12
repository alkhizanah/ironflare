import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "near"))
sys.path.insert(0, os.environ.get("PYLIB", os.path.expanduser("~/.cache/battle/pylib")))

import numpy as np
from PIL import Image

import pack
from grade import heath, summer


def main():
    src = Path(sys.argv[1])
    dst = Path(sys.argv[2])
    half = "--etc-half" in sys.argv[3:]
    keep = {int(k) for k in sys.argv[3:] if k != "--etc-half"}
    dst.mkdir(parents=True, exist_ok=True)

    for path in sorted(src.glob("t*.jpg")):
        index = int(path.stem[1:])

        if index in keep:
            continue

        rgb = np.asarray(Image.open(path).convert("RGB"), np.float32) / 255
        im = Image.fromarray((summer(heath(rgb)) * 255 + 0.5).astype(np.uint8))
        im.save(dst / path.name, quality=88)
        pack.write_etc(str(dst / f"{path.stem}.etc"), im, half)

    print("season graded", src)


if __name__ == "__main__":
    main()
