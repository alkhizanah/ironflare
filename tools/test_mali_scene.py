"""Offline unit tests for the A21s shader report. No phone or compiler required."""

import unittest

import mali_scene as ms


def scene(*shaders, soft=False):
    library = ms.LIBRARY + b"vec3 x) { return x; }\0"
    if soft:
        library += b"#define TERRAIN_DRY\n#define SOFT_STATIC\n\0"
    return library + b"".join(ms.VERSION + body + ms.MARKER + b"\0" for body in shaders)


class ScreenBudgetTests(unittest.TestCase):
    def test_bottleneck_and_clock(self):
        perf = {"shortest_path_cycles": {"cycle_count": [1, 3, 0, 1]},
                "longest_path_cycles": {"cycle_count": [9, 1, 0, 12]}}
        short, long = ms.a21s_screen(perf, 1000)
        self.assertAlmostEqual(short, 3.456)
        self.assertAlmostEqual(long, 13.824)
        self.assertAlmostEqual(ms.a21s_screen(perf, 500)[1], 2 * long)

    def test_unavailable_is_not_zero(self):
        for cycles in ([], [0, None], [1, -1], [float("nan")], [float("inf")]):
            perf = {"longest_path_cycles": {"cycle_count": cycles}}
            self.assertEqual(ms.a21s_screen(perf, 1000), (None, None))


class RaceProgramTests(unittest.TestCase):
    def test_race_probe_preserves_cutouts_and_glass(self):
        test = (b"void main() {\n    vec4 texel = texture(texture0, uv);\n"
                b"    if (texel.a < 0.45 || !covered()) discard;\n")
        leaf = test + b"    vec3 n = normalize(worldNormal);\n    shade();\n}"
        car = test + b"#ifdef MATTE_CARS\n    shade();\n#endif\n}"
        variants = dict(ms.race_albedo([("leaf-diffuse-flat-hard-cut", leaf),
                                         ("car-race-paint-cut", car),
                                         ("road-baked-forest-race", leaf)]))
        self.assertEqual(len(variants), 2)
        for output in variants.values():
            self.assertTrue(output.startswith(test))
            self.assertNotIn(b"shade()", output)
            self.assertIn(b"colDiffuse.rgb * texel.rgb", output)
        self.assertIn(b"uv.x < -1023.0 ? 0.99 : colDiffuse.a * tint.a",
                      variants["car-race-paint-cut"])

    def test_race_probe_rejects_late_discard(self):
        car = (b"void main() { vec4 texel = texture(texture0, uv);\n"
               b"#ifdef MATTE_CARS\n    discard;\n#endif\n}")
        with self.assertRaisesRegex(ValueError, "coverage"):
            ms.race_albedo([("car-cut", car)])

    def test_car_normal_space_and_alpha(self):
        paint = b"#define RACE_CAR_PAINT\nuniform vec4 carTune;\ndiscard;\n"
        obj = b"#define CAR_OBJECT_NORMAL\n" + paint
        binary = scene(paint, obj, b"#define OPAQUE_CAR\n" + obj)
        programs = dict(ms.fragments(binary, "clear"))
        self.assertEqual(set(programs), {"car-race-paint-cut", "car-race-object-cut",
                                         "car-race-object-open"})

    def test_surface_filters_and_fog(self):
        solid = (b"#define LIT_SOLID\n#if defined(ROADSIDE)\n#endif\n"
                 b"#ifdef FLAT_STRUCTURE\nflat in mediump vec4 streetLight;\n#endif\n")
        road = b"#define LIT_SOLID\n#define RACE_SURFACE\n#define ROAD_LIGHTMAP\n"
        binary = scene(solid, road, soft=True)
        name = "solid-forest-race-roadside"
        fog = dict(ms.fragments(binary, "hazy"))
        self.assertIn("road-baked-forest-race", fog)
        self.assertNotIn(b"#define NO_AIR_FOG", fog[name])
        self.assertIn(b"#define HARD_STATIC", fog[name])
        self.assertEqual(fog[name + "-soft"], fog[name].replace(b"HARD_STATIC", b"SOFT_STATIC"))
        self.assertIn("solid-suburb-street-soft", dict(ms.fragments(binary, "clear")))
        self.assertNotIn(name + "-soft", dict(ms.fragments(scene(solid), "hazy")))
        self.assertNotIn(name + "-interior", fog)
        interior = binary.replace(ms.LIBRARY, ms.LIBRARY + b"\n#ifdef STATIC_INTERIOR\n#endif\n")
        pairs = dict(ms.fragments(interior, "hazy"))
        for key in (name, name + "-soft"):
            self.assertEqual(pairs[key + "-interior"].replace(b"#define STATIC_INTERIOR\n", b""),
                             pairs[key])
        self.assertNotIn("road-baked-forest-race-interior", pairs)
        wet = dict(ms.fragments(binary, "weather"))
        self.assertNotIn(name, wet)
        self.assertNotIn("road-baked-forest-race", wet)


if __name__ == "__main__":
    unittest.main()
