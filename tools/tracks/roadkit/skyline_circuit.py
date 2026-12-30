from pathlib import Path

import numpy as np

from zoned_circuits import ZONES, course_points, make_course

CORNERS = [
    (-330, -235, 68), (330, -235, 120), (330, 240, 120), (132, 240, 127),
    (28, 136, 112), (-85, 136, 117), (-198, 224, 113), (-330, 185, 85),
    (-330, 39, 68), (111, 39, 66), (111, -97, 66), (-330, -97, 68),
]
HALF = 420
CELL = 15
WIDTH = 8.6
START = (-140, -235)


def route():
    points, _, spacing = course_points(CORNERS)
    first = np.linalg.norm(points - START, axis=1).argmin()
    points = np.roll(points, -first, axis=0)
    phase = (START[0] - points[0, 0]) / spacing
    points += abs(phase) * (np.roll(points, -int(np.sign(phase)), axis=0) - points)
    x, z = points.T
    zones = np.full(len(points), ZONES.index("town"), dtype=np.uint8)
    zones[z < -226] = ZONES.index("water")
    zones[(x > 329) & (abs(z) <= 90)] = ZONES.index("cut")
    return points, spacing, zones


def nearest(points):
    axis = np.arange(-HALF, HALF, CELL) + CELL / 2
    x, z = np.meshgrid(axis, axis)
    distance = np.full(x.shape, np.inf)
    field = np.zeros(x.shape, dtype="<u2")
    for i, (px, pz) in enumerate(points):
        d = (x - px) ** 2 + (z - pz) ** 2
        field[d < distance] = i
        np.minimum(distance, d, out=distance)
    return field


def validate(points, spacing, field):
    delta = np.roll(points, -1, axis=0) - points
    sides = np.roll(delta, 1, axis=0) + delta
    sides = sides[:, ::-1] * [1, -1] / np.linalg.norm(sides, axis=1)[:, None]
    assert np.allclose(points[0], START)
    assert np.max(abs(np.linalg.norm(delta, axis=1) - spacing)) < 0.001
    assert np.max(abs(points)) + 24 < HALF
    assert np.allclose(points[-28:, 1], START[1])
    assert np.allclose(points[(points[:, 0] > 290) & (abs(points[:, 1]) <= 95), 0], 330)
    radius = spacing / np.linalg.norm(sides - np.roll(sides, 1, axis=0), axis=1).max()
    assert radius > 65
    for i in range(45, len(points) // 2 + 1):
        assert np.linalg.norm(points - np.roll(points, i, axis=0), axis=1).min() > 80
    for lateral in np.linspace(-18, 18, 73):
        i, j = ((points + lateral * sides + HALF) / CELL).astype(int).T
        diff = abs(field[j, i] - np.arange(len(points)))
        assert np.minimum(diff, len(points) - diff).max() <= 8
    print(f"{len(points)} samples, {len(points) * spacing:.3f} m lap, minimum radius {radius:.2f} m")


if __name__ == "__main__":
    points, spacing, zones = route()
    field = nearest(points)
    validate(points, spacing, field)
    path = Path(__file__).resolve().parents[3] / "src/shared/maps/circuits/neon_course.bin"
    path.write_bytes(make_course(points, spacing, WIDTH, zones) + field.tobytes())
