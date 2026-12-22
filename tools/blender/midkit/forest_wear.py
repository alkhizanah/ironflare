"""Settle and weather the Forest Camp timber, logs and small gear.

settle() shifts loose logs, planks and sign boards inside the original bounds.
wear() gives every plank and log its own age, damp feet, pale tops and dark undersides.
"""
import numpy as np

STACKS = {'firewood', 'cordwood', 'woodshed'}
PLANKED = {'bridge', 'dock'}
CORNERED = {'logcabin', 'leanto'}
WORN = STACKS | PLANKED | CORNERED | {'aframe', 'bench', 'cooler', 'dome', 'fence', 'firepit', 'kiosk', 'lantern', 'lights',
                                      'outhouse', 'rack', 'sign', 'stump', 'roots', 'fallen', 'tripod'}
WOOD = {'cedar', 'silver', 'post', 'slat', 'shake', 'deck', 'boards'}
PALE = {'bridge', 'dock', 'fence', 'rack', 'sign', 'lantern', 'kiosk', 'lights'}
SPREAD = {'logcabin': (.94, 1.36), 'leanto': (.86, 1.30), 'aframe': (.82, 1.14), 'outhouse': (.86, 1.24), 'fence': (.78, 1.16), 'sign': (.88, 1.08)}
AGE = {'bridge': (.10, .55), 'dock': (.10, .55), 'bench': (.25, .70), 'logcabin': (.05, .40), 'leanto': (.15, .60), 'outhouse': (.10, .45),
       'woodshed': (.15, .55), 'aframe': (.05, .40)}


def spin(points, center, axis, angle):
    arm = points - center
    c, s = np.cos(angle), np.sin(angle)

    return center + arm * c + np.cross(axis, arm) * s + np.outer(arm @ axis, axis) * (1 - c)


def settle(name, points, normals, parts, low, high):
    out, turned = points.copy(), normals.copy()

    for part, inside, seed, kinds in parts:
        p, n = points[inside], normals[inside]
        L, W, T = part.size
        axis = part.axes[0]
        pick = [(seed * k) % 1 for k in (13.7, 29.3, 51.1, 83.9)]

        if name == 'dome':
            if W > 3:
                around = np.arctan2(p[:, 2], p[:, 0])
                rise = np.sin(np.pi * np.clip((p[:, 1] - .17) / 1.43, 0, 1))
                door = np.exp(-((around - np.pi / 2) / .45) ** 2)
                out[inside] = p * np.column_stack([1 - .075 * rise * np.cos(2 * around) ** 2 * (1 - door)] * 3) ** [1, .4, 1]

            continue

        slide = turn = 0
        about = axis
        fat = 1.0

        if name in STACKS and 'end' in kinds and T / W > .8 and W < .42 and not part.vertical:
            slide, turn, fat = (pick[0] - .5) * .20, pick[1] * 6.283, .94 + .14 * pick[2]
        elif name in PLANKED and abs(axis[2]) > .9 and 1.9 < L < 3.3 and T < .12 and W > .15:
            slide, turn, about = (pick[0] - .5) * .10, (pick[1] - .5) * .022, np.array([0, 1.0, 0])
        elif name in CORNERED and 'end' in kinds and L > 2.4 and T / W > .7:
            slide = (pick[0] - .5) * .13
        elif name == 'sign' and p[:, 1].min() > 1 and T < .14 and p[:, 1].max() < 2.2:
            post = np.array([-.26, part.center[1], .19])
            about = np.cross(axis, [0, 1.0, 0])
            about /= np.linalg.norm(about)
            moved = spin(p, post, about, (pick[0] - .5) * .15)
            edge = (np.abs(p - low) < 1e-4) | (np.abs(p - high) < 1e-4)
            out[inside] = np.where(edge, p, np.clip(moved, low, high))
            turned[inside] = spin(n, np.zeros(3), about, (pick[0] - .5) * .15)
            continue
        else:
            continue

        arm = p - part.center
        along = np.outer(arm @ axis, axis)
        moved = spin(part.center + along + (arm - along) * fat, part.center, about, turn) + axis * slide
        moved[:, 1] += (pick[3] - .5) * .016 if name in PLANKED else 0
        moved = np.clip(moved, low, high)
        edge = (np.abs(p - low) < 1e-4) | (np.abs(p - high) < 1e-4)

        if edge.any():
            keep = edge.any(0)
            moved[:, keep] = p[:, keep]

        out[inside] = moved

        if not edge.any():
            turned[inside] = spin(n, np.zeros(3), about, turn)

    return out, turned


def gray(amount):
    return 1 + amount * np.array([-.30, -.15, .04])


def wear(name, shade, points, normals, parts, members, kinds):
    out = shade.copy()
    floor = points[:, 1].min()

    for (part, inside, seed, _), groups in zip(parts, members):
        pick = [(seed * k) % 1 for k in (17.3, 41.9, 67.7)]
        low, high = SPREAD.get(name, (.80, 1.24))
        value = low + (high - low) * pick[0]
        first, last = AGE.get(name, (.05, .45))
        age = first + (last - first) * pick[1]

        age *= .2 if name in PALE else 1

        for g in groups:
            kind = kinds[g[0]]
            y, n = points[g, 1] - floor, normals[g].mean(0)

            if name in ('dome', 'cooler', 'tripod', 'lights') and kind not in WOOD:
                continue

            if kind in WOOD or kind == 'bark':
                tint = value * gray(age if kind != 'bark' else age * .4)
                tint = tint * (1.16 * gray(.25) if n[1] > .75 else .64 if n[1] < -.6 else 1.0)

                if name in STACKS and kind == 'bark':
                    tint = tint * .86
            elif kind == 'end':
                tint = (1.0 + .34 * pick[2]) * gray(age * .5)
            elif kind == 'roof_metal' and name == 'aframe':
                tint = np.full(3, 1.10 + .50 * ((seed * 11 + g[0] * .618) % 1))
            elif kind == 'stone':
                tint = np.full(3, .82 + .22 * ((seed * 7 + g[0] * .37) % 1))
            else:
                continue

            if name in ('outhouse', 'woodshed', 'aframe', 'logcabin') and kind in WOOD:
                tint = tint * (.88 + .22 * ((g[0] * .618) % 1))

            reach = .16 if np.ptp(y) < 1.3 else .02
            damp = np.exp(-y / max(reach, .02)) * (.55 if np.ptp(y) < 1.3 else .4)
            wet = 1 - damp[:, None] * np.array([.82, .66, .96])
            out[g, :3] = shade[g, :3] * tint * wet

    return out
