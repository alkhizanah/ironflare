import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from atlas import clusters, read, sheets

source, out = Path(sys.argv[1]), Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)

for name in sys.argv[3:]:
    doc, data, _ = read(source / f'{name}.hd.glb')

    for s, sheet in enumerate(sheets(doc, data)):
        if not len(sheet.tri):
            continue

        grid, near = clusters(sheet)
        w, h = sheet.colour.size
        tile = (300, round(300 * h / w))
        image = np.asarray(sheet.colour)
        page = Image.new('RGB', (tile[0] * 5, tile[1] * 2 + 22), (30, 30, 30))
        draw = ImageDraw.Draw(page)
        draw.text((6, 5), f'{name} #{s}', fill=(255, 255, 0))
        whole = sheet.colour.resize(tile, Image.Resampling.LANCZOS)
        page.paste(whole, (0, 22))
        page.paste(Image.fromarray(np.where(grid[..., None] >= 0, image, 0).astype('u1')).resize(tile, Image.Resampling.LANCZOS), (0, 22 + tile[1]))

        for i in range(8):
            mask = (near == i) & (grid >= 0)
            at = (tile[0] * (1 + i % 4), 22 + tile[1] * (i // 4))
            page.paste(Image.fromarray(np.where(mask[..., None], image, (255, 0, 255)).astype('u1')).resize(tile, Image.Resampling.BOX), at)
            draw.rectangle((at[0], at[1], at[0] + 62, at[1] + 13), fill=(0, 0, 0))
            draw.text((at[0] + 3, at[1] + 1), f'{i}: {100 * mask.sum() / max((grid >= 0).sum(), 1):.0f}%', fill=(255, 255, 255))

        page.save(out / f'{name}-{s}.png')
