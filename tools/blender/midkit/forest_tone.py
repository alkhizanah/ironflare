import sys
from pathlib import Path

import numpy as np
from PIL import Image

ATLAS = Path(__file__).resolve().parents[3] / 'src/client/assets/textures/forest_camp.jpg'
TONES = {
    'logs': ((0, 0, 512, 256), (150, 102, 62)),
    'planks': ((512, 0, 1024, 256), (130, 102, 75)),
    'boards': ((0, 256, 512, 384), (186, 114, 60)),
    'dock': ((0, 384, 512, 512), (128, 106, 84)),
    'deck': ((1536, 832, 2048, 1024), (164, 118, 72)),
    'roof': ((1024, 320, 2048, 512), (58, 109, 80)),
    'shingles': ((1024, 0, 2048, 320), (142, 106, 72)),
    'wall_stone': ((512, 256, 768, 512), (98, 95, 88)),
    'rock': ((768, 256, 1024, 512), (92, 92, 86)),
    'boulder': ((1024, 512, 1536, 1024), (82, 83, 75)),
}
WEIGHTS = np.array([.3, .59, .11])


def retone(patch, goal):
    grey = patch @ WEIGHTS
    grain = patch - grey[..., None]
    hue = np.array(goal, float) / (np.array(goal) @ WEIGHTS)
    level = grey / grey.mean() * (np.array(goal) @ WEIGHTS)
    warm = np.clip(level / 255, 0, 1)[..., None]
    tone = level[..., None] * (hue * (1 - warm * .35) + warm * .35) + grain * .45

    for _ in range(4):
        tone = np.clip(tone * np.array(goal) / tone.mean((0, 1)), 0, 255)

    return tone


def main(source, out):
    atlas = np.asarray(Image.open(source).convert('RGB'), float).copy()

    for name, ((x0, y0, x1, y1), goal) in TONES.items():
        patch = atlas[y0:y1, x0:x1]
        print(name, patch.mean((0, 1)).round(), goal)
        atlas[y0:y1, x0:x1] = retone(patch, goal)

    Image.fromarray(np.uint8(atlas + .5)).save(out, quality=91, subsampling=0, optimize=True)


if __name__ == '__main__':
    main(Path(sys.argv[1]), Path(sys.argv[2]))
