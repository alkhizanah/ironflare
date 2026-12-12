import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))
import grid

work = Path(sys.argv[1])
radius_m = float(sys.argv[2]) if len(sys.argv) > 2 else 6.0
rise = float(sys.argv[3]) if len(sys.argv) > 3 else 0.6
meta = json.loads((work / "dsm.json").read_text())
cell = meta["cell"]
dsm = np.load(work / "dsm.npy")
inside = ~np.isnan(dsm)
filled = grid.fill(np.nan_to_num(dsm), inside)
r = int(radius_m / cell)
opening = grid.maxfilt(grid.minfilt(filled, r), r)
objects = (filled - opening > rise) & inside
objects = grid.maxfilt(objects.astype(np.float32), 2) > 0.5
known = inside & ~objects
dtm = grid.fill(filled, known, 80)
dtm = grid.gauss(dtm, 0.4 / cell)
np.save(work / "dtm.npy", dtm)
np.save(work / "objects.npy", objects)
np.save(work / "inside.npy", inside)
shade = grid.hillshade(dtm, cell)
rgb = np.stack([shade] * 3, -1) * 255
rgb[objects] = rgb[objects] * 0.5 + np.array([255, 0, 0]) * 0.5
rgb[~inside] = 0
Image.fromarray(rgb.astype(np.uint8)).save(work / "dtm_view.png")
print("objects", objects[inside].mean(), "dtm", dtm[inside].min(), dtm[inside].max())
