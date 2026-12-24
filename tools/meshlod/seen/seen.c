#include <math.h>
#include <stdlib.h>

typedef struct { float x, y, z; } V;

static V sub(V a, V b) { return (V){ a.x - b.x, a.y - b.y, a.z - b.z }; }
static float dot(V a, V b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
static V cross(V a, V b) { return (V){ a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x }; }
static V unit(V a) { float l = sqrtf(dot(a, a)); return (V){ a.x / l, a.y / l, a.z / l }; }

typedef struct { float x, y, w; } P;

static void raster(P a, P b, P c, unsigned id, int size, float *depth, unsigned *ids) {
	float area = (b.x - a.x) * (c.y - a.y) - (b.y - a.y) * (c.x - a.x);
	if (fabsf(area) < 1e-9f) return;

	int x0 = (int)fmaxf(0, floorf(fminf(a.x, fminf(b.x, c.x))));
	int x1 = (int)fminf(size - 1, ceilf(fmaxf(a.x, fmaxf(b.x, c.x))));
	int y0 = (int)fmaxf(0, floorf(fminf(a.y, fminf(b.y, c.y))));
	int y1 = (int)fminf(size - 1, ceilf(fmaxf(a.y, fmaxf(b.y, c.y))));

	for (int y = y0; y <= y1; y++) {
		for (int x = x0; x <= x1; x++) {
			float px = x + 0.5f, py = y + 0.5f;
			float u = ((b.x - px) * (c.y - py) - (b.y - py) * (c.x - px)) / area;
			float v = ((c.x - px) * (a.y - py) - (c.y - py) * (a.x - px)) / area;
			float t = 1 - u - v;
			if (u < 0 || v < 0 || t < 0) continue;

			float w = u * a.w + v * b.w + t * c.w;
			int at = y * size + x;
			if (w <= depth[at]) continue;
			depth[at] = w;
			ids[at] = id + 1;
		}
	}
}

void seen(const V *pos, const unsigned *idx, unsigned tris, const V *eyes, unsigned count, V aim, float focal, int size, unsigned *hits, unsigned *view) {
	size_t n = (size_t)size * size;
	float *depth = malloc(n * sizeof(float));
	unsigned *ids = malloc(n * sizeof(unsigned));
	const float near = 0.02f;

	for (unsigned e = 0; e < count; e++) {
		V f = unit(sub(aim, eyes[e]));
		V r = unit(cross(f, (V){ 0, 1, 0 }));
		V u = cross(r, f);

		for (size_t i = 0; i < n; i++) { depth[i] = 0; ids[i] = 0; }

		for (unsigned k = 0; k < tris; k++) {
			V in[3], poly[4];
			int m = 0;

			for (int j = 0; j < 3; j++) {
				V d = sub(pos[idx[3 * k + j]], eyes[e]);
				in[j] = (V){ dot(d, r), dot(d, u), dot(d, f) };
			}

			for (int j = 0; j < 3; j++) {
				V a = in[j], b = in[(j + 1) % 3];
				if (a.z >= near) poly[m++] = a;
				if ((a.z >= near) != (b.z >= near)) {
					float t = (near - a.z) / (b.z - a.z);
					poly[m++] = (V){ a.x + (b.x - a.x) * t, a.y + (b.y - a.y) * t, near };
				}
			}

			P s[4];
			for (int j = 0; j < m; j++) s[j] = (P){ (0.5f + 0.5f * focal * poly[j].x / poly[j].z) * size, (0.5f - 0.5f * focal * poly[j].y / poly[j].z) * size, 1 / poly[j].z };
			for (int j = 2; j < m; j++) raster(s[0], s[j - 1], s[j], k, size, depth, ids);
		}

		for (size_t i = 0; i < n; i++) { if (ids[i]) hits[ids[i] - 1]++; if (view) view[e * n + i] = ids[i]; }
	}

	free(depth);
	free(ids);
}
