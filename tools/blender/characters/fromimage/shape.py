import ctypes as C, os, sys

import cv2
import numpy as np
import trimesh
from PIL import Image
from scipy import ndimage as nd

SCALE = 760


def simplify(P, I, target):
    L = C.CDLL(os.path.expanduser("~/.cache/battle/libmeshopt.so"))
    I = np.ascontiguousarray(I.ravel(), np.uint32)
    P = np.ascontiguousarray(P, np.float32)
    f = L.meshopt_simplify
    f.restype = C.c_size_t
    f.argtypes = [C.c_void_p, C.c_void_p, C.c_size_t, C.c_void_p, C.c_size_t, C.c_size_t, C.c_size_t, C.c_float, C.c_uint, C.c_void_p]
    d = np.empty_like(I)
    e = C.c_float()
    c = f(d.ctypes.data, I.ctypes.data, len(I), P.ctypes.data, len(P), 12, target * 3, 1.0, 0, C.byref(e))
    used, k = np.unique(d[:c], return_inverse=True)

    return P[used], k.reshape(-1, 3), used, e.value


def outline(path):
    a = np.asarray(Image.open(path))
    y, x = np.nonzero(a[..., 3] > 127)

    return a, (x.min(), y.min(), x.max() + 1, y.max() + 1)


def canvas(path):
    a, (x0, y0, x1, y1) = outline(path)
    k = SCALE * 1.9 / (y1 - y0)
    w, h = int(SCALE * 1.2), int(SCALE * 2.0)
    M = np.array([[k, 0, w / 2 - k * (x0 + x1) / 2], [0, k, SCALE * 1.95 - k * y1]])

    return cv2.warpAffine(a, M, (w, h), flags=cv2.INTER_AREA if k < 1 else cv2.INTER_LANCZOS4)


def pixels(P, back):
    s = -1 if back else 1

    return np.stack((SCALE * 0.6 + s * P[:, 0] * SCALE, SCALE * 1.95 - P[:, 1] * SCALE), 1)


def cover(P, I, back):
    m = np.zeros((int(SCALE * 2.0), int(SCALE * 1.2)), np.uint8)
    q = np.round(pixels(P, back) * 16).astype(np.int32)

    for t in q[I]:
        cv2.fillConvexPoly(m, t, 255, shift=4)

    return m > 0


def signed(m):
    return np.clip(nd.distance_transform_edt(m) - nd.distance_transform_edt(~m), -60, 60).astype(np.float32)


def flow(src, dst, rounds=60):
    h, w = src.shape
    gy, gx = np.mgrid[0:h, 0:w].astype(np.float32)
    S, D = signed(src), signed(dst)
    u = np.zeros((h, w, 2), np.float32)

    for r in range(rounds):
        cur = cv2.remap(D, gx + u[..., 0], gy + u[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        iy, ix = np.gradient(cur)
        e = S - cur
        k = e * np.exp(-(np.minimum(np.abs(S), np.abs(cur)) / 14) ** 2) / (ix * ix + iy * iy + 0.3)
        u[..., 0] += np.clip(k * ix, -3, 3)
        u[..., 1] += np.clip(k * iy, -3, 3)
        u = cv2.GaussianBlur(u, (0, 0), max(5, 16 - r * 0.2))

    return u


def sample(img, q, order=1):
    img = img if img.ndim == 3 else img[..., None]

    return np.stack([nd.map_coordinates(img[..., c].astype(np.float32), (q[:, 1] - 0.5, q[:, 0] - 0.5), order=order, mode="nearest") for c in range(img.shape[-1])], 1)


def iou(a, b):
    return (a & b).sum() / (a | b).sum()


def fit(ply, front, back):
    m = trimesh.load(ply, process=False)
    P, I = np.asarray(m.vertices, np.float32), np.asarray(m.faces)
    I = I[:, ::-1] if m.volume < 0 else I
    P = P * 1.9 / np.ptp(P[:, 1])
    P -= [(P[:, 0].min() + P[:, 0].max()) / 2, P[:, 1].min(), (P[:, 2].min() + P[:, 2].max()) / 2]
    F, B = canvas(front), canvas(back)

    return P, I, F, B


def match(P, I, F, B, passes=2):
    for k in range(passes):
        Q, T, _, _ = simplify(P, I, 30000)
        moves = []

        for img, back in ((F, False), (B, True)):
            have, want = cover(Q, T, back), img[..., 3] > 127
            u = flow(have, want)
            q = pixels(P, back).astype(np.float32)
            d = sample(u, q) / SCALE
            moves.append(np.stack((-d[:, 0] if back else d[:, 0], -d[:, 1]), 1))
            print("pass", k, "back" if back else "front", "overlap", round(float(iou(have, want)), 4), "move max mm", round(float(np.abs(d).max() * 1000), 1), flush=True)

        P[:, :2] += (moves[0] + moves[1]) / 2

    Q, T, _, _ = simplify(P, I, 30000)
    print("final front", round(float(iou(cover(Q, T, False), F[..., 3] > 127)), 4), "back", round(float(iou(cover(Q, T, True), B[..., 3] > 127)), 4), flush=True)

    return P


def glass(P, N, box):
    x0, x1, y0, y1 = box
    inside = (P[:, 0] > x0) & (P[:, 0] < x1) & (P[:, 1] > y0) & (P[:, 1] < y1) & (N[:, 2] > 0)
    k = np.flatnonzero(inside)
    x, y, z = P[k].T
    u, v = (x - (x0 + x1) / 2) / (x1 - x0), (y - (y0 + y1) / 2) / (y1 - y0)
    A = np.stack((np.ones_like(u), u, v, u * u), 1)
    front = z > np.quantile(z, 0.9) - 0.05
    use = front.copy()

    for _ in range(12):
        c = np.linalg.lstsq(A[use], z[use], rcond=None)[0]
        off = z - A @ c
        use = front & (off > -0.002) & (off < 0.008)

    near = np.abs(z - A @ c) < 0.022
    edge = np.minimum(np.minimum(x - x0, x1 - x), np.minimum(y - y0, y1 - y))
    w = np.clip(edge / 0.008, 0, 1) * near
    P = P.copy()
    P[k, 2] = z + (A @ c - z) * w
    print("glass verts", int(near.sum()), "moved mm", round(float(np.abs((A @ c - z) * w).mean() * 1000), 1))

    return P


def visor(P, low, high, depth, curve):
    front = depth - curve * P[:, 0] ** 2
    k = (P[:, 1] > low) & (P[:, 1] < high) & (P[:, 2] > front)
    P = P.copy()
    P[k, 2] = front[k] + (P[k, 2] - front[k]) * 0.12
    print("visor verts", int(k.sum()))

    return P


def main():
    name, ply, ref, out, target = sys.argv[1:6]
    P, I, F, B = fit(ply, f"{ref}/{name}_f.png", f"{ref}/{name}_b.png")
    P = match(P, I, F, B)
    m = trimesh.Trimesh(P, I, process=False)
    trimesh.smoothing.filter_taubin(m, iterations=4)
    P = np.asarray(m.vertices, np.float32)

    for box in os.environ.get("GLASS", "").split():
        P = glass(P, np.asarray(trimesh.Trimesh(P, I, process=False).vertex_normals), [float(v) for v in box.split(",")])

    if os.environ.get("VISOR"):
        P = visor(P, *(float(v) for v in os.environ["VISOR"].split(",")))

    N = np.asarray(trimesh.Trimesh(P, I, process=False).vertex_normals, np.float32)
    Q, T, used, err = simplify(P, I, int(target))
    np.savez(f"{out}/{name}.shape.npz", P=P, I=I, N=N, Q=Q, T=T, F=F, B=B)
    print("low", len(T), "error", round(err, 5))

    with open(f"{out}/{name}.low.obj", "w") as o:
        for x, y, z in Q:
            o.write(f"v {x:.6f} {-z:.6f} {y:.6f}\n")

        for t in T + 1:
            o.write("f %d %d %d\n" % tuple(t))


if __name__ == "__main__":
    main()
