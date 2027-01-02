in highp vec3 world;

#ifdef PHONE
uniform mediump sampler2D relief;

vec2 specks(highp vec2 p) {
    highp vec2 i = floor(p);
    highp vec2 f = p - i;

    return textureLod(relief, (i + f * f * (3.0 - 2.0 * f) + 0.5) / 128.0, 0.0).rg;
}
#endif

out vec4 color;

float room(vec4 r, vec2 p) {
    vec2 a = min(p - r.xy, r.zw - p);

    return min(a.x, a.y);
}

const vec4 west = vec4(-52.0, 4.0, 6.0, 14.0);
const vec4 middle = vec4(-4.0, -14.0, 6.0, 14.0);
const vec4 east = vec4(-4.0, -14.0, 52.0, -4.0);

vec2 slope(highp vec2 p, float far) {
    vec2 s = vec2(0.86, 0.51) * cos(dot(p, vec2(0.86, 0.51)) * 1.9 + clock * 0.9) * 0.010;

    s += vec2(-0.42, 0.91) * cos(dot(p, vec2(-0.42, 0.91)) * 3.3 - clock * 1.25) * 0.011;

#ifdef PHONE
    highp vec2 q = p + specks(p * 0.5 + clock * 0.06) * 1.3;

    s += (specks(q * 1.7 + vec2(clock * 0.22, clock * 0.2)) - 0.5) * 0.055;
    s += (vec2(specks(q * 6.3 - clock * 0.5).r, specks(q * 6.3 + 31.0 + clock * 0.45).g) - 0.5) * 0.17 * (1.0 - smoothstep(10.0, 38.0, far));
#else
    vec2 warp = vec2(speck(p * 0.5 + clock * 0.06), speck(p * 0.5 + 40.0 - clock * 0.05)) * 1.3;
    highp vec2 q = p + warp;

    s += vec2(speck(q * 1.7 + vec2(clock * 0.22, 0.0)) - 0.5, speck(q * 1.7 + vec2(19.0, clock * 0.2)) - 0.5) * 0.055;
    float fine = 1.0 - smoothstep(10.0, 34.0, far);

    s += (vec2(speck(q * 5.2 - clock * 0.5), speck(q * 5.2 + 31.0 + clock * 0.45)) - 0.5) * 0.120 * fine;
#endif

    return s;
}

void main() {
    highp vec3 toEye = eye - world;
    float far = length(toEye);
    vec3 v = toEye / far;
    float edge = max(room(west, world.xz), max(room(middle, world.xz), room(east, world.xz)));
    vec2 s = slope(world.xz, far) * 1.7;

    dull = 0.3;

#if !defined(WEAK_CARD) && !defined(PHONE)
    if (wet > 0.9 && far < 26.0) s += drops(world.xz) * 0.16;
#endif

    vec3 n = normalize(vec3(-s.x, 1.0, -s.y));
    vec3 m = reflect(-v, n);

    m.y = max(m.y, 0.03);
    m = normalize(m);

    vec4 here = lampsAt(world + vec3(0.0, 0.6, 0.0));
    vec3 body = vec3(0.002, 0.012, 0.019) * (0.6 + 0.8 * here.a) + here.rgb * vec3(0.0006, 0.0022, 0.0024);
    vec3 seen;

#if !defined(WEAK_CARD) && !defined(PHONE)
    seen = trace(world, normalize(vec3(m.x, m.y * 0.5, m.z)), 0.05) * 0.34 + trace(world, normalize(vec3(m.x, m.y * 1.15, m.z)), 0.05) * 0.33 + trace(world, normalize(vec3(m.x, m.y * 2.4, m.z)), 0.05) * 0.33;
#else
#ifdef PHONE
    seen = trace(world, m, here.rgb);
#else
    seen = trace(world, m, 0.09);
#endif
#endif

    float grey = dot(seen, vec3(0.3, 0.45, 0.25));

    seen = max(mix(vec3(grey), seen, 1.7), vec3(0.0));

    float peak = max(seen.r, max(seen.g, seen.b));

#ifdef PHONE
    seen *= 3.6 * smoothstep(0.012, 0.17, peak) / (1.0 + 2.0 * peak) * mix(1.0, 0.25 + 1.5 * smoothstep(-0.05, 0.09, s.x + s.y), 1.0 - smoothstep(14.0, 45.0, far));
#elif defined(WEAK_CARD)
    seen *= 4.2 * smoothstep(0.004, 0.14, peak) / (1.0 + 2.0 * peak);
#else
    seen *= 7.5 * smoothstep(0.002, 0.11, peak) / (1.0 + 2.0 * peak);
#endif

    float cosv = max(dot(n, v), 0.0);
    float slant = 1.0 - cosv;
    float f = 0.12 + 1.10 * slant * slant * slant;
    float path = 0.75 / max(v.y, 0.12);
    float murk = 1.0 - exp(-path * (0.45 + 1.8 * smoothstep(0.0, 1.5, edge)));
    vec3 c = veil(body * murk + seen * f, far, 0.0);

    color = vec4(graded(c).rgb, clamp(max(murk, f), 0.0, 1.0));
}
