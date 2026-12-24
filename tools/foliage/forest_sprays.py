"""Reassemble the Forest fir's needle spray on the three UV islands of the race pine."""
from PIL import Image, ImageDraw
import numpy as np

# UV coordinates in the original 1024 px race-pine branch atlas. First and last
# points correspond to twig base and growing tip. The stems connect across the
# mesh's bent cards. Keep the gutters clear where separate cards meet.
STEMS = [
    [(237,309),(255,459),(286,650),(294,797),(286,935)],
    [(785,1011),(759,843),(741,667),(716,505),(733,370)],
    [(552,476),(536,305),(535,243)],
]
SPRAYS = [
    [(267,503,52,576,64),(276,555,179,612,50),(260,474,140,476,44),
     (262,481,409,474,52),(284,564,466,603,59),(275,514,485,545,52),
     (276,575,277,638,43),(291,641,144,735,64),(292,665,214,762,46),
     (290,651,415,731,56),(291,675,361,762,42),(293,704,291,792,43),
     (294,793,204,875,39),(292,817,354,881,38),(287,837,284,968,39)],
    [(757,845,548,719,74),(758,837,661,723,60),(768,846,943,732,69),
     (770,849,859,723,64),(764,843,754,696,59),(741,668,611,573,46),
     (736,665,864,570,51),(740,663,718,526,51),(724,492,665,431,30),
     (729,496,823,446,32),(727,472,739,354,39)],
    [(544,439,536,207,84),(534,354,465,282,38),(540,369,610,292,38)],
]


def race_sprays(fir, *, density=1.):
    rng = np.random.default_rng(725)
    twig = np.array(fir.crop((76, 40, 154, 368))).astype(float)
    # Every tiny spray has its own axis, core and fine needles from the fir.
    # Lift the young tips, retain the silver-green underside of older growth.
    def emit(a, b, width, exposure):
        along = b - a
        length = np.linalg.norm(along)
        along /= length
        across = np.array([along[1], -along[0]]) * rng.choice([-1, 1])
        width *= density
        side = width * 0.5
        p0 = np.floor(np.minimum(a, b) - side)
        size = np.ceil(np.maximum(a, b) + side - p0).astype(int)
        row = across * twig.shape[1] / width
        col = -along * twig.shape[0] / length
        transform = (*row, row @ (p0 - a) + twig.shape[1] * .5, *col, col @ (p0 - b))
        values = np.clip(twig[..., 1] * 1.3 - 11, 18, 210)
        values *= (1.36 - np.arange(twig.shape[0])[:, None] * .53 / twig.shape[0]) * exposure
        image = np.stack([values * .83 - 7, values, values * .40 + 9, twig[..., 3]], axis=-1)
        segment = Image.fromarray(np.clip(image, 0, 255).astype('uint8')).transform(
            tuple(size), Image.Transform.AFFINE, transform, Image.Resampling.BILINEAR)
        result.alpha_composite(segment, dest=tuple(p0.astype(int)))

    result = Image.new('RGBA', (1024, 1024))
    draw = ImageDraw.Draw(result)
    for points, branches in zip(STEMS, SPRAYS):
        for i, (start, end) in enumerate(zip(points, points[1:])):
            draw.line([start, end], fill=(65,47,27,255), width=15-3*i)
            draw.line([start, end], fill=(109,80,45,255), width=5-i)
        for x, y, tx, ty, width in branches:
            a = np.array([x,y], float)
            b = np.array([tx,ty], float)
            delta = b-a
            sideways = np.array([-delta[1], delta[0]]) / np.linalg.norm(delta)
            draw.line([(x,y),(x*.12+tx*.88,y*.12+ty*.88)],fill=(77,54,29,255),width=5)
            light = rng.uniform(.78, 1.15)
            for sign in (-1,1):
                for t in np.linspace(.03,.78, max(4,round(np.linalg.norm(delta)/19))):
                    t += rng.uniform(-.03,.03)
                    p = a + delta*t
                    q = p + delta*rng.uniform(.13,.27) + sign*sideways*width*1.14*(1-.47*t)*rng.uniform(.73,1.16)
                    emit(p,q,width*rng.uniform(.72,1.0),light*rng.uniform(.79,1.25)*(.90+.32*t))
            emit(a,b,width*.70,light*.89)
    return result
