// Fit an azimuth / sin(elevation) light field to the Alpine art references.
// Only sky samples enter the fit. The hidden parts of the hemisphere use
// overlapping fields with different orientations and a continuous polar cap.
// c++ -std=c++17 -O3 tools/sky/night.cpp -lpng -ljpeg -o "$TMPDIR/night"
// "$TMPDIR/night" "$HOME/feedback/env" src/client/baked
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <jpeglib.h>
#include <png.h>
#include <string>
#include <vector>

using namespace std;
constexpr double pi = 3.141592653589793;
using Color = array<double, 3>;
Color operator+(Color a, Color b) {
    for (int k = 0; k < 3; k++)
        a[k] += b[k];
    return a;
}
Color operator*(Color a, double w) {
    for (double &c : a)
        c *= w;
    return a;
}
double sat(double x) {
    return clamp(x, 0., 1.);
}
double ramp(double a, double b, double x) {
    double t = sat((x - a) / (b - a));
    return t * t * (3 - 2 * t);
}
Color mix(Color a, Color b, double t) {
    return a * (1 - t) + b * t;
}
struct Key {
    double x, y;
};
template <size_t N> double profile(double x, const Key (&keys)[N]) {
    for (size_t i = 1; i < N; i++)
        if (x <= keys[i].x) {
            auto a = keys[i - 1], b = keys[i];
            return a.y + (b.y - a.y) * sat((x - a.x) / (b.x - a.x));
        }
    return keys[N - 1].y;
}
// Conservative skyline boundaries exclude the ski lift, wires, trees and snow.
constexpr Key boreal[] = {{0, 402},    {134, 414},  {198, 335}, {217, 338},  {260, 392},  {365, 373},
                          {501, 362},  {567, 379},  {627, 337}, {701, 307},  {763, 296},  {858, 334},
                          {913, 353},  {950, 354},  {993, 388}, {1053, 377}, {1136, 355}, {1213, 345},
                          {1261, 338}, {1370, 300}, {1672, 294}};
// The unoccluded lower boundary of the main arc. This continues smoothly
// behind the fir, cables and chairlift instead of extruding their silhouettes.
constexpr Key arc[] = {{0, 342},    {106, 367},  {192, 401},  {275, 391},  {343, 405},  {448, 422},
                       {567, 443},  {698, 429},  {779, 394},  {864, 386},  {898, 364},  {933, 371},
                       {998, 407},  {1048, 382}, {1099, 357}, {1154, 345}, {1192, 338}, {1211, 354},
                       {1272, 337}, {1320, 312}, {1373, 274}, {1442, 215}, {1463, 208}, {1487, 227},
                       {1542, 205}, {1672, 131}};
constexpr Key stellar[] = {{0, 465},    {134, 489},  {207, 413},  {257, 455},  {500, 438}, {575, 460},
                           {640, 409},  {700, 387},  {771, 369},  {848, 407},  {931, 429}, {1002, 462},
                           {1084, 444}, {1224, 423}, {1280, 419}, {1428, 374}, {1672, 364}};

struct Sky {
    bool polar;
    vector<unsigned char> pixels;
    Sky(bool a, const string &dir) : polar(a) {
        string path = dir + (a ? "/06-Aurora.png" : "/Subtle violet glow over alpine snow.png");
        png_image im{};
        im.version = PNG_IMAGE_VERSION;
        if (!png_image_begin_read_from_file(&im, path.c_str()) || im.width != 1672 || im.height != 941) {
            fprintf(stderr, "Expected 1672 x 941 sky reference at %s\n", path.c_str());
            exit(1);
        }
        im.format = PNG_FORMAT_RGB;
        pixels.resize(PNG_IMAGE_SIZE(im));
        if (!png_image_finish_read(&im, nullptr, pixels.data(), 0, nullptr))
            exit(1);
        png_image_free(&im);
    }
    Color get(int x, int y) const {
        int i = 3 * (1672 * clamp(y, 0, 480) + clamp(x, 0, 1671));
        return {double(pixels[i]), double(pixels[i + 1]), double(pixels[i + 2])};
    }
    // Reject isolated point sources before filtering the extended emission.
    Color field(double u, double v) const {
        int x = lround(u), y = lround(v);
        auto c = get(x, y);
        Color b = (get(x - 2, y) + get(x + 2, y) + get(x, y + 2) + get(x, y - 2)) * .25;
        auto m = (get(x - 1, y) + get(x + 1, y) + get(x, y + 1) + get(x, y - 1)) * .25;
        for (int k = 0; k < 3; k++) {
            double high = b[k] + (polar ? 5 : 16);
            c[k] = min(c[k], high);
            m[k] = min(m[k], high);
        }
        return polar ? c * .28 + m * .48 + b * .24 : c * .63 + m * .37;
    }
    Color sample(double x, double y) const {
        // Omit the reference moon. The moving curtain and lunar disc have
        // separate coordinates in the renderer.
        if (polar) {
            double r = hypot(x - 933.5, y - 307.5);
            if (r < 52) {
                Color l = field(885, y - 5), rgt = field(982, y + 3);
                return mix(mix(l, rgt, sat((x - 885) / 97)), field(x, y), ramp(27, 52, r));
            }
        }
        return field(x, y);
    }
    Color radiance(double a, double h) const {
        double horiz = sqrt(max(0., 1. - h * h)), z = cos(a) * horiz;
        double pitch = polar ? .11 : .24;
        double dz = max(.01, z * cos(pitch) + h * sin(pitch));
        double x = 836. + 560.72 * sin(a) * horiz / dz;
        double y = 470.5 - 560.72 * (h * cos(pitch) - z * sin(pitch)) / dz;
        double edge = polar ? profile(x, boreal) : profile(x, stellar);
        double w = ramp(.04, .14, z) * ramp(0, 76, x) * ramp(1671, 1595, x) * ramp(0, 32, y) *
                   ramp(edge - 2, edge - 32, y);
        // Unobserved azimuths receive smaller, dimmer lobes. Sampling on a
        // circle keeps both the value and the slope continuous at the join.

        Color sky;
        if (polar) {
            double fold = sin(3 * a + .7 * sin(5 * a)) + .29 * sin(9 * a) + .1 * sin(17 * a);
            double foot = .273 + .103 * fold + .06 * cos(2 * a);
            double t = (h - foot) * 820;
            double ray = 0.63 + .19 * sin(15 * a + .64 * sin(43 * a)) + .12 * sin(79 * a + .016 * t) +
                         .09 * sin(187 * a + .034 * t);
            double power = .15 + .68 * ramp(-.83, .91, sin(2 * a - .92) + .54 * sin(5 * a));
            double fall = ramp(-21, 9, t) * exp(-max(t, 0.) / 86.);
            sky = mix({1, 28, 58}, {2, 7, 32}, ramp(.01, .49, h));
            sky = sky + mix({2, 245, 167}, {15, 68, 163}, ramp(0, 155, t)) * (ray * power * fall);
            // Continue the tangent-plane data beyond its frame with a
            // gradually attenuated curtain, including its high blue fringe.
            if (z > .05 && x > -470 && x < 2142) {
                double extra = max(0., abs(x - 836.) - 833.);
                double xx = clamp(x, 3., 1668.) - .28 * copysign(extra, x - 836.);
                double ymax = profile(xx, boreal) - 8;
                double py = y + .19 * extra;
                double yy = clamp(py, 3., ymax);
                double drop = py - profile(xx, arc);
                Color tail = sample(xx, yy);
                double fade = ramp(ymax - 22, ymax + 13, py);
                double glint = (.31 + .12 * sin(0.09 * xx) + .085 * sin(.33 * xx)) * exp(-abs(drop) * .017);
                Color cont = sample(xx, ymax - 9) * .84 + Color{0, 145, 92} * glint;
                tail = mix(tail, mix(cont, {1, 19, 48}, ramp(-1, 21, drop)), fade);
                double amount = ramp(470., 0., extra) * exp(-max(0., -py) / 70.) * ramp(.02, .11, h);
                sky = mix(sky, tail, amount);
            }
        } else {
            // Continue the band through three tangent patches. The falloff
            // hides each patch edge before a different patch takes over.
            double band = h - (.40 + .26 * sin(a + .4) + .09 * cos(3 * a));
            double warp = sin(6 * a + 3 * h) * 11 + sin(13 * a - 17 * h) * 4;
            Color gas{};
            double weight = 0;
            for (int i = 0; i < 3; i++) {
                double phase = a - i * (2 * pi / 3);
                double gain = ramp(.24, .86, cos(phase));
                if (gain == 0)
                    continue;
                double du = sin(phase) * 586 + 76 * band + warp;
                double dv = 278 * band - 0.086 * du + warp;
                double u = 815 + (i == 1 ? -du : du) + 84 * cos(i * 4.);
                double v = 164 + (i == 2 ? -dv : dv);
                double coverage = ramp(0., 42., v) * ramp(324., 274., v);
                gas = gas + sample(u, clamp(v, 4., 321.)) * (gain * coverage);
                weight += gain;
            }
            double fade = (.15 + .50 * exp(-11 * band * band)) / max(.001, weight);
            sky = mix({10, 18, 38}, gas * fade, .85) + Color{6, 12, 26};
            double lower = ramp(0., .21, h);
            sky = mix({29, 44, 77}, sky, lower);
            // Continue the low clouds past the exclusion boundary without
            // carrying the shape of a mountain or ski lift into the dome.
            if (z > .1 && x > 0 && x < 1671 && y > 260) {
                double depth = max(0., y - edge + 23);
                double xx = x + depth * (.4 + .28 * sin(.019 * x)) + warp;
                double bottom = profile(xx, stellar) - 9;
                double yy = min(bottom, edge - 18 - .63 * depth + min(depth, 12.) * sin(.036 * x));
                double blend =
                    ramp(0, 105, x) * ramp(1671, 1565, x) * ramp(260, 319, y) * ramp(168, 0, depth);
                sky = mix(sky, sample(xx, yy), blend);
                w *= ramp(edge - 5, edge - 48, y);
            }
            // Continue the dusty core up and over the top of the projection.
            double left = abs(x - 836.);
            if (z > 0 && left < 839) {
                double t = abs(min(y, 0.));
                double xx = clamp(x + min(t, 350.) * .56 + 13 * sin(.027 * t), 4., 1666.);
                double yy = min(316., t * .69 + 4.);
                sky = mix(sky, sample(xx, yy), ramp(830, 700, left) * ramp(420, 0, t) * ramp(100, 0, y));
            }
        }
        if (w > 0)
            sky = mix(sky, sample(x, y), w);
        sky = mix(polar ? Color{2, 30, 59} : Color{29, 44, 77}, sky, ramp(.0, .15, h));
        return mix(sky, polar ? Color{3, 7, 28} : Color{11, 18, 38}, ramp(.83, 1., h));
    }
    void bake(const string &dest) const {
        int width = polar ? 2048 : 3072, height = polar ? 448 : 672;
        vector<unsigned char> row(width * 3);
        FILE *f = fopen(dest.c_str(), "wb");
        if (!f)
            exit(1);
        jpeg_compress_struct out{};
        jpeg_error_mgr err{};
        out.err = jpeg_std_error(&err);
        jpeg_create_compress(&out);
        jpeg_stdio_dest(&out, f);
        out.image_width = width;
        out.image_height = height;
        out.input_components = 3;
        out.in_color_space = JCS_RGB;
        jpeg_set_defaults(&out);
        jpeg_set_quality(&out, polar ? 94 : 95, TRUE);
        out.optimize_coding = TRUE;
        jpeg_start_compress(&out, TRUE);
        for (int j = 0; j < height; j++) {
            for (int i = 0; i < width; i++) {
                Color col{};
                for (double dx : {.25, .75})
                    for (double dy : {.25, .75})
                        col = col + radiance(((i + dx) / width - .5) * 2 * pi, (j + dy) / height) * .25;
                for (int k = 0; k < 3; k++)
                    row[3 * i + k] = clamp(lround(col[k]), 0l, 255l);
            }
            unsigned char *p = row.data();
            jpeg_write_scanlines(&out, &p, 1);
        }
        jpeg_finish_compress(&out);
        jpeg_destroy_compress(&out);
        fclose(f);
    }
};
int main(int argc, char **argv) {
    if (argc != 3)
        return 1;
    for (bool a : {true, false})
        Sky(a, argv[1]).bake(string(argv[2]) + (a ? "/aurora.jpg" : "/galaxy.jpg"));
}
