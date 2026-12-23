import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))

import appearance_masks as masks

folder, name = Path(sys.argv[1]), sys.argv[2]
mask = masks.card_mask(folder / "shots")
mask.save(folder / f"{name}.card.mask.png", optimize=True)

with Image.open(folder / f"{name}.card.png") as card:
    weights = np.asarray(mask.resize(card.size, Image.Resampling.BILINEAR), dtype=np.float32) / 255
    weights = weights * np.asarray(card.convert("RGBA"), dtype=np.float32)[..., 3:4] / 255
    masks.write_means(folder / f"{name}.card", card, weights)

print("MASK", name)
