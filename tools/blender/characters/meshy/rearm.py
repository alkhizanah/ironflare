import sys

import numpy as np


def turn(a, b):
    a, b = a / np.linalg.norm(a), b / np.linalg.norm(b)
    v = np.cross(a, b)
    k = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])

    return np.eye(3) + k + k @ k / (1 + a @ b)


def shift(t, r=np.eye(3)):
    m = np.eye(4)
    m[:3, :3] = r
    m[:3, 3] = t

    return m


def main():
    source, target = sys.argv[1:3]
    f = dict(np.load(source))
    slot = {str(n): i for i, n in enumerate(f["bones"])}
    ends, move, P = f["ends"].copy(), f["move"].copy(), f["P"]

    for tag, sign in ((".L", 1), (".R", -1)):
        elbow, wrist = f["ends"][slot["DEF-forearm" + tag]]

        def middle(at):
            m = (np.abs(P[:, 2] - at[2]) < 0.02) & (P[:, 0] * sign > abs(wrist[0]) - 0.085) & (np.abs(P[:, 0] * sign - abs(wrist[0])) < 0.13)

            return np.array([*(P[m, :2].min(0) + P[m, :2].max(0)) / 2, at[2]])

        def put(name, a, b):
            i = slot[name + tag]
            u, v = f["ends"][i]
            move[i] = f["move"][i] @ shift(u) @ shift(np.zeros(3), turn(b - a, v - u)) @ shift(-a)
            ends[i] = a, b

        elbow_now, wrist_now = middle(elbow), middle(wrist)
        put("DEF-upper_arm", f["ends"][slot["DEF-upper_arm" + tag]][0], elbow_now)
        put("DEF-forearm", elbow_now, wrist_now)
        rest = wrist_now - wrist

        for name in [k for k in slot if k.endswith(tag) and any(w in k for w in ("DEF-hand", "DEF-f_", "DEF-thumb"))]:
            i = slot[name]
            ends[i] = f["ends"][i] + rest
            move[i] = f["move"][i] @ shift(-rest)

        print(tag, "elbow moved", np.round(elbow_now - elbow, 3), "wrist moved", np.round(rest, 3))

    f["ends"], f["move"] = ends.astype(f["ends"].dtype), move.astype(f["move"].dtype)
    np.savez(target, **f)


main()
