"""Bake Mojave circuit ground colours at the existing three-metre terrain vertices."""
from pathlib import Path
import struct
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
COURSE = ROOT / "src/shared/maps/circuits"
field = (COURSE / "racing_field.bin").read_bytes()
count, half, step = struct.unpack_from("<Iff", field, 4)
height, edge = np.frombuffer(field, "<f4", count=2 * count**2, offset=16).reshape(2, count, count)
z, x = np.mgrid[:count, :count] * step - half

def smooth(lo, hi, v):
    u = np.clip((v - lo) / (hi - lo), 0, 1)
    return u * u * (3 - 2 * u)

def blend(a, b, mask):
    return np.array(a) + (np.array(b) - np.array(a)) * mask[..., None]

def noise(scale, seed):
    rng = np.random.default_rng(seed)
    gx, gz = (x + half) / scale, (z + half) / scale
    ix, iz = gx.astype(int), gz.astype(int)
    grid = rng.uniform(-1, 1, (iz.max()+2, ix.max()+2))
    u, v = smooth(0, 1, gx-ix), smooth(0, 1, gz-iz)
    return (grid[iz,ix]*(1-u)+grid[iz,ix+1]*u)*(1-v)+(grid[iz+1,ix]*(1-u)+grid[iz+1,ix+1]*u)*v

broad = noise(38, 7)
stones = noise(9, 19)
grade = np.hypot(*np.gradient(height, step))
base = blend([164, 141, 115], [182, 154, 118], 0.5 + broad*0.5)
# Pale distributary washes drain south from the rocky eastern shelf.
channel = np.minimum(abs(x - (72 + .34*z + 13*np.sin(z*.028))),
                     abs(x - (97 - .21*z + 9*np.sin(z*.019))))
wash = (1-smooth(4, 19, channel + 3*stones)) * smooth(-100,-32,z)
base = blend(base, [191, 173, 142], wash*.85)
scrub = smooth(.05,.75,broad + .35*stones) * (1-wash) * (1-smooth(.08,.35,grade))
base = blend(base,[132,133,102],scrub*.84)
# Offset the strata across the escarpments so their bedding stays continuous.
bedding = .5 + .5*np.sin(height*.83 + x*.019 - z*.012 + broad*.6)
rock = blend([150,112,91], [187,151,119], smooth(.16,.78,bedding))
base = blend(base,rock,smooth(.10,.52,grade))
# Aprons follow the motel strip and western garage frontage.
for cx, cz, rx, rz in [(-11,-111,70,25),(-148,50,26,46)]:
    apron = (1-smooth(.54,1.05,((x-cx)/rx)**2+((z-cz)/rz)**2+.09*stones))
    base = blend(base,[145,139,129],apron*(1-smooth(.10,.31,grade)))
shoulder = blend([153,141,122],[176,155,126],.5+.5*stones)
base = blend(shoulder,base,smooth(.8,6.5+stones*2,edge))
base += (3.4 * stones + 2.2*broad)[...,None]
(COURSE / "highway_ground.rgb").write_bytes(np.rint(np.clip(base,0,255)).astype("uint8").tobytes())
