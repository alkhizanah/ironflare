"""Twenty-foot worksite series. Atlas tiles are in image pixels, top left origin."""
from pathlib import Path

OUT = Path.home() / "ssd/ironflare/rebuild323/mif"
TMP = Path.home() / "ssd/tmp/containers_mif"
UNITS = {
    "047": ("blue", "IFLU 687230 3", (43, 65, 87), (55, 77, 98)),
    "048": ("green", "IFLU 263934 1", (40, 69, 44), (61, 84, 57)),
    "049": ("red", "IFLU 142805 6", (107, 48, 42), (180, 108, 92)),
}
SIZES = [(3072,2048), (512,512)]
ENAMEL = {
    "wall": (8,8,1856,752), "opposite": (8,776,1856,752),
    "fixed": (1880,8,952,962), "door": (1880,986,952,962),
    "roof": (8,1544,1224,496),
    "rail": (2848,8,60,2024), "post": (2924,8,60,1024),
    "strap": (2924,1048,60,984), "jamb": (3000,8,64,2024),
    "casting": (1248,1544,192,160), "socket": (1456,1544,192,160),
    "vent": (1664,1544,192,160), "hinge": (1248,1720,192,156),
    "slot": (1456,1720,192,156), "fold": (1664,1720,192,156),
    "sill": (1248,1892,608,148)
}
# Three compact weathering variants in a single shared 512px fittings atlas.
# The rubber seal, data plate and dark recesses are common to all units.
FITTINGS = {
    "zinc": (6,6,44,500), "saddle": (62,6,98,74), "keeper": (62,90,98,51),
    "pivot": (62,151,98,83), "catch": (62,244,41,86), "sleeve": (114,244,46,86),
    "lever": (62,341,98,23),
}
METAL = {
    "plate": (62,374,98,128), "oxide": (230,374,98,128), "black": (398,374,28,128),
    "bore": (438,374,58,52), "shadow": (438,438,58,64),
}
for index, unit in enumerate(UNITS):
    for name,(a,b,w,h) in FITTINGS.items():
        METAL[name+unit]=(a+168*index,b,w,h)
TILES = {**ENAMEL, **METAL}
