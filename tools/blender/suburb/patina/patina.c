#include <embree4/rtcore.h>
#include <math.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

static RTCDevice device;

void *scene_new(const float *v, int nv, const uint32_t *idx, int nt) {
    if (!device) device = rtcNewDevice("threads=2");

    RTCScene s = rtcNewScene(device);
    rtcSetSceneFlags(s, RTC_SCENE_FLAG_ROBUST);
    RTCGeometry g = rtcNewGeometry(device, RTC_GEOMETRY_TYPE_TRIANGLE);
    float *dv = rtcSetNewGeometryBuffer(g, RTC_BUFFER_TYPE_VERTEX, 0, RTC_FORMAT_FLOAT3, 12, nv + 1);
    uint32_t *di = rtcSetNewGeometryBuffer(g, RTC_BUFFER_TYPE_INDEX, 0, RTC_FORMAT_UINT3, 12, nt);
    memcpy(dv, v, nv * 12);
    dv[nv * 3] = dv[nv * 3 + 1] = dv[nv * 3 + 2] = 0;
    memcpy(di, idx, nt * 12);
    rtcSetGeometryEnableFilterFunctionFromArguments(g, true);
    rtcCommitGeometry(g);
    rtcAttachGeometry(s, g);
    rtcReleaseGeometry(g);
    rtcCommitScene(s);

    return s;
}

void scene_free(void *s) { rtcReleaseScene(s); }

void cast(void *s, int n, const float *o, const float *d, float tnear, float tfar, float *out, int *hit) {
    for (int i = 0; i < n; i++) {
        struct RTCRayHit r;
        memset(&r, 0, sizeof r);
        r.ray.org_x = o[i * 3];
        r.ray.org_y = o[i * 3 + 1];
        r.ray.org_z = o[i * 3 + 2];
        r.ray.dir_x = d[i * 3];
        r.ray.dir_y = d[i * 3 + 1];
        r.ray.dir_z = d[i * 3 + 2];
        r.ray.tnear = tnear;
        r.ray.tfar = tfar;
        r.ray.mask = -1;
        r.hit.geomID = RTC_INVALID_GEOMETRY_ID;
        rtcIntersect1(s, &r, NULL);
        out[i] = r.hit.geomID == RTC_INVALID_GEOMETRY_ID ? tfar : r.ray.tfar;

        if (hit) hit[i] = r.hit.geomID == RTC_INVALID_GEOMETRY_ID ? -1 : (int)r.hit.primID;
    }
}

void visible(void *s, int n, const float *p, const float *nn, int nd, const float *dirs, float reach, float ground, float *out) {
    for (int i = 0; i < n; i++) {
        const float *a = p + i * 3, *m = nn + i * 3;
        float sum = 0, total = 0;

        for (int k = 0; k < nd; k++) {
            const float *d = dirs + k * 3;
            float w = d[0] * m[0] + d[1] * m[1] + d[2] * m[2];

            if (w <= 0.02f) continue;

            total += w;
            struct RTCRay r;
            memset(&r, 0, sizeof r);
            r.org_x = a[0];
            r.org_y = a[1];
            r.org_z = a[2];
            r.dir_x = d[0];
            r.dir_y = d[1];
            r.dir_z = d[2];
            r.tnear = 0.0005f;
            r.tfar = reach;
            r.mask = -1;
            rtcOccluded1(s, &r, NULL);

            if (r.tfar < 0) continue;

            if (d[1] < 0 && a[1] + d[1] * reach < 0) sum += w * ground;
            else sum += w;
        }

        out[i] = total > 0 ? sum / total : 0;
    }
}

static void pass(const struct RTCFilterFunctionNArguments *a, float sign) {
    const struct RTCRay *r = (const struct RTCRay *)a->ray;
    const struct RTCHit *h = (const struct RTCHit *)a->hit;

    if ((h->Ng_x * r->dir_x + h->Ng_y * r->dir_y + h->Ng_z * r->dir_z) * sign <= 0) a->valid[0] = 0;
}

static void outward(const struct RTCFilterFunctionNArguments *a) { pass(a, 1); }

static void inward(const struct RTCFilterFunctionNArguments *a) { pass(a, -1); }

void seen(void *s, int n, const float *p, const float *nn, int nd, const float *dirs, float *out) {
    struct RTCOccludedArguments args;
    rtcInitOccludedArguments(&args);
    args.flags = RTC_RAY_QUERY_FLAG_INVOKE_ARGUMENT_FILTER;
    args.filter = outward;

    for (int i = 0; i < n; i++) {
        const float *a = p + i * 3, *m = nn + i * 3;
        float sum = 0, total = 0;

        for (int k = 0; k < nd; k++) {
            const float *d = dirs + k * 3;
            float w = d[0] * m[0] + d[1] * m[1] + d[2] * m[2];

            if (w <= 0.02f) continue;

            total += w;
            struct RTCRay r;
            memset(&r, 0, sizeof r);
            r.org_x = a[0];
            r.org_y = a[1];
            r.org_z = a[2];
            r.dir_x = d[0];
            r.dir_y = d[1];
            r.dir_z = d[2];
            r.tnear = 0.0003f;
            r.tfar = 200;
            r.mask = -1;
            rtcOccluded1(s, &r, &args);

            if (r.tfar >= 0) sum += w;
        }

        out[i] = total > 0 ? sum / total : 0;
    }
}

void front(void *s, int n, const float *o, const float *d, float *out, int *hit) {
    struct RTCIntersectArguments args;
    rtcInitIntersectArguments(&args);
    args.flags = RTC_RAY_QUERY_FLAG_INVOKE_ARGUMENT_FILTER;
    args.filter = inward;

    for (int i = 0; i < n; i++) {
        struct RTCRayHit r;
        memset(&r, 0, sizeof r);
        r.ray.org_x = o[i * 3];
        r.ray.org_y = o[i * 3 + 1];
        r.ray.org_z = o[i * 3 + 2];
        r.ray.dir_x = d[i * 3];
        r.ray.dir_y = d[i * 3 + 1];
        r.ray.dir_z = d[i * 3 + 2];
        r.ray.tfar = 1000;
        r.ray.mask = -1;
        r.hit.geomID = RTC_INVALID_GEOMETRY_ID;
        rtcIntersect1(s, &r, &args);
        out[i] = r.hit.geomID == RTC_INVALID_GEOMETRY_ID ? 1000 : r.ray.tfar;
        hit[i] = r.hit.geomID == RTC_INVALID_GEOMETRY_ID ? -1 : (int)r.hit.primID;
    }
}

typedef struct { int v[3], n[3]; } Tri;

static int64_t orient(const int64_t *p, int a, int b, int c) {
    return (p[b * 2] - p[a * 2]) * (p[c * 2 + 1] - p[a * 2 + 1]) - (p[b * 2 + 1] - p[a * 2 + 1]) * (p[c * 2] - p[a * 2]);
}

static int incircle(const int64_t *p, int a, int b, int c, int d) {
    __int128 ax = p[a * 2] - p[d * 2], ay = p[a * 2 + 1] - p[d * 2 + 1];
    __int128 bx = p[b * 2] - p[d * 2], by = p[b * 2 + 1] - p[d * 2 + 1];
    __int128 cx = p[c * 2] - p[d * 2], cy = p[c * 2 + 1] - p[d * 2 + 1];
    __int128 t = (ax * ax + ay * ay) * (bx * cy - cx * by) - (bx * bx + by * by) * (ax * cy - cx * ay) + (cx * cx + cy * cy) * (ax * by - bx * ay);

    return t > 0;
}

static int side(const Tri *t, int v) { return t->v[0] == v ? 0 : t->v[1] == v ? 1 : 2; }

static void link_to(Tri *t, int at, int old, int new) {
    if (at < 0) return;

    for (int k = 0; k < 3; k++)
        if (t[at].n[k] == old) {
            t[at].n[k] = new;
            return;
        }
}

static void flip(Tri *t, int a, int i) {
    int b = t[a].n[i];
    int j = t[b].n[0] == a ? 0 : t[b].n[1] == a ? 1 : 2;
    int p = t[a].v[i], q = t[a].v[(i + 1) % 3], r = t[a].v[(i + 2) % 3], s = t[b].v[j];
    int rp = t[a].n[(i + 1) % 3], pq = t[a].n[(i + 2) % 3];
    int k = side(&t[b], q);
    int l = side(&t[b], r);
    int rs = t[b].n[k], sq = t[b].n[l];
    t[a] = (Tri){{p, q, s}, {sq, b, pq}};
    t[b] = (Tri){{p, s, r}, {rs, rp, a}};
    link_to(t, sq, b, a);
    link_to(t, rp, a, b);
}

int cdt(int n, int64_t *p, int ns, const int32_t *segs, int32_t *out) {
    int cap = n * 2 + 16, nt = 1, bad = 0;
    Tri *t = malloc(cap * sizeof *t);
    int *stack = malloc((cap * 8 + 64) * sizeof(int));
    int64_t big = (int64_t)1 << 25;
    p[n * 2] = -big;
    p[n * 2 + 1] = -big;
    p[n * 2 + 2] = big;
    p[n * 2 + 3] = -big;
    p[n * 2 + 4] = 0;
    p[n * 2 + 5] = big;
    t[0] = (Tri){{n, n + 1, n + 2}, {-1, -1, -1}};
    int at = 0;

    for (int i = 0; i < n && !bad; i++) {
        int guard = 0;

        for (;;) {
            int moved = 0;

            for (int k = 0; k < 3; k++)
                if (orient(p, t[at].v[(k + 1) % 3], t[at].v[(k + 2) % 3], i) < 0) {
                    at = t[at].n[k];
                    moved = 1;
                    break;
                }

            if (!moved) break;

            if (at < 0 || ++guard > cap * 4) {
                bad = 1;
                break;
            }
        }

        if (bad) break;

        int zero = -1;

        for (int k = 0; k < 3; k++)
            if (orient(p, t[at].v[(k + 1) % 3], t[at].v[(k + 2) % 3], i) == 0) zero = k;

        int top = 0;

        if (zero < 0) {
            Tri o = t[at];
            int a = at, b = nt++, c = nt++;
            t[a] = (Tri){{i, o.v[1], o.v[2]}, {o.n[0], b, c}};
            t[b] = (Tri){{i, o.v[2], o.v[0]}, {o.n[1], c, a}};
            t[c] = (Tri){{i, o.v[0], o.v[1]}, {o.n[2], a, b}};
            link_to(t, o.n[1], a, b);
            link_to(t, o.n[2], a, c);
            stack[top++] = a;
            stack[top++] = b;
            stack[top++] = c;
        } else {
            int a = at, b = t[at].n[zero];

            if (b < 0) {
                bad = 1;
                break;
            }

            int j = t[b].n[0] == a ? 0 : t[b].n[1] == a ? 1 : 2;
            int x = t[a].v[zero], q = t[a].v[(zero + 1) % 3], r = t[a].v[(zero + 2) % 3], s = t[b].v[j];
            int rx = t[a].n[(zero + 1) % 3], xq = t[a].n[(zero + 2) % 3];
            int rs = t[b].n[side(&t[b], q)], sq = t[b].n[side(&t[b], r)];
            int c = nt++, d = nt++;
            t[a] = (Tri){{i, x, q}, {xq, d, c}};
            t[c] = (Tri){{i, r, x}, {rx, a, b}};
            t[b] = (Tri){{i, s, r}, {rs, c, d}};
            t[d] = (Tri){{i, q, s}, {sq, b, a}};
            link_to(t, rx, a, c);
            link_to(t, sq, b, d);
            stack[top++] = a;
            stack[top++] = b;
            stack[top++] = c;
            stack[top++] = d;
        }

        while (top) {
            int a = stack[--top];
            int k = side(&t[a], i);
            int b = t[a].n[k];

            if (b < 0 || t[a].v[k] != i) continue;

            int j = t[b].n[0] == a ? 0 : t[b].n[1] == a ? 1 : 2;

            if (incircle(p, t[a].v[0], t[a].v[1], t[a].v[2], t[b].v[j])) {
                flip(t, a, k);
                stack[top++] = a;
                stack[top++] = b;
            }
        }
    }

    for (int e = 0; e < ns && !bad; e++) {
        int a = segs[e * 2], b = segs[e * 2 + 1], guard = 0;

        if (a == b) continue;

        for (;;) {
            int done = 0, crossed = 0;

            for (int i = 0; i < nt && !done; i++) {
                int k = t[i].v[0] == a ? 0 : t[i].v[1] == a ? 1 : t[i].v[2] == a ? 2 : -1;

                if (k >= 0 && (t[i].v[(k + 1) % 3] == b || t[i].v[(k + 2) % 3] == b)) done = 1;
            }

            if (done) break;

            for (int i = 0; i < nt && !crossed; i++)
                for (int k = 0; k < 3; k++) {
                    int o = t[i].n[k];

                    if (o < i) continue;

                    int q = t[i].v[(k + 1) % 3], r = t[i].v[(k + 2) % 3];

                    if (q == a || r == a || q == b || r == b) continue;

                    int64_t s0 = orient(p, a, b, q), s1 = orient(p, a, b, r);
                    int64_t s2 = orient(p, q, r, a), s3 = orient(p, q, r, b);

                    if (!((s0 > 0 && s1 < 0) || (s0 < 0 && s1 > 0)) || !((s2 > 0 && s3 < 0) || (s2 < 0 && s3 > 0))) continue;

                    int j = t[o].n[0] == i ? 0 : t[o].n[1] == i ? 1 : 2;
                    int x = t[i].v[k], y = t[o].v[j];

                    if (orient(p, x, q, y) <= 0 || orient(p, x, y, r) <= 0) continue;

                    int64_t sx = orient(p, a, b, x), sy = orient(p, a, b, y);
                    int still = (sx > 0 && sy < 0) || (sx < 0 && sy > 0);

                    if (still && (guard * 2654435761u >> 28) % 3 != 0) continue;

                    flip(t, i, k);
                    crossed = 1;
                    break;
                }

            if (++guard > 4000) break;

            if (!crossed && guard > 60) break;
        }

        if (guard > 4000 || guard > 60) {
            int ok = 0;

            for (int i = 0; i < nt; i++) {
                int k = t[i].v[0] == a ? 0 : t[i].v[1] == a ? 1 : t[i].v[2] == a ? 2 : -1;

                if (k >= 0 && (t[i].v[(k + 1) % 3] == b || t[i].v[(k + 2) % 3] == b)) ok = 1;
            }

            if (!ok) bad = 1;
        }
    }

    uint8_t *fixed = calloc(1, (size_t)(n + 3) * (n + 3) / 8 + 1);

    for (int e = 0; e < ns; e++) {
        size_t f = (size_t)segs[e * 2] * (n + 3) + segs[e * 2 + 1], g = (size_t)segs[e * 2 + 1] * (n + 3) + segs[e * 2];
        fixed[f >> 3] |= 1 << (f & 7);
        fixed[g >> 3] |= 1 << (g & 7);
    }

    for (int pass = 0; pass < 24 && !bad; pass++) {
        int changed = 0;

        for (int i = 0; i < nt; i++)
            for (int k = 0; k < 3; k++) {
                int o = t[i].n[k];

                if (o < 0) continue;

                int q = t[i].v[(k + 1) % 3], r = t[i].v[(k + 2) % 3];
                size_t f = (size_t)q * (n + 3) + r;

                if (fixed[f >> 3] >> (f & 7) & 1) continue;

                int j = t[o].n[0] == i ? 0 : t[o].n[1] == i ? 1 : 2;
                int x = t[i].v[k], y = t[o].v[j];

                if (orient(p, x, q, y) <= 0 || orient(p, x, y, r) <= 0) continue;

                if (!incircle(p, t[i].v[0], t[i].v[1], t[i].v[2], y)) continue;

                flip(t, i, k);
                changed = 1;
            }

        if (!changed) break;
    }

    free(fixed);
    int m = 0;

    if (!bad)
        for (int i = 0; i < nt; i++) {
            if (t[i].v[0] >= n || t[i].v[1] >= n || t[i].v[2] >= n) continue;

            if (orient(p, t[i].v[0], t[i].v[1], t[i].v[2]) <= 0) continue;

            memcpy(out + m * 3, t[i].v, 12);
            m++;
        }

    free(t);
    free(stack);

    return bad ? -1 : m;
}

void raster(int nt, const int32_t *tri, const float *xy, int w, int h, int32_t *which, float *bary) {
    for (int i = 0; i < w * h; i++) which[i] = -1;

    for (int f = 0; f < nt; f++) {
        const float *a = xy + tri[f * 3] * 2, *b = xy + tri[f * 3 + 1] * 2, *c = xy + tri[f * 3 + 2] * 2;
        float det = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]);

        if (fabsf(det) < 1e-9f) continue;

        int x0 = (int)floorf(fminf(a[0], fminf(b[0], c[0])) - 0.5f), x1 = (int)ceilf(fmaxf(a[0], fmaxf(b[0], c[0])));
        int y0 = (int)floorf(fminf(a[1], fminf(b[1], c[1])) - 0.5f), y1 = (int)ceilf(fmaxf(a[1], fmaxf(b[1], c[1])));

        if (x0 < 0) x0 = 0;
        if (y0 < 0) y0 = 0;
        if (x1 > w - 1) x1 = w - 1;
        if (y1 > h - 1) y1 = h - 1;

        for (int y = y0; y <= y1; y++)
            for (int x = x0; x <= x1; x++) {
                float px = x + 0.5f - a[0], py = y + 0.5f - a[1];
                float v = (px * (c[1] - a[1]) - py * (c[0] - a[0])) / det;
                float q = (py * (b[0] - a[0]) - px * (b[1] - a[1])) / det;

                if (v < -1e-4f || q < -1e-4f || v + q > 1.0001f) continue;

                int k = y * w + x;
                which[k] = f;
                bary[k * 3] = 1 - v - q;
                bary[k * 3 + 1] = v;
                bary[k * 3 + 2] = q;
            }
    }
}

void edge_distance(int w, int h, const uint8_t *in, float *d) {
    for (int i = 0; i < w * h; i++) d[i] = in[i] ? 1e6f : 0;

#define AT(x, y) ((x) < 0 || (y) < 0 || (x) >= w || (y) >= h ? 0.f : d[(y) * w + (x)])
    for (int y = 0; y < h; y++)
        for (int x = 0; x < w; x++) {
            float m = d[y * w + x];
            m = fminf(m, AT(x - 1, y) + 1);
            m = fminf(m, AT(x, y - 1) + 1);
            m = fminf(m, AT(x - 1, y - 1) + 1.414f);
            m = fminf(m, AT(x + 1, y - 1) + 1.414f);
            d[y * w + x] = m;
        }

    for (int y = h - 1; y >= 0; y--)
        for (int x = w - 1; x >= 0; x--) {
            float m = d[y * w + x];
            m = fminf(m, AT(x + 1, y) + 1);
            m = fminf(m, AT(x, y + 1) + 1);
            m = fminf(m, AT(x + 1, y + 1) + 1.414f);
            m = fminf(m, AT(x - 1, y + 1) + 1.414f);
            d[y * w + x] = m;
        }
}
