import ctypes
import hashlib
import os
import subprocess
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "3")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "3")

import numpy as np

HERE = Path(__file__).resolve().parent
CACHE = Path.home() / ".cache" / "ironflare-multiview"
F = ctypes.POINTER(ctypes.c_float)
I = ctypes.POINTER(ctypes.c_int32)
U = ctypes.POINTER(ctypes.c_uint8)


class ViewC(ctypes.Structure):
    _fields_ = [("m", ctypes.c_float * 12), ("scale", ctypes.c_float), ("width", ctypes.c_int), ("height", ctypes.c_int), ("sdf", F)]


def library():
    source = HERE / "core.cpp"
    key = hashlib.sha256(source.read_bytes()).hexdigest()[:16]
    out = CACHE / f"core-{key}.so"

    if not out.exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        part = out.with_suffix(f".{os.getpid()}.part")
        subprocess.run(["g++", "-O3", "-march=native", "-std=c++17", "-fopenmp", "-shared", "-fPIC", str(source), "-lembree4", "-o", str(part)], check=True)
        part.replace(out)

    lib = ctypes.CDLL(str(out))
    lib.scene_new.restype = ctypes.c_void_p
    lib.scene_free.argtypes = [ctypes.c_void_p]

    return lib


LIB = library()


def f32(a):
    return np.ascontiguousarray(a, np.float32)


def fp(a):
    assert a.dtype == np.float32 and a.flags["C_CONTIGUOUS"]

    return a.ctypes.data_as(F)


def ip(a):
    return a.ctypes.data_as(I)


def edt(on):
    on = np.ascontiguousarray(on, np.uint8)
    out = np.empty(on.shape, np.float32)
    LIB.edt(on.ctypes.data_as(U), on.shape[1], on.shape[0], fp(out))

    return out


def pack(views):
    arr = (ViewC * len(views))()

    for c, v in zip(arr, views):
        c.m[:] = v.matrix().astype(np.float32).ravel().tolist()
        c.scale = float(v.scale)
        c.height, c.width = v.sdf.shape
        c.sdf = fp(v.sdf)

    return arr


def ray_violation(packed, p, d, reach, steps):
    p, d = f32(p), f32(d)
    best, where = np.empty(len(p), np.float32), np.empty(len(p), np.float32)
    LIB.ray_violation(packed, len(packed), fp(p), fp(d), len(p), ctypes.c_float(reach), steps, fp(best), fp(where))

    return best, where


class Grid:
    def __init__(self, lo, hi, cells, pad=4):
        lo, hi = np.asarray(lo, float), np.asarray(hi, float)
        self.h = float((hi - lo).max() / cells)
        self.origin = lo - pad * self.h
        self.n = np.ceil((hi - lo) / self.h).astype(np.int32) + 2 * pad + 1

    @property
    def shape(self):
        return tuple(int(k) for k in self.n[::-1])

    def axis(self, k):
        return self.origin[k] + np.arange(self.n[k]) * self.h

    def args(self):
        return ip(self.n), fp(f32(self.origin))


def hull(packed, grid):
    field, active = np.empty(grid.shape, np.float32), np.empty(grid.shape, np.uint8)
    origin = f32(grid.origin)
    LIB.hull(packed, len(packed), ip(grid.n), fp(origin), ctypes.c_float(grid.h), fp(field), active.ctypes.data_as(U))

    return field, active


def sample(field, grid, p):
    p, origin = f32(p), f32(grid.origin)
    out = np.empty(len(p), np.float32)
    LIB.sample_field(fp(f32(field)), ip(grid.n), fp(origin), ctypes.c_float(grid.h), fp(p), len(p), fp(out))

    return out


def field_rays(field, grid, p, d, reach, step):
    p, d, origin = f32(p), f32(d), f32(grid.origin)
    low, where = np.empty(len(p), np.float32), np.empty(len(p), np.float32)
    LIB.field_rays(fp(f32(field)), ip(grid.n), fp(origin), ctypes.c_float(grid.h), fp(p), fp(d), len(p), ctypes.c_float(reach), ctypes.c_float(step), fp(low), fp(where))

    return low, where


def contour(field, active, packed, grid):
    counts = np.zeros(2, np.int32)
    origin = f32(grid.origin)
    field = f32(field)
    LIB.contour(fp(field), active.ctypes.data_as(U), packed, len(packed), ip(grid.n), fp(origin), ctypes.c_float(grid.h), ip(counts))
    v, f = np.empty((counts[0], 3), np.float32), np.empty((counts[1], 3), np.int32)
    LIB.contour_copy(fp(v), ip(f))

    return v, f


def smooth_faces(v, f, normal_steps, vertex_steps, sigma, pin):
    v, f = f32(v).copy(), np.ascontiguousarray(f, np.int32)
    pin = f32(np.broadcast_to(pin, (len(v),)))
    LIB.smooth_faces(fp(v), len(v), ip(f), len(f), normal_steps, vertex_steps, ctypes.c_float(sigma), fp(pin))

    return v


class Scene:
    def __init__(self, v, f):
        self.v, self.f = f32(v), np.ascontiguousarray(f, np.int32)
        self.ptr = ctypes.c_void_p(LIB.scene_new(fp(self.v), len(self.v), ip(self.f), len(self.f)))

    def __del__(self):
        LIB.scene_free(self.ptr)

    def cast(self, o, d, far=1e6):
        o, d = f32(o), f32(d)
        tri, uvt = np.empty(len(o), np.int32), np.empty((len(o), 3), np.float32)
        LIB.cast(self.ptr, fp(o), fp(d), len(o), ctypes.c_float(far), ip(tri), fp(uvt))

        return tri, uvt[:, :2], uvt[:, 2]

    def openness(self, p, n, rays, far):
        p, n = f32(p), f32(n)
        out = np.empty(len(p), np.float32)
        LIB.openness(self.ptr, fp(p), fp(n), len(p), rays, ctypes.c_float(far), fp(out))

        return out

    def nearest(self, p):
        p = f32(p)
        dist, at, tri = np.empty(len(p), np.float32), np.empty((len(p), 3), np.float32), np.empty(len(p), np.int32)
        LIB.nearest(self.ptr, fp(self.v), ip(self.f), fp(p), len(p), fp(dist), fp(at), ip(tri))

        return dist, at, tri


def uv_raster(uv, f, size):
    uv, f = f32(uv), np.ascontiguousarray(f, np.int32)
    tri, bary = np.empty((size, size), np.int32), np.zeros((size, size, 2), np.float32)
    LIB.uv_raster(fp(uv), ip(f), len(f), size, ip(tri), fp(bary))

    return tri, bary


def blur(a, sigma):
    if sigma <= 0:
        return a

    r = max(1, int(np.ceil(3 * sigma)))
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2).astype(np.float32)
    k /= k.sum()

    for axis in (0, 1):
        pad = [(0, 0)] * a.ndim
        pad[axis] = (r, r)
        wide = np.pad(a, pad, mode="edge")
        out = np.zeros_like(a, dtype=np.float32)

        for i, w in enumerate(k):
            cut = [slice(None)] * a.ndim
            cut[axis] = slice(i, i + a.shape[axis])
            out += w * wide[tuple(cut)]

        a = out

    return a


def bilinear(img, x, y):
    h, w = img.shape[:2]
    x, y = np.clip(x, 0, w - 1.001), np.clip(y, 0, h - 1.001)
    ix, iy = x.astype(np.int32), y.astype(np.int32)
    fx, fy = (x - ix).astype(np.float32), (y - iy).astype(np.float32)

    if img.ndim == 3:
        fx, fy = fx[..., None], fy[..., None]

    return (img[iy, ix] * (1 - fx) + img[iy, ix + 1] * fx) * (1 - fy) + (img[iy + 1, ix] * (1 - fx) + img[iy + 1, ix + 1] * fx) * fy
