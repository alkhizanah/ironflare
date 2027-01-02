#include <math.h>
#include <stdlib.h>
#include <string.h>

typedef struct { float x, y, z; } V;

static V sub(V a, V b) { return (V){ a.x - b.x, a.y - b.y, a.z - b.z }; }
static float dot(V a, V b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
static V cross(V a, V b) { return (V){ a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x }; }
static int at(float v, float low, float cell, int n) { int i = (int)floorf((v - low) / cell); return i < 0 ? 0 : i >= n ? n - 1 : i; }

static float closest(V p, V a, V b, V c, float *bv, float *bw) {
    V ab = sub(b, a), ac = sub(c, a), ap = sub(p, a);
    float d1 = dot(ab, ap), d2 = dot(ac, ap), v = 0, w = 0;
    V bp = sub(p, b), cp = sub(p, c);
    float d3 = dot(ab, bp), d4 = dot(ac, bp), d5 = dot(ab, cp), d6 = dot(ac, cp);
    float va = d3 * d6 - d5 * d4, vb = d5 * d2 - d1 * d6, vc = d1 * d4 - d3 * d2;

    if (d1 <= 0 && d2 <= 0) { v = 0; w = 0; }
    else if (d3 >= 0 && d4 <= d3) { v = 1; w = 0; }
    else if (d6 >= 0 && d5 <= d6) { v = 0; w = 1; }
    else if (vc <= 0 && d1 >= 0 && d3 <= 0) { v = d1 / (d1 - d3); w = 0; }
    else if (vb <= 0 && d2 >= 0 && d6 <= 0) { v = 0; w = d2 / (d2 - d6); }
    else if (va <= 0 && d4 - d3 >= 0 && d5 - d6 >= 0) { w = (d4 - d3) / ((d4 - d3) + (d5 - d6)); v = 1 - w; }
    else { float s = 1 / (va + vb + vc); v = vb * s; w = vc * s; }

    *bv = v;
    *bw = w;
    V q = { a.x + ab.x * v + ac.x * w - p.x, a.y + ab.y * v + ac.y * w - p.y, a.z + ab.z * v + ac.z * w - p.z };

    return dot(q, q);
}

static void search(const V *pos, const V *nrm, const unsigned *tri, int count, const V *ask, const V *facing, const int *chart, const int *wanted, int asks, float reach, V *out) {
    V low = { 1e30f, 1e30f, 1e30f }, high = { -1e30f, -1e30f, -1e30f };

    for (int i = 0; i < count * 3; i++) {
        V p = pos[tri[i]];
        low = (V){ fminf(low.x, p.x), fminf(low.y, p.y), fminf(low.z, p.z) };
        high = (V){ fmaxf(high.x, p.x), fmaxf(high.y, p.y), fmaxf(high.z, p.z) };
    }

    float size = fmaxf(high.x - low.x, fmaxf(high.y - low.y, high.z - low.z));
    float cell = fmaxf(size / 96, 1e-4f);
    int nx = (int)((high.x - low.x) / cell) + 1, ny = (int)((high.y - low.y) / cell) + 1, nz = (int)((high.z - low.z) / cell) + 1;
    int *start = calloc((size_t)nx * ny * nz + 1, sizeof(int));
    int *items = 0;
    V *face = malloc(sizeof(V) * (size_t)count);

    for (int pass = 0; pass < 2; pass++) {
        for (int t = count - 1; t >= 0; t--) {
            V a = pos[tri[t * 3]], b = pos[tri[t * 3 + 1]], c = pos[tri[t * 3 + 2]];
            V n = cross(sub(b, a), sub(c, a));
            float l = sqrtf(dot(n, n));
            face[t] = l > 0 ? (V){ n.x / l, n.y / l, n.z / l } : (V){ 0, 0, 0 };

            if (l <= 0) continue;

            int x0 = at(fminf(a.x, fminf(b.x, c.x)), low.x, cell, nx), x1 = at(fmaxf(a.x, fmaxf(b.x, c.x)), low.x, cell, nx);
            int y0 = at(fminf(a.y, fminf(b.y, c.y)), low.y, cell, ny), y1 = at(fmaxf(a.y, fmaxf(b.y, c.y)), low.y, cell, ny);
            int z0 = at(fminf(a.z, fminf(b.z, c.z)), low.z, cell, nz), z1 = at(fmaxf(a.z, fmaxf(b.z, c.z)), low.z, cell, nz);

            for (int x = x0; x <= x1; x++) for (int y = y0; y <= y1; y++) for (int z = z0; z <= z1; z++) {
                size_t k = ((size_t)x * ny + y) * nz + z;

                if (pass) items[--start[k]] = t;
                else start[k]++;
            }
        }

        if (!pass) {
            size_t cells = (size_t)nx * ny * nz;

            for (size_t k = 1; k <= cells; k++) start[k] += start[k - 1];
            items = malloc(sizeof(int) * (size_t)(start[cells] + 1));
        }
    }

    int rings = (int)(reach / cell) + 2;

    for (int i = 0; i < asks; i++) {
        V p = ask[i];
        int cx = at(p.x, low.x, cell, nx), cy = at(p.y, low.y, cell, ny), cz = at(p.z, low.z, cell, nz);
        float best = reach * reach;
        out[i] = (V){ 0, 0, 0 };

        for (int r = 0; r <= rings && (r < 2 || (r - 1) * cell * (r - 1) * cell < best); r++)
            for (int x = cx - r; x <= cx + r; x++) for (int y = cy - r; y <= cy + r; y++) {
                int edge = abs(x - cx) == r || abs(y - cy) == r;

                for (int z = cz - r; z <= cz + r; z += edge || r == 0 ? 1 : 2 * r) {
                    if (x < 0 || y < 0 || z < 0 || x >= nx || y >= ny || z >= nz) continue;

                    size_t k = ((size_t)x * ny + y) * nz + z;

                    for (int j = start[k]; j < start[k + 1]; j++) {
                        int t = items[j];

                        if (wanted ? chart[t] != wanted[i] : dot(face[t], facing[i]) < 0.5f) continue;

                        float v, w;
                        float d = closest(p, pos[tri[t * 3]], pos[tri[t * 3 + 1]], pos[tri[t * 3 + 2]], &v, &w);

                        if (d >= best) continue;

                        V a = nrm[tri[t * 3]], b = nrm[tri[t * 3 + 1]], c = nrm[tri[t * 3 + 2]];
                        float u = 1 - v - w;
                        best = d;
                        out[i] = (V){ a.x * u + b.x * v + c.x * w, a.y * u + b.y * v + c.y * w, a.z * u + b.z * v + c.z * w };
                    }
                }
            }
    }

    free(start);
    free(items);
    free(face);
}

void nearest(const V *pos, const V *nrm, const unsigned *tri, int count, const V *ask, const V *facing, int asks, float reach, V *out) {
    search(pos, nrm, tri, count, ask, facing, 0, 0, asks, reach, out);
}

void nearest_in(const V *pos, const V *nrm, const unsigned *tri, int count, const V *ask, const int *chart, const int *wanted, int asks, float reach, V *out) {
    search(pos, nrm, tri, count, ask, 0, chart, wanted, asks, reach, out);
}
