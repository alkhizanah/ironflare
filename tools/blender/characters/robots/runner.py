import math
import os

import numpy as np

from kit import C, FA, FT, H, HA, HD, JOINT, MATS, N, SH, TH, UA, unit, v

LOOK = dict(armour=(108, 109, 111), accent=(214, 74, 16), gun=(68, 69, 71), frame=(49, 50, 51), dirt=(88, 80, 70))
SPREAD = (0.05, 0.03)
FLOOR = -1.0
LIFT = v(0, 0.067, 0)
OWN = ("enamel", "titanium", "epdm", "graphite", "signal", "chrome", "ash", "loom", "carbon")
FINGERS = {"Index": "DEF-f_index", "Middle": "DEF-f_middle", "Ring": "DEF-f_ring", "Little": "DEF-f_pinky", "Thumb": "DEF-thumb"}
DENSE = {H: 0.85, C: 1.0, N: 0.9, HD: 1.7, UA: 1.05, FA: 1.15, HA: 1.25, TH: 1.0, SH: 0.85}
PALM = 1.2
FINGER = 1.08


def frame(axis, second):
    a = unit(axis)
    b = unit(second - a * (second @ a))

    return np.stack((a, b, np.cross(a, b)), 1)


def build(k):
    data = np.load(os.environ["OWNER"], allow_pickle=True)
    at = {n: np.asarray(p, np.float64) for n, p in data["at"].item().items()}
    J = {n: v(*p) for n, p in JOINT.items()}
    ahead = v(0, 0, 1)
    still = np.eye(3)
    across = at["Index.01.L"] - at["Little.01.L"]
    spread = J["DEF-f_index.01.L"] - J["DEF-f_pinky.01.L"]
    fits = {"Pelvis": (H, still, v(0, 0, 0), LIFT, 1), "Thorax": (C, still, v(0, 0, 0), LIFT, 1), "Cervical": (N, still, v(0, 0, 0), LIFT, 1), "Crown": (HD, still, v(0, 0, 0), LIFT, 1)}

    def limb(name, tip, bone, end, second, other, scale=1.0):
        turn = frame(J[end] - J[bone], other) @ frame(at[tip] - at[name], second).T
        fits[name] = (bone, turn, at[name], J[bone], scale)

    limb("UpperArm.L", "Forearm.L", UA, FA, ahead, ahead)
    limb("Forearm.L", "Hand.L", FA, HA, across, spread)
    limb("Hand.L", "Middle.01.L", HA, "DEF-f_middle.01.L", across, spread, PALM)
    down = np.cross(unit(at["Middle.01.L"] - at["Hand.L"]), unit(across))
    flat = np.cross(unit(J["DEF-f_middle.01.L"] - J[HA]), unit(spread))

    for name, bone in FINGERS.items():
        a, b = (down, flat) if name == "Thumb" else (across, spread)

        for i in (1, 2, 3):
            one, two = (i, i + 1) if i < 3 else (2, 3)
            turn = frame(J[f"{bone}.0{two}.L"] - J[f"{bone}.0{one}.L"], b) @ frame(at[f"{name}.0{two}.L"] - at[f"{name}.0{one}.L"], a).T
            fits[f"{name}.0{i}.L"] = (f"{bone}.0{i}.L", turn, at[f"{name}.0{i}.L"], J[f"{bone}.0{i}.L"], FINGER)

    knee = at["Knee.L"] - at["Tibia.L"]
    a = math.atan2(knee[2], -knee[1])
    c, s = math.cos(a), math.sin(a)
    straight = np.array([[1, 0, 0], [0, c, -s], [0, s, c]])
    fits["Tibia.L"] = (TH, straight, at["Tibia.L"], J[TH], 1)
    fits["Knee.L"] = fits["Spring.L"] = (SH, still, at["Knee.L"], J[SH], 1)
    hinge = J[TH] + straight @ knee
    print("KNEE", np.round(straight @ knee, 4).tolist())

    for r in data["rows"]:
        bone, turn, pivot, place, scale = fits[r["bone"]]
        P = (r["P"] - pivot) @ turn.T * scale + place
        weights = [(bone, bone, 0.0)] * len(P)
        card = P

        if r["other"] != r["bone"]:
            other = fits[r["other"]][0]
            weights = [(bone, other, float(t)) for t in r["T"]]
        elif r["bone"] in ("Knee.L", "Spring.L"):
            bend = np.clip((0.5 - r["P"][:, 1]) / 0.36, 0, 1)
            weights = [(SH, FT, float(t)) for t in bend * bend * (3 - 2 * bend)]
            tip = v(0, -0.668, -0.075)
            goal = v(0, J["DEF-toe.L"][1] - J[SH][1], 0.03)
            lean = frame(goal, ahead) @ frame(tip, ahead).T
            card = (r["P"] - pivot) @ lean.T * (np.linalg.norm(goal) / np.linalg.norm(tip)) + J[SH]
        elif bone == TH:
            card = (P - J[TH]) * (1, 0.4 / 0.2514, 1) + J[TH]

        kind = OWN[r["mat"]]
        soft = kind in ("epdm", "loom")
        k.parts.append(dict(name=f"{r['name']}#{len(k.parts)}", bone=bone, mat=MATS.index(kind), V=P, F=[tuple(f) for f in r["F"]], N=r["N"] @ turn.T, card=card, bevel=0, mirror=r["twice"], crease=0, weights=weights, wear=0.0 if soft else 0.34, line=0.0, smooth=180, glow=kind == "signal", dirt=0.36, dense=DENSE.get(bone, 1.2) * (0.6 if kind == "loom" else 1), inside=None, soft=None))
