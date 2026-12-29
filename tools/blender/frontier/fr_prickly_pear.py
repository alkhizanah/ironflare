"""Build the seven joined prickly-pear pads and the two distance meshes.

Run python3 fr_prickly_pear.py <staging frontier_bend directory>. As with the
other bend assets, run race_finish.py on the clean export for game colours.
"""
import math
import sys
from pathlib import Path

import numpy as np
import fr_strata
from fr_glb import write_glb


def cactus_skin():
    from PIL import Image, ImageDraw
    from io import BytesIO

    size = 128
    rng = np.random.default_rng(921)
    fine = rng.normal(0, 2.8, (size, size))
    mottled = fr_strata.fbm((size, size), (8, 10), 912, 4)
    pixels = np.clip(232 + fine + mottled * 13, 0, 255)
    image = Image.fromarray(np.uint8(pixels[..., None] * (1.00, 0.995, 0.975)), "RGB")
    draw = ImageDraw.Draw(image)
    for row in range(6):
        for column in range(5):
            if rng.random() < 0.25:
                continue
            x = 10 + column * 24 + (row % 2) * 10 + rng.uniform(-4, 4)
            y = 12 + row * 21 + rng.uniform(-3, 3)
            draw.ellipse((x - 1.7, y - 1.2, x + 1.4, y + 2.1), fill=(149, 125, 93))
            draw.ellipse((x - 0.9, y - 1.6, x + 0.6, y + 0.2), fill=(249, 226, 176))
            draw.line((x, y, x - 2, y - 3), fill=(255, 239, 210))
    buffer = BytesIO()
    image.save(buffer, format="PNG", optimize=True)
    return buffer.getvalue()


def prickly_pear(output):
    # Each basal point sits inside a parent pad. The skeleton and thickness
    # are identical at all distances, including the six-sided far model.
    # (socket, longitudinal axis as an endpoint, yaw, half width)
    pads = (
        ((-.025, .00, -.055), (-.161, -.032, .423), -.28, .142),
        (( .022, .00, -.055), ( .163,  .028, .502),  .47, .155),
        (( .118, .02,  .258), ( .451,  .131, .573),  .38, .132),
        ((-.105,-.02,  .225), (-.440, -.136, .530),  .33, .139),
        (( .142, .026, .408), ( .066,  .018, .787), -.43, .139),
        ((-.153,-.03,  .348), (-.193,  .054, .758),  .53, .109),
        (( .376, .11,  .497), ( .469, -.006, .763), -.84, .087),
    )
    skin = cactus_skin()
    for level, (steps, rows) in enumerate(((12, 5), (8, 4), (6, 3))):
        positions, normals, colors, triangles, uvs = [], [], [], [], []
        for i, (socket, tip, angle, width) in enumerate(pads):
            base = len(positions)
            axis = np.subtract(tip, socket)
            tall = np.linalg.norm(axis) * 0.5
            axis /= 2 * tall
            centre = (np.array(tip) + socket) * 0.5
            back = np.cross(axis, [math.cos(angle), math.sin(angle), 0])
            back /= np.linalg.norm(back)
            matrix = np.stack([np.cross(back, axis), back, axis], axis=1)
            pigment = np.array((0.345, 0.369, 0.248)) * (1 + (i % 4 - 1.5) * 0.075)
            for row in range(rows + 1):
                phi = math.pi * (0.03 + 0.94 * row / rows)
                for step in range(steps):
                    theta = step * math.tau / steps
                    direction = np.array((math.cos(theta) * math.sin(phi),
                                          math.sin(theta) * math.sin(phi), math.cos(phi)))
                    wobble = 1 + 0.07 * math.sin(theta * 3 + i * 1.3) + 0.035 * math.cos(phi * 3 - theta * 2 + i)
                    taper = 0.92 + 0.30 * math.cos(phi)
                    thick = (0.016 + 0.001 * (i % 3)) * (1.0 - 0.18 * direction[0] ** 2)
                    p = matrix @ (direction * (width * taper * wobble, thick, tall)) + centre
                    n = matrix @ (direction / (width * taper, thick, tall))
                    n /= np.linalg.norm(n)
                    positions.append(p)
                    normals.append(n)
                    uvs.append((0.5 + 0.46 * direction[0], 0.5 - 0.49 * direction[2]))
                    mottling = 1 + 0.10 * math.sin(step * 1.79 + row * 2.1 + i * 0.64)
                    rim = (1 - abs(math.sin(theta))) * 0.048
                    colors.append(pigment * mottling + (rim * 0.73, rim * 0.68, rim * 0.39))
            for row in range(rows):
                for step in range(steps):
                    a = base + row * steps + step
                    b = base + row * steps + (step + 1) % steps
                    triangles.extend((a, a + steps, b + steps, a, b + steps, b))
            for step in range(1, steps - 1):
                bottom = base + rows * steps
                triangles.extend((base, base + step, base + step + 1, bottom, bottom + step + 1, bottom + step))
            if level == 0:
                for row, step in ((1, 2), (2, 3), (3, 2), (4, 3), (1, 9), (2, 10), (3, 9), (4, 10)):
                    index = base + row * steps + step
                    anchor = positions[index]
                    normal = normals[index]
                    tangent = matrix @ np.array((0.004, 0.0, 0.001))
                    spot = anchor + normal * 0.002
                    q = len(positions)
                    positions.extend((spot - tangent, spot + tangent, spot + normal * (0.007 + 0.004 * ((i + step) % 2)) + tangent))
                    normals.extend((normal,) * 3)
                    uvs.extend((uvs[index],) * 3)
                    colors.extend((np.array((0.53, 0.46, 0.29)),) * 3)
                    triangles.append(q)
                    triangles.extend((q + 1, q + 2))

        stem = "bend_cactus" if level == 0 else f"bend_cactus.lod{level}"
        write_glb(output / f"{stem}.glb", positions, normals, colors, uvs, triangles, skin if level == 0 else None, "image/png")
        print(f"BUILT {stem} {len(triangles) // 3}")
    (output / "bend_cactus.lods").write_text("foliage 0.050 0.12 chain\n")


if __name__ == "__main__":
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    prickly_pear(out)
