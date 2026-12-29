"""Return the unmodified Alpine flame triangles from the in-engine Low capture.

The fire is animated at runtime. Keep the vertex positions and indexing order
for all detail settings. Each record has three (Z-up point, sRGB tint) pairs.
"""
import struct
from pathlib import Path


def flame():
    mesh = Path('zig-out/environment-review/edits323/meshes/0/alpine/firepit.glb.mesh').read_bytes()
    magic, parts, n, count, flags, slot = struct.unpack_from('<4s5I', mesh)
    if (magic,parts,n,count,flags,slot) != (b'IFM1',1,2781,1115,15,1):
        raise ValueError('Recheck firepit capture layout')

    def corner(index):
        x, y, z = struct.unpack_from('<3f', mesh, 24+12*index)
        r, g, b, finish = struct.unpack_from('4B', mesh, 24+32*n+4*index)
        assert finish == 255 and r > b and y > .15 and max(abs(x),abs(z)) < .2
        return (x, -z, y), (r, g, b)

    # The last three groups of 30 faces are the moving flame tongues.
    faces = [tuple(corner(k) for k in struct.unpack_from('<3H', mesh, 24+36*n+6*i))
             for i in range(count-90, count)]
    assert abs(max(point[2] for face in faces for point, _ in face) - 1.06) < 1e-5
    return faces
