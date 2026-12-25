#include <float.h>
#include <math.h>
#include <stdlib.h>
#include <string.h>

typedef struct { float lo[3], hi[3]; int left, count; } Node;

static const float *P;
static const int *T;
static int *order;
static Node *nodes;
static int used;

static void bounds(Node *n, int a, int b)
{
    for (int k = 0; k < 3; k++) { n->lo[k] = FLT_MAX; n->hi[k] = -FLT_MAX; }
    for (int i = a; i < b; i++)
        for (int c = 0; c < 3; c++)
            for (int k = 0; k < 3; k++) {
                float v = P[T[order[i] * 3 + c] * 3 + k];
                if (v < n->lo[k]) n->lo[k] = v;
                if (v > n->hi[k]) n->hi[k] = v;
            }
}

static float middle(int t, int k)
{
    return P[T[t * 3] * 3 + k] + P[T[t * 3 + 1] * 3 + k] + P[T[t * 3 + 2] * 3 + k];
}

static int axis;

static int by_axis(const void *a, const void *b)
{
    float x = middle(*(const int *)a, axis), y = middle(*(const int *)b, axis);
    return (x > y) - (x < y);
}

static void split(int at, int a, int b)
{
    Node *n = &nodes[at];
    bounds(n, a, b);
    if (b - a <= 4) { n->left = a; n->count = b - a; return; }
    axis = 0;
    for (int k = 1; k < 3; k++) if (n->hi[k] - n->lo[k] > n->hi[axis] - n->lo[axis]) axis = k;
    qsort(order + a, b - a, sizeof(int), by_axis);
    int l = used;
    used += 2;
    n->left = l;
    n->count = 0;
    split(l, a, (a + b) / 2);
    split(l + 1, (a + b) / 2, b);
}

static float nearest(const float *o, const float *d, float reach)
{
    int stack[64], top = 0;
    float best = reach, inv[3] = { 1 / d[0], 1 / d[1], 1 / d[2] };
    stack[top++] = 0;
    while (top) {
        Node *n = &nodes[stack[--top]];
        float t0 = 0, t1 = best;
        for (int k = 0; k < 3; k++) {
            float a = (n->lo[k] - o[k]) * inv[k], b = (n->hi[k] - o[k]) * inv[k];
            t0 = fmaxf(t0, fminf(a, b));
            t1 = fminf(t1, fmaxf(a, b));
        }
        if (t0 > t1) continue;
        if (!n->count) { stack[top++] = n->left; stack[top++] = n->left + 1; continue; }
        for (int i = n->left; i < n->left + n->count; i++) {
            const float *a = P + T[order[i] * 3] * 3, *b = P + T[order[i] * 3 + 1] * 3, *c = P + T[order[i] * 3 + 2] * 3;
            float e[3], f[3], p[3], q[3], s[3];
            for (int k = 0; k < 3; k++) { e[k] = b[k] - a[k]; f[k] = c[k] - a[k]; s[k] = o[k] - a[k]; }
            p[0] = d[1] * f[2] - d[2] * f[1]; p[1] = d[2] * f[0] - d[0] * f[2]; p[2] = d[0] * f[1] - d[1] * f[0];
            float det = e[0] * p[0] + e[1] * p[1] + e[2] * p[2];
            if (fabsf(det) < 1e-12f) continue;
            float u = (s[0] * p[0] + s[1] * p[1] + s[2] * p[2]) / det;
            if (u < 0 || u > 1) continue;
            q[0] = s[1] * e[2] - s[2] * e[1]; q[1] = s[2] * e[0] - s[0] * e[2]; q[2] = s[0] * e[1] - s[1] * e[0];
            float v = (d[0] * q[0] + d[1] * q[1] + d[2] * q[2]) / det;
            if (v < 0 || u + v > 1) continue;
            float t = (f[0] * q[0] + f[1] * q[1] + f[2] * q[2]) / det;
            if (t > 0 && t < best) best = t;
        }
    }
    return best;
}

void crease(const float *pos, const int *tris, int count, const float *at, const float *nrm, int points, int rays, float reach, float lift, float *out)
{
    P = pos;
    T = tris;
    order = malloc(count * sizeof(int));
    nodes = malloc(2 * count * sizeof(Node));
    for (int i = 0; i < count; i++) order[i] = i;
    used = 1;
    split(0, 0, count);
#pragma omp parallel for schedule(dynamic, 64)
    for (int i = 0; i < points; i++) {
        const float *n = nrm + i * 3;
        float a[3] = { fabsf(n[0]) < 0.8f, 0, 0 }, u[3], v[3], o[3], sum = 0;
        if (!a[0]) a[1] = 1;
        u[0] = n[1] * a[2] - n[2] * a[1]; u[1] = n[2] * a[0] - n[0] * a[2]; u[2] = n[0] * a[1] - n[1] * a[0];
        float l = sqrtf(u[0] * u[0] + u[1] * u[1] + u[2] * u[2]);
        for (int k = 0; k < 3; k++) { u[k] /= l; o[k] = at[i * 3 + k] + n[k] * lift; }
        v[0] = n[1] * u[2] - n[2] * u[1]; v[1] = n[2] * u[0] - n[0] * u[2]; v[2] = n[0] * u[1] - n[1] * u[0];
        for (int r = 0; r < rays; r++) {
            float z = (r + 0.5f) / rays, rad = sqrtf(z), h = sqrtf(1 - z), w = r * 2.39996323f, d[3];
            for (int k = 0; k < 3; k++) d[k] = u[k] * rad * cosf(w) + v[k] * rad * sinf(w) + n[k] * h;
            float t = nearest(o, d, reach) / reach;
            sum += t * t;
        }
        out[i] = sum / rays;
    }
    free(order);
    free(nodes);
}
