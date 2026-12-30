uniform vec3 moon;
uniform vec4 heaven;

in highp vec3 ray;

out vec4 color;

float puff(highp vec2 p) {
    float s = speck(p) * 0.5 + speck(p * 2.03 + 11.0) * 0.25;

#ifndef PHONE
    s += speck(p * 4.1 + 23.0) * 0.125;
#endif
#if !defined(WEAK_CARD) && !defined(PHONE)
    s += speck(p * 8.3 + 5.0) * 0.0625 + speck(p * 16.9 + 71.0) * 0.032;

    return s / 0.969;
#elif defined(PHONE)
    return s / 0.75;
#else
    return s / 0.875;
#endif
}

vec3 curtains(highp vec2 p, float up) {
    highp float reach = length(p);
    highp vec2 round = p / max(reach, 0.001);
    vec3 sum = vec3(0.0);

    for (int k = 0; k < 2; k++) {
        float n = float(k);
        float fold = speck(round * 2.3 + n * 13.0 + clock * 0.018);
        float line = 1.95 - n * 0.65 + (fold - 0.5) * 1.5 + 0.10 * speck(round * 9.0 - clock * 0.05);
        float past = line - reach;
        float rays = 0.40 + 0.85 * speck(round * 34.0 + vec2(past * 0.7, n * 7.0 + clock * 0.10));
        float gate = smoothstep(0.30, 0.62, speck(round * 1.7 + n * 31.0 + 5.0 - clock * 0.012));
        float hem = smoothstep(-0.10, 0.03, past);
        float rise = exp(-max(past, 0.0) * 1.7);

        sum += mix(vec3(0.20, 0.10, 0.62), vec3(0.02, 0.62, 0.50), rise * rise) * hem * rise * rays * gate;
    }

    return sum * smoothstep(0.02, 0.16, up);
}

vec3 river(highp vec3 d, highp vec2 p) {
    float off = dot(d, vec3(0.52, -0.34, 0.785));
    float mist = puff(p * 1.9 + 3.0);
    float band = exp(-off * off * 16.0) * (0.35 + 1.1 * mist);
    float lane = exp(-off * off * 190.0) * smoothstep(0.35, 0.75, puff(p * 2.7 + 17.0));

    return (vec3(0.16, 0.07, 0.36) + vec3(0.34, 0.14, 0.24) * exp(-off * off * 60.0)) * band * (1.0 - 0.75 * lane);
}

void main() {
    highp vec3 d = normalize(ray);
    vec3 c = airAt(d);
    float up = max(d.y, 0.0);

    if (up > 0.01) {
        highp vec2 p = d.xz / (up + 0.22);
        highp vec2 drift = vec2(clock * 0.006, clock * 0.0035);
        float roll = puff(p * 0.8 + drift + 4.0);
        highp vec2 q = p * 1.7 + vec2(roll * 1.5, roll) + drift * 2.0;
        float mass = puff(q);
        float cover = smoothstep(0.62 - heaven.y * 0.42, 0.86 - heaven.y * 0.30, mass) * smoothstep(0.01, 0.10, up);
        float body = smoothstep(0.35, 0.8, puff(q + vec2(0.10, 0.16)));
        float low = exp(-up * 3.4);
        vec3 lit = cloud.rgb * (0.30 + 1.15 * low) * (1.25 - 0.75 * body);
        float glow = max(dot(d, moon), 0.0);
        float night = (1.0 - smoothstep(0.06, 0.22, horizon.r)) * (1.0 - 0.82 * smoothstep(0.62, 1.0, heaven.y));
        float rim = smoothstep(0.22, 0.60, roll) * (1.0 - smoothstep(0.46, 0.77, mass));
        float warm = smoothstep(0.42, 0.70, roll) * exp(-up * 2.8);
        vec3 bloom = mix(vec3(0.007, 0.076, 0.31), vec3(0.30, 0.032, 0.20), warm);
        c += bloom * ((0.18 + 0.8 * rim + 0.31 * low) * night);
        lit += bloom * (0.14 + 0.73 * (1.0 - body)) * night;


        if (heaven.x > 0.0) {
            highp vec2 g = p * 74.0;
            highp vec2 i = floor(g);
            vec2 at = vec2(dice(i + 7.0), dice(i + 53.0)) * 0.6 + 0.2;
            float star = max(1.0 - length(fract(g) - at) * 6.0, 0.0) * step(0.93, dice(i)) * (0.3 + 0.7 * dice(i + 3.0));

            c += vec3(0.75, 0.85, 1.0) * star * star * (heaven.x * 0.32) * smoothstep(0.08, 0.4, up);
        }

        if (heaven.w > 0.5) c += curtains(p, up) * 0.85;
        if (heaven.w < -0.5) c += river(d, p) * 0.75 * smoothstep(0.02, 0.2, up);

        c += heaven.z * vec3(0.55, 0.68, 1.0) * (smoothstep(0.99965, 0.99985, glow) * 1.4 + pow(glow, 240.0) * 0.10);
        c = mix(c, lit + c * 0.25, cover * 0.85);
        c += heaven.z * cloud.rgb * cover * pow(glow, 24.0) * 1.4;
    }

    color = graded(c) + vec4(vec3((dice(gl_FragCoord.xy) - 0.5) / 200.0), 0.0);
}
