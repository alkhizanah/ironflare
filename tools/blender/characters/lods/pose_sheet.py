import os
import sys

from PIL import Image, ImageDraw

src, dst, name = sys.argv[1:4]
clips = ("Jog_Fwd_Loop", "Crouch_Idle_Loop", "Pistol_Aim_Neutral", "Pistol_Reload")
tiles = [os.path.join(src, f"pose_{c}_{s}.png") for c in clips for s in ("f", "s")]
tiles += [os.path.join(src, f"tex{k}.png") for k in range(4)] + [os.path.join(src, f"wire{k}.png") for k in range(4)]
ims = [Image.open(t).convert("RGB").resize((240, 320)) for t in tiles if os.path.exists(t)]
cols = 8
rows = (len(ims) + cols - 1) // cols
sheet = Image.new("RGB", (cols * 240, rows * 320 + 30), (24, 24, 27))
ImageDraw.Draw(sheet).text((8, 8), f"{name}: run, crouch, aim, reload (front, side), then LOD0 to LOD3 textured and wire", (235, 235, 235))

for i, im in enumerate(ims):
    sheet.paste(im, ((i % cols) * 240, 30 + (i // cols) * 320))

sheet.save(dst)
print("SHEET", dst)
