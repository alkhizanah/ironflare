import io
import json
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image

from tag import feel


def pink(path, out):
    raw = path.read_bytes()
    size = struct.unpack_from('<I', raw, 12)[0]
    doc, data = json.loads(raw[20:20 + size]), raw[28 + size:]
    parts = [data[v.get('byteOffset', 0):][:v['byteLength']] for v in doc['bufferViews']]

    for info in doc.get('images', []):
        image = Image.open(io.BytesIO(parts[info['bufferView']])).convert('RGBA')
        full = np.asarray(image, 'f4') / 255
        rgb = full[..., :3]
        hi, sat, hue = feel(rgb)
        green = np.clip((hue - 48) / 14, 0, 1) * np.clip((185 - hue) / 15, 0, 1) * np.clip((sat - .1) / .12, 0, 1)
        light = np.clip(rgb @ np.array([.3, .59, .11]) * 1.5, 0, 1)[..., None]
        petal = np.clip(light * np.array([1.0, .16, .56]) + light ** 3 * np.array([0, .25, .2]), 0, 1)
        new = full.copy()
        new[..., :3] = rgb + (petal - rgb) * green[..., None]
        store = io.BytesIO()
        Image.fromarray((new * 255 + .5).astype('u1')).quantize(256, Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE).save(store, 'PNG', optimize=True)
        parts[info['bufferView']] = store.getvalue()

    body = b''

    for view, part in zip(doc['bufferViews'], parts):
        body += bytes(-len(body) % 4)
        view['byteOffset'], view['byteLength'] = len(body), len(part)
        body += part

    body += bytes(-len(body) % 4)
    doc['buffers'][0]['byteLength'] = len(body)
    meta = json.dumps(doc, separators=(',', ':')).encode()
    meta += b' ' * (-len(meta) % 4)
    out.write_bytes(struct.pack('<4sIII4s', b'glTF', 2, 28 + len(body) + len(meta), len(meta), b'JSON') + meta + struct.pack('<I4s', len(body), b'BIN\0') + body)


if __name__ == '__main__':
    pink(Path(sys.argv[1]), Path(sys.argv[2]))
