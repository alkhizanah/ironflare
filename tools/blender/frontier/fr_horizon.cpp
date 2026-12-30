// Offline Frontier escarpment material bake. Read the original raycast fields
// before JPEG packing, keeping all lighting and visibility data unmodified.
// c++ -std=c++17 -O2 fr_horizon.cpp -ljpeg -o fr_horizon
// ./fr_horizon ~/ssd/ironflare/rebuild323/frontier-horizon-20261230/orig desert.jpg
// Input at 8192 x 512, one row-major byte per channel. The three buffers
// contain rock RGB + depth/coverage, normal XY, and three sun visibilities.
// Repacking them without this material pass recreates the original texture
// at 5beb39db using quality 94 and 4:4:4 sampling.
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <filesystem>
#include <fstream>
#include <jpeglib.h>
#include <stdexcept>
#include <vector>

namespace {
using std::clamp;
using Byte = unsigned char;
namespace fs = std::filesystem;
constexpr int w = 8192, h = 512, size = w * h;
using Field = std::vector<Byte>;
Field read(const fs::path &path, size_t channels) {
    Field result(size * channels);
    std::ifstream input(path, std::ios::binary);
    if (!input.read(reinterpret_cast<char *>(result.data()), result.size()) || input.peek() != EOF)
        throw std::runtime_error("Invalid raycast buffer " + path.string());
    return result;
}
int at(int x, int y) {
    return clamp(y, 0, h - 1) * w + (x & (w - 1));
}
float mix(float a, float b, float t) {
    return a + (b - a) * t;
}
float smooth(float x) {
    x = clamp(x, 0.f, 1.f);
    return x * x * (3 - 2 * x);
}
float random_value(int x, int y, uint32_t seed) {
    uint32_t a = x * 374761393u + y * 668265263u + seed * 2246822519u;
    a = (a ^ (a >> 13)) * 1274126177u;
    return float((a ^ (a >> 16)) & 65535) / 32767.5f - 1;
}
// The circumference is periodic. Coordinates are in angular samples, so the
// angular scale of joints varies with each outcrop's distance.
float field(float x, float y, int period, float sy, uint32_t seed) {
    x /= period;
    y /= sy;
    int i = std::floor(x), j = std::floor(y), mask = w / period - 1;
    float t = smooth(x - i);
    auto row = [&](int k) {
        return mix(random_value(i & mask, k, seed), random_value((i + 1) & mask, k, seed), t);
    };
    return mix(row(j), row(j + 1), smooth(y - j));
}
void bake(Field &out, const Field &a, const Field &b, const Field &c) {
    for (int y = 0; y < h; y++)
        for (int x = 0; x < w; x++) {
            int i = at(x, y);
            const Byte *rock = &a[4 * i], *normal = &b[2 * i];
            Byte *color = &out[i * 3], *profile = &out[(size + i) * 3], *cast = &out[(2 * size + i) * 3];
            int depth = rock[3];
            if (!depth) {
                color[0] = 90;
                color[1] = color[2] = 95;
                profile[0] = profile[1] = 128;
                profile[2] = 0;
                std::fill_n(cast, 3, 128);
                continue;
            }
            std::copy_n(rock, 3, color);
            std::copy_n(normal, 2, profile);
            profile[2] = depth;
            std::copy_n(&c[3 * i], 3, cast);
            float wall =
                smooth((157 - normal[1]) / 80.f) * smooth((depth - 165) / 35.f) * smooth((430 - y) / 60.f);
            if (wall <= 0 || rock[0] < rock[1])
                continue;

            // Estimate the average mineral colour of the adjacent courses, excluding
            // nearby ridges silhouetted against a separate, more distant rock face.
            float weight = 0, tone[3] = {}, range = 0;
            for (int dy = -24; dy <= 24; dy += 3) {
                const Byte *p = &a[4 * at(x, y + dy)];
                float q = smooth(1 - std::abs(int(p[3]) - depth) / 11.f);
                if (p[0] < p[1])
                    continue;
                for (int k = 0; k < 3; k++)
                    tone[k] += q * p[k];
                range += q * p[3];
                weight += q;
            }
            // Use the original distance encoding to vary the outcrop spacing.
            float dist = 900 + (255 - range / weight) * (5200.f / 102);
            float radial = clamp(dist / 2350.f, .7f, 1.75f);
            float shelf = field(x, y, 64, 70, 59);
            float slip = field(x, y, 16, 25, 58);
            float breccia = field(x, y, 4, 3, 74);
            float level = y + 6.2f * shelf + 1.6f * slip + .72f * breccia;
            float dip = level + 1.85f * field(x, level, 16, 39, 242);
            float course = field(x, dip, 64, 10, 76);
            float weak = field(x, dip, 32, 3, 65);
            float parting = std::abs(field(x, dip, 64, 12, 138));
            float cut = smooth((.165f - parting) / .15f) * smooth((.45f + course + .28f * breccia) / .55f);
            float seam = smooth((.17f - std::abs(weak)) / .15f) * smooth((.52f + slip) / .9f);
            // Fractures follow near-vertical runnels. Shorter side cracks terminate
            // at course boundaries rather than continuing across the entire face.
            float across =
                x + 5.2f * field(x, y, 64, 100, 48) + .9f * field(x, y, 8, 16, 78) + .49f * breccia;
            float joint = field(across, level, 16, 63, 91);
            float flute = field(across, level, 8, 39, 33);
            float cleft = smooth((.13f * radial - std::abs(joint)) / .115f) *
                          smooth((.65f + slip + .34f * course) / .95f);
            float runoff = field(across, level, 4, 22, 74);
            float chips = field(across, level, 2, 2, 43);
            // Occlusion at re-entrant corners, keyed to the actual raycast normals.
            auto side = [&](int offset) {
                int j = at(x + offset, y);
                return std::abs(int(a[j * 4 + 3]) - depth) > 11 ? normal[0] : b[j * 2];
            };
            float relief = clamp((side(3) - side(-3) + .52f * (side(7) - side(-7))) / 170.f, -1.f, 1.f);
            float bedding = field(x, dip, 32, 5, 172);
            float bedrock = smooth((bedding + .02f) * 6.f) - .5f;
            float cavity = .28f * cleft + .28f * cut + .18f * seam;
            float surface = 1.059f + .084f * course + .078f * weak + .09f * flute + .05f * runoff +
                            .145f * bedrock + .087f * breccia + .062f * chips + .165f * relief - cavity;
            for (int k = 0; k < 3; k++) {
                float value = mix(rock[k], tone[k] / weight, .43f) * surface;
                color[k] = Byte(clamp(mix(rock[k], value, wall) + .5f, 0.f, 255.f));
            }
        }
}
void pack(const fs::path &path, Field &data) {
    FILE *file = std::fopen(path.c_str(), "wb");
    if (!file)
        throw std::runtime_error("Cannot write output");
    jpeg_compress_struct enc{};
    jpeg_error_mgr error{};
    enc.err = jpeg_std_error(&error);
    jpeg_create_compress(&enc);
    jpeg_stdio_dest(&enc, file);
    enc.image_width = w;
    enc.image_height = 3 * h;
    enc.input_components = 3;
    enc.in_color_space = JCS_RGB;
    jpeg_set_defaults(&enc);
    jpeg_set_quality(&enc, 94, TRUE);
    enc.comp_info[0].h_samp_factor = enc.comp_info[0].v_samp_factor = 1;
    enc.optimize_coding = TRUE;
    jpeg_start_compress(&enc, TRUE);
    while (enc.next_scanline < enc.image_height) {
        JSAMPROW row = data.data() + enc.next_scanline * w * 3;
        jpeg_write_scanlines(&enc, &row, 1);
    }
    jpeg_finish_compress(&enc);
    jpeg_destroy_compress(&enc);
    std::fclose(file);
}
} // namespace
int main(int argc, char **argv) {
    if (argc != 3)
        return 2;
    fs::path dir(argv[1]);
    Field atlas(size * 9);
    bake(atlas, read(dir / "a.raw", 4), read(dir / "b.raw", 2), read(dir / "c.raw", 3));
    pack(argv[2], atlas);
}
