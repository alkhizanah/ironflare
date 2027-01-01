
uniform highp vec4 wound[12];

highp float woundHash(highp vec3 p) {
    p = fract(p * vec3(0.1031, 0.1030, 0.0973));
    p += dot(p, p.yzx + 33.33);
    return fract((p.x + p.y) * p.z);
}

float woundNoise(highp vec3 p) {
    highp vec3 i = floor(p);
    highp vec3 f = p - i;
    f = f * f * (3.0 - 2.0 * f);
    vec4 low = vec4(woundHash(i), woundHash(i + vec3(1, 0, 0)), woundHash(i + vec3(0, 1, 0)), woundHash(i + vec3(1, 1, 0)));
    vec4 top = vec4(woundHash(i + vec3(0, 0, 1)), woundHash(i + vec3(1, 0, 1)), woundHash(i + vec3(0, 1, 1)), woundHash(i + vec3(1, 1, 1)));
    vec4 m = mix(low, top, f.z);
    vec2 r = mix(m.xz, m.yw, f.x);
    return mix(r.x, r.y, f.y);
}

vec4 woundCell(highp vec2 p, float seed) {
    highp vec2 i = floor(p);
    highp vec2 f = p - i;
    float near = 8.0, next = 8.0;
    vec2 own = vec2(0.0);
    for (int y = -1; y <= 1; y++) {
        for (int x = -1; x <= 1; x++) {
            vec2 g = vec2(float(x), float(y));
            highp vec3 k = vec3(i + g, seed);
            vec2 h = vec2(woundHash(k), woundHash(k + 17.3));
            float d = length(g + 0.15 + 0.7 * h - f);
            if (d < near) { next = near; near = d; own = h; }
            else next = min(next, d);
        }
    }
    return vec4(near, next - near, own);
}

void woundOn(int k, inout vec3 base, inout float rough, inout vec3 n, inout vec3 ember, inout float gone) {
    highp vec4 a = wound[k * 3];
    if (a.w <= 0.0) return;
    highp vec3 q = worldPos - a.xyz;
    if (dot(q, q) > 0.13) return;

    highp vec4 b = wound[k * 3 + 1], c = wound[k * 3 + 2];
    vec3 along = b.xyz, outward = c.xyz, side = cross(outward, along);
    float seed = floor(b.w), span = b.w - seed;
    int tone = int(floor(c.w));
    float t = fract(c.w), age = t * a.w;
    highp vec3 p = vec3(dot(q, along), dot(q, side), dot(q, outward));
    float front = smoothstep(-0.10, 0.30, dot(n, outward)) * (1.0 - smoothstep(0.10, 0.18, abs(p.z)));
    if (front <= 0.0) return;

    highp vec3 s = p + seed * 3.17;
    float low = woundNoise(s * 27.0), fine = woundNoise(s * 95.0);
    float x = p.x / span, taper = max(0.0, 1.0 - x * x);
    float fade = 1.0 - smoothstep(0.70, 1.0, t);
    float quick = smoothstep(0.0, 0.07, age);
    float open = (0.0022 + 0.0068 * taper) * quick;
    float c0 = abs(p.y + 0.013 * (low - 0.5) + 0.005 * (fine - 0.5));
    float slit = (1.0 - smoothstep(open * 0.55, open + 0.0012, c0)) * smoothstep(0.0, 0.16, taper) * front;
    float d = length(vec2(max(abs(p.x) - span * 0.78, 0.0), p.y));

    if (tone == 5) {
        float reach = 0.112 * (1.0 - exp(-age * 4.5));
        vec4 cell = woundCell(p.xy * vec2(46.0, 34.0) + 0.7 * low, seed);
        float feather = woundNoise(vec3(p.x * 150.0 + 40.0 * low, p.y * 34.0, seed));
        float leaves = smoothstep(0.60, 0.98, t);
        float kept = smoothstep(leaves - 0.10, leaves, 0.98 * cell.z + 0.03);
        kept = mix(1.0, kept, step(0.0001, leaves));
        float e = reach - d * (0.72 + 0.62 * low) - 0.010 * fine;
        float ice = smoothstep(0.0, 0.018, e) * front * kept;
        float hoar = smoothstep(-0.030, 0.0, e) * smoothstep(0.52, 0.66, fine) * front * kept;
        float crack = 1.0 - smoothstep(0.02, 0.09, cell.y);
        float vein = 1.0 - smoothstep(0.0, 0.035, abs(woundNoise(s * vec3(20.0, 46.0, 20.0)) - 0.5));
        float pane = 0.35 + 0.65 * cell.w;
        float edge = (1.0 - smoothstep(0.0, 0.022, e));
        vec3 through = base * mix(vec3(0.84, 0.98, 1.06), vec3(0.56, 0.84, 0.98), pane) + vec3(0.008, 0.026, 0.040) * pane;
        float white_ = clamp(0.30 * crack * feather + 0.20 * vein * feather + 0.18 * edge, 0.0, 0.42);
        through = mix(through, vec3(0.48, 0.78, 0.94), white_);
        through = mix(through, vec3(0.03, 0.13, 0.22), slit * 0.8);
        base = mix(base, through, ice);
        base = mix(base, vec3(0.46, 0.72, 0.88), hoar * 0.22);
        rough = mix(rough, 0.13 + 0.40 * white_, ice);
        n = normalize(n + (along * (cell.z - 0.5) + side * (cell.w - 0.5)) * (0.60 * ice));
        ember += vec3(0.004, 0.020, 0.034) * (ice * (1.0 - white_));
    } else if (tone == 1) {
        float reach = 0.082 * (1.0 - exp(-age * 2.6));
        float cool = exp(-age * 0.75);
        float e = reach - d * (0.65 + 0.75 * low) - 0.012 * fine;
        float burnt = smoothstep(0.0, 0.020, e) * front;
        float rim = (1.0 - smoothstep(0.0, 0.0065, abs(e))) * smoothstep(0.30, 0.62, fine) * front;
        float vein = smoothstep(0.86, 0.98, 1.0 - abs(2.0 * woundNoise(s * 58.0) - 1.0)) * burnt;
        base = mix(base, base * 0.05 + vec3(0.012, 0.009, 0.008) + 0.035 * smoothstep(0.62, 0.9, fine), burnt * fade);
        base *= 1.0 - 0.45 * smoothstep(-0.05, 0.0, e) * front * fade;
        rough = mix(rough, 0.95, burnt);
        ember += vec3(2.6, 0.62, 0.07) * (rim * cool * fade);
        ember += vec3(1.9, 0.34, 0.03) * (vein * cool * fade * (0.55 + 0.45 * low));
        ember += mix(vec3(4.2, 1.9, 0.55), vec3(1.5, 0.17, 0.012), smoothstep(0.0, 1.3, age)) * (slit * exp(-age * 0.42) * fade * (0.6 + 0.6 * fine));
    } else if (tone == 0) {
        float cool = exp(-age * 0.85);
        float burnt = (1.0 - smoothstep(0.004, 0.044, d + 0.016 * (low - 0.5))) * front;
        float glass = (1.0 - smoothstep(0.008, 0.017, c0)) * smoothstep(0.0, 0.2, taper) * front;
        base = mix(base, vec3(0.02, 0.025, 0.035), burnt * 0.85 * fade);
        rough = mix(rough, 0.18, glass);
        ember += mix(vec3(0.10, 0.75, 1.5), vec3(1.8, 2.6, 3.0), cool * cool) * (slit * (0.25 + cool) * fade);
        ember += vec3(0.02, 0.32, 0.62) * (burnt * cool * cool * 0.75);
    } else if (tone == 2 || tone == 4 || tone == 9) {
        vec3 level = normalize(cross(outward, vec3(0.0, 1.0, 0.0)) + vec3(0.0001));
        highp float across = dot(q, level), fall = -q.y;
        float line = woundNoise(vec3(across * 74.0, seed, 3.0));
        float slow = 1.0 - exp(-age * 1.1);
        float long_ = (0.05 + 0.24 * line * line) * slow * smoothstep(0.42, 0.66, line);
        float run = (1.0 - smoothstep(long_ - 0.012, long_, fall)) * smoothstep(-0.015, 0.0, fall) * smoothstep(0.44, 0.56, line) * (1.0 - smoothstep(span * 0.7, span, abs(across)));
        float spread = tone == 2 ? 0.125 : tone == 4 ? 0.060 : 0.118;
        float e = spread * (1.0 - exp(-age * 5.0)) - d * (0.50 + 1.05 * low) - 0.014 * fine;
        float pool = smoothstep(0.0, tone == 2 ? 0.030 : 0.005, e);
        float wet = max(pool, run) * front;
        if (tone == 2) {
            wet *= 1.0 - smoothstep(0.45, 1.0, t);
            base *= 1.0 - 0.50 * wet;
            base = mix(base, vec3(0.03, 0.15, 0.21), 0.42 * wet);
            float shine = smoothstep(0.60, 0.72, woundNoise(vec3(p.x * 34.0, p.y * 90.0 - age * 3.0, seed))) * wet;
            ember += vec3(0.035, 0.075, 0.095) * shine;
            rough = mix(rough, 0.34, wet);
            n = normalize(n + (along * (woundNoise(s * 30.0 + vec3(0.0, age * 3.0, 0.0)) - 0.5) + side * (low - 0.5)) * (0.07 * wet));
            ember += vec3(0.06, 0.22, 0.28) * (slit * exp(-age * 2.5));
        } else if (tone == 4) {
            vec4 cell = woundCell(p.xy * 62.0 + vec2(0.0, 0.12 * sin(age * 2.0)), seed);
            float bead = 1.0 - smoothstep(0.12, 0.42, cell.x);
            wet *= fade;
            base = mix(base, mix(vec3(0.006, 0.055, 0.026), vec3(0.045, 0.30, 0.12), 0.14 + 0.80 * bead * cell.z + 0.25 * (fine - 0.5)), wet * 0.93);
            base = mix(base, vec3(0.003, 0.016, 0.008), slit * fade);
            rough = mix(rough, 0.33, wet);
            n = normalize(n + (along * (cell.z - 0.5) + side * (cell.w - 0.5)) * (0.35 * bead * wet));
            ember += vec3(0.004, 0.050, 0.022) * (wet * (0.25 + 0.55 * bead)) + vec3(0.16, 0.30, 0.04) * (wet * smoothstep(0.80, 0.98, cell.w) * smoothstep(0.55, 0.95, bead));
        } else {
            wet *= fade;
            base = mix(base, vec3(0.010, 0.010, 0.016), wet * 0.97);
            rough = mix(rough, mix(0.55, 0.85, smoothstep(0.0, 1.6, age)), wet);
            gone = max(gone, 0.55 * wet);
        }
    } else if (tone == 3) {
        float alive = 1.0 - smoothstep(0.55, 1.0, t);
        float e = 0.078 * (1.0 - exp(-age * 6.0)) * alive - d * (0.55 + 0.95 * low) - 0.010 * fine;
        float hole = smoothstep(0.0, 0.003, e) * front * smoothstep(0.0, 0.06, alive);
        float rim = (1.0 - smoothstep(0.0, 0.0085, abs(e))) * front * alive;
        float reach = (1.0 - smoothstep(0.02, 0.14, d)) * alive * front;
        float wisp = (1.0 - smoothstep(0.0, 0.055, abs(woundNoise(s * vec3(17.0, 34.0, 17.0) - vec3(0.0, age * 0.8, 0.0)) - 0.5))) * reach;
        gone = max(gone, hole);
        base *= 1.0 - 0.72 * max(wisp, reach * 0.5);
        ember += vec3(0.95, 0.20, 2.5) * (rim * (0.55 + 0.6 * fine)) + vec3(0.20, 0.03, 0.55) * wisp;
    } else if (tone == 6) {
        vec2 path = vec2(p.x - clamp(p.x, -span * 0.7, span * 0.7), p.y);
        vec2 ray = path / max(d, 0.0001);
        float bent = d + 0.018 * (low - 0.5);
        float stem = abs(woundNoise(vec3(ray * 2.6 + p.x * 9.0, bent * 13.0 + seed)) - 0.5);
        float twig = abs(woundNoise(vec3(ray * 5.4 + p.x * 21.0, bent * 30.0 + seed * 2.0)) - 0.5);
        float reach = 0.165 * (1.0 - exp(-age * 16.0)) * (0.62 + 0.76 * low);
        float inside = (1.0 - smoothstep(reach * 0.55, reach, d)) * front;
        float thin = 0.030 * (1.0 - 0.6 * d / 0.17);
        float fern = max(1.0 - smoothstep(thin * 0.45, thin, stem), 0.75 * (1.0 - smoothstep(0.012, 0.034, twig)) * smoothstep(0.012, 0.05, d)) * inside;
        float singe = max((1.0 - smoothstep(0.03, 0.13, stem)) * inside * 0.55, (1.0 - smoothstep(0.006, 0.040, d + 0.014 * (low - 0.5))) * front);
        float cool = exp(-age * 2.2), slow = exp(-age * 1.15);
        base = mix(base, base * 0.10 + vec3(0.010, 0.009, 0.008), singe * 0.85 * fade);
        rough = mix(rough, 0.92, singe * fade);
        ember += mix(vec3(0.60, 0.20, 0.02), vec3(3.4, 2.7, 1.1), cool) * (fern * slow * fade);
        ember += mix(vec3(0.90, 0.36, 0.04), vec3(3.8, 3.1, 1.5), cool) * (slit * slow * fade);
        ember += vec3(0.30, 0.22, 0.05) * (inside * cool * cool);
    } else if (tone == 7) {
        vec4 cell = woundCell(p.xy * vec2(25.0, 33.0), seed);
        float when_ = 0.55 * cell.w + 6.0 * d;
        float grown = smoothstep(when_, when_ + 0.30, age * 1.6);
        float leaves = smoothstep(0.60, 1.0, t);
        float shape = 1.0 - smoothstep(0.42, 0.47, cell.x / max(0.05, grown));
        float inside = 1.0 - smoothstep(0.075, 0.115, d + 0.03 * (low - 0.5));
        float petal = shape * step(0.28, cell.z) * inside * front * step(leaves, cell.z + 0.001);
        float stem = (1.0 - smoothstep(0.0, 0.028, abs(woundNoise(s * vec3(18.0, 32.0, 18.0)) - 0.5))) * (1.0 - smoothstep(0.05, 0.13, d)) * front * quick * fade;
        base = mix(base, vec3(0.10, 0.16, 0.06), max(stem * 0.8, slit * fade));
        base = mix(base, mix(vec3(0.60, 0.07, 0.25), vec3(0.88, 0.30, 0.50), clamp(cell.x * 2.2 + 0.30 * cell.w, 0.0, 1.0)), petal);
        rough = mix(rough, 0.55, petal);
        n = normalize(n + (along * (cell.z - 0.5) + side * (cell.w - 0.5)) * (0.6 * petal));
        ember += vec3(0.15, 0.03, 0.07) * petal;
    } else {
        float cool = exp(-age * 0.70);
        float claws = slit;
        for (int i = 0; i < 2; i++) {
            float at = i == 0 ? 0.030 : -0.026;
            float w = open * 0.62;
            float c1 = abs(p.y - at + 0.011 * (low - 0.5) + 0.004 * (fine - 0.5));
            claws = max(claws, (1.0 - smoothstep(w * 0.5, w + 0.001, c1)) * smoothstep(0.0, 0.35, 1.0 - x * x * 1.7) * front);
        }
        float sore = (1.0 - smoothstep(0.012, 0.062, d + 0.016 * (low - 0.5))) * front;
        base *= 1.0 - 0.72 * sore * fade;
        base = mix(base, vec3(0.020, 0.0, 0.002), claws * fade);
        ember += mix(vec3(0.85, 0.008, 0.016), vec3(3.4, 0.55, 0.42), cool * cool * cool) * (claws * cool * fade);
        ember += vec3(0.20, 0.002, 0.005) * (sore * cool * cool);
    }
}
