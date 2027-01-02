vec3 plaster(vec2 p) {
    vec2 warp = 0.05 * vec2(perlin(p, ivec2(3), 11), perlin(p, ivec2(3), 12));
    float broad = cloud(p + warp, ivec2(4), 20, 3, 0.55);
    float stroke = 0.0;

    for (int k = 0; k < 2; k++) {
        vec4 c = cells(p + warp * 0.6, ivec2(5 + 2 * k), 40 + k, 0.9);
        float a = c.z * 6.2831853;
        vec2 dir = vec2(cos(a), sin(a));
        vec2 q = p + 0.025 * vec2(perlin(p, ivec2(7), 43), perlin(p, ivec2(7), 44));
        float lines = perlin(vec2(dot(q, vec2(-dir.y, dir.x)) * 1.0, dot(q, dir) * 0.06) + c.z * 9.0, ivec2(64), 50 + k);
        stroke += lines * smoothstep(0.0, 0.25, c.w);
        stroke -= 1.1 * (1.0 - smoothstep(0.0, 0.05, c.w)) * (c.z - 0.3);
    }

    float grit = cloud(p, ivec2(64), 60, 4, 0.9);
    float hole = pits(p, ivec2(48), 70, 0.22, 0.05, 0.20);
    float h = 0.25 * broad + 0.42 * stroke + 0.40 * grit - 0.9 * hole;
    float tone = 0.02 * cloud(p + warp, ivec2(3), 90, 5, 0.6) + 0.05 * stroke + 0.14 * grit - 0.22 * hole;

    return vec3(h, tone, 0.10 * grit - 0.12 * broad);
}

vec3 concrete(vec2 p) {
    float broad = cloud(p, ivec2(3), 120, 4, 0.5);
    float sand = cloud(p, ivec2(80), 130, 4, 0.9);
    float hole = max(pits(p, ivec2(22), 140, 0.42, 0.04, 0.26), 0.7 * pits(p, ivec2(60), 145, 0.35, 0.10, 0.32));
    float stone = cells(p, ivec2(70), 150, 1.0).z;
    float split = crack(p, ivec2(3), 160, 0.010);
    float h = 0.7 * broad + 0.36 * sand - 1.5 * hole - 1.0 * split;
    float damp = cloud(p + 0.06 * broad, ivec2(4), 170, 5, 0.62);

    return vec3(h, 0.15 * damp + 0.14 * sand - 0.5 * hole - 0.5 * split + 0.05 * (stone - 0.5), 0.16 * damp + 0.1 * sand);
}

vec3 stone(vec2 p) {
    vec2 warp = 0.045 * vec2(cloud(p, ivec2(4), 211, 3, 0.5), cloud(p, ivec2(4), 212, 3, 0.5));
    float broad = cloud(p + warp, ivec2(3), 220, 6, 0.52);
    vec4 facet = cells(p + warp, ivec2(6), 230, 1.0);
    vec4 chip = cells(p + warp * 1.6, ivec2(17), 235, 1.0);
    float worn = ridge(p + warp, ivec2(7), 240, 4, 0.5);
    float grit = cloud(p, ivec2(60), 250, 4, 0.9);
    float hole = max(pits(p + warp * 0.3, ivec2(34), 260, 0.5, 0.05, 0.36), 0.6 * pits(p, ivec2(80), 265, 0.5, 0.10, 0.34));
    float split = crack(p, ivec2(4), 270, 0.022);
    float h = 2.0 * broad + 1.3 * (facet.z - 0.5) * smoothstep(0.0, 0.3, facet.w) + 0.8 * (chip.z - 0.5) * smoothstep(0.0, 0.25, chip.w) - 1.0 * worn + 0.56 * grit - 1.3 * hole - 2.2 * split;
    float fleck = smoothstep(0.80, 0.86, cells(p, ivec2(120), 280, 1.0).z) - smoothstep(0.16, 0.10, cells(p, ivec2(95), 285, 1.0).z);
    float mineral = cloud(p + warp * 2.0, ivec2(3), 290, 6, 0.66);

    return vec3(h, 0.20 * mineral + 0.19 * grit + 0.13 * fleck - 0.42 * hole - 0.65 * split + 0.10 * broad, 0.12 * grit + 0.1 * mineral);
}

vec4 knot(vec2 p, ivec2 wrap, int seed) {
    vec2 q = p * vec2(wrap);
    vec2 i = floor(q);
    vec2 bend = vec2(0.0);
    float core = 0.0, ring = 0.0;

    for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) {
        ivec2 c = ivec2(i) + ivec2(x, y);

        if (rnd(c, wrap, seed + 7) > 0.34) continue;

        vec2 d = q - vec2(c) - 0.25 - 0.5 * rnd2(c, wrap, seed);
        float l = length(d / vec2(wrap) * vec2(1.0, 0.62)) / mix(0.010, 0.024, rnd(c, wrap, seed + 5));
        bend.x += d.x * exp(-l * l * 0.22) * 1.15;
        core = max(core, 1.0 - smoothstep(0.75, 1.0, l));
        ring = max(ring, exp(-l * 0.9) * (0.5 + 0.5 * sin(l * 21.0)));
    }

    return vec4(bend, core, ring);
}

vec3 timber(vec2 p, float aged) {
    vec4 k = knot(p, ivec2(4, 3), 310);
    vec2 q = p - vec2(k.x / 4.0, 0.0);
    q.x += 0.012 * perlin(p, ivec2(4, 2), 320) + 0.004 * perlin(p, ivec2(9, 5), 321);
    float year = value(vec2(q.x, p.y), ivec2(26, 1), 330) + 0.6 * value(vec2(q.x, p.y), ivec2(61, 2), 331);
    float fibre = value(q, ivec2(150, 5), 340) + 0.75 * value(q, ivec2(330, 11), 341) + 0.4 * value(q, ivec2(500, 27), 342);
    float late = smoothstep(0.15, 0.8, year);
    float open = smoothstep(0.52, 0.86, value(q, ivec2(120, 4), 350) * 0.75 + 0.45 * value(q, ivec2(40, 3), 351));
    float deep = smoothstep(0.62, 0.80, value(q + vec2(0.003 * perlin(p, ivec2(30, 30), 353), 0.0), ivec2(30, 2), 352)) * smoothstep(0.1, 0.5, value(p, ivec2(7, 3), 354));
    float tooth = cloud(p, ivec2(190, 46), 345, 2, 0.9);
    float h = 0.10 * tooth + mix(0.12, 0.30, aged) * late + mix(0.10, 0.30, aged) * fibre - aged * (0.9 * open + 1.1 * deep) + 0.35 * k.z * aged + 0.12 * k.w;
    float tone = 0.08 * tooth - 0.05 * late + 0.13 * fibre - mix(0.08, 0.20, aged) * open - 0.20 * aged * deep - 0.10 * k.z - 0.06 * k.w + 0.05 * cloud(p, ivec2(5, 2), 360, 3, 0.5);

    return vec3(h, tone, 0.12 * fibre + 0.14 * open - 0.10 * late);
}

vec3 paintedWood(vec2 p) {
    vec3 under = timber(p, 0.8);
    float brush = value(p + vec2(0.004 * perlin(p, ivec2(5), 401), 0.0), ivec2(210, 17), 402) + 0.6 * value(p, ivec2(95, 11), 403);
    float tooth = cloud(p, ivec2(120, 44), 405, 3, 0.9);
    float drip = cloud(p, ivec2(6, 3), 410, 3, 0.5);
    float check = smoothstep(0.66, 0.9, value(p, ivec2(75, 9), 420) * 0.7 + 0.5 * value(p, ivec2(23, 4), 421));
    float h = 0.34 * under.x + 0.12 * tooth + 0.14 * brush + 0.25 * drip - 0.8 * check;

    return vec3(h, 0.10 * tooth + 0.05 * brush + 0.07 * drip + 0.10 * under.y - 0.30 * check, 0.20 * brush + 0.22 * drip + 0.15 * check);
}

vec3 paintedMetal(vec2 p) {
    float dent = cloud(p, ivec2(3), 510, 2, 0.4);
    float peel = cloud(p, ivec2(130), 520, 2, 0.5);
    float line = max(scratches(p, ivec2(7), 530, 0.55, 0.010, 6.0), 0.6 * scratches(p, ivec2(15), 535, 0.5, 0.016, 6.0));
    float chip = smoothstep(0.80, 0.90, ridge(p, ivec2(9), 540, 4, 0.55)) * smoothstep(0.35, 0.75, cloud(p, ivec2(4), 545, 3, 0.5));
    float grime = cloud(p, ivec2(4), 550, 5, 0.6);
    float run = value(p, ivec2(70, 2), 560) * 0.6 + value(p, ivec2(23, 1), 561) * 0.6;

    return vec3(1.1 * dent + 0.08 * peel - 0.30 * line - 0.35 * chip, 0.055 * peel + 0.09 * grime + 0.05 * run + 0.22 * line - 0.40 * chip, 0.34 * grime + 0.16 * run + 0.25 * line + 0.6 * chip);
}

vec3 steel(vec2 p) {
    float dent = cloud(p, ivec2(4), 610, 2, 0.5);
    float brush = value(p, ivec2(6, 420), 620) + 0.7 * value(p, ivec2(3, 200), 621);
    float line = max(scratches(p, ivec2(8), 630, 0.7, 0.010, 6.0), 0.6 * scratches(p, ivec2(19), 635, 0.6, 0.016, 6.0));
    float stain = cloud(p + 0.05 * dent, ivec2(3), 640, 6, 0.62);
    float spot = pits(p, ivec2(40), 650, 0.25, 0.06, 0.28);

    return vec3(0.8 * dent + 0.05 * brush - 0.28 * line - 0.3 * spot, 0.14 * stain + 0.05 * brush + 0.22 * line - 0.30 * spot, 0.42 * stain + 0.12 * brush + 0.3 * spot);
}

vec3 rust(vec2 p) {
    vec2 warp = 0.05 * vec2(cloud(p, ivec2(5), 711, 3, 0.5), cloud(p, ivec2(5), 712, 3, 0.5));
    float bloom = cloud(p + warp, ivec2(4), 720, 6, 0.62);
    vec4 flake = cells(p + warp, ivec2(13), 730, 1.0);
    float lift = (flake.z - 0.5) * smoothstep(0.0, 0.16, flake.w) * smoothstep(-0.3, 0.5, bloom);
    float grain = cloud(p, ivec2(80), 740, 4, 0.8);
    float hole = pits(p, ivec2(48), 750, 0.5, 0.08, 0.38);
    float run = value(p, ivec2(44, 2), 760);

    return vec3(0.9 * bloom + 1.2 * lift + 0.38 * grain - 0.9 * hole, 0.30 * bloom + 0.18 * grain + 0.14 * lift - 0.25 * hole + 0.09 * run, 0.14 * bloom + 0.1 * grain);
}

vec3 clay(vec2 p) {
    float turn = value(p + vec2(0.0, 0.003 * perlin(p, ivec2(5), 801)), ivec2(2, 58), 810) + 0.6 * value(p, ivec2(4, 130), 811);
    float broad = cloud(p, ivec2(3), 820, 3, 0.5);
    float grit = cloud(p, ivec2(70), 830, 4, 0.9);
    float hole = pits(p, ivec2(30), 840, 0.10, 0.04, 0.15);
    float salt = smoothstep(0.1, 1.1, cloud(p + 0.04 * broad, ivec2(3), 850, 4, 0.5));
    float speck = smoothstep(0.90, 0.95, cells(p, ivec2(85), 860, 1.0).z);

    return vec3(0.34 * turn + 0.5 * broad + 0.28 * grit - 0.45 * hole, 0.05 * turn + 0.08 * broad + 0.13 * grit - 0.14 * hole + 0.14 * salt - 0.06 * speck, 0.12 * grit + 0.34 * salt);
}

vec3 cloth(vec2 p) {
    const float threads = 76.0;
    vec2 q = p * threads + 0.20 * vec2(perlin(p, ivec2(9), 901), perlin(p, ivec2(9), 902));
    vec2 c = floor(q);
    vec2 f = fract(q) - 0.5;
    ivec2 wrap = ivec2(76);
    bool over = mod(c.x + c.y, 2.0) < 0.5;
    float a = over ? f.x : f.y;
    float b = over ? f.y : f.x;
    float fat = 0.44 + 0.10 * (rnd(ivec2(over ? c.x : c.y, 3), wrap, 910) - 0.5);
    float round_ = sqrt(max(1.0 - pow(abs(a) / fat, 2.0), 0.0)) * cos(b * 2.4);
    float twist = sin((a * 2.6 + b) * 9.0 + rnd(ivec2(c), wrap, 911) * 2.0);
    float fuzz = cloud(p, ivec2(190), 920, 2, 0.8);
    float slack = cloud(p, ivec2(3), 930, 3, 0.5);
    float yarn = rnd(ivec2(over ? c.x : c.y, over ? 1 : 2), wrap, 940) - 0.5;

    return vec3(0.75 * round_ + 0.07 * twist + 0.10 * fuzz + 0.5 * slack, 0.42 * (round_ - 0.6) + 0.12 * yarn + 0.05 * twist + 0.05 * fuzz, 0.08 * fuzz);
}

vec3 straw(vec2 p) {
    float h = -1.0, tone = 0.0;

    for (int k = 0; k < 5; k++) {
        ivec2 wrap = ivec2(34 + 7 * k, 2 + k % 3);
        vec2 q = p + vec2(0.012 * perlin(p, ivec2(3 + k, 4), 1001 + k) + float(k) * 0.37, float(k) * 0.21);
        q *= vec2(wrap);
        q.y += rnd(ivec2(floor(q.x), 0), wrap, 1010 + k) * float(wrap.y);
        ivec2 c = ivec2(floor(q));
        vec2 f = fract(q);
        float s = rnd(c, wrap, 1020 + k);
        float w = mix(0.28, 0.48, s);
        float across = abs(f.x - 0.5) / w;
        float body = sqrt(max(1.0 - across * across, 0.0));
        float high = body + 0.7 * rnd(c, wrap, 1030 + k) + 0.35 * float(k) - 0.6 * smoothstep(0.46, 0.5, abs(f.y - 0.5));

        if (body > 0.0 && high > h) {
            h = high;
            tone = (s - 0.5) * 0.5 + 0.32 * (body - 0.7) + 0.10 * value(p, ivec2(300, 9), 1040);
        }
    }

    return vec3(0.9 * h, tone - 0.34 * (1.0 - smoothstep(0.6, 1.9, h)), 0.0);
}

vec3 snow(vec2 p) {
    float drift = cloud(p, ivec2(3), 1101, 4, 0.5);
    vec2 wind = p + vec2(0.0, 0.05 * drift);
    float crust = smoothstep(-0.1, 0.5, cloud(wind, ivec2(4, 11), 1110, 4, 0.55));
    float grain = cloud(p, ivec2(140), 1120, 3, 0.9);
    float clump = cloud(p, ivec2(34), 1130, 3, 0.6);

    return vec3(1.9 * drift + 0.9 * crust + 0.20 * grain + 0.30 * clump, 0.035 * drift + 0.025 * crust + 0.06 * grain, -0.14 * crust + 0.2 * grain);
}

vec3 rubber(vec2 p) {
    float dent = cloud(p, ivec2(4), 1201, 3, 0.5);
    float skin = cloud(p, ivec2(150), 1210, 2, 0.8);
    float line = scratches(p, ivec2(10), 1220, 0.6, 0.014, 6.0);
    float dust = cloud(p, ivec2(5), 1230, 5, 0.62);

    return vec3(0.45 * dent + 0.13 * skin - 0.2 * line, 0.12 * dust + 0.09 * skin + 0.2 * line, 0.25 * dust + 0.1 * skin);
}

vec3 surface(vec2 p) {
    if (kind == 0) return plaster(p);
    if (kind == 1) return concrete(p);
    if (kind == 2) return stone(p);
    if (kind == 3) return timber(p, 1.0);
    if (kind == 4) return paintedWood(p);
    if (kind == 5) return paintedMetal(p);
    if (kind == 6) return steel(p);
    if (kind == 7) return rust(p);
    if (kind == 8) return clay(p);
    if (kind == 9) return cloth(p);
    if (kind == 10) return straw(p);
    if (kind == 11) return snow(p);

    return rubber(p);
}

void main() {
    made = vec4(surface(at), 1.0);
}
