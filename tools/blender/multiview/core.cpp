#include <embree4/rtcore.h>
#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <limits>
#include <random>
#include <unordered_map>
#include <vector>

struct V3 {
    float x, y, z;
    V3 operator+(V3 b) const { return {x + b.x, y + b.y, z + b.z}; }
    V3 operator-(V3 b) const { return {x - b.x, y - b.y, z - b.z}; }
    V3 operator*(float t) const { return {x * t, y * t, z * t}; }
};

static float dot(V3 a, V3 b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
static V3 cross(V3 a, V3 b) { return {a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x}; }
static V3 unit(V3 a) { return a * (1.f / std::sqrt(std::max(dot(a, a), 1e-20f))); }

struct View {
    float m[12];
    float scale;
    int width, height;
    const float* sdf;
};

static float bilinear(const float* img, int w, int h, float x, float y) {
    x = std::min(std::max(x, 0.f), w - 1.001f);
    y = std::min(std::max(y, 0.f), h - 1.001f);
    int ix = (int)x, iy = (int)y;
    float fx = x - ix, fy = y - iy;
    const float* p = img + (size_t)iy * w + ix;

    return (p[0] * (1 - fx) + p[1] * fx) * (1 - fy) + (p[w] * (1 - fx) + p[w + 1] * fx) * fy;
}

static float distance(const View& v, V3 p) {
    float x = v.m[0] * p.x + v.m[1] * p.y + v.m[2] * p.z + v.m[3];
    float y = v.m[4] * p.x + v.m[5] * p.y + v.m[6] * p.z + v.m[7];
    float ox = std::max({0.f, -x, x - (v.width - 1)}), oy = std::max({0.f, -y, y - (v.height - 1)});

    return (bilinear(v.sdf, v.width, v.height, x, y) + ox + oy) / v.scale;
}

static void edt1(const float* f, int n, float* d, std::vector<int>& v, std::vector<float>& z) {
    int k = 0;
    v[0] = 0;
    z[0] = -1e20f;
    z[1] = 1e20f;

    for (int q = 1; q < n; q++) {
        float s = ((f[q] + (float)q * q) - (f[v[k]] + (float)v[k] * v[k])) / (2.f * q - 2.f * v[k]);

        while (s <= z[k]) {
            k--;
            s = ((f[q] + (float)q * q) - (f[v[k]] + (float)v[k] * v[k])) / (2.f * q - 2.f * v[k]);
        }

        k++;
        v[k] = q;
        z[k] = s;
        z[k + 1] = 1e20f;
    }

    k = 0;

    for (int q = 0; q < n; q++) {
        while (z[k + 1] < q) k++;

        d[q] = ((float)q - v[k]) * (q - v[k]) + f[v[k]];
    }
}

extern "C" void edt(const uint8_t* on, int w, int h, float* out) {
    std::vector<float> g((size_t)w * h);
    int n = std::max(w, h);
#pragma omp parallel
    {
        std::vector<float> a(n), b(n), z(n + 1);
        std::vector<int> v(n);
#pragma omp for
        for (int x = 0; x < w; x++) {
            for (int y = 0; y < h; y++) a[y] = on[(size_t)y * w + x] ? 0.f : 1e12f;

            edt1(a.data(), h, b.data(), v, z);

            for (int y = 0; y < h; y++) g[(size_t)y * w + x] = b[y];
        }
#pragma omp for
        for (int y = 0; y < h; y++) {
            edt1(&g[(size_t)y * w], w, b.data(), v, z);

            for (int x = 0; x < w; x++) out[(size_t)y * w + x] = std::sqrt(b[x]);
        }
    }
}

extern "C" void ray_violation(const View* views, int nv, const V3* p, const V3* d, int n, float reach, int steps,
                              float* best, float* where) {
#pragma omp parallel for schedule(dynamic, 64)
    for (int i = 0; i < n; i++) {
        float low = 1e9f, at = 0;

        for (int s = 0; s <= steps; s++) {
            float t = -reach + 2 * reach * s / steps, worst = -1e9f;
            V3 x = p[i] + d[i] * t;

            for (int j = 0; j < nv && worst < low; j++) worst = std::max(worst, distance(views[j], x));

            if (worst < low) low = worst, at = t;
        }

        float step = reach / steps;

        for (int k = 0; k < 6; k++, step *= 0.5f)
            for (float t : {at - step, at + step}) {
                float worst = -1e9f;
                V3 x = p[i] + d[i] * t;

                for (int j = 0; j < nv && worst < low; j++) worst = std::max(worst, distance(views[j], x));

                if (worst < low) low = worst, at = t;
            }

        best[i] = low;
        where[i] = at;
    }
}

extern "C" void hull(const View* views, int nv, const int* n, const float* origin, float h, float* field, uint8_t* active) {
#pragma omp parallel for schedule(dynamic, 2)
    for (int k = 0; k < n[2]; k++)
        for (int j = 0; j < n[1]; j++)
            for (int i = 0; i < n[0]; i++) {
                V3 p = {origin[0] + i * h, origin[1] + j * h, origin[2] + k * h};
                float worst = -1e9f;
                int id = 0;

                for (int v = 0; v < nv; v++) {
                    float d = distance(views[v], p);

                    if (d > worst) worst = d, id = v;
                }

                size_t at = ((size_t)k * n[1] + j) * n[0] + i;
                field[at] = worst;
                active[at] = id;
            }
}

static float trilinear(const float* f, const int* n, float x, float y, float z) {
    x = std::min(std::max(x, 0.f), n[0] - 1.001f);
    y = std::min(std::max(y, 0.f), n[1] - 1.001f);
    z = std::min(std::max(z, 0.f), n[2] - 1.001f);
    int i = (int)x, j = (int)y, k = (int)z;
    float a = x - i, b = y - j, c = z - k;
    size_t sx = 1, sy = n[0], sz = (size_t)n[0] * n[1], at = k * sz + j * sy + i;
    auto lerp = [](float p, float q, float t) { return p + (q - p) * t; };

    return lerp(lerp(lerp(f[at], f[at + sx], a), lerp(f[at + sy], f[at + sy + sx], a), b),
                lerp(lerp(f[at + sz], f[at + sz + sx], a), lerp(f[at + sz + sy], f[at + sz + sy + sx], a), b), c);
}

extern "C" void sample_field(const float* f, const int* n, const float* origin, float h, const V3* p, int count, float* out) {
#pragma omp parallel for
    for (int i = 0; i < count; i++)
        out[i] = trilinear(f, n, (p[i].x - origin[0]) / h, (p[i].y - origin[1]) / h, (p[i].z - origin[2]) / h);
}

extern "C" void field_rays(const float* f, const int* n, const float* origin, float h, const V3* p, const V3* d, int count, float reach, float step, float* low, float* where) {
#pragma omp parallel for schedule(dynamic, 512)
    for (int i = 0; i < count; i++) {
        float best = 1e9f, at = 0;

        for (float t = -reach; t <= reach; t += step) {
            V3 q = p[i] + d[i] * t;
            float x = (q.x - origin[0]) / h, y = (q.y - origin[1]) / h, z = (q.z - origin[2]) / h;

            if (x < 0 || y < 0 || z < 0 || x > n[0] - 1 || y > n[1] - 1 || z > n[2] - 1) continue;

            float v = trilinear(f, n, x, y, z);

            if (v < best) best = v, at = t;
        }

        low[i] = best;
        where[i] = at;
    }
}

static V3 grid_gradient(const float* f, const int* n, V3 g) {
    float e = 0.6f;

    return unit({trilinear(f, n, g.x + e, g.y, g.z) - trilinear(f, n, g.x - e, g.y, g.z),
                 trilinear(f, n, g.x, g.y + e, g.z) - trilinear(f, n, g.x, g.y - e, g.z),
                 trilinear(f, n, g.x, g.y, g.z + e) - trilinear(f, n, g.x, g.y, g.z - e)});
}

static V3 view_gradient(const View& v, V3 p) {
    float x = v.m[0] * p.x + v.m[1] * p.y + v.m[2] * p.z + v.m[3];
    float y = v.m[4] * p.x + v.m[5] * p.y + v.m[6] * p.z + v.m[7];
    float e = 1.5f;
    float gx = bilinear(v.sdf, v.width, v.height, x + e, y) - bilinear(v.sdf, v.width, v.height, x - e, y);
    float gy = bilinear(v.sdf, v.width, v.height, x, y + e) - bilinear(v.sdf, v.width, v.height, x, y - e);

    return unit({v.m[0] * gx + v.m[4] * gy, v.m[1] * gx + v.m[5] * gy, v.m[2] * gx + v.m[6] * gy});
}

static bool solve3(double a[3][3], double b[3], double x[3]) {
    double m[3][4];

    for (int i = 0; i < 3; i++) {
        for (int j = 0; j < 3; j++) m[i][j] = a[i][j];

        m[i][3] = b[i];
    }

    for (int c = 0; c < 3; c++) {
        int p = c;

        for (int r = c + 1; r < 3; r++)
            if (std::fabs(m[r][c]) > std::fabs(m[p][c])) p = r;

        if (std::fabs(m[p][c]) < 1e-12) return false;

        std::swap(m[p], m[c]);

        for (int r = 0; r < 3; r++)
            if (r != c) {
                double f = m[r][c] / m[c][c];

                for (int k = c; k < 4; k++) m[r][k] -= f * m[c][k];
            }
    }

    for (int i = 0; i < 3; i++) x[i] = m[i][3] / m[i][i];

    return true;
}

struct Built {
    std::vector<V3> v;
    std::vector<int32_t> f;
};

static Built built;

extern "C" void contour(const float* f, const uint8_t* active, const View* views, int nv, const int* n, const float* origin,
                        float h, int* counts) {
    built.v.clear();
    built.f.clear();
    size_t sy = n[0], sz = (size_t)n[0] * n[1], total = sz * n[2];
    std::vector<int32_t> id(total, -1);
    std::vector<size_t> cells;

    for (int k = 0; k + 1 < n[2]; k++)
        for (int j = 0; j + 1 < n[1]; j++)
            for (int i = 0; i + 1 < n[0]; i++) {
                size_t at = k * sz + j * sy + i;
                int in = 0;

                for (int c = 0; c < 8; c++) in += f[at + (c & 1) + (c >> 1 & 1) * sy + (c >> 2 & 1) * sz] < 0;

                if (in > 0 && in < 8) {
                    id[at] = cells.size();
                    cells.push_back(at);
                }
            }

    built.v.resize(cells.size());
#pragma omp parallel for schedule(static)
    for (size_t q = 0; q < cells.size(); q++) {
        size_t at = cells[q];
        int k = at / sz, j = at % sz / sy, i = at % sy;
        double a[3][3] = {}, b[3] = {}, x[3];
        V3 mass = {0, 0, 0}, pts[12], nor[12];
        int count = 0;

        for (int axis = 0; axis < 3; axis++)
            for (int e = 0; e < 4; e++) {
                int o[3] = {i, j, k};
                o[(axis + 1) % 3] += e & 1;
                o[(axis + 2) % 3] += e >> 1;
                size_t p = o[2] * sz + o[1] * sy + o[0], r = p + (axis == 0 ? 1 : axis == 1 ? sy : sz);

                if ((f[p] < 0) == (f[r] < 0)) continue;

                float t = f[p] / (f[p] - f[r]);
                V3 g = {(float)o[0], (float)o[1], (float)o[2]};
                (axis == 0 ? g.x : axis == 1 ? g.y : g.z) += t;
                size_t outside = f[p] < 0 ? r : p;
                V3 w = {origin[0] + g.x * h, origin[1] + g.y * h, origin[2] + g.z * h};
                nor[count] = active[outside] < nv ? view_gradient(views[active[outside]], w) : grid_gradient(f, n, g);
                pts[count] = g;
                mass = mass + g;
                count++;
            }

        mass = mass * (1.f / count);

        for (int c = 0; c < count; c++) {
            double v[3] = {nor[c].x, nor[c].y, nor[c].z}, d = dot(nor[c], pts[c] - mass);

            for (int r = 0; r < 3; r++) {
                b[r] += v[r] * d;

                for (int s = 0; s < 3; s++) a[r][s] += v[r] * v[s];
            }
        }

        for (int r = 0; r < 3; r++) a[r][r] += 0.06;

        V3 g = mass;

        if (solve3(a, b, x)) g = g + V3{(float)x[0], (float)x[1], (float)x[2]};

        g.x = std::min(std::max(g.x, i - 0.1f), i + 1.1f);
        g.y = std::min(std::max(g.y, j - 0.1f), j + 1.1f);
        g.z = std::min(std::max(g.z, k - 0.1f), k + 1.1f);
        built.v[q] = {origin[0] + g.x * h, origin[1] + g.y * h, origin[2] + g.z * h};
    }

    size_t step[3] = {1, sy, sz};

    for (int k = 1; k + 1 < n[2]; k++)
        for (int j = 1; j + 1 < n[1]; j++)
            for (int i = 1; i + 1 < n[0]; i++) {
                size_t at = k * sz + j * sy + i;

                for (int axis = 0; axis < 3; axis++) {
                    size_t r = at + step[axis], u = step[(axis + 1) % 3], v = step[(axis + 2) % 3];
                    bool a = f[at] < 0, b = f[r] < 0;

                    if (a == b) continue;

                    int32_t c[4] = {id[at - u - v], id[at - v], id[at], id[at - u]};

                    if (c[0] < 0 || c[1] < 0 || c[2] < 0 || c[3] < 0) continue;

                    if (!a) std::swap(c[1], c[3]);

                    V3 p0 = built.v[c[0]], p1 = built.v[c[1]], p2 = built.v[c[2]], p3 = built.v[c[3]];
                    float s02 = dot(unit(cross(p1 - p0, p2 - p0)), unit(cross(p2 - p0, p3 - p0)));
                    float s13 = dot(unit(cross(p1 - p0, p3 - p0)), unit(cross(p2 - p1, p3 - p1)));

                    if (s02 >= s13)
                        for (int32_t w : {c[0], c[1], c[2], c[0], c[2], c[3]}) built.f.push_back(w);
                    else
                        for (int32_t w : {c[0], c[1], c[3], c[1], c[2], c[3]}) built.f.push_back(w);
                }
            }

    counts[0] = built.v.size();
    counts[1] = built.f.size() / 3;
}

extern "C" void contour_copy(V3* v, int32_t* f) {
    std::memcpy(v, built.v.data(), built.v.size() * sizeof(V3));
    std::memcpy(f, built.f.data(), built.f.size() * 4);
}

extern "C" void smooth_faces(V3* v, int nv, const int32_t* f, int nf, int normal_steps, int vertex_steps, float sigma, const float* pin) {
    std::vector<int> start(nv + 1), list(3 * (size_t)nf);

    for (int i = 0; i < 3 * nf; i++) start[f[i] + 1]++;

    for (int i = 0; i < nv; i++) start[i + 1] += start[i];

    std::vector<int> fill(start.begin(), start.end() - 1);

    for (int i = 0; i < 3 * nf; i++) list[fill[f[i]]++] = i / 3;

    std::vector<V3> n(nf), m(nf), c(nf), out(nv);
    std::vector<float> area(nf);

    for (int i = 0; i < nf; i++) {
        V3 a = v[f[3 * i]], b = v[f[3 * i + 1]], d = v[f[3 * i + 2]], x = cross(b - a, d - a);
        area[i] = std::sqrt(dot(x, x));
        n[i] = unit(x);
        c[i] = (a + b + d) * (1 / 3.f);
    }

    double span = 0;

    for (int i = 0; i < nf; i++) span += std::sqrt(area[i]);

    span = 2.0 * span / nf;

    for (int s = 0; s < normal_steps; s++) {
#pragma omp parallel for schedule(static, 1024)
        for (int i = 0; i < nf; i++) {
            V3 sum = {0, 0, 0};

            for (int e = 0; e < 3; e++)
                for (int q = start[f[3 * i + e]]; q < start[f[3 * i + e] + 1]; q++) {
                    int j = list[q];
                    V3 dn = n[j] - n[i], dc = c[j] - c[i];
                    float w = area[j] * std::exp(-dot(dn, dn) / (2 * sigma * sigma) - dot(dc, dc) / (2 * span * span));
                    sum = sum + n[j] * w;
                }

            m[i] = dot(sum, sum) > 1e-20f ? unit(sum) : n[i];
        }

        n.swap(m);
    }

    std::vector<V3> home(v, v + nv);

    for (int s = 0; s < vertex_steps; s++) {
#pragma omp parallel for schedule(static, 1024)
        for (int i = 0; i < nv; i++) {
            V3 move = {0, 0, 0};
            float sum = 0;

            for (int q = start[i]; q < start[i + 1]; q++) {
                int j = list[q];
                V3 mid = (v[f[3 * j]] + v[f[3 * j + 1]] + v[f[3 * j + 2]]) * (1 / 3.f);
                move = move + n[j] * (dot(n[j], mid - v[i]) * area[j]);
                sum += area[j];
            }

            out[i] = sum > 0 ? v[i] + move * (1 / sum) : v[i];
            V3 off = out[i] - home[i];
            float far = std::sqrt(dot(off, off));

            if (far > pin[i]) out[i] = home[i] + off * (pin[i] / far);
        }

        std::copy(out.begin(), out.end(), v);
    }
}

static RTCDevice device() {
    static RTCDevice d = rtcNewDevice("threads=3");

    return d;
}

static RTCScene build(const V3* v, int nv, const int32_t* f, int nf) {
    RTCScene scene = rtcNewScene(device());
    rtcSetSceneFlags(scene, RTC_SCENE_FLAG_ROBUST);
    RTCGeometry g = rtcNewGeometry(device(), RTC_GEOMETRY_TYPE_TRIANGLE);
    void* pv = rtcSetNewGeometryBuffer(g, RTC_BUFFER_TYPE_VERTEX, 0, RTC_FORMAT_FLOAT3, 12, nv);
    void* pf = rtcSetNewGeometryBuffer(g, RTC_BUFFER_TYPE_INDEX, 0, RTC_FORMAT_UINT3, 12, nf);
    std::memcpy(pv, v, (size_t)nv * 12);
    std::memcpy(pf, f, (size_t)nf * 12);
    rtcCommitGeometry(g);
    rtcAttachGeometry(scene, g);
    rtcReleaseGeometry(g);
    rtcCommitScene(scene);

    return scene;
}

extern "C" void* scene_new(const V3* v, int nv, const int32_t* f, int nf) { return build(v, nv, f, nf); }

extern "C" void scene_free(void* s) { rtcReleaseScene((RTCScene)s); }

extern "C" void cast(void* s, const V3* o, const V3* d, int n, float far, int32_t* tri, float* uvt) {
#pragma omp parallel for schedule(dynamic, 4096)
    for (int i = 0; i < n; i++) {
        RTCRayHit r;
        r.ray = {o[i].x, o[i].y, o[i].z, 0, d[i].x, d[i].y, d[i].z, 0, far, 0xffffffffu, 0, 0};
        r.hit.geomID = RTC_INVALID_GEOMETRY_ID;
        r.hit.instID[0] = RTC_INVALID_GEOMETRY_ID;
        rtcIntersect1((RTCScene)s, &r);
        bool ok = r.hit.geomID != RTC_INVALID_GEOMETRY_ID;
        tri[i] = ok ? (int32_t)r.hit.primID : -1;
        uvt[3 * i] = r.hit.u;
        uvt[3 * i + 1] = r.hit.v;
        uvt[3 * i + 2] = ok ? r.ray.tfar : far;
    }
}

extern "C" void openness(void* s, const V3* p, const V3* nor, int n, int rays, float far, float* out) {
#pragma omp parallel for schedule(dynamic, 1024)
    for (int i = 0; i < n; i++) {
        V3 w = unit(nor[i]), a = std::fabs(w.x) > 0.7f ? V3{0, 1, 0} : V3{1, 0, 0}, u = unit(cross(a, w)), v = cross(w, u);
        float open = 0, turn = (i * 0.61803f - std::floor(i * 0.61803f)) * 6.2831f;

        for (int r = 0; r < rays; r++) {
            float z = (r + 0.5f) / rays, rad = std::sqrt(z), phi = turn + r * 2.39996f, up = std::sqrt(1 - z);
            V3 d = u * (rad * std::cos(phi)) + v * (rad * std::sin(phi)) + w * up;
            RTCRay ray = {p[i].x, p[i].y, p[i].z, 0, d.x, d.y, d.z, 0, far, 0xffffffffu, 0, 0};
            rtcOccluded1((RTCScene)s, &ray);
            open += ray.tfar < 0 ? 0.f : 1.f;
        }

        out[i] = open / rays;
    }
}

struct Near {
    const V3* v;
    const int32_t* f;
    float best;
    V3 at;
    int tri;
};

static V3 closest(V3 p, V3 a, V3 b, V3 c) {
    V3 ab = b - a, ac = c - a, ap = p - a;
    float d1 = dot(ab, ap), d2 = dot(ac, ap);

    if (d1 <= 0 && d2 <= 0) return a;

    V3 bp = p - b;
    float d3 = dot(ab, bp), d4 = dot(ac, bp);

    if (d3 >= 0 && d4 <= d3) return b;

    float vc = d1 * d4 - d3 * d2;

    if (vc <= 0 && d1 >= 0 && d3 <= 0) return a + ab * (d1 / (d1 - d3));

    V3 cp = p - c;
    float d5 = dot(ab, cp), d6 = dot(ac, cp);

    if (d6 >= 0 && d5 <= d6) return c;

    float vb = d5 * d2 - d1 * d6;

    if (vb <= 0 && d2 >= 0 && d6 <= 0) return a + ac * (d2 / (d2 - d6));

    float va = d3 * d6 - d5 * d4;

    if (va <= 0 && d4 - d3 >= 0 && d5 - d6 >= 0) return b + (c - b) * ((d4 - d3) / ((d4 - d3) + (d5 - d6)));

    float k = 1 / (va + vb + vc);

    return a + ab * (vb * k) + ac * (vc * k);
}

static bool visit(RTCPointQueryFunctionArguments* a) {
    Near* s = (Near*)a->userPtr;
    const int32_t* t = s->f + 3 * (size_t)a->primID;
    V3 p = {a->query->x, a->query->y, a->query->z}, c = closest(p, s->v[t[0]], s->v[t[1]], s->v[t[2]]), d = c - p;
    float len = std::sqrt(dot(d, d));

    if (len < s->best) {
        s->best = len;
        s->at = c;
        s->tri = a->primID;
        a->query->radius = len;

        return true;
    }

    return false;
}

extern "C" void nearest(void* scene, const V3* v, const int32_t* f, const V3* p, int n, float* dist, V3* at, int32_t* tri) {
#pragma omp parallel for schedule(dynamic, 1024)
    for (int i = 0; i < n; i++) {
        Near s = {v, f, 1e9f, p[i], -1};
        RTCPointQuery q = {p[i].x, p[i].y, p[i].z, 0, 1e9f};
        RTCPointQueryContext c;
        rtcInitPointQueryContext(&c);
        rtcPointQuery((RTCScene)scene, &q, &c, visit, &s);
        dist[i] = s.best;
        at[i] = s.at;
        tri[i] = s.tri;
    }
}

extern "C" void uv_raster(const float* uv, const int32_t* f, int nf, int size, int32_t* tri, float* bary) {
    std::fill(tri, tri + (size_t)size * size, -1);

    for (int pass = 0; pass < 2; pass++)
        for (int i = 0; i < nf; i++) {
            float x[3], y[3];

            for (int k = 0; k < 3; k++) x[k] = uv[2 * f[3 * i + k]] * size - 0.5f, y[k] = uv[2 * f[3 * i + k] + 1] * size - 0.5f;

            double area = (double)(x[1] - x[0]) * (y[2] - y[0]) - (double)(x[2] - x[0]) * (y[1] - y[0]);

            if (std::fabs(area) < 1e-9) continue;

            float slack = pass ? 0.75f : 0.f;
            int x0 = std::max(0, (int)std::floor(std::min({x[0], x[1], x[2]}) - slack)), x1 = std::min(size - 1, (int)std::ceil(std::max({x[0], x[1], x[2]}) + slack));
            int y0 = std::max(0, (int)std::floor(std::min({y[0], y[1], y[2]}) - slack)), y1 = std::min(size - 1, (int)std::ceil(std::max({y[0], y[1], y[2]}) + slack));
            double tol[3];

            for (int k = 0; k < 3; k++) {
                int a = (k + 1) % 3, b = (k + 2) % 3;
                tol[k] = -slack * std::hypot(x[a] - x[b], y[a] - y[b]) / std::fabs(area) - 1e-6;
            }

            for (int py = y0; py <= y1; py++)
                for (int px = x0; px <= x1; px++) {
                    size_t at = (size_t)py * size + px;

                    if (tri[at] >= 0) continue;

                    double b1 = ((px - x[0]) * (double)(y[2] - y[0]) - (x[2] - x[0]) * (double)(py - y[0])) / area;
                    double b2 = ((x[1] - x[0]) * (double)(py - y[0]) - (px - x[0]) * (double)(y[1] - y[0])) / area;
                    double b0 = 1 - b1 - b2;

                    if (b0 < tol[0] || b1 < tol[1] || b2 < tol[2]) continue;

                    tri[at] = i;
                    bary[2 * at] = b1;
                    bary[2 * at + 1] = b2;
                }
        }
}
