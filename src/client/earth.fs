vec4 stones(vec2 p, ivec2 wrap, int seed, float share, float low, float high, float round) {
    p *= vec2(wrap);
    vec2 i = floor(p);
    vec4 best = vec4(0.0, 0.0, 0.0, 9.0);

    for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) {
        ivec2 c = ivec2(i) + ivec2(x, y);

        if (rnd(c, wrap, seed + 7) > share) continue;

        vec2 d = p - vec2(c) - 0.2 - 0.6 * rnd2(c, wrap, seed);
        float s = rnd(c, wrap, seed + 5);
        float r = mix(low, high, s * s);
        float turn = rnd(c, wrap, seed + 3) * 6.2831853;
        d = vec2(cos(turn) * d.x + sin(turn) * d.y, (cos(turn) * d.y - sin(turn) * d.x) * mix(1.0, 1.6, rnd(c, wrap, seed + 9))) / r;
        float side = 0.0;

        for (int k = 0; k < 6; k++) {
            float a = (float(k) + 0.7 * rnd(c, wrap, seed + 20 + k)) * 1.0471976;
            side = max(side, dot(d, vec2(cos(a), sin(a))) * mix(1.0, 1.35, rnd(c, wrap, seed + 30 + k)));
        }

        float l = length(d);
        float away = mix(side, l, round);
        best.w = min(best.w, (away - 1.0) * r);

        if (away >= 1.0) continue;

        vec2 lean = rnd2(c, wrap, seed + 40) - 0.5;
        float dome = sqrt(max(1.0 - away * away, 0.0));
        float slab = min((1.0 - away) * 2.4, 0.62 + dot(d, lean) * 0.8);
        float h = r * mix(slab, dome * 0.8, round) * mix(0.55, 1.0, rnd(c, wrap, seed + 11));

        if (h > best.x) best.xyz = vec3(h, rnd(c, wrap, seed + 99), dot(d, lean));
    }

    return best;
}

float rubble(vec2 p, int seed) {
    vec2 warp = 0.008 * vec2(cloud(p, ivec2(20), seed + 1, 3, 0.6), cloud(p, ivec2(20), seed + 2, 3, 0.6));
    float h = 0.0, gain = 1.0;
    ivec2 wrap = ivec2(34);

    for (int k = 0; k < 4; k++) {
        vec4 c = cells(p + warp, wrap, seed + 10 + k, 1.0);
        h += gain * (c.z * 0.9 + 0.5 * smoothstep(0.0, 0.34, c.w) - 0.75);
        gain *= 0.58;
        wrap = ivec2(vec2(wrap) * 1.9);
    }

    return h;
}

vec3 stoneTint(float id, vec3 a, vec3 b, vec3 c) {
    return id < 0.5 ? mix(a, b, id * 2.0) : mix(b, c, id * 2.0 - 1.0);
}

void lay(inout vec3 tone, inout float h, vec4 s, float metres, vec3 colour, float sunk, float speck) {
    float top = s.x * metres;
    float shown = smoothstep(0.0, 0.0012, top - sunk);
    float shade = smoothstep(0.0, 0.35, s.w);

    tone *= mix(0.74, 1.0, smoothstep(-0.02, 0.12, s.w)) * mix(0.95, 1.0, shade);
    tone = mix(tone, colour * (1.0 + 0.10 * speck + 0.10 * s.z), shown);
    h += max(top - sunk, 0.0);
}

vec4 dryEarth(vec2 p) {
    const float span = 2.5;
    float broad = cloud(p, ivec2(5), 2010, 4, 0.6);
    float damp = cloud(p + 0.03 * broad, ivec2(7), 2020, 6, 0.74);
    float grain = cloud(p, ivec2(260), 2035, 2, 0.8);
    float loose = smoothstep(-0.55, 0.45, cloud(p, ivec2(5), 2045, 5, 0.66));
    float clod = rubble(p, 2060);
    vec2 bent = p + 0.007 * vec2(cloud(p, ivec2(26), 2041, 3, 0.7), cloud(p, ivec2(26), 2042, 3, 0.7));
    vec4 plate = cells(bent, ivec2(37), 2050, 1.0);
    float split = (1.0 - smoothstep(0.0, 0.07 + 0.05 * damp, plate.w)) * (1.0 - loose) * step(0.25, rnd(ivec2(plate.z * 977.0, 3), ivec2(4096), 2051));
    float fine = (1.0 - smoothstep(0.0, 0.11, cells(bent, ivec2(83), 2055, 1.0).w)) * (1.0 - loose);
    float h = 0.010 * broad + 0.0062 * clod * mix(0.30, 1.0, loose) + 0.0006 * grain - 0.0046 * split - 0.0015 * fine;
    vec3 tone = mix(vec3(0.43, 0.322, 0.216), vec3(0.645, 0.508, 0.355), clamp(0.56 + 0.34 * damp + 0.44 * clod * mix(0.5, 1.0, loose), -0.1, 1.15));
    tone *= 1.0 + 0.07 * grain;
    tone *= 1.0 - 0.38 * split - 0.13 * fine;
    vec4 a = stones(p, ivec2(83), 2080, 0.14 + 0.24 * loose, 0.14, 0.46, 0.1);
    vec4 b = stones(p, ivec2(33), 2090, 0.07 + 0.13 * loose, 0.12, 0.38, 0.05);
    vec4 c = stones(p, ivec2(12), 2100, 0.12, 0.07, 0.17, 0.05);
    vec3 dark = vec3(0.44, 0.36, 0.28), mid = vec3(0.60, 0.50, 0.385), pale = vec3(0.735, 0.65, 0.535);

    lay(tone, h, a, span / 83.0, stoneTint(a.y, dark, mid, pale), 0.0012, damp);
    lay(tone, h, b, span / 33.0, stoneTint(b.y, dark, mid, pale), 0.0042, damp);
    lay(tone, h, c, span / 12.0, stoneTint(c.y, dark, mid, pale), 0.0085, damp);

    return vec4(tone, h);
}

vec4 gravel(vec2 p) {
    const float span = 2.2;
    float broad = cloud(p, ivec2(3), 2210, 4, 0.55);
    float sift = smoothstep(-0.7, 0.5, cloud(p, ivec2(3), 2215, 5, 0.6));
    float grit = cloud(p, ivec2(190), 2220, 3, 0.8);
    float crumb = cloud(p, ivec2(60), 2225, 3, 0.7);
    float h = 0.012 * broad + 0.0010 * grit + 0.0012 * crumb;
    vec3 tone = mix(vec3(0.47, 0.41, 0.32), vec3(0.60, 0.53, 0.42), 0.5 + 0.5 * broad) * (1.0 + 0.13 * grit + 0.06 * crumb);
    vec3 dark = vec3(0.37, 0.355, 0.33), mid = vec3(0.585, 0.53, 0.44), pale = vec3(0.79, 0.745, 0.655);
    vec4 a = stones(p, ivec2(128), 2230, 0.55 + 0.40 * sift, 0.20, 0.52, 0.4);
    vec4 b = stones(p, ivec2(71), 2240, 0.30 + 0.50 * sift, 0.20, 0.52, 0.35);
    vec4 c = stones(p, ivec2(38), 2250, 0.10 + 0.42 * sift, 0.18, 0.48, 0.3);
    vec4 d = stones(p, ivec2(17), 2260, 0.15 * sift, 0.14, 0.36, 0.3);

    lay(tone, h, a, span / 128.0, stoneTint(a.y, dark, mid, pale), 0.0004, grit);
    lay(tone, h, b, span / 71.0, stoneTint(b.y, dark, mid, pale), 0.0010, grit);
    lay(tone, h, c, span / 38.0, stoneTint(c.y, dark, mid, pale), 0.0020, grit);
    lay(tone, h, d, span / 17.0, stoneTint(d.y, dark, mid, pale), 0.0040, grit);

    return vec4(tone, h);
}

vec4 dirt(vec2 p) {
    const float span = 2.5;
    float broad = cloud(p, ivec2(4), 2410, 4, 0.6);
    float patchy = cloud(p + 0.03 * broad, ivec2(6), 2420, 6, 0.76);
    float grain = cloud(p, ivec2(300), 2425, 2, 0.8);
    float worn = smoothstep(-0.5, 0.5, cloud(p, ivec2(5), 2430, 5, 0.66));
    float clod = rubble(p, 2440);
    float h = 0.010 * broad + 0.0042 * clod * (1.0 - 0.72 * worn) + 0.0016 * patchy + 0.0005 * grain;
    vec3 tone = mix(vec3(0.60, 0.45, 0.31), vec3(0.79, 0.62, 0.445), clamp(0.52 + 0.32 * patchy + 0.34 * clod * (1.0 - 0.6 * worn), -0.1, 1.1));
    tone *= 1.0 + 0.07 * grain;
    vec4 a = stones(p, ivec2(90), 2450, 0.13, 0.14, 0.44, 0.1);
    vec4 b = stones(p, ivec2(27), 2460, 0.06, 0.10, 0.28, 0.15);
    vec3 dark = vec3(0.50, 0.38, 0.28), mid = vec3(0.68, 0.55, 0.41), pale = vec3(0.82, 0.71, 0.56);

    lay(tone, h, a, span / 90.0, stoneTint(a.y, dark, mid, pale), 0.0016, patchy);
    lay(tone, h, b, span / 27.0, stoneTint(b.y, dark, mid, pale), 0.0050, patchy);

    return vec4(tone, h);
}

vec4 sand(vec2 p) {
    const float span = 2.6;
    vec2 warp = 0.06 * vec2(cloud(p, ivec2(3), 2611, 3, 0.5), cloud(p, ivec2(3), 2612, 3, 0.5));
    float broad = cloud(p, ivec2(2), 2610, 4, 0.5);
    float gate = smoothstep(-0.35, 0.55, cloud(p + warp, ivec2(3), 2615, 3, 0.55));
    float phase = (p.y + warp.y * 1.3) * 17.0 + (p.x + warp.x) * 4.0 + 0.55 * cloud(p, ivec2(7), 2620, 3, 0.5);
    float wave = abs(fract(phase) * 2.0 - 1.0);
    wave = wave * wave * (3.0 - 2.0 * wave);
    float grain = cloud(p, ivec2(340), 2630, 2, 0.9);
    float lump = cloud(p, ivec2(38), 2635, 4, 0.66);
    float h = 0.014 * broad + 0.0095 * wave * gate + 0.0009 * grain + 0.0040 * lump;
    vec3 tone = mix(vec3(0.57, 0.505, 0.375), vec3(0.71, 0.645, 0.49), 0.5 + 0.10 * broad + 0.16 * lump + 0.30 * (wave - 0.5) * gate);
    tone *= 1.0 + 0.10 * grain + 0.045 * lump;
    vec4 a = stones(p, ivec2(74), 2640, 0.03, 0.10, 0.34, 0.6);
    vec4 b = stones(p, ivec2(23), 2650, 0.02, 0.10, 0.24, 0.6);

    lay(tone, h, a, span / 74.0, stoneTint(a.y, vec3(0.42, 0.37, 0.29), vec3(0.66, 0.60, 0.48), vec3(0.86, 0.82, 0.72)), 0.0012, grain);
    lay(tone, h, b, span / 23.0, stoneTint(b.y, vec3(0.47, 0.42, 0.34), vec3(0.64, 0.58, 0.47), vec3(0.83, 0.79, 0.69)), 0.0050, grain);

    return vec4(tone, h);
}

float presses(vec2 p, ivec2 wrap, int seed, float share, float low, float high) {
    p *= vec2(wrap);
    vec2 i = floor(p);
    float h = 0.0;

    for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) {
        ivec2 c = ivec2(i) + ivec2(x, y);

        if (rnd(c, wrap, seed + 7) > share) continue;

        vec2 d = p - vec2(c) - 0.15 - 0.7 * rnd2(c, wrap, seed);
        float a = rnd(c, wrap, seed + 3) * 6.2831853;
        d = vec2(cos(a) * d.x + sin(a) * d.y, (cos(a) * d.y - sin(a) * d.x) * mix(1.5, 2.4, rnd(c, wrap, seed + 9)));
        float l = length(d) / mix(low, high, rnd(c, wrap, seed + 5));
        float gone = 1.0 - smoothstep(1.1, 2.0, l);
        h += (0.20 * exp(-9.0 * (l - 1.05) * (l - 1.05)) - (1.0 - smoothstep(0.30, 1.10, l))) * gone * mix(0.35, 1.0, rnd(c, wrap, seed + 11));
    }

    return h;
}

vec4 snowfall(vec2 p, float trodden) {
    vec2 soft = vec2(perlin(p, ivec2(9), 2811), perlin(p, ivec2(9), 2812));
    vec2 torn = vec2(cloud(p, ivec2(48), 2813, 3, 0.7), cloud(p, ivec2(48), 2814, 3, 0.7));
    float broad = cloud(p, ivec2(3), 2810, 3, 0.45);
    float lump = cloud(p + 0.010 * soft, ivec2(12), 2820, 3, 0.55);
    float gate = smoothstep(-0.5, 0.6, cloud(p, ivec2(3), 2825, 2, 0.5));
    float phase = p.y * 11.0 + p.x * 3.0 + 0.55 * perlin(p, ivec2(4), 2830) + 0.24 * perlin(p, ivec2(9), 2831);
    float wave = fract(phase);
    wave = smoothstep(0.0, 0.72, wave) * (1.0 - smoothstep(0.72, 1.0, wave));
    float grain = cloud(p, ivec2(120), 2850, 4, 0.86);
    float sugar = cloud(p, ivec2(40), 2855, 4, 0.72);
    float step_ = 0.7 * presses(p + 0.006 * soft + 0.006 * torn, ivec2(10), 2840, 1.0, 0.34, 0.50) + 0.7 * presses(p + 0.006 * soft + 0.007 * torn, ivec2(8), 2845, 0.9, 0.30, 0.46);
    vec4 crumb = stones(p + 0.0015 * torn, ivec2(76), 2860, mix(0.07, 0.42, trodden), 0.10, 0.46, 0.85);
    vec4 chunk = stones(p + 0.002 * torn, ivec2(31), 2865, mix(0.02, 0.16, trodden), 0.08, 0.36, 0.6);
    float h = 0.030 * broad + 0.0085 * lump + 0.0115 * wave * gate * (1.0 - trodden) + 0.0021 * sugar + 0.0010 * grain + 0.020 * step_ * mix(0.10, 1.0, trodden) + crumb.x * 0.026 + chunk.x * 0.060;
    float lit = 0.62 + 0.14 * broad + 0.14 * lump + 0.34 * (wave - 0.4) * gate * (1.0 - trodden) + 0.34 * step_ * mix(0.15, 1.0, trodden) + 0.08 * sugar;
    vec3 tone = mix(vec3(0.72, 0.785, 0.865), vec3(0.955, 0.958, 0.960), clamp(lit, 0.0, 1.0));
    tone *= 1.0 + 0.040 * grain;

    return vec4(tone, h);
}

vec4 earth(vec2 p) {
    if (kind == 0) return snowfall(p, 0.0);
    if (kind == 1) return snowfall(p, 1.0);
    if (kind == 2) return gravel(p);
    if (kind == 3) return dryEarth(p);
    if (kind == 4) return dirt(p);

    return sand(p);
}

void main() {
    made = earth(at);
}
