#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef uint8_t u8;
typedef struct { float p[48]; } Block;

static const int mods[8][2] = { { 2, 8 }, { 5, 17 }, { 9, 29 }, { 13, 42 }, { 18, 60 }, { 24, 80 }, { 33, 106 }, { 47, 183 } };
static const int dists[8] = { 3, 6, 11, 16, 23, 32, 41, 64 };

static int clamp(int v) { return v < 0 ? 0 : v > 255 ? 255 : v; }
static int e4(int v) { return v << 4 | v; }
static int e5(int v) { return v << 3 | v >> 2; }
static int e6(int v) { return v << 2 | v >> 4; }
static int e7(int v) { return v << 1 | v >> 6; }

static void decode(const u8 *b, Block *out) {
    uint32_t hi = (uint32_t)b[0] << 24 | b[1] << 16 | b[2] << 8 | b[3];
    uint32_t lo = (uint32_t)b[4] << 24 | b[5] << 16 | b[6] << 8 | b[7];
    int base[2][3], paint[4][3], mode = 0;

    if (hi >> 1 & 1) {
        for (int c = 0; c < 3 && !mode; c++) {
            int v = b[c] >> 3, d = b[c] & 7;
            if (d > 3) d -= 8;
            if (v + d < 0 || v + d > 31) mode = c + 1;
            else base[0][c] = e5(v), base[1][c] = e5(v + d);
        }
    } else {
        for (int c = 0; c < 3; c++) base[0][c] = e4(b[c] >> 4), base[1][c] = e4(b[c] & 15);
    }

    if (mode == 3) {
        int o[3] = { e6(hi >> 25 & 63), e7((hi >> 24 & 1) << 6 | (hi >> 17 & 63)), e6((hi >> 16 & 1) << 5 | (hi >> 11 & 3) << 3 | (hi >> 7 & 7)) };
        int h[3] = { e6((hi >> 2 & 31) << 1 | (hi & 1)), e7(lo >> 25 & 127), e6(lo >> 19 & 63) };
        int v[3] = { e6(lo >> 13 & 63), e7(lo >> 6 & 127), e6(lo & 63) };

        for (int y = 0; y < 4; y++) for (int x = 0; x < 4; x++) for (int c = 0; c < 3; c++)
            out->p[(y * 4 + x) * 3 + c] = clamp((x * (h[c] - o[c]) + y * (v[c] - o[c]) + 4 * o[c] + 2) >> 2);
        return;
    }

    if (mode) {
        int a[3], z[3], d;

        if (mode == 1) {
            a[0] = e4((hi >> 27 & 3) << 2 | (hi >> 24 & 3)), a[1] = e4(hi >> 20 & 15), a[2] = e4(hi >> 16 & 15);
            z[0] = e4(hi >> 12 & 15), z[1] = e4(hi >> 8 & 15), z[2] = e4(hi >> 4 & 15);
            d = dists[(hi >> 2 & 3) << 1 | (hi & 1)];
            for (int c = 0; c < 3; c++) paint[0][c] = a[c], paint[1][c] = clamp(z[c] + d), paint[2][c] = z[c], paint[3][c] = clamp(z[c] - d);
        } else {
            a[0] = e4(hi >> 27 & 15), a[1] = e4((hi >> 24 & 7) << 1 | (hi >> 20 & 1)), a[2] = e4((hi >> 19 & 1) << 3 | (hi >> 15 & 7));
            z[0] = e4(hi >> 11 & 15), z[1] = e4(hi >> 7 & 15), z[2] = e4(hi >> 3 & 15);
            d = dists[(hi >> 2 & 1) << 2 | (hi & 1) << 1 | ((a[0] << 16 | a[1] << 8 | a[2]) >= (z[0] << 16 | z[1] << 8 | z[2]))];
            for (int c = 0; c < 3; c++) paint[0][c] = clamp(a[c] + d), paint[1][c] = clamp(a[c] - d), paint[2][c] = clamp(z[c] + d), paint[3][c] = clamp(z[c] - d);
        }
    }

    for (int i = 0; i < 16; i++) {
        int x = i / 4, y = i % 4, k = (lo >> (16 + i) & 1) << 1 | (lo >> i & 1);
        int half = hi & 1 ? y > 1 : x > 1;
        int m = mods[half ? hi >> 2 & 7 : hi >> 5 & 7][k & 1];

        for (int c = 0; c < 3; c++) out->p[(y * 4 + x) * 3 + c] = mode ? paint[k][c] : clamp(base[half][c] + (k & 2 ? -m : m));
    }
}

static float differ(const Block *a, const Block *b, float limit) {
    static const float w[3] = { 0.30f, 0.55f, 0.15f };
    float s = 0;

    for (int i = 0; i < 48 && s < limit; i++) s += w[i % 3] * (a->p[i] - b->p[i]) * (a->p[i] - b->p[i]);
    return s;
}

int main(int argc, char **argv) {
    if (argc < 4) return fprintf(stderr, "tighten <in.etc> <out.etc> <strength>\n"), 2;

    float strength = atof(argv[3]);
    FILE *f = fopen(argv[1], "rb");
    if (!f) return 1;
    fseek(f, 0, SEEK_END);
    long size = ftell(f);
    rewind(f);
    u8 *d = malloc(size);
    if (fread(d, 1, size, f) != (size_t)size || memcmp(d, "DFE2", 4)) return 1;
    fclose(f);

    double total = 0;
    long count = 0, reused = 0, at = 10;

    for (int level = 0; level < d[8]; level++) {
        uint32_t len = d[at] | d[at + 1] << 8 | d[at + 2] << 16 | (uint32_t)d[at + 3] << 24;
        u8 *b = d + at + 4;
        long n = len / 8, offset = 0;
        Block *now = malloc(n * sizeof(Block));
        int window = 1536;

        for (long i = 0; i < n; i++) {
            Block was, trial;
            decode(b + i * 8, &was);
            now[i] = was;

            float mean[3] = { 0 }, spread = 0;
            for (int k = 0; k < 48; k++) mean[k % 3] += was.p[k] / 16;
            for (int k = 0; k < 48; k++) spread += (was.p[k] - mean[k % 3]) * (was.p[k] - mean[k % 3]) / 48;

            float unit = strength * (0.35f + sqrtf(spread)), best = 64 * unit, worst = 0;
            long take = -1;
            int part = 0;

            for (long j = i - 1; j >= 0 && j >= i - window; j--) {
                float bits = i - j == offset ? 4 : 24;
                if (bits * unit < best) {
                    float e = differ(&was, &now[j], best - bits * unit);
                    if (e + bits * unit < best) best = e + bits * unit, take = j, part = 0, worst = e;
                }
                if (j < i - 384 || memcmp(b + j * 8 + 4, b + i * 8 + 4, 4) == 0) continue;
                bits = 50;
                if (bits * unit >= best) continue;
                u8 mix[8];
                memcpy(mix, b + i * 8, 4);
                memcpy(mix + 4, b + j * 8 + 4, 4);
                decode(mix, &trial);
                float e = differ(&was, &trial, best - bits * unit);
                if (e + bits * unit < best) best = e + bits * unit, take = j, part = 1, worst = e;
            }

            if (take >= 0) {
                memcpy(b + i * 8 + part * 4, b + take * 8 + part * 4, 8 - part * 4);
                decode(b + i * 8, &now[i]);
                if (!part) offset = i - take;
                reused++;
                total += worst;
            }
            count++;
        }

        free(now);
        at += 4 + len;
    }

    f = fopen(argv[2], "wb");
    if (!f || fwrite(d, 1, size, f) != (size_t)size) return 1;
    fclose(f);
    printf("%ld of %ld blocks reused, psnr %.1f dB\n", reused, count, 10 * log10(255.0 * 255.0 * 16 * count / (total + 1e-9)));
    return 0;
}
