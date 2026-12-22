import math

import numpy as np

import vmhandgeo as hg
import vmhandmodel as vm

RAKE = math.radians(16)
GRIP_TOP = np.array([0.0, 0.023, 0.0])
TRIGGER = np.array([0.0, 0.058, -0.017])


def grip_axes(rake=RAKE):
    s, c = math.sin(rake), math.cos(rake)

    return np.array([0, -s, -c]), np.array([0, c, -s])


def axis_angle(axis, angle):
    a = hg.unit(axis)
    k = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])

    return np.eye(3) + math.sin(angle) * k + (1 - math.cos(angle)) * k @ k


def grip_proxy(rake=RAKE, fat=0.0, guard=True):
    d, fwd = grip_axes(rake)
    rot = np.stack([np.array([1.0, 0, 0]), fwd, -d], axis=1)
    p = hg.Proxy()
    p.box(GRIP_TOP + d * 0.055, rot, (0.0155 + fat, 0.024 + fat, 0.058), 0.009)
    p.box((0, 0.06, 0.032), np.eye(3), (0.021, 0.22, 0.032), 0.004)

    if not guard:
        return p

    p.box((0, 0.068, -0.027), np.eye(3), (0.006, 0.032, 0.003), 0.002)
    p.box((0, 0.098, -0.012), np.eye(3), (0.006, 0.004, 0.016), 0.002)

    return p


def handle_proxy(r=0.0145):
    p = hg.Proxy()
    p.cyl((0, -0.055, 0), (0, 0.055, 0), r)

    return p


def mag_proxy():
    p = hg.Proxy()
    p.box((0, 0, 0), np.eye(3), (0.0135, 0.034, 0.065), 0.006)

    return p


GRASP = ("index", "middle", "ring", "pinky")


def rail_proxy(half, height, bevel):
    return hg.Proxy().box((0, 0, height / 2), np.eye(3), (half, .20, height / 2), bevel)


def pistol_proxy(fat=0.0):
    d, fwd = grip_axes()
    rot = np.stack([np.array([1.0, 0, 0]), fwd, -d], axis=1)
    p = hg.Proxy()
    p.box(GRIP_TOP + d * .055 + fwd * fat * .5, rot, (.0155 + fat, .024 + fat * .5, .050), .011)
    p.box((0, .06, .026), np.eye(3), (.0155, .22, .026), .004)

    return p


def wrap_grip(name, wrap, forearm, proxy, along=.068):
    d, fwd = grip_axes()
    rot = axis_angle(d, wrap) @ np.stack([d, fwd, np.cross(d, fwd)], axis=1) @ hg.ry(-.12)
    pose = hg.Pose(name, rot, GRIP_TOP + d * .050 + rot @ np.array([0, -along, .06]), forearm=forearm)
    stem = hg.Proxy()
    stem.shapes = proxy.shapes[:1]
    vm.seat(pose, stem, .003)

    for finger in GRASP[1:]:
        vm.close(pose, proxy, finger)

    return pose


def solve_grip():
    proxy = grip_proxy()
    pose = wrap_grip("grip_r", .06, (.30, -.70, -.65), proxy)
    vm.finger_to(pose, "index", TRIGGER)
    vm.thumb_to(pose, proxy, (-.030, .030, -.014), (-.028, .010, -.008), wrap=True)

    return pose, proxy


def solve_pistol():
    proxy = grip_proxy()
    pose = wrap_grip("pistol_r", .30, (.15, -.62, -.77), proxy, .066)
    vm.finger_to(pose, "index", TRIGGER)
    vm.thumb_to(pose, proxy, (-.030, .036, -.012), (-.028, .014, -.010), wrap=True)

    return pose, proxy


def solve_vgrip():
    proxy = grip_proxy(guard=False)
    pose = wrap_grip("vgrip_l", -.15, (.34, -.62, -.70), proxy)
    vm.close(pose, proxy, "index")
    vm.thumb_to(pose, proxy, (-.030, .022, -.020), (-.024, .002, -.014), wrap=True)

    return pose, proxy


def support_pose(name, proxy, half, forearm):
    rot = hg.frame([-.80, .59, .03], [.56, -.04, -.83])
    pose = hg.Pose(name, rot, (half, 0, 0), forearm=forearm)
    centre = np.array([half - .006, 0, .008])
    pose.wrist = centre - rot @ np.array([-.004, .050, 0]) + rot @ np.array([0, 0, .06])
    vm.seat(pose, proxy)

    for finger in GRASP:
        vm.close(pose, proxy, finger)

    vm.thumb_to(pose, proxy, (half + .009, .088, .030), (half + .010, .066, .026))

    return pose, proxy


def solve_guard():
    return support_pose("guard_l", rail_proxy(.024, .056, .009), .024, (.34, -.62, -.70))


def solve_slim_guard():
    return support_pose("guard_liner", rail_proxy(.016, .050, .007), .016, (.34, -.62, -.70))


def solve_cup():
    rot = hg.frame([-.20, .90, -.36], [.97, .20, .06])
    proxy = pistol_proxy(.020)
    pose = hg.Pose("cup_l", rot, np.array([.09, .055, -.030]) - rot @ np.array([0, .094, 0]), forearm=(.43, -.55, -.71))
    vm.seat(pose, proxy)

    for name in GRASP:
        vm.close(pose, proxy, name)

    vm.thumb_to(pose, proxy, (.024, .092, .004), (.027, .068, .002), GRASP)

    return pose, proxy


FIST_TURN = 2.2


def solve_fist():
    turn = hg.ry(FIST_TURN)
    rot = turn @ hg.frame(np.array([-0.55, 0.15, -0.82]), np.array([0.8, -0.1, 0.55]))
    pose = hg.Pose("fist_r", rot, turn @ np.array((0.04, -0.004, 0.05)), forearm=tuple(turn @ np.array((0.35, -0.8, -0.5))))
    proxy = handle_proxy()
    pose.wrist = -rot @ np.array([0, .086, -.031])

    for name in GRASP:
        vm.close(pose, proxy, name)

    vm.thumb_to(pose, proxy, rot @ np.array([-.020, .004, -.040]), None, GRASP)

    return pose, proxy


def solve_mag():
    rot = np.stack([np.array([0, 0.0, -1.0]), np.array([0, 1.0, 0]), np.array([1.0, 0, 0])], axis=1) @ hg.rz(.1)
    pose = hg.Pose("mag_l", rot, (.033, -.07, -.012), forearm=(.3, -.7, -.65))
    proxy = mag_proxy()
    vm.seat(pose, proxy)

    for name in GRASP:
        vm.close(pose, proxy, name)

    vm.thumb_to(pose, proxy, (-.022, -.008, .002), None)

    return pose, proxy


def rest_pose():
    return hg.Pose("rest", np.eye(3), (0, 0, 0), fingers={f: [0.2, 0.25, 0.15] for f in hg.FINGERS}, thumb=(0.7, 0.35, -0.8, 0.15, 0.1), forearm=(0, -1, 0))


def lowered(solve, name, forearm):
    def run():
        pose, proxy = solve()
        pose.name = name
        pose.forearm = forearm

        return pose, proxy

    return run


SOLVERS = {
    "grip_r": solve_grip,
    "guard_l": solve_guard,
    "guard_liner": solve_slim_guard,
    "cup_l": solve_cup,
    "fist_r": solve_fist,
    "mag_l": solve_mag,
    "grip_low_r": lowered(solve_grip, "grip_low_r", (0.25, -0.3, -0.92)),
    "pistol_r": solve_pistol,
    "vgrip_l": solve_vgrip,
}

LEFT = ("guard_l", "guard_liner", "cup_l", "mag_l", "vgrip_l")
