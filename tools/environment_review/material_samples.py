"""Compare corresponding swatches in published images, after WebP compression.

Run from the repo root with one or more gallery IDs. Coordinates identify a
material, not matching geometry. Use this alongside visual review of the image.
"""
import argparse
import csv
import os
from pathlib import Path
from PIL import Image, ImageStat

from aframe import REVIEW, names

# Rectangles in the original four-view sheet and 800 x 640 front elevation.
# The same camera and framing apply across the three geometry tiers.
PATCHES = {
    '005': {
        'upper rail': ((155,80,608,105), (145,151,610,174)),
        'middle rail': ((155,127,608,156), (145,197,610,226)),
        'bottom rail': ((155,177,608,206), (145,251,610,279)),
        'seat': ((278,271,525,305), (278,331,525,367)),
        'granite': ((95,338,155,420), (94,409,147,482)),
        'seat snow': ((107,249,214,277), (91,322,185,348)),
    },
    '006': {
        'turquoise': ((153,171,213,218), (255,186,313,229)),
        'red': ((279,171,338,218), (378,186,430,229)),
        'blue': ((403,171,462,218), (493,186,547,229)),
        'frame': ((94,169,110,518), (178,154,192,508)),
        'stripe': ((300,351,318,361), (399,360,414,371)),
    },
    '010': {
        'back': ((113,420,178,472), (288,381,334,425)),
        'nameplate': ((211,429,301,459), (359,391,441,414)),
        'seat': ((128,524,375,562), (300,459,500,486)),
    },
    '031': {
        'left':((160,243,320,380),(165,332,342,473)),
        'right':((507,242,590,399),(549,327,635,479)),
        'gable':((345,152,432,220),(376,214,453,309)),
        'door':((379,284,450,461),(406,377,484,556)),
        'jamb':((340,279,360,397),(361,383,381,491)),
        'ashlar':((482,407,595,445),(516,505,652,539)),
        'lower':((482,451,595,482),(516,549,652,582)),
        'verge':((86,246,104,255),(61,316,78,330)),
        'iron':((472,50,491,93),(506,81,519,125)),
        'snowcap':((348,78,369,85),(366,112,395,131)),
        'bench':((202,390,305,401),(206,484,319,494)),
    },
    '045': {
        'orange foot': ((46,281,171,297),(73,360,192,384)),
    },
    '047': {
        'blue folds': ((99,164,604,299),(120,247,580,382)),
    },
    '048': {
        'green folds': ((99,164,604,299),(120,247,580,382)),
    },
    '049': {
        'red folds': ((99,174,604,291),(120,247,580,382)),
    },
    '050': {
        'door': ((332,322,367,374),(379,400,393,429)),
        'front pane': ((272,288,289,325),(329,375,341,395)),
        'edge channel': ((358,237,401,241),(442,334,486,337)),
        'roof apron': ((354,92,483,96),(409,203,510,207)),
        'top cladding': ((357,109,487,124),(403,218,530,235)),
        'toe plate': ((388,226,410,230),(469,323,494,326)),
    },
    '059': {
        'front enamel': ((342,206,438,259),(354,260,452,318)),
        'lower panel': ((320,290,416,380),(336,364,436,410)),
        'vent recess': ((122,214,254,224),(130,272,270,282)),
        'exhaust': ((161,63,201,103),(164,100,208,139)),
        'sill': ((75,421,606,447),(83,484,718,513)),
        'display': ((523,234,597,247),(578,274,654,285)),
    },
    '065': {
        'drum': ((183,202,434,266),(302,235,497,310)),
        'lower shell': ((225,349,366,376),(315,397,464,423)),
        'interior': ((250,66,343,161),(353,88,445,154)),
    },
    '066': {
        'first course': ((255,95,358,147),(329,93,472,157)),
        'second course': ((255,190,358,242),(329,200,472,264)),
        'third course': ((255,285,358,337),(329,324,472,388)),
        'fourth course': ((255,376,358,428),(329,437,472,501)),
        'strap': ((189,82,202,452),(241,88,258,510)),
    },
    '067': {
        'rail': ((113,62,643,70),(92,130,705,141)),
        'orange and white': ((112,106,659,207),(83,181,715,279)),
        'clamp': ((89,110,105,126),(60,171,80,189)),
        'foot': ((105,430,155,443),(91,502,136,513)),
    },
    '071': {
        'upright': ((115,43,122,75),(187,71,193,94)),
        'bundle': ((211,515,393,543),(314,535,492,567)),
        'strap': ((197,459,209,532),(288,517,298,561)),
        'timber': ((70,571,119,599),(174,590,218,601)),
    },
    '074': {
        'toe board': ((207,165,455,187),(233,211,578,241)),
        'pole': ((82,67,89,147),(56,83,65,130)),
        'clamp': ((78,188,93,211),(52,245,66,271)),
        'brace': ((349,316,354,322),(394,396,399,400)),
    },
    '075': {
        'zinc': ((231,219,532,229),(224,275,595,289)),
        'wood': ((172,274,539,284),(204,344,559,359)),
        'strap': ((119,225,130,299),(133,266,144,367)),
    },
    '076': {
        'film': ((103,109,200,154),(194,119,251,158)),
        'chevron': ((203,209,235,232),(301,199,332,229)),
        'post': ((135,415,150,479),(198,429,212,479)),
        'foot': ((114,565,169,579),(175,590,227,602)),
    },
    '213': {
        'plaster': ((85,185,290,239), (165,227,355,278)),
        'lower wall': ((360,465,537,523), (429,512,606,570)),
        'door': ((158,306,240,525), (232,336,311,553)),
        'shutter': ((343,283,385,430), (414,324,457,468)),
        'upper glass': ((405,301,431,346), (474,339,507,384)),
        'lower glass': ((405,369,431,413), (474,411,507,451)),
        'trim': ((141,255,253,264), (211,301,345,309)),
    },
}


def measure(image, box):
    left, top, right, bottom = box
    assert 0 <= left < right <= image.width and 0 <= top < bottom <= image.height
    crop = image.crop(box).convert('RGB')
    color = '#%02X%02X%02X' % tuple(round(x) for x in ImageStat.Stat(crop).mean)
    return f'{color} {ImageStat.Stat(crop.convert("L")).stddev[0]:4.1f}'


def inspect(root, row):
    number = row['id']
    sheet, slug, _ = names(number, row['asset'])
    files = [root/'references'/(sheet+'.png')]
    files.extend(root/'models'/f"{slug}-{row['studio_pick']}-{tier}-entry.webp"
                 for tier in ('low', 'medium', 'high'))
    print(number, row['asset'], '    reference      low           medium        high')
    samples = {}
    for index, path in enumerate(files):
        with Image.open(path) as image:
            if index and image.size != (800, 640):
                raise ValueError(f'Unexpected framing of {path}')
            for label, pair in PATCHES[number].items():
                samples.setdefault(label, []).append(measure(image, pair[bool(index)]))
    for label, values in samples.items():
        print(f'{label:19}', '  '.join(values))


if __name__ == '__main__':
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument('ids', choices=PATCHES, nargs='+')
    args.add_argument('--root', type=Path, default=Path(os.environ.get(
        'IRONFLARE_REFSHOTS', Path.home()/'ssd/ironflare/refshots'))/'image-to-3d')
    opts = args.parse_args()
    with (REVIEW/'edits323/checklist.csv').open(newline='') as source:
        records = {row['id']: row for row in csv.DictReader(source)}
    print('Mean sRGB and luminance standard deviation')
    for number in opts.ids:
        inspect(opts.root, records[number])
