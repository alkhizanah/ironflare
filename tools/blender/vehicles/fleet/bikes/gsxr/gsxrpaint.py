import sys

import numpy as np
from PIL import Image

work = sys.argv[1]
mat = np.asarray(Image.open(f"{work}/body.mat.png").convert("RGB")).astype(np.float32) / 255
size = mat.shape[0]
albedo = np.asarray(Image.open(f"{work}/albedo.png").convert("RGB").resize((size, size), Image.BOX)).astype(np.float32) / 255
sat = (albedo.max(-1) - albedo.min(-1)) / np.maximum(albedo.max(-1), 1e-3)
paint = (albedo[..., 0] > 0.3) & (albedo[..., 1] > 0.2) & (albedo[..., 2] < 0.5 * albedo[..., 1]) & (sat > 0.55)
mat[paint, 0] = 0.058
mat[paint, 1] = 0.08
mat[paint, 2] = np.maximum(mat[paint, 2], 0.84)
Image.fromarray((mat * 255 + 0.5).astype(np.uint8)).save(f"{work}/body.mat.png", optimize=True)
print("PAINT pixels", int(paint.sum()))
