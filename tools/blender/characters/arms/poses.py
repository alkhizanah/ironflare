import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from arms import *


def seat(pose, gun, palm, press=.0005):
    kin = np.array(rig.names)[rig.W.argmax(1)]
    pick = np.array([k.startswith("palm_") for k in kin]) & (rig.P[:, 1] > .02)
    for _ in range(30):
        P, N = rig.skin(pose)
        q = P[pick]
        inner = (N[pick] @ -pose.rot[:, 2]) > .3
        gap = min(gun.near(p) for p in q[inner]) - press
        if abs(gap) < 3e-4:
            break
        pose.wrist = pose.wrist + palm * gap * .7


def search(cost, start, lo, hi, seed=4, rounds=160):
    rng = np.random.default_rng(seed)
    best = np.array(start, float)
    low = cost(best)

    for wide in (.6, .35, .2, .1, .05, .025):
        for _ in range(rounds):
            v = np.clip(best + rng.normal(size=len(best)) * wide, lo, hi)
            c = cost(v)

            if c < low:
                best, low = v, c

    return best


LOOSE = ((-.9, -.9, -.5, -.05, -.1), (.9, .9, .7, .8, .7))
WRAP = ((-1.1, -1.2, -.5, -.05, -.1), (1.1, 1.2, 1.0, 1.0, 1.1))


def thumb(pose, gun, target, rest=(0, 0, .05, .12, .1), press=.001, float_=.002, limits=LOOSE):
    rad = ar.RADIUS["thumb"]
    target = np.asarray(target, float)
    ease = np.array((.004, .003, .008, .05, .05))

    def cost(v):
        c = rig.chain(pose, "thumb", [(v[0], v[1]), *v[2:]])
        gap = [gun.capsule(c[k], c[k + 1], rad[k], rad[min(k + 1, 2)]) for k in range(3)]
        deep = sum(max(0, -press * (4 if k == 0 else 1) - g) for k, g in enumerate(gap))
        far = max(0, gap[2] - float_)

        return .5 * np.linalg.norm(c[3] - target) + 10 * deep + .5 * far + float((ease * (v - rest) ** 2).sum())

    v = search(cost, rest, *limits, rounds=220)
    pose.a["thumb"] = [(v[0], v[1]), *v[2:]]


def finger(pose, gun, f, splay, rest, press=.001, hug=1.0):
    rad = ar.RADIUS[f]
    ease = np.array((.02, .003, .002, .006))
    rest = np.array((splay, *rest), float)

    def cost(v):
        c = rig.chain(pose, f, v)
        gap = [gun.capsule(c[k], c[k + 1], rad[k], rad[min(k + 1, 2)]) for k in range(3)]
        deep = sum(max(0, -press - g) for g in gap)

        return 10 * deep + hug * sum(w * max(0, g) for w, g in zip((.15, .35, .6), gap)) + float((ease * (v - rest) ** 2).sum()) + .01 * max(0, v[3] - .75 * v[2]) ** 2

    v = search(cost, rest, (splay - .2, -.45, .05, .02), (splay + .2, 1.5, 1.8, 1.1))
    pose.a[f] = v.tolist()


def place(pose, finger, at):
    pose.wrist = np.asarray(at, float) - pose.rot @ rig.R0.T @ rig.J[finger][0]


def guard(name, gun, f, dorsal, bend, side, at, tip, splay=(.08, .02, -.04, -.09), curl=(.3, 1.1, .5), drop=0.0, seated=True, wrap=False):
    pose = ar.Pose(name, True, oriented(f, dorsal, bend, side), (0, 0, 0), ar.unit(f))
    place(pose, "middle", at)

    if seated:
        seat(pose, gun, -pose.rot[:, 2])

    pose.wrist = pose.wrist + pose.rot[:, 2] * drop

    for i, s in zip(ar.FINGERS, splay):
        finger(pose, gun, i, s, curl)

    thumb(pose, gun, tip, limits=WRAP if wrap else LOOSE)

    return pose


def grip(name, gun, f, dorsal, bend, side, at, tip, index=(.0, .12, .25, .15), splay=(.02, -.02, -.05), curl=(.7, 1.3, .6), drop=0.0, seated=True):
    pose = ar.Pose(name, False, oriented(f, dorsal, bend, side), (0, 0, 0), ar.unit(f))
    place(pose, "middle", at)

    if seated:
        seat(pose, gun, -pose.rot[:, 2])

    pose.wrist = pose.wrist + pose.rot[:, 2] * drop

    finger(pose, gun, "index", index[0], index[1:], hug=.4)

    for i, s in zip(ar.FINGERS[1:], splay):
        finger(pose, gun, i, s, curl)

    thumb(pose, gun, tip)

    return pose


def rod(radius, lo, hi, axis, at=(0, 0, 0), n=20):
    a = ar.unit(axis)
    r = ar.frame(a, (1, 0, 0) if abs(a[0]) < .9 else (0, 0, 1))
    t = np.linspace(0, 2 * math.pi, n, endpoint=False)
    ring = np.stack((np.cos(t) * radius, 0 * t, np.sin(t) * radius), 1) @ r.T
    V = np.concatenate([ring + a * h + np.asarray(at) for h in np.linspace(lo, hi, 5)])
    F = [[k * n + i, k * n + (i + 1) % n, (k + 1) * n + i] for k in range(4) for i in range(n)]
    F += [[k * n + (i + 1) % n, (k + 1) * n + (i + 1) % n, (k + 1) * n + i] for k in range(4) for i in range(n)]

    return V, np.array(F)


def box(size, at, rot):
    x, y, z = np.asarray(size) / 2
    V = np.array([(a, b, c) for a in (-x, x) for b in (-y, y) for c in (-z, z)]) @ np.asarray(rot).T + np.asarray(at)
    F = [[0, 1, 3], [0, 3, 2], [4, 6, 7], [4, 7, 5], [0, 4, 5], [0, 5, 1], [2, 3, 7], [2, 7, 6], [0, 2, 6], [0, 6, 4], [1, 5, 7], [1, 7, 3]]

    return V, np.array(F)


def host(name, kind, roll=0.0):
    left = kind != "grip"

    if name == "Handle":
        return Gun(*rod(.017, -.04, .11, (0, 1, 0), (0, 0, .008)))

    if name == "Upright":
        return Gun(*rod(.017, -.12, .02, (0, math.sin(-RAKE), math.cos(RAKE))))

    if name == "Magazine":
        return Gun(*box((.024, .062, .16), (0, .004, -.02), np.eye(3)))

    if name == "Pistol":
        V, F = in_hand("Nine", "grip", False)
        t = dict(TABLE["pistol_r"])
        t.pop("kind"), t.pop("gun")
        other = grip("pistol_r", Gun(V, F), **t)
        P, _ = rig.skin(other)
        T = shown()
        T = T[(rig.P[T][:, :, 1] > -.02).all(1)]
        V, F = np.concatenate((V, P)), np.concatenate((F, T + len(V)))

        return Gun(V * np.array((-1, 1, 1)), F[:, ::-1])

    return Gun(*in_hand(name, "grip" if kind == "grip" else "guard", left, roll))


TABLE = json.load(open(os.environ.get("TABLE", os.path.join(os.path.dirname(os.path.abspath(__file__)), "poses.json"))))

if __name__ == "__main__":
    names = sys.argv[sys.argv.index("--") + 1:] or list(TABLE)

    for n in names:
        t = dict(TABLE[n])
        kind = t.pop("kind")
        roll = t.pop("roll", 0.0)
        gun = host(t.pop("gun"), kind, roll)

        if roll:
            t["tip"] = ar.mirror(rolled(ar.mirror(t["tip"]), roll))

        p = (grip if kind == "grip" else guard)(n, gun, **t)
        report(p, gun)
        preview(p, gun, n)

        if "=" not in n:
            export(p, f"{DEST}/vmhand_{n}.glb", [(gun.V, gun.F)])
