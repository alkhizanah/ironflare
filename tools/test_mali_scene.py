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

    def test_wheel_shader_pair(self):
        paint = b"#define RACE_CAR_PAINT\nuniform vec4 carTune;\ndiscard;\n"
        binary = scene(paint, b"#define WHEEL_BATCH\n" + paint)
        fs = dict(ms.fragments(binary, "clear"))
        self.assertEqual(ms.vertex_stage("wheel-race-paint-cut", fs["wheel-race-paint-cut"], {}), "wheel")
        self.assertEqual(ms.vertex_stage("car-race-paint-cut", fs["car-race-paint-cut"], {}), "rigid")

    def test_combat_weather(self):
        solid = (b"#define LIT_SOLID\n#if defined(COMBAT_NO_PAINT)\n#endif\n"
                 b"#ifdef FLAT_STRUCTURE\nflat in mediump vec4 streetLight;\n#endif\n")
        ground = b"uniform sampler2D groundCode;\n#ifdef RUNTIME_GROUND\n#endif\n"
        view = b"#define VIEWMODEL_GUN\n#define PACKED_VIEW\n"
        leaf = b"#define LIT_LEAF\n"
        old = dict(ms.fragments(scene(ground, solid, view, leaf), "night"))
        self.assertNotIn("view-packed-open", old)
        self.assertNotIn(b"#define NO_RAIN", old["leaf-diffuse-flat-hard-open"])
        self.assertIn(b"#define NO_RAIN", old["ground-alpine"])
        binary = scene(b"#define GROUND_RECEIVER\n" + ground, solid, view, leaf)
        for mode in ("night", "rain"):
            programs = dict(ms.fragments(binary, mode))
            self.assertIn(b"#define RUNTIME_GROUND", programs["ground-desert"])
            self.assertNotIn("solid-desert-race", programs)
            for name in ("solid-desert-structure", "ground-alpine", "view-packed-open"):
                self.assertIn(b"#define NO_AIR_FOG", programs[name])
                self.assertNotIn(b"#define NO_WINDOW_LIGHT", programs[name])
                self.assertEqual(b"#define NO_RAIN" in programs[name], mode == "night")

    def test_rain_film_uses_only_the_spare_classifier_sampler(self):
        ground = (b"#define GROUND_RECEIVER\n#ifndef RAIN_FILM\nuniform sampler2D groundCode;\n#endif\n"
                  b"#ifdef RUNTIME_GROUND\n#endif\n")
        for mode in ("clear", "night", "rain"):
            receiver = dict(ms.fragments(scene(ground), mode))["ground-desert"]
            self.assertEqual(b"#define RAIN_FILM" in receiver, mode == "rain")
            if mode == "rain":
                self.assertIn(b"#define RUNTIME_GROUND", receiver)

    def test_live_samplers_cannot_alias_the_sky_volume(self):
        sky = "skyVol: offset -1, type 8b5f\n"
        film = "groundCode: offset -1, type 8b5e\n"
        light = "groundLit: offset -1, type 8b5e\n"
        ms.check_sampler_units(sky + light)
        ms.check_sampler_units(film + light)
        with self.assertRaisesRegex(ValueError, "texture unit 10"):
            ms.check_sampler_units(sky + film)

    def test_shared_film_on_fixed_surfaces(self):
        solid = (b"#define LIT_SOLID\n#if defined(COMBAT_NO_PAINT)\n#endif\n"
                 b"#if defined(ROADSIDE)\n#endif\n#ifdef FLAT_STRUCTURE\n#endif\n")
        frontier = b"#define GROUND_RECEIVER\n#ifdef FRONTIER_BAKED_DETAIL\n#endif\n"
        road = b"#define RACE_SURFACE\n#define LIT_SOLID\n"
        previous = scene(solid, frontier, road) + b"#ifdef RAIN_FILM\n\0"
        roadside = "solid-forest-race-roadside"
        self.assertNotIn(b"#define RAIN_FILM", dict(ms.fragments(previous, "weather"))[roadside])
        binary = previous + b"#define RAIN_FILM 1\n\0"
        for mode in ("clear", "night", "hazy", "rain", "weather"):
            programs = dict(ms.fragments(binary, mode))
            for name in ("solid-desert", "solid-desert-structure", "road-forest-race",
                         "ground-desert-race-base", "ground-desert-race-detail"):
                if name in programs:
                    self.assertEqual(b"#define RAIN_FILM" in programs[name], mode in ("rain", "weather"))
            if mode == "rain":
                self.assertIn("solid-desert-structure", programs)
            if mode == "weather":
                self.assertIn("ground-desert-race-detail", programs)
                self.assertIn("road-forest-race", programs)
                self.assertIn(b"#define RAIN_FILM", programs[roadside])
                self.assertNotIn(b"#define NO_WINDOW_LIGHT", programs[roadside])

    def test_full_rain_is_specialized_for_combat_only(self):
        view = b"#define VIEWMODEL_GUN\n#define PACKED_VIEW\n"
        ground = b"#define GROUND_RECEIVER\nuniform sampler2D groundCode;\n#ifdef RUNTIME_GROUND\n#endif\n"
        binary = scene(ground, view)
        self.assertNotIn(b"#define FULL_RAIN", dict(ms.fragments(binary, "rain"))["view-packed-open"])
        binary = binary.replace(ms.LIBRARY, ms.LIBRARY + b"\n#elif defined(FULL_RAIN)\n")
        for mode in ("clear", "night", "rain"):
            programs = dict(ms.fragments(binary, mode))
            for name in ("ground-desert", "view-packed-open"):
                self.assertEqual(b"#define FULL_RAIN" in programs[name], mode == "rain")

    def test_track_rain_film_never_affects_dry_asphalt(self):
        road = (b"#define LIT_SOLID\n#define RACE_SURFACE\n#define ROAD_LIGHTMAP\n"
                b"wetSurface(col, n, dist, 1.0, illumination.a);\n")
        binary = scene(road)
        name = "road-baked-forest-race"
        self.assertNotIn(b"#define RAIN_FILM", dict(ms.fragments(binary, "weather"))[name])
        binary = binary.replace(ms.LIBRARY, ms.LIBRARY + b"\n#ifdef RAIN_FILM\n")
        for mode in ("hazy", "clear", "weather"):
            source = dict(ms.fragments(binary, mode))[name]
            self.assertEqual(b"#define RAIN_FILM" in source, mode == "weather")

    def test_suburb_specialization_with_shared_material_condition(self):
        for condition in (b"#ifdef SUBURB_DECOR", b"#if defined(SUBURB_DECOR) || defined(CHUNK_LIT)"):
            solid = b"#define LIT_SOLID\n#ifdef FLAT_STRUCTURE\n#endif\n" + condition + b"\n#endif\n"
            binary = scene(solid)
            clear = dict(ms.fragments(binary, "clear"))
            for name in ("solid-suburb", "solid-suburb-street"):
                self.assertIn(b"#define SUBURB_DECOR\n", clear[name])
            self.assertNotIn(b"#define SUBURB_DECOR\n", clear["solid-construction"])
            self.assertNotIn(b"#define SUBURB_DECOR\n", dict(ms.fragments(binary, "hazy"))["solid-suburb"])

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
        runtime = scene(solid, road + b"wetSurface(col, n, dist, 1.0, illumination.a);\n")
        self.assertIn("road-baked-forest-race", dict(ms.fragments(runtime, "weather")))


if __name__ == "__main__":
    unittest.main()
