from sdf import arc, arc_end, bez, box, chevron, circle, line, mirrored, poly, rotated, rounded, scaled, seg, shifted, sub, ucap, union
NAMES = ['fire', 'aim', 'jump', 'brake', 'boost', 'reload', 'swap', 'grenade', 'enter', 'exit', 'pickup', 'missile', 'pause', 'board', 'sprint', 'gas', 'pedal', 'horn', 'camera', 'flip', 'seat', 'hit_left', 'hit_right', 'kick', 'grab', 'block', 'target', 'knife', 'handbrake']

NAMES += ["rocket_up", "rocket_down", "parry"]


def L_rocket_up():
    hull = (
        bez((17.28, 6.72), (17.97, 9.04), (17.10, 10.95), (15.66, 12.40))
        + bez((14.84, 13.22), (15.19, 14.49), (14.79, 15.59), (13.63, 16.75))
        + [(12.93, 14.78), (9.22, 11.07)]
        + bez((7.25, 10.37), (8.41, 9.21), (9.51, 8.81), (10.78, 9.16))
        + bez((11.60, 8.34), (13.05, 6.90), (14.96, 6.03), (17.28, 6.72))
    )
    with rotated(-45):
        return dict(m=line(*hull), fs=circle(14.09, 9.91, 1.0),
                    s=union(seg((7.31, 14.14), (6.03, 15.42)), seg((9.86, 16.69), (8.58, 17.97))))


def L_skid():
    torso = line((8.8, 10.4), (11.2, 14.8), (15.4, 13.8), (19.8, 15.7))
    arm = line((8.8, 10.4), (12.8, 11.5), (16.0, 10.4))
    trail = union(seg((2.6, 10.6), (6.1, 10.6)), seg((3.6, 13.1), (6.1, 13.1)))
    return dict(dot=circle(8.2, 7.1, 1.65), m=union(torso, arm), s=union(trail, seg((5.3, 18.0), (21.1, 18.0))))


def L_parry():
    with rotated(-24):
        guard = box(5.0, 2.8, 9.0, 21.2, 2.0)
    marks = union(seg((12.6, 10.6), (13.9, 9.2)), seg((14.6, 14.0), (16.4, 12.0)), seg((17.4, 16.0), (19.4, 13.8)))
    return dict(f=guard, m=circle(18.6, 5.4, 2.7), s=marks)


def ogive(x0, x1, base, tip, bulge=0.0):
    cx = (x0 + x1) / 2
    left = bez((x0, base), (x0 - bulge, tip + (base - tip) * 0.45), (cx, tip))
    right = bez((cx, tip), (x1 + bulge, tip + (base - tip) * 0.45), (x1, base))
    return left + right[1:]

def L_fire():
    with rotated(45):
        tip = ogive(8.6, 15.4, 10.4, 2.6)
        return dict(f=poly(tip), m=line((8.6, 10.4), (8.6, 17.4), (15.4, 17.4), (15.4, 10.4)), s=seg((7.4, 20.6), (16.6, 20.6)))

def blade_pts():
    return [(10.4, 14.0), (10.4, 5.4)] + bez((10.4, 5.4), (10.6, 3.8), (12.0, 2.4))[1:] + bez((12.0, 2.4), (15.6, 6.0), (14.6, 14.0))[1:]

def L_knife():
    with rotated(45):
        return dict(f=poly(blade_pts()), m=seg((8.0, 14.4), (17.0, 14.4)), os=box(10.2, 16.2, 14.8, 21.6, 1.8))

def ticks(r0, r1):
    return union(seg((12, 12 - r1), (12, 12 - r0)), seg((12, 12 + r0), (12, 12 + r1)), seg((12 - r1, 12), (12 - r0, 12)), seg((12 + r0, 12), (12 + r1, 12)))

def L_aim():
    return dict(o=circle(12, 12, 7.0), s=ticks(4.6, 10.0), dot=circle(12, 12, 1.4))

def L_jump():
    return dict(m=union(seg((12, 16.6), (12, 4.2)), line((6.4, 9.8), (12, 4.2), (17.6, 9.8))), s=seg((5.0, 20.6), (19.0, 20.6)))

def bang():
    return union(box(10.9, 7.4, 13.1, 13.0, 1.1), circle(12, 16.0, 1.35))

def side_arcs(r):
    return union(arc(12, 12, r, 140, 220), arc(12, 12, r, -40, 40))

def L_brake():
    return dict(o=circle(12, 12, 6.4), s=side_arcs(9.6), dot=bang())

def bolt():
    return [(13.4, 2.4), (5.0, 13.8), (11.4, 13.8), (10.4, 21.6), (19.0, 10.2), (12.6, 10.2)]

def L_boost():
    return dict(f=poly(bolt()))

def mini_round(cx=12, cy=12, w=3.4, h=9.2):
    top = cy - h / 2
    split = top + h * 0.42
    x0, x1 = (cx - w / 2, cx + w / 2)
    return union(poly(ogive(x0, x1, split + 0.2, top)), box(x0, split, x1, cy + h / 2 - 1.2, 0.5), box(x0 - 0.5, cy + h / 2 - 0.9, x1 + 0.5, cy + h / 2, 0.4))

def L_reload():
    end, d = arc_end(12, 12, 8.4, -20, 280)
    return dict(m=union(arc(12, 12, 8.4, -20, 280), line(*chevron((end[0] + d[0] * 0.6, end[1] + d[1] * 0.6), d, 3.8))), dot=mini_round(12, 12.2, 3.4, 9.0))

def arrow_right(y, x0, x1, half=4.0):
    return union(seg((x0, y), (x1, y)), line((x1 - half, y - half), (x1, y), (x1 - half, y + half)))

def arrow_left(y, x0, x1, half=4.0):
    return union(seg((x0, y), (x1, y)), line((x1 + half, y - half), (x1, y), (x1 + half, y + half)))

def L_swap():
    return dict(m=arrow_right(7.8, 4.0, 19.8), s=arrow_left(16.2, 20.0, 4.2))

def L_grenade():
    body = box(6.2, 9.6, 17.8, 22.0, 5.6)
    grooves = union(seg((9.8, 14.0), (14.2, 14.0)), seg((9.8, 17.6), (14.2, 17.6)))
    cap_ = box(9.4, 5.8, 14.6, 9.6, 0.6)
    lever = line(*bez((14.6, 6.6), (18.4, 6.4), (19.2, 12.2)))
    pin = circle(6.0, 4.8, 2.2)
    return dict(f=body, s=grooves, o=cap_, m=lever, os=pin)

def door_frame(right):
    if right:
        pts = rounded([(13.6, 3.4), (20.4, 3.4), (20.4, 20.6), (13.6, 20.6)], 2.6, closed=False)
    else:
        pts = rounded([(10.4, 3.4), (3.6, 3.4), (3.6, 20.6), (10.4, 20.6)], 2.6, closed=False)
    return line(*pts)

def L_enter():
    return dict(s=door_frame(True), m=arrow_right(12, 3.4, 14.4, 4.2))

def L_exit():
    return dict(s=door_frame(False), m=arrow_right(12, 9.6, 20.6, 4.2))

def tray():
    return poly(rounded([(3.4, 14.2), (8.2, 14.2), (9.8, 17.0), (14.2, 17.0), (15.8, 14.2), (20.6, 14.2), (20.6, 20.8), (3.4, 20.8)], [1.6, 0.8, 0.8, 0.8, 0.8, 1.6, 2.2, 2.2]))

def L_pickup():
    return dict(m=union(seg((12, 2.8), (12, 13.0)), line((7.8, 8.8), (12, 13.0), (16.2, 8.8))), fs=tray())

def L_missile():
    with rotated(45):
        body = poly(ogive(9.6, 14.4, 9.0, 2.4) + [(14.4, 16.6), (9.6, 16.6)])
        fins = union(line((9.6, 12.0), (6.6, 15.4), (6.6, 18.6), (9.6, 16.6)), line((14.4, 12.0), (17.4, 15.4), (17.4, 18.6), (14.4, 16.6)))
        return dict(f=body, m=fins, s=seg((12, 19.4), (12, 21.6)))

def L_pause():
    bars = union(box(6.0, 4.0, 10.0, 20.0, 1.4), box(14.0, 4.0, 18.0, 20.0, 1.4))
    return dict(dot=bars)

def star(cx, cy, r, inner=0.48):
    import math
    pts = []
    for i in range(10):
        a = math.radians(-90 + i * 36)
        rr = r if i % 2 == 0 else r * inner
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    return pts

def L_board():
    left = poly([(3.0, 20.6), (3.0, 14.0), (9.0, 14.0), (9.0, 20.6)])
    mid = poly([(9.0, 20.6), (9.0, 9.4), (15.0, 9.4), (15.0, 20.6)])
    right = poly([(15.0, 20.6), (15.0, 16.0), (21.0, 16.0), (21.0, 20.6)])
    return dict(o=union(left, right), f=mid, dot=poly(rounded(star(12, 4.4, 2.9), 0.25)))

def chev(y, half=6.6, rise=6.6):
    return [(12 - half, y + rise), (12, y), (12 + half, y + rise)]

def L_sprint():
    return dict(m=line(*chev(4.8)), s=line(*chev(12.0)))

def gas_plate(grow=0.0):
    return poly(rounded([(7.0 - grow, 2.4 - grow), (17.0 + grow, 2.4 - grow), (16.0 + grow, 21.6 + grow), (8.0 - grow, 21.6 + grow)], 2.6))

def L_gas():
    ribs = union(*[seg((10.0, y), (14.0, y)) for y in (7.6, 12.0, 16.4)])
    return dict(f=gas_plate(), s=ribs)

def L_pedal():
    return dict(f=box(2.4, 5.8, 21.6, 18.2, 3.2), s=union(seg((6.6, 10.0), (17.4, 10.0)), seg((6.6, 14.0), (17.4, 14.0))))

def L_handbrake():
    grip = poly(rounded([(13.4, 3.6), (18.6, 7.8), (16.8, 10.0), (11.6, 5.8)], 0.9))
    return dict(m=seg((7.6, 16.6), (14.6, 7.6)), o=circle(7.6, 16.6, 2.3), f=grip, s=seg((3.6, 21.0), (20.4, 21.0)))

def L_horn():
    tube = box(2.4, 10.2, 7.6, 13.8, 1.0)
    bell = poly(rounded([(7.6, 10.2), (14.6, 4.6), (14.6, 19.4), (7.6, 13.8)], 0.8))
    waves = union(arc(12.4, 12, 6.0, -42, 42), arc(12.4, 12, 9.6, -44, 44))
    return dict(o=tube, f=bell, s=waves)

def L_camera():
    return dict(o=box(2.4, 7.0, 21.6, 20.2, 3.0), m=line(*rounded([(8.0, 7.0), (9.6, 4.2), (14.4, 4.2), (16.0, 7.0)], 0.8, closed=False)), f=circle(12, 13.6, 3.6))

def car_side(cx=12, cy=12.6, s=1.0):

    def P(x, y):
        return (cx + x * s, cy + y * s)
    body = poly(rounded([P(-4.8, 1.6), P(-4.8, -0.4), P(-3.2, -1.2), P(-1.8, -3.4), P(2.0, -3.4), P(3.4, -1.2), P(4.8, -0.6), P(4.8, 1.6)], [0.6, 0.6, 0.4, 0.6, 0.6, 0.4, 0.6, 0.6]))
    wheels = union(circle(*P(-2.6, 1.8), 1.45 * s), circle(*P(2.6, 1.8), 1.45 * s))
    return union(sub(body, wheels, 0.55 * s), wheels)

def two_arrows(r, arm=3.4):
    parts = []
    for a0, a1 in ((200, 330), (20, 150)):
        end, d = arc_end(12, 12, r, a0, a1)
        parts.append(union(arc(12, 12, r, a0, a1), line(*chevron((end[0] + d[0] * 0.5, end[1] + d[1] * 0.5), d, arm))))
    return parts

def L_flip():
    a, b = two_arrows(8.6)
    return dict(m=a, s=b, dot=car_side(12, 12.4, 0.92))

def seat_body(g=0.0):
    return poly(rounded([(5.8 - g, 7.0 - g), (9.6 + g, 7.0 - g), (11.6 + g, 13.2 - g), (18.0 + g, 13.2 - g), (19.0 + g, 17.6 + g), (8.8 - g, 17.6 + g)], [1.6, 1.6, 1.4, 1.8, 1.6, 1.6]))

def L_seat():
    return dict(f=seat_body(), m=seg((6.4, 3.6), (9.2, 3.6)), s=union(seg((8.2, 21.0), (19.6, 21.0)), seg((11.0, 17.6), (11.0, 21.0)), seg((16.8, 17.6), (16.8, 21.0))))
PIVOT = (16.2, 18.2)
REACH = 11.6
TIP_ANGLE = 203
ARC_R = 12.6
ARC_FROM = 286
ARC_TO = 226

def bat_area(g=0.0):
    import math
    a = math.radians(TIP_ANGLE)
    tip = (PIVOT[0] + (REACH - 2.4) * math.cos(a), PIVOT[1] + (REACH - 2.4) * math.sin(a))
    grip = (PIVOT[0] + 2.0 * math.cos(a + math.pi), PIVOT[1] + 2.0 * math.sin(a + math.pi))
    knob = (PIVOT[0] + 3.4 * math.cos(a + math.pi), PIVOT[1] + 3.4 * math.sin(a + math.pi))
    return union(ucap(grip, tip, 0.95 + g, 2.4 + g), circle(knob[0], knob[1], 1.35 + g))

def grow(r, k):
    return {key: v * k for key, v in r.items()}

def L_hit():
    with scaled(1.12), shifted(-0.9, -1.2):
        return grow(hit_lines(), 1.12)

def hit_lines():
    end, d = arc_end(PIVOT[0], PIVOT[1], ARC_R, ARC_FROM, ARC_TO)
    trail = union(arc(PIVOT[0], PIVOT[1], ARC_R, ARC_TO, ARC_FROM), line(*chevron((end[0] + d[0] * 0.5, end[1] + d[1] * 0.5), d, 3.4)))
    return dict(f=bat_area(), s=trail)

def L_hit_left():
    return L_hit()

def L_hit_right():
    with mirrored():
        return L_hit()

def plain_boot(g=0.0):
    toe = bez((11.0, 9.0), (17.6, 9.4), (19.4, 14.4))
    return poly(rounded([(4.6, 2.6), (10.6, 2.6)] + toe + [(19.4, 19.6), (4.6, 19.6)], 1.2)) - g

def impact():
    return union(seg((17.6, 5.6), (19.2, 3.2)), seg((20.0, 8.6), (22.4, 7.4)))

def L_kick():
    with shifted(0.6, 1.2), scaled(0.84) as k:
        with rotated(-16):
            body = plain_boot() * k
            sole = seg((4.6, 15.8), (19.4, 15.8)) * k
        hit = impact() * k
    return dict(f=body, s=union(sole, hit))
FINGERS = [(7.4, 7.6), (10.8, 4.8), (14.2, 4.4), (17.6, 6.8)]

def hand(g=0.0, r=1.7):
    palm = box(5.7 - g, 9.0, 19.3 + g, 21.8 + g, 5.0)
    fingers = union(*[box(x - r - g, top - g, x + r + g, 14.0, r + g) for x, top in FINGERS])
    thumb = ucap((7.2, 17.2), (2.9, 12.0), 1.85 + g, 1.7 + g)
    return union(palm, fingers, thumb)

def finger_gaps(y1=12.6):
    return union(*[seg((x, max(FINGERS[i][1], FINGERS[i + 1][1]) + 1.6), (x, y1)) for i, x in enumerate((9.1, 12.5, 15.9))])

def L_grab():
    return dict(f=hand(), s=finger_gaps())

def shield(s=1.0, cy=12.0):

    def P(x, y):
        return (12 + x * s, cy + y * s)
    side = bez(P(7.6, 0.0), P(7.6, 5.6), P(0, 9.6))
    pts = [P(0, -9.4), P(7.6, -6.6)] + side + [(24 - x, y) for x, y in reversed(side[:-1])] + [P(-7.6, -6.6)]
    return poly(pts)

def L_block():
    return dict(f=shield(), s=line((8.4, 10.0), (12, 13.2), (15.6, 10.0)))

def corners(a=3.0, b=21.0, arm=4.6, r=2.4):
    parts = []
    for cx, cy, sx, sy in ((a, a, 1, 1), (b, a, -1, 1), (a, b, 1, -1), (b, b, -1, -1)):
        parts.append(line(*rounded([(cx, cy + sy * arm), (cx, cy), (cx + sx * arm, cy)], r, closed=False)))
    return union(*parts)

def L_target():
    return dict(m=corners(), fs=circle(12, 12, 3.8), dot=circle(12, 12, 1.1))
