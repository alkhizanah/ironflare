import math
import os

import numpy as np

FINGERS = ("index", "middle", "ring", "pinky")
DIGITS = (*FINGERS, "thumb")
RADIUS = {"index": (.0118, .0112, .0104), "middle": (.0120, .0114, .0108), "ring": (.0116, .0108, .0100), "pinky": (.0108, .0098, .0092), "thumb": (.0150, .0126, .0112)}
FOREARM = .255
REACH = .07


def unit(v):
    v = np.asarray(v, float)

    return v / np.linalg.norm(v)


def about(axis, angle):
    a = unit(axis)
    k = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])

    return np.eye(3) + math.sin(angle) * k + (1 - math.cos(angle)) * k @ k


def frame(y, z):
    y = unit(y)
    x = unit(np.cross(y, z))

    return np.stack([x, y, np.cross(x, y)], 1)


def turn(r, axis, angle, at):
    m = about(axis, angle) if r is None else r
    out = np.eye(4)
    out[:3, :3] = m
    out[:3, 3] = at - m @ at

    return out


class Rig:
    def __init__(self, path):
        d = np.load(path)
        self.P, self.N, self.UV, self.T, self.weld = d["P"], d["N"], d["UV"], d["T"], d["weld"]
        self.W, self.names = d["W"][d["weld"]], list(d["names"])
        self.J = {f: d["j_" + f] for f in DIGITS}
        self.elbow, self.shoulder = d["elbow"], d["shoulder"]
        y = unit(self.J["middle"][0])
        self.R0 = frame(y, np.cross(self.J["pinky"][0] - self.J["index"][0], y))
        self.close(path)
        self.axis, self.rest = {}, {}

        for f, j in self.J.items():
            b = [unit(j[k + 1] - j[k]) for k in range(3)]
            n = unit(np.cross(b[2], b[0]))

            if f != "thumb" and n @ self.R0[:, 0] < 0:
                n = -n

            self.axis[f] = n
            angles = [math.atan2(np.cross(b[k + 1], b[k]) @ n, b[k] @ b[k + 1]) for k in range(2)]
            first = math.asin(np.clip(-(b[0] @ self.R0[:, 2]), -1, 1)) if f != "thumb" else 0.0
            side = math.atan2(-(b[0] @ self.R0[:, 0]), b[0] @ self.R0[:, 1]) if f != "thumb" else 0.0
            self.rest[f] = (side, first, *angles)

    def close(self, path):
        kind = np.load(os.path.join(os.path.dirname(path), "kind.npz"))["tri"]
        T = self.weld[self.T]
        n = self.weld.max() + 1
        P, W = np.zeros((n, 3)), np.zeros((n, self.W.shape[1]))
        P[self.weld], W[self.weld] = self.P, self.W
        glove, cloth, skin = (set(T[kind == k].ravel()) for k in range(3))
        hem, lip = np.array(sorted(skin & glove)), np.array(sorted(skin & cloth))
        near = {b: set() for b in lip}

        for t in T[kind == 2]:
            for b in t:
                if b in near:
                    near[b] |= {a for a in t if a in glove}

        Q = P @ self.R0
        ang = lambda i: np.arctan2(Q[i, 2] - Q[lip, 2].mean(), Q[i, 0] - Q[lip, 0].mean())
        gap = lambda a, b: np.abs((a - b + math.pi) % (2 * math.pi) - math.pi)
        mate = np.array([min(near[b] or hem, key=lambda a: gap(ang(a), ang(b))) for b in lip])
        rest = np.array(sorted(cloth))
        k = np.exp(-(gap(ang(rest)[:, None], ang(lip)[None]) / .22) ** 2) + 1e-9
        k /= k.sum(1, keepdims=True)
        fall = np.clip(1 - (k @ Q[lip, 1] - Q[rest, 1]) / REACH, 0, 1)
        fall = fall * fall * (3 - 2 * fall)
        move, wear = P[mate] - P[lip], W[mate]
        P[rest] += (k @ move) * fall[:, None]
        W[rest] = W[rest] * (1 - fall[:, None]) + (k @ wear) * fall[:, None]
        flat = P[rest] @ self.R0
        near = np.clip((flat[:, 1] + .036) / .016, 0, 1)
        flat[:, 2] *= 1 - .2 * near * (flat[:, 2] > 0)
        flat[:, 0] *= 1 - .08 * near
        P[rest] = flat @ self.R0.T
        P[lip], W[lip] = P[mate], wear
        self.P, self.W = P[self.weld], W[self.weld]
        self.lip = np.isin(self.weld, lip)
        inner = np.isin(self.weld, hem)
        self.lining = np.where(inner, .08, 1.0)
        ring = np.unique(self.T[(kind == 0) & inner[self.T].any(1)])
        self.lining[ring[~inner[ring]]] = .34

    def digit(self, f, a):
        j, n = self.J[f], self.axis[f]
        s, *flex = a

        if f == "thumb":
            root = turn(None, self.R0[:, 2], s[0], j[0]) @ turn(None, unit(j[1] - j[0]), s[1], j[0])
            d = [flex[0], flex[1] - self.rest[f][2], flex[2] - self.rest[f][3]]
        else:
            root = turn(None, self.R0[:, 2], s - self.rest[f][0], j[0])
            d = [flex[k] - self.rest[f][k + 1] for k in range(3)]

        out, m = [], root

        for k in range(3):
            m = m @ turn(None, n, -d[k], j[k])
            out.append(m)

        return out

    def hand(self, pose):
        m = np.eye(4)
        m[:3, :3] = pose.rot @ self.R0.T
        m[:3, 3] = pose.wrist

        return m

    def chain(self, pose, f, a=None):
        base = self.hand(pose)
        ms = [base @ m for m in self.digit(f, a if a is not None else pose.a[f])]
        j = np.c_[self.J[f], np.ones(4)]

        return np.array([(base @ j[0])[:3]] + [(ms[k] @ j[k + 1])[:3] for k in range(3)])

    def bones(self, pose):
        base = self.hand(pose)
        d = unit(pose.forearm)
        up = pose.rot[:, 2]
        fr = frame(-self.elbow, self.R0[:, 2])
        to = frame(-d, up)
        twist = getattr(pose, "twist", 0.0)
        to = to @ about((0, 1, 0), twist)
        g = {}
        fore = np.eye(4)
        fore[:3, :3] = to @ np.diag([1, FOREARM / np.linalg.norm(self.elbow), 1]) @ fr.T
        fore[:3, 3] = pose.wrist
        g["forearm"] = fore
        upper = np.eye(4)
        ur = frame(self.elbow - self.shoulder, self.R0[:, 2])
        upper[:3, :3] = to @ ur.T
        upper[:3, 3] = pose.wrist + d * FOREARM - upper[:3, :3] @ self.elbow
        g["upper"] = upper

        for f in DIGITS:
            g["palm_" + f] = base

            for k, m in enumerate(self.digit(f, pose.a[f])):
                g[f"{f}_{k}"] = base @ m

        return np.array([g[n] for n in self.names])

    def skin(self, pose):
        m = np.einsum("vb,bij->vij", self.W, self.bones(pose))
        p = np.einsum("vij,vj->vi", m, np.c_[self.P, np.ones(len(self.P))])[:, :3]
        n = np.einsum("vij,vj->vi", m[:, :3, :3], self.N)

        return p, n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)


class Pose:
    def __init__(self, name, left, rot, wrist, forearm):
        self.name, self.left, self.rot, self.wrist, self.forearm = name, left, rot, np.asarray(wrist, float), forearm
        self.a = {f: [0.0, .3, .35, .2] for f in FINGERS}
        self.a["thumb"] = [(0.0, 0.0), 0.0, .15, .15]


def mirror(v):
    return np.asarray(v) * np.array((-1, 1, 1))
