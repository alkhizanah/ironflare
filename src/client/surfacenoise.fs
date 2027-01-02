uniform int kind;
in highp vec2 at;
out highp vec4 made;

uint mixed(uvec3 v) {
    v = v * 1664525u + 1013904223u;
    v.x += v.y * v.z;
    v.y += v.z * v.x;
    v.z += v.x * v.y;
    v ^= v >> 16u;
    v.x += v.y * v.z;
    v.y += v.z * v.x;
    v.z += v.x * v.y;

    return v.x ^ (v.z >> 5u);
}

float rnd(ivec2 c, ivec2 wrap, int seed) {
    c = ((c % wrap) + wrap) % wrap;

    return float(mixed(uvec3(c, seed)) >> 8u) / 16777215.0;
}

vec2 rnd2(ivec2 c, ivec2 wrap, int seed) {
    return vec2(rnd(c, wrap, seed), rnd(c, wrap, seed + 517));
}

float value(vec2 p, ivec2 wrap, int seed) {
    p *= vec2(wrap);
    vec2 i = floor(p);
    vec2 f = p - i;
    f = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
    ivec2 c = ivec2(i);

    return mix(mix(rnd(c, wrap, seed), rnd(c + ivec2(1, 0), wrap, seed), f.x), mix(rnd(c + ivec2(0, 1), wrap, seed), rnd(c + ivec2(1, 1), wrap, seed), f.x), f.y) * 2.0 - 1.0;
}

float grad(ivec2 c, ivec2 wrap, int seed, vec2 d) {
    float a = rnd(c, wrap, seed) * 6.2831853;

    return dot(vec2(cos(a), sin(a)), d);
}

float perlin(vec2 p, ivec2 wrap, int seed) {
    p *= vec2(wrap);
    vec2 i = floor(p);
    vec2 f = p - i;
    vec2 u = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
    ivec2 c = ivec2(i);

    return 1.5 * mix(mix(grad(c, wrap, seed, f), grad(c + ivec2(1, 0), wrap, seed, f - vec2(1.0, 0.0)), u.x), mix(grad(c + ivec2(0, 1), wrap, seed, f - vec2(0.0, 1.0)), grad(c + ivec2(1, 1), wrap, seed, f - vec2(1.0, 1.0)), u.x), u.y);
}

float cloud(vec2 p, ivec2 wrap, int seed, int steps, float keep) {
    float sum = 0.0, gain = 1.0, total = 0.0;

    for (int i = 0; i < steps; i++) {
        sum += gain * perlin(p, wrap, seed + i * 31);
        total += gain * gain;
        gain *= keep;
        wrap *= 2;
    }

    return sum / sqrt(total);
}

float ridge(vec2 p, ivec2 wrap, int seed, int steps, float keep) {
    float sum = 0.0, gain = 1.0, total = 0.0, over = 1.0;

    for (int i = 0; i < steps; i++) {
        float n = 1.0 - abs(perlin(p, wrap, seed + i * 31));
        n *= n;
        sum += gain * n * over;
        total += gain;
        over = clamp(n * 1.6, 0.0, 1.0);
        gain *= keep;
        wrap *= 2;
    }

    return sum / total;
}

vec4 cells(vec2 p, ivec2 wrap, int seed, float loose) {
    p *= vec2(wrap);
    vec2 i = floor(p);
    vec2 f = p - i;
    float near = 9.0, next = 9.0, id = 0.0;
    vec2 to = vec2(0.0);

    for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) {
        ivec2 c = ivec2(i) + ivec2(x, y);
        vec2 d = vec2(x, y) + 0.5 + (rnd2(c, wrap, seed) - 0.5) * loose - f;
        float l = length(d);

        if (l < near) {
            next = near;
            near = l;
            id = rnd(c, wrap, seed + 99);
        } else if (l < next) next = l;
    }

    return vec4(near, next, id, next - near);
}

float pits(vec2 p, ivec2 wrap, int seed, float share, float low, float high) {
    p *= vec2(wrap);
    vec2 i = floor(p);
    float deep = 0.0;

    for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) {
        ivec2 c = ivec2(i) + ivec2(x, y);

        if (rnd(c, wrap, seed + 7) > share) continue;

        vec2 d = vec2(c) + 0.25 + 0.5 * rnd2(c, wrap, seed) - p;
        float a = rnd(c, wrap, seed + 3) * 3.14159;
        float s = rnd(c, wrap, seed + 5);
        d = vec2(cos(a) * d.x + sin(a) * d.y, (cos(a) * d.y - sin(a) * d.x) * mix(1.0, 1.7, rnd(c, wrap, seed + 9)));
        deep = max(deep, (1.0 - smoothstep(0.55, 1.0, length(d) / mix(low, high, s * s * s))) * mix(0.45, 1.0, s));
    }

    return deep;
}

float scratches(vec2 p, ivec2 wrap, int seed, float share, float wide, float lean) {
    p *= vec2(wrap);
    vec2 i = floor(p);
    float mark = 0.0;

    for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) {
        ivec2 c = ivec2(i) + ivec2(x, y);

        if (rnd(c, wrap, seed + 7) > share) continue;

        vec2 d = p - vec2(c) - rnd2(c, wrap, seed);
        float a = (rnd(c, wrap, seed + 3) - 0.5) * lean;
        float l = mix(0.25, 0.95, rnd(c, wrap, seed + 5));
        vec2 q = vec2(cos(a) * d.x + sin(a) * d.y, cos(a) * d.y - sin(a) * d.x);
        q.y += 0.10 * q.x * q.x * (rnd(c, wrap, seed + 11) - 0.5);
        float taper = 1.0 - smoothstep(0.3, 1.0, abs(q.x) / l);
        mark = max(mark, taper * (1.0 - smoothstep(0.3, 1.0, abs(q.y) / wide)) * mix(0.3, 1.0, rnd(c, wrap, seed + 13)));
    }

    return mark;
}

float crack(vec2 p, ivec2 wrap, int seed, float wide) {
    vec2 bent = p + 0.035 * vec2(cloud(p, wrap, seed + 1, 4, 0.6), cloud(p, wrap, seed + 2, 4, 0.6));
    float gate = smoothstep(0.05, 0.65, cloud(p, wrap, seed + 3, 2, 0.5));

    return (1.0 - smoothstep(0.0, wide, cells(bent, wrap, seed, 0.9).w)) * gate;
}

