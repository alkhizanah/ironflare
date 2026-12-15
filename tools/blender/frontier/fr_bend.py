"""Generate the Frontier bend's sandstone and dry plants without photo inputs."""

import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fr_drylands
import fr_rockface as rock
from fr_glb import write_glb


class FracturedCliff(rock.Cliff):
    def relief(self, x, y):
        u = x / self.a
        return (
            0.68 + 0.28 * rock.smooth(-0.97, -0.51, u) - 0.34 * rock.smooth(0.25, 1.0, u)
            + 0.11 * rock.n3(x * 0.43, y * 0.36, 0.0, self.seed + 112)
            + 0.14 * rock.n3(x * 0.24, y * 0.23, 0.0, self.seed + 113)
        )

    def bedding_height(self, x, y, z):
        return (
            0.045 * x + 0.028 * y
            + 0.21 * rock.n3(x * 0.21, y * 0.26, z * 0.21, self.seed + 96)
        )

    def inset(self, x, y, z):
        seed = self.seed
        _, lo, hi, kind = self.bed(z)
        t = (z + self.offset - lo) / (hi - lo)
        hard = rock.fr_strata.KINDS[kind]["hard"]
        height = max(z, 0) / self.height

        # Shallow cross-bedding cuts the exposed face without setting every
        # bed back by the same amount. The soft seams weather out first.
        scour = rock.n3(x * 0.12, y * 0.18, z * 0.18, seed + 104)
        lamination = 0.062 * math.sin(21 * z + 1.1 * x + 2.2 * scour)
        profile = 0.44 * height + 0.32 * rock.smooth(-0.3, 0.26, scour)
        if not hard:
            profile += (0.13 + 0.24 * rock.smooth(-0.24, 0.48, scour)) * math.sin(math.pi * t)
        profile += (0.07 + 0.17 * scour) * (1 - rock.smooth(0.0, 0.24, t))

        # Faults lean through more than one bed and widen into the gullies
        # above the apron. Some peter out below the cliff rim.
        seams = 0.0
        for i, center in enumerate(self.joints):
            major = i == 1 or i == len(self.joints) - 2
            tilt = (rock.hashf(seed, i, 22) - 0.39) * 0.56
            fractured = x - center - z * tilt - 0.12 * math.sin(z * 1.66 + i)
            width = 0.12 + 0.14 * rock.hashf(seed, i, 25) + (0.21 if major else 0)
            depth = (0.52 if major else 0.09) + 0.31 * rock.hashf(seed, i, 26)
            start = -0.1 if major else rock.hashf(seed, i, 31) * 0.76 - 0.13
            end = 1.05 if major else start + 0.24 + 0.27 * rock.hashf(seed, i, 32)
            open_joint = rock.smooth(start, start + 0.11, height) * (1 - rock.smooth(end - 0.11, end, height))
            seams += depth * open_joint * max(1 - abs(fractured) / width, 0)
            seams += 0.08 * open_joint * rock.smooth(-0.05, 0.20, fractured)

        shoulders = 0.90 * rock.n3(x * 0.27, y * 0.45, z * 0.16, seed + 107)
        spall = rock.fbm3(x * 1.05, y * 1.05, z * 1.31, seed + 120, 3)
        chips = 0.25 * rock.smooth(0.02, 0.39, spall)
        flakes = 0.07 * rock.n3(x * 0.83, y * 0.89, z * 3.13, seed + 123)
        apron = -0.97 * (1 - rock.smooth(0.0, self.height * 0.32, z))
        return apron + profile + lamination + seams + shoulders + chips + flakes

    def build(self):
        vertices, faces = super().build()
        shaped = []
        for x, y, z in vertices:
            edge = max(z, 0) / self.height
            foot = rock.smooth(-0.83, 0.55, z)
            # The lower apron stays wide, while the crest leans and erodes
            # into a long irregular silhouette with a deeper return.
            shaped.append((
                x - self.a * 0.10 * edge ** 1.5,
                y * (1 - 0.27 * edge) + edge * (0.16 * x + 0.15),
                z + foot * (self.bedding_height(x, y, z) + max(z, 0) * (self.relief(x, y) - 1)),
            ))
        return shaped, faces


def cliff_shading_height(cliff):
    def height(p):
        # The body leans a little from its base to the top. Undo that lean
        # approximately to follow the physical beds with the shared atlas.
        z = p.z
        for _ in range(4):
            edge = max(z, 0) / cliff.height
            x = p.x + cliff.a * 0.10 * edge ** 1.5
            y = (p.y - edge * (0.16 * x + 0.15)) / (1 - 0.27 * edge)
            foot = rock.smooth(-0.83, 0.55, z)
            z = (p.z - foot * cliff.bedding_height(x, y, z)) / (1 + foot * (cliff.relief(x, y) - 1))
        return z
    return height


def stone_tint(position, height, offset, seed):
    x, y, z = position
    _, lo, hi, bed = rock.fr_strata.bed_at(height + offset)
    palette = {
        "massive": (0.65, 0.60, 0.56),
        "red": (0.59, 0.48, 0.42),
        "buff": (0.73, 0.66, 0.60),
        "pale": (0.84, 0.80, 0.75),
        "soft": (0.53, 0.46, 0.42),
    }
    fraction = (height + offset - lo) / (hi - lo)
    weather = rock.n3(x * 0.27, y * 0.31, z * 0.57, seed + 35)
    varnish = rock.smooth(-0.16, 0.58, rock.n3(x * 0.32, y * 0.45, z * 0.21, seed + 49))
    return tuple(c * (1 + 0.13 * weather + 0.064 * fraction - 0.29 * varnish) for c in palette[bed])


def sandstone(output):
    shelves = (
        ("bend_cliff", 517, 19.0, 9.2, 5.5, 1.7, (2999, 859, 220)),
        ("bend_shelf", 563, 6.9, 3.45, 3.4, 4.3, (1249, 390, 95)),
    )
    for name, seed, width, height, depth, offset, budgets in shelves:
        cliff = FracturedCliff(seed, width, height, depth, [], offset, (1.35, 3.35), power=3.1, spacing=0.18)
        points, faces = cliff.build()
        block = rock.to_object(name, points, faces)
        bed_height = cliff_shading_height(cliff)
        rock.emit(name, block, budgets, 2.4, seed, offset, 1, str(output), None, None, False,
                  crease_degrees=52, tile_size=2.45,
                  stone_tint=lambda p: stone_tint(p, bed_height(p), offset, seed))

    points, faces = rock.rounded(857, (0.82, 0.56, 0.51), 0.26, 3.1, 0.34, 3, 6)
    block = rock.to_object("bend_block", points, faces)
    rock.emit("bend_block", block, (400, 130, 42), 0.6, 857, 3.5, 4.2, str(output), None, None, False,
              crease_degrees=38, tile_size=1.30, stone_tint=lambda p: stone_tint(p, p.z, 5.7, 857))


def cactus_skin():
    from PIL import Image, ImageDraw
    from io import BytesIO

    size = 128
    rng = np.random.default_rng(921)
    fine = rng.normal(0, 2.8, (size, size))
    mottled = rock.fr_strata.fbm((size, size), (8, 10), 912, 4)
    pixels = np.clip(232 + fine + mottled * 13, 0, 255)
    image = Image.fromarray(np.uint8(pixels[..., None] * (1.00, 0.995, 0.975)), "RGB")
    draw = ImageDraw.Draw(image)
    for row in range(7):
        for column in range(6):
            x = 8 + column * 20 + (row % 2) * 9 + rng.uniform(-3.3, 3.3)
            y = 8 + row * 17 + rng.uniform(-3.9, 3.9)
            radius = rng.uniform(0.6, 1.45)
            draw.ellipse((x - radius - 0.6, y - radius - 0.5, x + radius + 0.5, y + radius + 0.7), fill=(158, 150, 134))
            draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=(249, 228, 187))
    buffer = BytesIO()
    image.save(buffer, format="PNG", optimize=True)
    return buffer.getvalue()


def prickly_pear(output):
    # The offset pad joints, elliptical sections and subtle areoles are
    # generated together. The two lower LODs keep the silhouette.
    pads = (
        (-0.12, 0.00, 0.22, -0.42, 0.16, 0.28),
        (0.11, 0.03, 0.23, 0.29, 0.19, 0.30),
        (0.31, -0.05, 0.36, 0.61, 0.14, 0.24),
        (-0.30, -0.08, 0.39, -0.64, 0.15, 0.24),
        (0.10, 0.04, 0.53, -0.22, 0.15, 0.27),
        (-0.09, 0.06, 0.59, 0.11, 0.12, 0.20),
        (0.31, 0.05, 0.65, 0.74, 0.095, 0.15),
    )
    skin = cactus_skin()
    for level, (steps, rows) in enumerate(((12, 5), (8, 4), (6, 3))):
        positions, normals, colors, triangles, uvs = [], [], [], [], []
        for i, (x, y, z, lean, width, tall) in enumerate(pads):
            base = len(positions)
            angle = (i % 3 - 1) * 0.49 + i * 0.11
            turn = np.array(((math.cos(angle), -math.sin(angle), 0),
                             (math.sin(angle), math.cos(angle), 0), (0, 0, 1)))
            tilt = np.array(((math.cos(lean), 0, math.sin(lean)), (0, 1, 0),
                             (-math.sin(lean), 0, math.cos(lean))))
            matrix = turn @ tilt
            pigment = np.array((0.345, 0.369, 0.248)) * (1 + (i % 4 - 1.5) * 0.075)
            for row in range(rows + 1):
                phi = math.pi * (0.03 + 0.94 * row / rows)
                for step in range(steps):
                    theta = step * math.tau / steps
                    direction = np.array((math.cos(theta) * math.sin(phi),
                                          math.sin(theta) * math.sin(phi), math.cos(phi)))
                    wobble = 1 + 0.07 * math.sin(theta * 3 + i * 1.3) + 0.035 * math.cos(phi * 3 - theta * 2 + i)
                    taper = 1 - 0.12 * math.cos(phi)
                    p = matrix @ (direction * (width * taper * wobble, 0.023, tall)) + (x, y, z)
                    n = matrix @ (direction / (width * taper, 0.023, tall))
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
                    positions.extend((spot - tangent, spot + tangent, spot + normal * (0.011 + 0.005 * ((i + step) % 2)) + tangent))
                    normals.extend((normal,) * 3)
                    uvs.extend((uvs[index],) * 3)
                    colors.extend((np.array((0.53, 0.46, 0.29)),) * 3)
                    triangles.append(q)
                    triangles.extend((q + 1, q + 2))

        stem = "bend_cactus" if level == 0 else f"bend_cactus.lod{level}"
        write_glb(output / f"{stem}.glb", positions, normals, colors, uvs, triangles, skin if level == 0 else None, "image/png")
        print(f"BUILT {stem} {len(triangles) // 3}")
    (output / "bend_cactus.lods").write_text("foliage 0.050 0.12 chain\n")


def main():
    args = sys.argv[sys.argv.index("--") + 1:]
    output = Path(args[0])
    textures = Path(args[1]) if len(args) > 1 else (
        output.parent.parent / "textures" if output.parent.name == "props" else output / "textures"
    )
    output.mkdir(parents=True, exist_ok=True)
    sandstone(output)
    fr_drylands.brush(output, textures)
    fr_drylands.grass(output)
    for name in ("bend_brush", "bend_grass"):
        (output / f"{name}.lods").write_text("foliage 0.075 0.19 chain\n")
    prickly_pear(output)


if __name__ == "__main__":
    main()
