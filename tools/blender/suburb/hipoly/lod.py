import ctypes
import os

import numpy as np

LIB = ctypes.CDLL(os.environ.get("MESHOPT_LIB", os.path.expanduser("~/.cache/battle/libmeshopt.so")))
F32P, U32P, SZ, VP = ctypes.POINTER(ctypes.c_float), ctypes.POINTER(ctypes.c_uint), ctypes.c_size_t, ctypes.c_void_p
LIB.meshopt_simplifyWithAttributes.restype = SZ
LIB.meshopt_simplifyWithAttributes.argtypes = [U32P, U32P, SZ, F32P, SZ, SZ, F32P, SZ, F32P, SZ, VP, SZ, ctypes.c_float, ctypes.c_uint, F32P]
LIB.meshopt_optimizeVertexCache.restype = None
LIB.meshopt_optimizeVertexCache.argtypes = [U32P, U32P, SZ, SZ]
ABSOLUTE, PRUNE = 1 << 2, 1 << 3


def f32(a):
    return a.ctypes.data_as(F32P)


def u32(a):
    return a.ctypes.data_as(U32P)


def order(F, count):
    idx = F.astype(np.uint32).reshape(-1)
    out = np.empty_like(idx)
    LIB.meshopt_optimizeVertexCache(u32(out), u32(idx), len(idx), count)
    return out.reshape(-1, 3).astype(int)


def compact(P, N, U, C, F):
    seen = F.reshape(-1)
    _, at = np.unique(seen, return_index=True)
    ranked = seen[np.sort(at)]
    back = np.full(len(P), -1)
    back[ranked] = np.arange(len(ranked))
    return P[ranked], N[ranked], U[ranked], C[ranked], back[F]


def simplify(arrays, error, keep=0.0):
    P, N, U, C, F = arrays
    sheet = C[:, 3] > 62
    attr = np.concatenate([N, U * np.where(sheet, 6.0, 0.4)[:, None], C[:, :3] / 255], 1).astype(np.float32)
    weight = np.array([0.35 * error] * 3 + [0.5 if error < 0.05 else 0.25] * 2 + [error * 1.5] * 3, np.float32)
    idx = F.astype(np.uint32).reshape(-1)
    pos = P.astype(np.float32)
    out = np.empty_like(idx)
    got = ctypes.c_float(0)
    n = LIB.meshopt_simplifyWithAttributes(u32(out), u32(idx), len(idx), f32(pos), len(pos), 12, f32(attr), attr.shape[1] * 4, f32(weight), attr.shape[1], None, int(len(idx) * keep) // 3 * 3, error, ABSOLUTE | PRUNE, ctypes.byref(got))
    return compact(P, N, U, C, order(out[:n].reshape(-1, 3).astype(int), len(P)))
