"""Compare equal-weight sRGB patches inside the same stone on four final views.
Run in the repository after rendering. No reference data enters the bake.
"""
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path.home()/'ssd/ironflare/rebuild323/dfkit'
REF = Path('zig-out/environment-review/rebuild323/references/009-cairn.png')
# (sheet rectangle, 800x640 studio rectangle). Front, back, left and right.
# Skip occluded/foreshortened views of the side wedge and cap.
PATCHES = {
    'base': [
        ((157,507,425,552),(252,519,540,572)), ((759,489,1071,543),(237,526,566,573)),
        ((135,1132,433,1162),(235,531,512,567)), ((785,1128,1120,1159),(244,524,545,567))],
    'second': [
        ((170,398,453,437),(253,407,550,466)), ((778,379,1071,426),(240,387,556,460)),
        ((160,1010,414,1066),(259,396,543,463)), ((791,1005,1098,1064),(242,398,533,451))],
    'bridge': [
        ((190,312,438,336),(251,322,512,351)), ((821,307,1046,333),(295,317,539,340)),
        ((211,923,399,951),(303,321,542,350)), ((865,930,1055,962),(275,328,484,347))],
    'wedge': [
        ((441,252,474,275),(509,264,547,289)), None, None,
        ((951,874,1041,900),(337,276,468,303))],
    'upper': [
        ((216,199,417,252),(300,218,470,265)), ((810,200,1012,249),(298,208,489,264)),
        ((202,824,405,875),(314,218,506,268)), ((866,818,1056,850),(298,213,479,246))],
    'neck': [
        ((231,127,401,154),(309,154,465,181)), ((857,127,1006,161),(336,153,482,182)),
        ((213,743,351,777),(349,154,466,180)), ((902,752,1024,780),(333,165,439,184))],
    'cap': [
        ((326,72,402,95),(454,86,509,116)), ((850,68,929,93),(300,90,368,119)),
        None, ((928,683,1023,706),(359,103,453,128))],
}
VIEWS = ['entry','back','left','right']
def measure(images, side):
    def rgb(im, box):
        return np.asarray(im.crop(box),dtype=float)[:,:,:3].mean((0,1))
    return np.array([np.mean([rgb(im,p[side]) for im,p in zip(images,patches) if p],axis=0)
                     for patches in PATCHES.values()])

if __name__ == '__main__':
    reference = measure([Image.open(REF)]*4, 0)
    samples = [reference]
    for suffix in ['', '-medium', '-high']:
        samples.append(measure([Image.open(ROOT/f'009{suffix}-{view}.png') for view in VIEWS],1))
    values = np.stack(samples)
    luma = values@[.2126,.7152,.0722]
    print('sRGB channel means / luma Y-prime (0–255). Order is reference, Low, Medium, High.')
    for name, rgb, row in zip(PATCHES,values.transpose(1,0,2),luma.T):
        print(name.ljust(8), ' | '.join('/'.join(str(round(c)) for c in col)+f' {y:.1f}' for col,y in zip(rgb,row)))
    print('Mean absolute luma error',np.abs(luma[1:]-luma[0]).mean(1).round(2))
    # Individual faces receive different light from the reference. Report this
    # spread too, so equal and opposite differences cannot cancel in the mean.
    images = [Image.open(REF)]*4
    differences = []
    for suffix in ['', '-medium', '-high']:
        errors = []
        for j,view in enumerate(VIEWS):
            render = Image.open(ROOT/f'009{suffix}-{view}.png')
            for name,patches in PATCHES.items():
                if patches[j]:
                    a,b = patches[j]
                    rgb = np.asarray(render.crop(b))[:,:,:3].mean((0,1))
                    target = np.asarray(images[j].crop(a))[:,:,:3].mean((0,1))
                    errors.append(abs((rgb-target)@[.2126,.7152,.0722]))
        differences.append(np.mean(errors))
    print('Mean absolute error over',len(errors),'individual patches',np.round(differences,2))
