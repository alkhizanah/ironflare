import os
import sys

import bpy

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
OUT = os.path.join(ROOT, "src", "shared", "brawlclips.zig")
FPS = 30

CHANNELS = (
    ("torso", 3),
    ("head", 2),
    ("hand_w", 1),
    ("hand", 3),
    ("pole", 3),
    ("aim", 3),
    ("off_w", 1),
    ("off", 3),
    ("foot_w", 1),
    ("foot", 3),
    ("knee", 3),
    ("hips", 2),
    ("roll", 1),
)

REST = {
    "torso": (0.0, 0.0, 0.0),
    "head": (0.0, 0.0),
    "hand_w": (0.0,),
    "hand": (0.30, -0.14, 0.40),
    "pole": (0.8, -0.5, -0.3),
    "aim": (0.35, 0.45, -0.82),
    "off_w": (0.0,),
    "off": (-0.30, -0.14, 0.40),
    "foot_w": (0.0,),
    "foot": (0.18, -0.45, 0.30),
    "knee": (0.45, 0.35, 1.0),
    "hips": (0.0, 0.0),
    "roll": (0.0,),
}


def key(frame, ease="smooth", **channels):
    return (frame, ease, channels)


def swing(raise_at, contact, end, ready, strike, hit, follow, low, torso, roll, lift=None, whirl=None):
    keys = [
        key(0, "out", **REST),
        key(2, "smooth", hand_w=0.85, hand=(0.40, 0.06, 0.18), aim=(0.35, 0.9, -0.25), pole=(0.9, -0.3, -0.2),
            torso=(0.0, -0.12, -0.04), head=(0.15, 0.0), roll=-0.02),
    ]

    if whirl:
        span = (raise_at - 3) / len(whirl)

        for index, (hand, aim) in enumerate(whirl):
            keys.append(key(3 + round(index * span), "linear", hand_w=1.0, hand=hand, aim=aim, pole=(1.0, 0.1, -0.2)))

    keys.append(key(raise_at, "in", hand_w=1.0, hand=ready[0], aim=ready[1], pole=(1.0, 0.15, -0.35),
                    torso=(-0.06, -torso[0], -torso[1]), head=(0.55, 0.0), roll=-roll[0], hips=(-0.02, 0.0)))

    if lift:
        keys.append(key(lift[0], "in", hand=lift[1], aim=lift[2], torso=(-0.12, -torso[0] * 1.45, -torso[1] * 1.4),
                        roll=-roll[0] * 1.4))

    keys += [
        key(contact - 2, "linear", hand=strike[0], aim=strike[1], pole=(0.9, 0.35, -0.5),
            torso=(0.04, -torso[0] * 0.25, torso[2] * 0.35), roll=roll[1] * 0.45),
        key(contact, "linear", hand=hit[0], aim=hit[1], pole=(0.35, -0.55, -0.75),
            torso=(0.14, torso[3], torso[2]), head=(0.75, 0.1), roll=roll[1], hips=(0.05, 0.0)),
        key(contact + 3, "out", hand=follow[0], aim=follow[1], pole=(0.7, -0.6, -0.3),
            torso=(0.2, torso[3] * 1.35, torso[2] * 1.1), head=(0.5, 0.15), roll=roll[1] * 1.1),
        key(contact + 7, "smooth", hand=low[0], aim=low[1], pole=(0.6, -0.8, -0.1),
            torso=(0.16, torso[3] * 1.15, torso[2] * 0.7), head=(0.35, 0.05), roll=roll[1] * 0.7),
        key(contact + 10, "smooth", hand=low[0], aim=low[1]),
        key(end - 5, "smooth", hand_w=0.9, hand=(0.34, 0.05, 0.22), aim=(0.4, 0.75, -0.55), pole=(0.85, -0.4, -0.3),
            torso=(0.03, 0.08, 0.04), head=(0.1, 0.0), roll=0.03, hips=(0.0, 0.0)),
        key(end, "smooth", **REST),
    ]

    return {"contact": contact, "hold": raise_at, "keys": keys}


def clips():
    bat = swing(7, 11, 26,
                ready=((0.26, 0.50, -0.06), (-0.88, 0.22, -0.42)),
                strike=((0.50, 0.38, 0.02), (-0.05, 0.35, -0.94)),
                hit=((0.74, 0.10, 0.20), (0.98, 0.02, 0.18)),
                follow=((0.38, -0.06, 0.46), (-0.20, -0.30, 0.93)),
                low=((-0.08, -0.14, 0.36), (-0.86, -0.46, -0.20)),
                torso=(0.34, 0.12, 0.30, 0.40), roll=(0.06, 0.17))
    bat_heavy = swing(7, 14, 34,
                      ready=((0.26, 0.50, -0.06), (-0.88, 0.22, -0.42)),
                      lift=(10, (0.16, 0.52, -0.18), (-0.96, 0.05, 0.28)),
                      strike=((0.50, 0.40, -0.06), (0.05, 0.25, -0.97)),
                      hit=((0.76, 0.08, 0.20), (0.97, -0.04, 0.24)),
                      follow=((0.30, -0.10, 0.50), (-0.45, -0.35, 0.82)),
                      low=((-0.24, -0.16, 0.14), (-0.70, -0.40, -0.60)),
                      torso=(0.42, 0.16, 0.42, 0.62), roll=(0.08, 0.26))
    sword = swing(6, 10, 25,
                  ready=((0.30, 0.46, -0.02), (-0.30, 0.55, -0.78)),
                  strike=((0.58, 0.32, -0.02), (0.42, 0.28, -0.86)),
                  hit=((0.75, 0.08, 0.22), (0.96, -0.02, 0.28)),
                  follow=((0.40, -0.06, 0.48), (-0.35, -0.18, 0.92)),
                  low=((-0.06, -0.12, 0.38), (-0.95, -0.28, -0.12)),
                  torso=(0.30, 0.10, 0.28, 0.42), roll=(0.05, 0.16))
    sword_heavy = swing(6, 13, 36,
                        ready=((0.30, 0.46, -0.02), (-0.30, 0.55, -0.78)),
                        lift=(9, (0.36, 0.44, -0.20), (0.50, 0.30, -0.80)),
                        strike=((0.70, 0.22, -0.04), (0.98, 0.06, -0.20)),
                        hit=((0.70, 0.12, 0.30), (0.70, 0.0, 0.72)),
                        follow=((0.04, 0.02, 0.50), (-0.96, -0.05, 0.26)),
                        low=((-0.20, -0.18, 0.06), (-0.55, -0.45, -0.70)),
                        torso=(0.46, 0.14, 0.36, 0.60), roll=(0.07, 0.24))
    chain = swing(9, 13, 29,
                  ready=((0.30, 0.52, -0.04), (-0.60, 0.20, -0.78)),
                  whirl=(((0.30, 0.50, 0.04), (0.10, 0.20, 0.97)),
                         ((0.20, 0.54, 0.0), (-0.98, 0.18, 0.05)),
                         ((0.26, 0.54, -0.08), (0.05, 0.20, -0.98)),
                         ((0.38, 0.52, -0.02), (0.98, 0.18, -0.05))),
                  strike=((0.46, 0.44, -0.06), (-0.10, 0.18, -0.98)),
                  hit=((0.76, 0.14, 0.18), (0.99, -0.02, 0.12)),
                  follow=((0.46, -0.06, 0.40), (0.05, -0.50, 0.86)),
                  low=((0.18, -0.20, 0.28), (-0.50, -0.85, 0.05)),
                  torso=(0.30, 0.10, 0.28, 0.42), roll=(0.05, 0.17))
    chain_heavy = swing(9, 17, 38,
                        ready=((0.30, 0.52, -0.04), (-0.60, 0.20, -0.78)),
                        whirl=(((0.30, 0.50, 0.04), (0.10, 0.20, 0.97)),
                               ((0.20, 0.54, 0.0), (-0.98, 0.18, 0.05)),
                               ((0.26, 0.54, -0.08), (0.05, 0.20, -0.98)),
                               ((0.38, 0.52, -0.02), (0.98, 0.18, -0.05))),
                        lift=(13, (0.18, 0.54, -0.14), (-0.90, 0.20, 0.38)),
                        strike=((0.46, 0.46, -0.10), (0.0, 0.18, -0.98)),
                        hit=((0.78, 0.12, 0.18), (0.99, -0.04, 0.12)),
                        follow=((0.36, -0.10, 0.46), (-0.45, -0.45, 0.77)),
                        low=((-0.16, -0.20, 0.20), (-0.80, -0.60, -0.10)),
                        torso=(0.40, 0.14, 0.38, 0.56), roll=(0.08, 0.25))
    axe = swing(9, 14, 31,
                ready=((0.22, 0.52, -0.12), (-0.20, 0.10, -0.97)),
                strike=((0.42, 0.50, 0.06), (0.30, 0.94, -0.16)),
                hit=((0.73, 0.14, 0.22), (0.90, -0.35, 0.25)),
                follow=((0.52, -0.18, 0.34), (0.25, -0.90, 0.35)),
                low=((0.36, -0.26, 0.20), (-0.10, -0.96, -0.24)),
                torso=(0.30, 0.14, 0.36, 0.34), roll=(0.08, 0.20))
    axe_heavy = swing(9, 18, 40,
                      ready=((0.22, 0.52, -0.12), (-0.20, 0.10, -0.97)),
                      lift=(14, (0.10, 0.54, -0.22), (-0.25, -0.45, -0.86)),
                      strike=((0.36, 0.56, 0.04), (0.20, 0.98, 0.05)),
                      hit=((0.74, 0.12, 0.22), (0.86, -0.45, 0.24)),
                      follow=((0.48, -0.24, 0.32), (0.10, -0.95, 0.30)),
                      low=((0.28, -0.30, 0.14), (-0.30, -0.90, -0.30)),
                      torso=(0.38, 0.18, 0.52, 0.48), roll=(0.10, 0.29))
    hammer = swing(10, 15, 34,
                   ready=((0.18, 0.50, -0.14), (-0.55, -0.15, -0.82)),
                   strike=((0.40, 0.54, 0.0), (0.15, 0.97, -0.18)),
                   hit=((0.72, 0.12, 0.22), (0.92, -0.32, 0.22)),
                   follow=((0.50, -0.20, 0.36), (0.30, -0.88, 0.36)),
                   low=((0.34, -0.28, 0.22), (0.0, -0.97, -0.20)),
                   torso=(0.36, 0.16, 0.40, 0.36), roll=(0.09, 0.22))
    hammer_heavy = swing(10, 20, 44,
                         ready=((0.18, 0.50, -0.14), (-0.55, -0.15, -0.82)),
                         lift=(16, (0.06, 0.52, -0.24), (-0.35, -0.65, -0.67)),
                         strike=((0.32, 0.58, 0.0), (0.05, 0.99, -0.10)),
                         hit=((0.74, 0.10, 0.22), (0.88, -0.42, 0.22)),
                         follow=((0.46, -0.28, 0.34), (0.15, -0.95, 0.28)),
                         low=((0.26, -0.32, 0.16), (-0.20, -0.95, -0.25)),
                         torso=(0.46, 0.20, 0.58, 0.52), roll=(0.12, 0.32))

    punch = {"contact": 6, "hold": 3, "keys": [
        key(0, "out", **REST),
        key(3, "linear", hand_w=1.0, hand=(0.22, 0.04, 0.02), pole=(0.7, -0.35, -0.9), aim=(0.1, 1.0, 0.0),
            torso=(-0.04, -0.30, -0.10), head=(0.55, 0.0), roll=-0.04),
        key(6, "linear", hand=(0.78, 0.13, 0.17), pole=(0.2, -0.8, -0.6), aim=(0.0, 0.6, 0.8),
            torso=(0.10, 0.40, 0.30), head=(0.75, 0.05), roll=0.13, hips=(0.03, 0.0)),
        key(8, "smooth", hand=(0.76, 0.10, 0.22), torso=(0.12, 0.48, 0.32), roll=0.14),
        key(12, "smooth", hand_w=0.9, hand=(0.34, -0.02, 0.18), torso=(0.04, 0.12, 0.10), head=(0.25, 0.0),
            roll=0.04, hips=(0.0, 0.0)),
        key(16, "smooth", **REST),
    ]}
    punch_heavy = {"contact": 11, "hold": 3, "keys": [
        key(0, "out", **REST),
        key(3, "smooth", hand_w=1.0, hand=(0.22, 0.04, 0.02), pole=(0.7, -0.35, -0.9), aim=(0.1, 1.0, 0.0),
            torso=(-0.04, -0.30, -0.10), head=(0.55, 0.0), roll=-0.04),
        key(8, "linear", hand=(0.16, 0.22, -0.18), pole=(1.0, 0.1, -0.7), torso=(-0.12, -0.52, -0.18), roll=-0.09),
        key(11, "linear", hand=(0.80, 0.12, 0.18), pole=(0.3, -0.5, -0.8), aim=(0.0, 0.6, 0.8),
            torso=(0.18, 0.62, 0.42), head=(0.75, 0.1), roll=0.24, hips=(0.06, 0.0)),
        key(14, "out", hand=(0.56, -0.06, 0.40), torso=(0.22, 0.75, 0.42), roll=0.24),
        key(20, "smooth", hand_w=0.9, hand=(0.34, -0.02, 0.18), torso=(0.05, 0.15, 0.10), head=(0.25, 0.0),
            roll=0.05, hips=(0.0, 0.0)),
        key(25, "smooth", **REST),
    ]}
    kick = {"contact": 10, "hold": 7, "keys": [
        key(0, "out", **REST),
        key(4, "smooth", torso=(-0.02, -0.12, -0.26), head=(0.45, 0.0), hips=(-0.06, 0.02), roll=-0.12,
            foot_w=0.8, foot=(0.22, -0.28, 0.30), knee=(0.55, 0.75, 0.9),
            off_w=0.0, hand_w=0.6, hand=(0.34, 0.12, -0.14), pole=(0.6, -0.4, -0.7), aim=(0.2, 0.7, -0.7)),
        key(8, "linear", torso=(-0.06, -0.20, -0.46), hips=(-0.09, 0.05), roll=-0.17,
            foot_w=1.0, foot=(0.30, 0.02, 0.16), knee=(0.45, 1.0, 0.55),
            hand_w=0.9, hand=(0.42, 0.20, -0.22)),
        key(10, "linear", torso=(-0.08, -0.10, -0.56), head=(0.65, -0.05), hips=(0.02, 0.07), roll=0.06,
            foot=(0.92, 0.02, 0.14), knee=(0.15, 1.0, 0.1), hand=(0.52, 0.28, -0.18)),
        key(13, "smooth", torso=(-0.06, -0.06, -0.52), hips=(0.04, 0.06), roll=0.14,
            foot=(0.88, -0.02, 0.17)),
        key(17, "smooth", torso=(0.0, -0.04, -0.24), hips=(-0.01, 0.02), roll=0.05,
            foot=(0.34, -0.26, 0.28), knee=(0.55, 0.7, 0.9), hand_w=0.4),
        key(22, "smooth", **REST),
    ]}
    grab = {"contact": 8, "hold": 8, "keys": [
        key(0, "out", **REST),
        key(3, "smooth", hand_w=0.9, hand=(0.40, 0.08, 0.20), pole=(0.6, -0.7, -0.4), aim=(0.1, 1.0, 0.1),
            torso=(0.02, 0.10, 0.14), head=(0.55, 0.0), roll=0.05),
        key(8, "out", hand_w=1.0, hand=(0.76, 0.16, 0.16), pole=(0.25, -0.9, -0.35),
            torso=(0.16, 0.34, 0.46), head=(0.80, 0.12), roll=0.17, hips=(0.06, 0.0)),
        key(14, "smooth", hand=(0.76, 0.14, 0.16)),
    ]}
    grab_hold = {"contact": 0, "hold": 0, "keys": [
        key(0, "smooth", **REST | {"hand_w": (1.0,), "hand": (0.72, 0.14, 0.16), "pole": (0.25, -0.9, -0.35),
                                   "aim": (0.1, 1.0, 0.1), "torso": (0.14, 0.30, 0.40), "head": (0.75, 0.10),
                                   "roll": (0.14,), "hips": (0.05, 0.0)}),
        key(7, "smooth", hand=(0.62, 0.20, 0.12), torso=(0.06, 0.14, 0.30), roll=0.09),
        key(14, "smooth", hand=(0.74, 0.12, 0.18), torso=(0.18, 0.36, 0.44), roll=0.16),
        key(20, "smooth", hand=(0.72, 0.14, 0.16), torso=(0.14, 0.30, 0.40), roll=0.14),
    ]}
    grab_miss = {"contact": 8, "hold": 8, "keys": grab["keys"][:3] + [
        key(11, "smooth", hand=(0.80, 0.10, 0.20), torso=(0.20, 0.40, 0.50)),
        key(16, "smooth", hand=(0.28, 0.06, 0.20), pole=(0.7, -0.7, -0.2), torso=(0.04, 0.08, 0.20), head=(0.45, 0.0),
            roll=0.06),
        key(24, "smooth", **REST),
    ]}
    throw = {"contact": 7, "hold": 0, "keys": [
        grab_hold["keys"][0],
        key(4, "linear", hand=(0.34, 0.22, 0.04), pole=(0.9, -0.5, -0.5), torso=(-0.10, -0.30, -0.10),
            head=(0.60, 0.0), roll=-0.10, hips=(-0.04, 0.0)),
        key(7, "linear", hand=(0.84, 0.14, 0.34), pole=(0.2, -0.8, -0.5), torso=(0.22, 0.55, 0.50),
            head=(0.75, 0.15), roll=0.24, hips=(0.08, 0.0)),
        key(10, "out", hand=(0.74, -0.04, 0.46), torso=(0.26, 0.66, 0.50), roll=0.22),
        key(15, "smooth", hand_w=0.8, hand=(0.40, 0.04, 0.28), torso=(0.08, 0.18, 0.16), head=(0.30, 0.0),
            roll=0.07, hips=(0.0, 0.0)),
        key(20, "smooth", **REST),
    ]}
    slam = {"contact": 9, "hold": 0, "keys": [
        grab_hold["keys"][0],
        key(5, "linear", hand=(0.64, 0.46, -0.04), pole=(0.9, 0.1, -0.5), torso=(-0.22, -0.10, 0.24),
            head=(0.65, -0.08), roll=0.04, hips=(0.0, 0.02)),
        key(9, "linear", hand=(0.70, -0.08, 0.40), pole=(0.6, 0.4, -0.7), torso=(0.52, 0.40, 0.44),
            head=(0.75, 0.38), roll=0.24, hips=(0.09, 0.0)),
        key(13, "out", hand=(0.70, -0.10, 0.42), torso=(0.50, 0.40, 0.44)),
        key(19, "smooth", hand_w=0.8, hand=(0.40, 0.08, 0.24), torso=(0.08, 0.12, 0.14), head=(0.25, 0.0),
            roll=0.05, hips=(0.0, 0.0)),
        key(24, "smooth", **REST),
    ]}
    slammed = {"contact": 0, "hold": 0, "keys": [
        key(0, "out", **REST),
        key(3, "out", torso=(0.80, -0.10, 0.10), head=(0.0, 0.70), roll=0.10, hips=(0.0, 0.05), hand_w=0.8,
            hand=(0.26, -0.30, 0.46), pole=(1.0, 0.0, -0.2), aim=(0.0, 0.6, 0.8)),
        key(9, "smooth", torso=(0.62, 0.06, -0.14), head=(0.10, 0.45), roll=-0.14),
        key(15, "smooth", torso=(0.20, -0.04, 0.08), head=(-0.20, -0.20), roll=0.06, hand_w=0.4),
        key(24, "smooth", **REST),
    ]}
    block = {"contact": 3, "hold": 8, "keys": [
        key(0, "out", **REST),
        key(3, "out", hand_w=1.0, hand=(0.36, 0.34, 0.20), pole=(0.9, -0.5, -0.1), aim=(0.15, 0.96, 0.22),
            torso=(0.06, 0.08, -0.18), head=(0.70, 0.12), roll=-0.07),
        key(12, "smooth", hand=(0.36, 0.34, 0.20)),
        key(18, "smooth", **REST),
    ]}
    blocked = {"contact": 0, "hold": 0, "keys": [
        key(0, "out", **REST | {"hand_w": (1.0,), "hand": (0.70, 0.14, 0.20), "pole": (0.35, -0.55, -0.75),
                                "aim": (0.80, 0.45, 0.35), "torso": (0.10, 0.36, 0.28), "head": (0.70, 0.08),
                                "roll": (0.14,)}),
        key(3, "out", hand=(0.46, 0.40, -0.12), pole=(1.0, 0.0, -0.4), aim=(0.10, 0.60, -0.80),
            torso=(-0.18, -0.26, -0.20), head=(0.45, -0.20), roll=-0.12),
        key(8, "smooth", hand=(0.40, 0.30, -0.08), torso=(-0.10, -0.16, -0.12), roll=-0.06),
        key(16, "smooth", **REST),
    ]}
    hit_light = {"contact": 0, "hold": 0, "keys": [
        key(0, "out", **REST),
        key(2, "out", torso=(-0.18, -0.30, -0.52), head=(-0.75, -0.40), roll=-0.12, hips=(-0.06, 0.02),
            hand_w=0.7, hand=(0.24, 0.20, 0.06), pole=(0.9, -0.3, -0.4), aim=(0.0, 0.9, -0.3)),
        key(6, "smooth", torso=(0.14, -0.14, -0.28), head=(-0.30, 0.18), roll=0.07, hand_w=0.3),
        key(10, "smooth", torso=(0.06, 0.0, 0.06), head=(0.0, 0.04), roll=-0.03, hand_w=0.0),
        key(14, "smooth", **REST),
    ]}
    hit_heavy = {"contact": 0, "hold": 0, "keys": [
        key(0, "out", **REST),
        key(3, "out", torso=(-0.36, -0.55, -0.88), head=(-0.95, -0.55), roll=-0.22, hips=(-0.13, 0.05),
            hand_w=1.0, hand=(0.10, 0.34, -0.14), pole=(0.8, -0.2, -0.6), aim=(-0.2, 0.9, -0.4)),
        key(8, "smooth", torso=(0.32, -0.14, -0.42), head=(-0.20, 0.45), roll=0.12, hand=(0.30, 0.02, 0.18)),
        key(13, "smooth", torso=(0.14, 0.04, 0.10), head=(0.10, 0.12), roll=-0.06, hand_w=0.4),
        key(18, "smooth", **REST),
    ]}
    aiming = {"hand_w": (1.0,), "hand": (0.46, 0.12, 0.38), "pole": (0.75, -0.65, -0.15), "aim": (0.0, 0.0, 1.0),
              "torso": (0.02, 0.18, 0.06), "head": (0.35, 0.0)}
    gun_draw = {"contact": 4, "hold": 4, "keys": [
        key(0, "out", **REST),
        key(1, "smooth", hand_w=0.8, hand=(0.26, -0.24, 0.02), pole=(0.8, -0.2, -0.7), aim=(0.1, -0.7, 0.7),
            torso=(0.03, -0.08, 0.08), head=(0.15, 0.10)),
        key(2, "smooth", hand_w=1.0, hand=(0.34, -0.04, 0.18), aim=(0.1, -0.2, 0.97), torso=(0.02, 0.06, 0.08),
            head=(0.30, 0.0)),
        key(4, "out", **aiming),
    ]}
    gun_fire = {"contact": 0, "hold": 0, "keys": [
        key(0, "out", **REST | aiming),
        key(1, "out", hand=(0.43, 0.17, 0.30), aim=(0.0, 0.30, 0.95), torso=(-0.03, 0.14, 0.04)),
        key(5, "smooth", **aiming),
    ]}
    gun_reload = {"contact": 30, "hold": 0, "keys": [
        key(0, "smooth", **REST | aiming),
        key(7, "smooth", hand=(0.08, -0.12, 0.34), pole=(0.9, -0.6, 0.0), aim=(-0.55, 0.65, 0.52),
            torso=(0.16, -0.06, 0.0), head=(0.05, 0.42)),
        key(12, "smooth", off_w=1.0, off=(-0.06, -0.34, 0.12)),
        key(19, "smooth", off=(0.02, -0.20, 0.32)),
        key(24, "smooth", off=(0.06, -0.15, 0.34), hand=(0.08, -0.09, 0.34)),
        key(28, "smooth", off=(0.04, -0.06, 0.36), hand=(0.08, -0.12, 0.34)),
        key(33, "smooth", off_w=0.0),
        key(42, "smooth", **aiming),
    ]}
    gun_holster = {"contact": 3, "hold": 0, "keys": [
        key(0, "smooth", **REST | aiming),
        key(2, "smooth", hand=(0.24, -0.26, 0.02), pole=(0.8, -0.2, -0.7), aim=(0.1, -0.8, 0.6),
            torso=(0.04, -0.08, 0.08), head=(0.0, 0.10)),
        key(4, "smooth", **REST),
    ]}

    return [
        ("punch", punch), ("punch_heavy", punch_heavy),
        ("bat", bat), ("bat_heavy", bat_heavy),
        ("chain", chain), ("chain_heavy", chain_heavy),
        ("axe", axe), ("axe_heavy", axe_heavy),
        ("hammer", hammer), ("hammer_heavy", hammer_heavy),
        ("sword", sword), ("sword_heavy", sword_heavy),
        ("kick", kick), ("grab", grab), ("grab_hold", grab_hold), ("grab_miss", grab_miss), ("throw", throw), ("slam", slam), ("slammed", slammed),
        ("block", block), ("blocked", blocked), ("hit_light", hit_light), ("hit_heavy", hit_heavy),
        ("gun_draw", gun_draw), ("gun_fire", gun_fire), ("gun_reload", gun_reload), ("gun_holster", gun_holster),
    ]


EASING = {
    "smooth": ("BEZIER", "AUTO"),
    "linear": ("LINEAR", "AUTO"),
    "in": ("QUAD", "EASE_IN"),
    "out": ("SINE", "EASE_OUT"),
}


def curves(action, owner):
    layer = action.layers[0] if action.layers else None

    if layer is None:
        return list(action.fcurves)

    bag = layer.strips[0].channelbag(owner.animation_data.action_slot)

    return list(bag.fcurves)


def author(name, clip):
    ctrl = bpy.data.objects.new(f"ctrl_{name}", None)
    bpy.context.scene.collection.objects.link(ctrl)
    length = clip["keys"][-1][0]

    for channel, size in CHANNELS:
        ctrl[channel] = [float(v) for v in REST[channel]]

    eases = {}

    for frame, ease, channels in clip["keys"]:
        for channel, value in channels.items():
            values = value if isinstance(value, (tuple, list)) else (value,)
            ctrl[channel] = [float(v) for v in values]
            ctrl.keyframe_insert(f'["{channel}"]', frame=frame)
            eases[(f'["{channel}"]', frame)] = ease

    for curve in curves(ctrl.animation_data.action, ctrl):
        for point in curve.keyframe_points:
            ease = eases.get((curve.data_path, round(point.co.x)), "smooth")
            interpolation, easing = EASING[ease]
            point.interpolation = interpolation
            point.easing = easing
            point.handle_left_type = "AUTO_CLAMPED"
            point.handle_right_type = "AUTO_CLAMPED"

        curve.update()

    table = {curve.data_path + str(curve.array_index): curve for curve in curves(ctrl.animation_data.action, ctrl)}
    frames = []

    for frame in range(length + 1):
        row = []

        for channel, size in CHANNELS:
            for index in range(size):
                curve = table.get(f'["{channel}"]{index}')
                row.append(curve.evaluate(frame) if curve else REST[channel][index])

        frames.append(row)

    return frames


def emit(out):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.render.fps = FPS
    built = [(name, clip, author(name, clip)) for name, clip in clips()]
    width = sum(size for _, size in CHANNELS)
    lines = ["pub const rate: f32 = %d;" % FPS, ""]
    offset = 0

    for channel, size in CHANNELS:
        lines.append("pub const at_%s = %d;" % (channel, offset))
        offset += size

    lines += ["pub const width = %d;" % width, "", "pub const Id = enum(u8) { %s };" % ", ".join(n for n, _, _ in built), ""]
    lines += ["pub const Clip = struct { contact: u8, hold: u8, frames: []const [width]f32 };", ""]
    lines.append("pub const clips = [_]Clip{")

    for name, clip, frames in built:
        lines.append("    .{ .contact = %d, .hold = %d, .frames = &%s_frames }," % (clip["contact"], clip["hold"], name))

    lines.append("};")

    for name, _, frames in built:
        lines += ["", "const %s_frames = [_][width]f32{" % name]

        for row in frames:
            lines.append("    .{ %s }," % ", ".join("%g" % (round(v, 3) + 0.0) for v in row))

        lines.append("};")

    with open(out, "w") as handle:
        handle.write("\n".join(lines) + "\n")

    blend = os.environ.get("BRAWL_BLEND")

    if blend:
        bpy.ops.wm.save_as_mainfile(filepath=blend)

    print("clips", len(built), "frames", sum(len(f) for _, _, f in built))


emit(sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else OUT)
