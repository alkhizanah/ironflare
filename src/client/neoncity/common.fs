uniform mediump sampler3D lamps;
uniform mediump sampler3D mirror;
#ifndef PHONE
uniform mediump sampler3D fine;
uniform mediump sampler3D lean;
#endif
uniform highp vec3 eye;
uniform vec3 skyHigh;
uniform vec3 skyLow;
uniform vec3 zenith;
uniform vec3 horizon;
uniform vec4 cloud;
uniform vec4 fog;
uniform vec4 gain;
uniform float wet;
uniform highp float clock;
#ifndef PHONE
uniform float thrift;
#endif

vec4 lampsAt(highp vec3 p) {
    vec4 v = textureLod(lamps, (p - vec3(-64.0, -3.0, -64.0)) / vec3(128.0, 32.0, 128.0), 0.0);

    return vec4(v.rgb * v.rgb * 6.0 * gain.x, v.a);
}

#ifndef PHONE
vec4 fineAt(highp vec3 p) {
    vec4 v = textureLod(fine, (p - vec3(-56.0, -3.0, -56.0)) / vec3(112.0, 24.0, 112.0), 0.0);

    return vec4(v.rgb * v.rgb * 6.0 * gain.x, v.a);
}

#endif

float dice(highp vec2 i) {
    highp vec3 q = fract(i.xyx * 0.1031);

    q += dot(q, q.yzx + 33.33);

    return fract((q.x + q.y) * q.z);
}

float speck(highp vec2 p) {
    highp vec2 i = floor(p);
    vec2 f = fract(p);

    f = f * f * (3.0 - 2.0 * f);

    return mix(mix(dice(i), dice(i + vec2(1.0, 0.0)), f.x), mix(dice(i + vec2(0.0, 1.0)), dice(i + vec2(1.0, 1.0)), f.x), f.y);
}

vec3 airAt(vec3 d) {
    float up = clamp(d.y, 0.0, 1.0);
    vec3 air = mix(horizon, zenith, smoothstep(0.0, 0.62, pow(up, 0.72)));

    return air + cloud.rgb * 0.16 * exp(-up * 9.0);
}

vec3 veil(vec3 c, highp float far, highp float y) {
    float thick = fog.a * (0.70 + 1.3 * exp(-max(y, 0.0) * 0.075));
    float haze = 1.0 - exp(-max(far - 8.0, 0.0) * thick);

    return mix(c, fog.rgb + cloud.rgb * 0.14 * exp(-max(y, 0.0) * 0.03), haze);
}

vec3 vivid(vec3 c) {
    float g = dot(c, vec3(0.30, 0.45, 0.25));

    return max(mix(vec3(g), c, 1.18), 0.0);
}

vec4 graded(vec3 c) {
    float top = max(c.r, max(c.g, c.b));
    float hot = max(top - 0.52, 0.0);

    c = mix(c, vec3(top), 0.065 * hot / (hot + 2.5));
    c *= (1.0 + hot * 0.19) / (1.0 + hot * (0.32 + hot * 0.15));
    c = c * (1.0 + c * 0.08) / (1.0 + c * 0.49);

    return vec4(sqrt(clamp(c, 0.0, 1.0)), 1.0);
}

#ifdef PHONE
const float lift = 2.3;
#elif defined(WEAK_CARD)
#define SPARE 0.0
const float coarse = 0.0;
const float lift = 1.4;
const int marks = 10;
const float first = 0.6;
const float pace = 0.55;
#else
#define SPARE thrift
const float coarse = 0.0;
const float lift = 1.0;
const int marks = 10;
const float first = 0.56;
const float pace = 0.49;
#endif

float dull = 1.0;

vec3 closed(vec3 sum, float gone, vec3 glow, vec3 m) {
    sum = vivid(sum * gain.y * 0.36 * lift);

    float top = max(sum.r, max(sum.g, sum.b));

    sum *= 1.25 * top / ((top + 0.16) * (1.0 + 0.16 * top));
    sum += gone * (glow * vec3(0.028) + skyLow * 0.06) * dull;

    return sum + (1.0 - gone) * airAt(m) * dull;
}

#ifdef PHONE
#define MARK(T, GO, LOD) \
    at = (p + m * T - vec3(-64.0, -2.5, -64.0)) / vec3(128.0, 16.0, 128.0); \
    s = textureLod(mirror, at, LOD) * step(at.y, 1.0); \
    peak = max(s.r, max(s.g, s.b)); \
    solid = min(1.0, s.a * max(1.0, GO * 2.0)) * mix(dull, 1.0, smoothstep(0.02, 0.12, peak * peak)) * (1.0 - gone); \
    sum += s.rgb * s.rgb * (4.0 * solid / max(s.a, 0.004)); \
    gone += solid;

vec3 trace(highp vec3 p, vec3 m, vec3 glow) {
    vec3 sum = vec3(0.0);
    float gone = 0.0;
    float solid;
    float peak;
    highp vec3 at;
    vec4 s;

    MARK(0.8, 1.1, 0.0)
    MARK(1.9, 2.6, 0.0)
    MARK(4.5, 6.2, 1.0)
    MARK(10.7, 15.0, 2.0)
    MARK(25.7, 36.0, 3.0)

    return closed(sum, gone, glow, m);
}
#else
vec3 trace(highp vec3 p, vec3 m, float spread) {
    vec3 sum = vec3(0.0);
    float gone = 0.0;
    float t = first;
    float hit = 0.0;

    for (int i = 0; i < marks; i++) {
        float go = max(first, t * (pace + 0.25 * SPARE));
        highp vec3 at = (p + m * t - vec3(-64.0, -2.5, -64.0)) / vec3(128.0, 16.0, 128.0);

        if (at.y > 1.0 || t > 60.0 + 1000.0 * (1.0 - SPARE)) break;

        vec4 s = textureLod(mirror, at, max(0.0, log2(max(t * spread, go * 0.6) * 2.0) - coarse));
        float k = 1.0 - gone;

        float solid = min(1.0, s.a * max(1.0, go * 2.0)) * mix(dull, 1.0, smoothstep(0.02, 0.12, max(s.r, max(s.g, s.b)) * max(s.r, max(s.g, s.b))));

        sum += k * s.rgb * s.rgb * 4.0 * solid / max(s.a, 0.004);
        hit += k * solid * t;
        gone += k * solid;
        t += go;

        if (gone > 1.0 - 0.02 * SPARE) break;
    }

    return closed(sum, gone, lampsAt(p + m * hit / max(gone, 0.05)).rgb, m);
}
#endif

#if !defined(WEAK_CARD) && !defined(PHONE)
vec2 drops(highp vec2 p) {
    vec2 sum = vec2(0.0);

    for (int k = 0; k < 2; k++) {
        highp vec2 q = p * (1.6 + 0.7 * float(k)) + float(k) * 17.3;
        highp vec2 i = floor(q);
        highp float t = clock * 1.3 + dice(i) * 13.0;
        vec2 at = vec2(dice(i + floor(t) * 3.0 + 4.0), dice(i + floor(t) * 5.0 + 91.0)) * 0.5 + 0.25;
        vec2 d = fract(q) - at;
        float r = length(d);
        float age = fract(t);
        float ring = r - age * 0.24;

        sum += d / max(r, 0.01) * cos(ring * 90.0) * exp(-ring * ring * 1600.0) * (1.0 - age);
    }

    return sum;
}
#endif
