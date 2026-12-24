import ctypes
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import armrig as ar

WORK = os.path.expanduser("~/ssd/tmp/crew/hands")
lib = ctypes.CDLL(os.path.expanduser("~/.cache/battle/libmeshopt.so"))
fn = lib.meshopt_simplifyWithAttributes
fn.restype = ctypes.c_size_t
fn.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_size_t, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_float, ctypes.c_uint, ctypes.c_void_p]
d = np.load(WORK + "/rigw/rig.npz")
k = np.load(WORK + "/rigw/kind.npz")
src = d["T"][k["tri"] != 2]
tri = k["tri"][k["tri"] != 2]
rig = ar.Rig(WORK + "/rigw/rig.npz")
P = rig.P.astype(np.float32).copy()
A = np.concatenate((d["N"], d["UV"] * 4), 1).astype(np.float32).copy()
lock = ((k["vert"] != 1) | rig.lip).astype(np.uint8)
weights = np.array((.5, .5, .5, 1, 1), np.float32)
idx = src[tri == 1].astype(np.uint32).ravel().copy()
out = np.zeros_like(idx)
err = ctypes.c_float()
want = (int(sys.argv[1]) - int((tri == 0).sum())) * 3
n = fn(out.ctypes.data, idx.ctypes.data, len(idx), P.ctypes.data, len(P), 12, A.ctypes.data, A.shape[1] * 4, weights.ctypes.data, 5, lock.ctypes.data, want, .05, 0, ctypes.byref(err))
slim = np.concatenate((src[tri == 0], out[:n].reshape(-1, 3).astype(src.dtype)))
print("tris", len(src), "to", len(slim), "error", err.value)
np.savez(WORK + "/rigw/slim.npz", T=slim)
