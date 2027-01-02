uniform sampler2D seaScene;
uniform sampler2D seaDepth;
uniform mat4 seaView;
uniform vec4 seaClip;

#ifndef WATER_DULL
#define WATER_DULL 0.0
#endif

#if WATER_PLACE <= 4
#define RW_LIFT 1.7
#define RW_SOFT 4.2
#define RW_SHEEN 0.62
#define RW_NET 1.0
#define RW_TINT vec3(0.70, 0.93, 0.92)
#define RW_GLOW 1.9
#else
#define RW_LIFT 0.7
#define RW_SOFT 1.2
#define RW_SHEEN 0.9
#define RW_NET 0.4
#define RW_TINT vec3(1.0)
#define RW_GLOW 1.2
#endif

#if WATER_PLACE == 1
#define RW_DEEP vec3(0.030, 0.185, 0.330)
#define RW_SHOAL vec3(0.045, 0.420, 0.440)
#define RW_EXTINCT vec3(0.330, 0.060, 0.048)
#define RW_BAND vec2(1.6, 11.0)
#define RW_WAVE 1.0
#define RW_SURF 1.0
#define RW_LACE 0.35
#define RW_WIND vec2(0.82, 0.57)
#define RW_REACH 420.0
#elif WATER_PLACE == 2
#define RW_DEEP vec3(0.030, 0.135, 0.235)
#define RW_SHOAL vec3(0.050, 0.265, 0.320)
#define RW_EXTINCT vec3(1.300, 0.420, 0.300)
#define RW_BAND vec2(1.0, 7.0)
#define RW_WAVE 1.12
#define RW_SURF 1.0
#define RW_LACE 1.0
#define RW_WIND vec2(0.71, 0.70)
#define RW_REACH 420.0
#elif WATER_PLACE == 3
#define RW_DEEP vec3(0.024, 0.115, 0.140)
#define RW_SHOAL vec3(0.055, 0.215, 0.215)
#define RW_EXTINCT vec3(0.480, 0.200, 0.190)
#define RW_BAND vec2(1.0, 6.0)
#define RW_WAVE 0.42
#define RW_SURF 0.0
#define RW_LACE 0.1
#define RW_WIND vec2(0.34, 0.94)
#define RW_REACH 700.0
#elif WATER_PLACE == 4
#define RW_DEEP vec3(0.054, 0.186, 0.304)
#define RW_SHOAL vec3(0.050, 0.345, 0.375)
#define RW_EXTINCT vec3(0.360, 0.085, 0.070)
#define RW_BAND vec2(0.9, 4.2)
#define RW_WAVE 1.04
#define RW_SURF (0.8 * exposed)
#define RW_LACE 0.35
#define RW_WIND vec2(0.93, 0.36)
#define RW_REACH 160.0
#elif WATER_PLACE == 5
#define RW_DEEP vec3(0.085, 0.180, 0.125)
#define RW_SHOAL vec3(0.180, 0.240, 0.155)
#define RW_EXTINCT vec3(1.250, 0.850, 1.050)
#define RW_BAND vec2(0.3, 1.8)
#define RW_WAVE 0.30
#define RW_SURF 0.0
#define RW_LACE 0.0
#define RW_WIND vec2(0.31, 0.95)
#define RW_REACH 140.0
#define RW_PROBE 0.85
#elif WATER_PLACE == 6
#define RW_DEEP vec3(0.034, 0.088, 0.100)
#define RW_SHOAL vec3(0.075, 0.115, 0.085)
#define RW_EXTINCT vec3(1.500, 1.050, 1.100)
#define RW_BAND vec2(0.2, 1.3)
#define RW_WAVE 0.55
#define RW_SURF 0.0
#define RW_LACE 0.0
#define RW_WIND vec2(0.88, 0.47)
#define RW_REACH 170.0
#define RW_PROBE 0.75
#elif WATER_PLACE == 7
#define RW_DEEP vec3(0.050, 0.125, 0.140)
#define RW_SHOAL vec3(0.110, 0.185, 0.150)
#define RW_EXTINCT vec3(0.700, 0.400, 0.400)
#define RW_BAND vec2(0.5, 3.0)
#define RW_WAVE 0.62
#define RW_SURF 0.0
#define RW_LACE 0.0
#define RW_WIND vec2(0.80, 0.60)
#define RW_REACH 380.0
#define RW_PROBE 0.5
#else
#define RW_DEEP vec3(0.020, 0.270, 0.285)
#define RW_SHOAL vec3(0.055, 0.375, 0.370)
#define RW_EXTINCT vec3(1.150, 0.300, 0.290)
#define RW_BAND vec2(0.1, 1.3)
#define RW_WAVE 0.24
#define RW_SURF 0.0
#define RW_LACE 0.0
#define RW_WIND vec2(0.40, 0.92)
#define RW_REACH 60.0
#define RW_PROBE 0.75
#undef RW_NET
#define RW_NET 1.25
#undef RW_SHEEN
#define RW_SHEEN 0.7
#endif

float sceneAway(vec2 at) {
    float z = textureLod(seaDepth, at, 0.0).r * 2.0 - 1.0;

    return 2.0 * seaClip.x * seaClip.y / (seaClip.y + seaClip.x - z * (seaClip.y - seaClip.x));
}

float slopeAt(highp vec2 at) {
#if WATER_PLACE <= 2
    // The wave field is scalar noise. On Battle Low, filter each octave
    // once at its widest screen footprint, including at grazing angles.
    // Keep full anisotropic filtering on the terrain below the water.
    if (seaClip.w > 0.5) {
        vec2 dx = dFdx(at);
        vec2 dy = dFdy(at);
        float size = float(textureSize(matLib, 0).x);
        float lod = 0.5 * log2(max(1.0, max(dot(dx, dx), dot(dy, dy)) * size * size));

        return textureLod(matLib, vec3(at, WATER_SLOPE), lod).r * 2.0 - 1.0;
    }
#endif
#if defined(THRIFT) && WATER_PLACE >= 5
    vec2 wide = dFdx(at);
    vec2 tall = dFdy(at);
    float size = float(textureSize(matLib, 0).x);
    float lod = 0.5 * log2(max(1.0, max(dot(wide, wide), dot(tall, tall)) * size * size)) - 0.7;

    return textureLod(matLib, vec3(at, WATER_SLOPE), max(lod, 0.0)).r * 2.0 - 1.0;
#else
    return texture(matLib, vec3(at, WATER_SLOPE)).r * 2.0 - 1.0;
#endif
}

float web(highp vec2 p, float size) {
    return slopeAt(p / size) + slopeAt(mat2(-0.5, 0.866, -0.866, -0.5) * p / (size * 1.13) + 0.37) + slopeAt(mat2(-0.5, -0.866, 0.866, -0.5) * p / (size * 0.91) + 0.71);
}

#if defined(THRIFT) && WATER_PLACE >= 5
float broadWeb(highp vec2 p, float size, float span) {
    highp vec2 q = p / size;
    float lod = max(log2(span / size) - 1.0, 0.0);

    return (textureLod(matLib, vec3(q, WATER_SLOPE), lod).r + textureLod(matLib, vec3(mat2(-0.5, 0.866, -0.866, -0.5) * q / 1.13 + 0.37, WATER_SLOPE), lod).r + textureLod(matLib, vec3(mat2(-0.5, -0.866, 0.866, -0.5) * q / 0.91 + 0.71, WATER_SLOPE), lod).r) * 2.0 - 3.0;
}
#else
#define broadWeb(p, size, span) web(p, size)
#endif

vec2 train(highp vec2 p, vec2 way, float size, float pace) {
    highp vec2 q = vec2(dot(p, way) - pace * sea.y, dot(p, vec2(-way.y, way.x)) * 0.62) / size;

    return way * slopeAt(q);
}

float lace(highp vec2 p, float cover) {
    float broad = web(p, 12.0);
    float fine = web(p + 3.0, 4.6);
    float wide = 0.04 + cover * cover * 0.62;
    float thread = 1.0 - smoothstep(wide * 0.25, wide + 0.12, abs(broad + fine * 0.35));
    float strand = 1.0 - smoothstep(wide * 0.2, wide + 0.16, abs(fine - broad * 0.4));
    float froth = web(p + 17.0, 1.7);

    return max(thread, strand * (0.30 + 0.55 * cover)) * smoothstep(-0.75, 0.35, froth + (cover - 0.5) * 1.4 + 0.2) * (0.86 + 0.14 * clamp(fine, -1.0, 1.0));
}

vec4 mirrored(vec3 way, float lod) {
    vec4 from = seaView * vec4(worldPos, 1.0);
    vec4 step1 = seaView * vec4(way, 0.0);
    float last = 0.0;

    // Battle Low keeps the first two samples next to the hull, then
    // widens the search. Hits retain all five depth refinements.
#if defined(THRIFT) && (WATER_PLACE == 6 || WATER_PLACE == 7)
    const int stride = 2;
#else
    int stride = WATER_PLACE <= 2 && seaClip.w > 0.5 ? 2 : 1;
#endif
    for (int i = 1; i <= 14; i += i == 1 ? 1 : stride) {
        float k = float(i) / 14.0;
        float s = 0.12 + RW_REACH * k * k * k;
        vec4 c = from + step1 * s;

        if (c.w <= seaClip.x) break;

        vec2 at = c.xy / c.w * 0.5 + 0.5;

        if (at.x < 0.0 || at.x > 1.0 || at.y > 1.0 || at.y < 0.0) break;

        float gap = c.w - sceneAway(at);

        if (gap > 0.0 && gap < 0.5 + (s - last) * 2.4) {
            float lo = last;
            float hi = s;

            for (int j = 0; j < 5; j++) {
                float mid = (lo + hi) * 0.5;

                c = from + step1 * mid;
                at = c.xy / c.w * 0.5 + 0.5;

                if (c.w > sceneAway(at)) hi = mid;
                else lo = mid;
            }

            c = from + step1 * hi;
            at = c.xy / c.w * 0.5 + 0.5;

            vec2 rim = smoothstep(vec2(0.0), vec2(0.20, 0.06), at) * smoothstep(vec2(0.0), vec2(0.20, 0.06), 1.0 - at);

            float sure = 1.0 - smoothstep(0.12 + 0.004 * s, 0.5 + 0.03 * s, abs(c.w - sceneAway(at)));

            if (sure > 0.05) return vec4(textureLod(seaScene, at, max(lod, 1.9)).rgb, rim.x * rim.y * sure);
        }

        last = s;
    }

    return vec4(0.0);
}

#if WATER_PLACE == 8
vec3 cobble(highp vec2 p, float share) {
    p += vec2(slopeAt(p * 0.23), slopeAt(p.yx * 0.23 + 0.4)) * 0.16;

    highp vec2 cell = floor(p);
    vec2 inner = p - cell;
    vec3 sand = mix(vec3(0.27, 0.31, 0.26), vec3(0.42, 0.42, 0.33), 0.5 + 0.5 * slopeAt(p * 0.61 + 0.2));
    float best = 0.0;
    float ring = 0.0;
    vec3 stone = sand;

    for (int y = -1; y <= 1; y++) {
        for (int x = -1; x <= 1; x++) {
            vec2 o = vec2(float(x), float(y));
            highp vec2 k = cell + o;
            vec2 h = fract(sin(vec2(dot(k, vec2(127.1, 311.7)), dot(k, vec2(269.5, 183.3)))) * 43758.5453);

            if (fract(h.x * 7.31 + h.y * 3.17) > share) continue;

            vec2 to = o + 0.2 + h * 0.6 - inner;
            float size = mix(0.26, 0.60, h.y);
            float d = length(to * vec2(1.0, mix(1.0, 1.5, h.x))) / size;
            float body = 1.0 - smoothstep(0.80, 1.0, d);

            ring = max(ring, 1.0 - smoothstep(0.9, 1.45, d));

            if (body > best) {
                best = body;
                stone = mix(vec3(0.36, 0.38, 0.33), vec3(0.62, 0.57, 0.44), h.x) * (1.12 - 0.50 * d * d);
            }
        }
    }

    return mix(sand * (1.0 - 0.45 * ring), stone, best);
}
#endif

vec4 deepWater(float dist, vec3 lit) {
    vec3 v = (viewPos - worldPos) / max(dist, 0.001);

    if (seaClip.z < 0.5 || v.y <= 0.0) return seaSurface(dist, lit);

    highp vec2 p = worldPos.xz;
    highp float t = sea.y;
    highp vec2 guv = (p + groundXf.x) * groundXf.y;
    float enc = (guv.x < 0.0 || guv.y < 0.0 || guv.x > 1.0 || guv.y > 1.0) ? 1.0 : texture(groundMap, guv).a;
    float off = enc * 12.5 - 4.0 + max(enc - 0.8, 0.0) * SHELF;

    if (off < -2.0) return vec4(0.0);

    vec2 at = gl_FragCoord.xy / vec2(textureSize(seaDepth, 0));
    float here = 1.0 / gl_FragCoord.w;
    float bedAway = sceneAway(at);
    float mapped = max(off, 0.0) * 0.25;
#if WATER_PLACE <= 3
    float chartFade = smoothstep(0.462, 0.5, max(abs(p.x), abs(p.y)) * groundXf.y);
    mapped = mix(mapped, max(mapped, 16.0), chartFade);
#endif
    bool cut = bedAway < here * 0.997;
    bool open = cut || bedAway > seaClip.y * 0.97;
    float run = open ? 60.0 : (bedAway / here - 1.0) * dist;
    float depth = open ? 60.0 : run * v.y;
    float still = min(depth, run * 0.55);

#if defined(THRIFT) && WATER_PLACE >= 5
    highp float span = max(length(dFdx(p)), length(dFdy(p))) * float(textureSize(matLib, 0).x);
#endif
    float gust = clamp(0.5 + 0.30 * broadWeb(p - RW_WIND * t * 0.8, 210.0, span), 0.0, 1.0);
    float squall = clamp(0.5 + 0.30 * broadWeb(p - RW_WIND * t * 1.1 + 50.0, 58.0, span), 0.0, 1.0);
    float breeze = smoothstep(0.22, 0.80, gust * 0.62 + squall * 0.38);
    float strength = RW_WAVE * mix(0.55, 1.28, breeze) * (1.0 + 0.35 * RAIN_AMOUNT) * mix(0.35, 1.0, smoothstep(0.0, 1.1, depth));

    vec2 warp = (swell(p * 0.013).yz - swell(p * 0.031 + 5.0).yz * 0.4) * 1.9;
    highp vec2 q = p + warp;
    vec2 w0 = RW_WIND;
    vec2 w1 = vec2(w0.x * 0.79 - w0.y * 0.61, w0.x * 0.61 + w0.y * 0.79);
    vec2 w2 = vec2(w0.x * 0.88 + w0.y * 0.47, w0.y * 0.88 - w0.x * 0.47);
    vec2 w3 = vec2(w0.x * 0.36 - w0.y * 0.93, w0.x * 0.93 + w0.y * 0.36);
    vec2 w4 = vec2(w0.x * 0.36 + w0.y * 0.93, w0.y * 0.36 - w0.x * 0.93);
    vec2 g = train(q, w1, 13.0, 1.7) * 0.19 + train(q + 31.0, w2, 4.7, 1.0) * 0.27;
    float body = g.x * w0.x + g.y * w0.y;

#if WATER_PLACE <= 4
    vec2 long1 = train(q, w0, 61.0, 3.9);

    g += long1 * 0.17;
    body += dot(long1, w0) * 0.2;
#endif

    float close = 1.0 - smoothstep(30.0, 170.0, dist);

    if (close > 0.0) {
        g += train(p + g * 0.25, w3, 1.9, 0.44) * 0.27 * close;

        float fine = 1.0 - smoothstep(8.0, 62.0, dist);

        if (fine > 0.0) {
            g += train(p + 11.0, w4, 0.97, 0.30) * 0.25 * fine;
            g += train(p + 23.0, w2, 0.53, 0.22) * 0.20 * fine * fine;
        }
    }

#if WATER_PLACE == 6
    float flowing = 1.0 - smoothstep(-4.0, 14.0, p.y);
    float riffle = 0.0;

    if (flowing > 0.0 && dist < 60.0) {
        vec2 down = vec2(-0.62, -0.785);
        float along = dot(p, down);
        float across = dot(p, vec2(-down.y, down.x)) + sin(along * 0.22) * 0.5;
        float streak = slopeAt(vec2(across * 0.31, along * 0.045 - t * 0.055)) + slopeAt(vec2(across * 0.73 + 0.4, along * 0.11 - t * 0.12)) * 0.6;

        vec2 veer = vec2(down.x * 0.85 - down.y * 0.53, down.x * 0.53 + down.y * 0.85);
        vec2 chop = train(p + g * 0.6, down, 2.3, 0.9) * 0.34 + train(p + 5.0, veer, 1.1, 0.7) * 0.30;

        g = g * mix(1.0, 1.15, flowing) + (chop + vec2(-down.y, down.x) * streak * 0.13) * flowing;
        riffle = flowing * smoothstep(0.30, 0.75, streak * 0.5 + dot(chop, down) * 0.9) * (1.0 - smoothstep(35.0, 60.0, dist));

        riffle = riffle > 0.01 ? riffle * lace(vec2(across * 1.7, along * 0.8 - t * 0.7) + g, 0.22) : 0.0;
    }
#endif

    g *= strength;

#ifdef SHELF_TINT
    highp vec3 roll = vec3(dot(p + warp * 4.0, vec2(0.094, 0.076)), dot(p + warp * 2.0, vec2(-0.071, 0.19)), dot(q, vec2(0.3, -0.217))) - t * vec3(1.09, 1.41, 1.9) + vec3(0.0, 1.3, 4.1);
    vec3 lift = cos(roll) * vec3(0.3, 0.17, 0.08) * mix(0.25, 1.15, squall) * smoothstep(1.5, 8.0, min(depth, mapped + 2.0)) * (1.0 - smoothstep(120.0, 420.0, dist));

    g += vec2(dot(lift, vec3(0.094, -0.071, 0.3)), dot(lift, vec3(0.076, 0.19, -0.217)));
#endif

    if (RAIN_AMOUNT > 0.0 && dist < 13.0) g += drops(p * 1.75, dropAway(p * 1.75), dist, 1.0) * 0.6;

    float far = smoothstep(14.0, 520.0, dist);
    float rough = 0.17 * strength * mix(0.30, 1.0, sqrt(far));
    vec3 n = normalize(vec3(-g.x, 1.0, -g.y));
    float nv = max(dot(n, v), 0.10 * v.y + 0.012);
    float fres = 0.02 + 0.98 * pow(1.0 - nv, 5.0 * exp(-2.69 * rough)) / (1.0 + 22.7 * pow(rough, 1.5)) * mix(1.0, RW_SHEEN, far);
    vec3 r = reflect(-v, n);

    r.y = abs(r.y) + rough * RW_LIFT;
    r = normalize(r);

    vec3 sky = skyEnv(r, mix(RW_SOFT, 4.5, max(far, min(rough * 4.0, 1.0))));

#ifdef RW_PROBE
    if (probeOn > 0.5) {
        vec2 around = vec2(atan(r.z, r.x) * 0.159155 + 0.5, acos(clamp(r.y, 0.0, 1.0)) * 0.31831);

        sky = mix(sky, textureLod(probeMap, around, 1.0).rgb, RW_PROBE);
    }
#endif

    vec3 calm = reflect(-v, normalize(vec3(-g.x, 1.0 / mix(0.85, 0.38, smoothstep(6.0, 70.0, dist)), -g.y)));

    calm.y = abs(calm.y) + rough * RW_LIFT * 0.4;

    vec4 seen = vec4(0.0);

    bool trace = fres > 0.03;
#if WATER_PLACE == 4
    trace = trace && (dot(p, p) < 125.0 * 125.0 || dot(p, calm.xz) < 0.0);
#endif

    if (trace) seen = mirrored(normalize(calm), min(4.0, rough * 9.0 + far * 1.5));

    seen.a *= smoothstep(0.03, 0.05, fres) * smoothstep(0.0, 0.08, depth) * (1.0 - 0.55 * smoothstep(260.0, 900.0, dist));

    vec3 mirror = toLinear(mix(sky * mix(vec3(1.0), RW_TINT, smoothstep(0.25, 0.55, sunDir.y) * (1.0 - WATER_DULL)), seen.rgb, seen.a));

    vec2 side = normalize(vec2(-v.z, v.x) + 1e-5);
    vec2 bent = at + vec2(dot(g, side), -dot(g, normalize(v.xz + 1e-5)) * v.y) * min(run, 1.6) * 0.16 / (1.0 + 0.35 * dist);
    float bentAway = sceneAway(bent);

    if (open || bentAway < here * 1.0005 || bentAway > seaClip.y * 0.97) bent = at;
    else {
        run = (bentAway / here - 1.0) * dist;
        depth = run * v.y;
    }

    float slant = sqrt(1.0 - (1.0 - v.y * v.y) * 0.565);
    float path = depth * (1.0 / slant + 1.1);
    vec3 through = exp(-RW_EXTINCT * path);
#if WATER_PLACE <= 3
    float hiddenBed = smoothstep(3.4, 5.4, depth);
    through *= (1.0 - hiddenBed) * (1.0 - chartFade);
#if WATER_PLACE <= 2
    // Submerged hulls are much closer than the mapped seabed. The water
    // around them is aerated, so fade the refracted silhouette within a
    // few centimetres while retaining the original clear shallows.
    float hull = smoothstep(0.45, 1.8, mapped - depth) * (1.0 - smoothstep(0.45, 1.4, depth));
    through *= 1.0 - hull * smoothstep(0.0, 0.052, depth);
#endif
#elif WATER_PLACE == 4
    through *= 1.0 - smoothstep(4.5, 11.0, off);
#endif

    vec3 bed = toLinear(textureLod(seaScene, clamp(bent, 0.001, 0.999), 0.0).rgb);

    float overcast = WATER_DULL * smoothstep(0.1, 1.2, depth);

    bed = mix(bed, dot(bed, vec3(0.2126, 0.7152, 0.0722)) * vec3(0.90, 1.02, 1.06), overcast * 0.95) * (1.0 - 0.62 * overcast);

#if WATER_PLACE == 2
    bed *= mix(1.0, 0.07 / max(0.07, bed.r), smoothstep(0.0, 0.3, depth));
#endif

#if WATER_PLACE == 8
    if (!open && dist < 60.0) {
        highp vec2 under = p - v.xz * run;
        float bedding = smoothstep(-0.05, 0.45, slopeAt(under * 0.11));
        vec3 stones = vec3(0.0);

        if (bedding < 1.0) stones += cobble(under * 1.25, 0.34) * (1.0 - bedding);
        if (bedding > 0.0) stones += cobble(under * 3.6 + 7.0, 0.62) * bedding;

        stones = mix(stones, vec3(0.38, 0.39, 0.32), smoothstep(14.0, 40.0, dist));
        bed = mix(bed, toLinear(stones * lit) * mix(1.0, clamp(dot(bed, vec3(0.2126, 0.7152, 0.0722)) * 9.0, 0.45, 1.25), 0.6), smoothstep(0.02, 0.14, depth) * smoothstep(0.30, 0.65, depth / max(mapped, 0.05)));
    }
#endif

    float sunlit = smoothstep(0.15, 0.6, dot(sunLight.rgb, vec3(0.333))) * smoothstep(0.1, 0.5, sunDir.y) * (1.0 - RAIN_AMOUNT);

    if (sunlit > 0.0 && depth < 3.0 && dist < 34.0) {
        highp vec2 floorAt = p - v.xz * run;
        float a = slopeAt(floorAt * vec2(0.47, 0.58) + t * vec2(0.041, 0.016));
        float b = slopeAt(floorAt.yx * vec2(0.61, 0.52) - t * vec2(0.034, 0.023));
        float net = 1.0 - smoothstep(0.0, 0.34, abs(a + b * 0.8));

        bed *= 1.0 + (net * net * 1.1 - 0.16) * RW_NET * sunlit * smoothstep(0.10, 0.6, depth) * (1.0 - smoothstep(1.2, 3.0, depth)) * (1.0 - smoothstep(16.0, 34.0, dist));
    }

#if WATER_PLACE <= 3
    float sunk = mix(mapped, depth, 0.65 * (1.0 - hiddenBed));
#elif WATER_PLACE == 4
    float sunk = mapped;
#else
    float sunk = open ? depth : mapped * 0.35 + depth * 0.65;
#endif

    float murk = smoothstep(RW_BAND.x, RW_BAND.y, sunk + (gust - 0.5) * RW_BAND.y * 0.35);
    vec3 water = toLinear(mix(RW_SHOAL, RW_DEEP, murk) * lit);

#if WATER_PLACE <= 2
    if (hiddenBed < 1.0 && mapped > 0.1 && mapped < 6.5) {
        float reef = (1.0 - hiddenBed) * smoothstep(0.10, 0.75, web(p + 70.0, 19.0) + 0.55 * web(p + 9.0, 6.3)) * smoothstep(0.15, 0.9, mapped) * (1.0 - smoothstep(3.2, 6.5, mapped));

        bed *= mix(vec3(1.0), vec3(0.34, 0.37, 0.31), reef);
        water *= mix(vec3(1.0), vec3(0.66, 0.60, 0.62), reef);
    }
#endif

    water *= 1.0 + clamp(body * 0.9 - dot(g, normalize(sunDir.xz + 1e-4)) * RW_GLOW, -0.45, 0.8) * mix(1.0, 0.45, far) + (squall - 0.5) * 0.22;

    water = mix(water, dot(water, vec3(0.2126, 0.7152, 0.0722)) * vec3(0.80, 1.06, 1.16), WATER_DULL * 0.78) * (1.0 - 0.38 * WATER_DULL);

    vec3 c = mix(water, bed, through);

#if WATER_PLACE == 8
    float skim = open ? 1.0 : smoothstep(0.0, 0.24, depth);
#else
    float skim = open ? 1.0 : smoothstep(0.0, 0.05, depth);
#endif

    c = mix(c, mirror, fres * skim);

    vec3 h = normalize(v + sunDir);
    vec2 lean = h.xz / max(h.y, 0.05) + g;
    float spread = 0.0016 + rough * rough * 0.62;
    float lobe = exp(-dot(lean, lean) / (2.0 * spread)) / (6.2832 * spread);
    float vh = 1.0 - max(dot(v, h), 0.0);
    float vh2 = vh * vh;
    float shine = lobe * (0.02 + 0.98 * vh2 * vh2 * vh) / (4.0 * max(v.y, 0.06)) * max(sunDir.y, 0.0);

    c += toLinear(sunLight.rgb) * (shine / (1.0 + shine * 0.55)) * 0.55 * (1.0 - 0.7 * RAIN_AMOUNT) * skim;

    float foam = 0.0;
    float reach = 1.0 - smoothstep(120.0, 700.0, dist);

    // All three Battle shoreline terms vanish by eleven metres.
    if (WATER_PLACE <= 4 && !open && reach > 0.0 && (WATER_PLACE > 2 || mapped < 11.0)) {
        float wander = clamp(0.5 + 0.30 * web(p + t * 0.3 + 9.0, 27.0), 0.0, 1.0);
#if WATER_PLACE == 4
        float exposed = max(smoothstep(50.0, 57.0, p.x), 1.0 - smoothstep(-20.0, -13.0, p.x));
#endif
        float tide = 0.045 + 0.035 * sin(t * 0.62 + wander * 9.0) + 0.05 * wander + 0.0007 * min(dist, 260.0);
        float touch = still;
        float edge = 1.0 - smoothstep(tide * 0.55, tide * 1.35 + 0.02, touch);
        float wash = 1.0 - smoothstep(tide, tide * 3.2 + 0.14 + 0.55 * RW_SURF * squall, touch);
        float cover = edge * mix(0.42, 0.72, RW_SURF) + wash * mix(0.22, 0.46, RW_SURF);

#if WATER_PLACE <= 2
        // Scene depth also contains tyres, the keel and ship hulls. A
        // silhouette in deep water isn't the shoreline. Fade in from zero
        // thickness instead of tracing the terrain's triangle boundaries.
        cover *= (1.0 - smoothstep(0.78, 3.1, mapped));
        float d = mapped + (wander - 0.5) * 0.7;
        float phase = fract(d * 0.42 + t * 0.085 + gust * 1.7);
        float crest = smoothstep(0.80, 0.965, phase) * (1.0 - smoothstep(0.972, 1.0, phase));
        float trail = smoothstep(0.25, 0.9, phase) * 0.4;
        float band = 0.8 * smoothstep(0.10, 0.45, mapped) * (1.0 - smoothstep(1.3, 3.0, mapped)) * smoothstep(0.35, 0.62, squall * 0.5 + wander * 0.5);

        cover = max(cover, (crest * 0.85 + trail) * band * RW_SURF);
        cover = max(cover, RW_LACE * smoothstep(0.54, 0.74, gust * 0.35 + squall * 0.3 + wander * 0.35) * (1.0 - smoothstep(3.0, 11.0, mapped)) * 0.34);
#endif

#if WATER_PLACE == 4
        float surge = 0.62 + 0.38 * sin(t * 0.55 + wander * 11.0);

        cover = max(cover, exposed * surge * smoothstep(0.30, 0.62, squall * 0.45 + wander * 0.55) * (1.0 - smoothstep(0.2, 1.7, mapped)) * 0.62);
#endif

#if WATER_PLACE <= 2
        cover *= 0.76 * smoothstep(0.002, 0.092 + wander * 0.046, still);
#endif
        if (cover > 0.01) foam = lace(p + g * 0.4 + vec2(t * 0.10, t * 0.06), min(cover, 1.0)) * smoothstep(0.0, 0.3, cover) * reach;

    }

#if WATER_PLACE <= 2
    float peak = smoothstep(0.62, 0.95, body * 3.1 + breeze * 0.35) * smoothstep(0.55, 0.9, breeze) * smoothstep(1.0, 4.0, depth);

    if (peak > 0.0 && dist < 420.0) foam = max(foam, peak * lace(p * 1.4 + t * 0.2, 0.5 * peak) * 0.6 * (1.0 - smoothstep(180.0, 420.0, dist)));
#endif

#if WATER_PLACE == 4
    float cap = smoothstep(0.13, 0.27, body) * smoothstep(0.46, 0.84, breeze) * smoothstep(0.9, 2.8, depth);
    float tip = smoothstep(0.13, 0.29, dot(g, w0));

    foam = max(foam, cap * tip * (0.42 + 0.49 * squall) * reach);
#endif

#if WATER_PLACE == 6
    foam = max(foam, riffle * 0.6);
#endif

    c = mix(c, toLinear(vec3(0.86, 0.89, 0.89) * min(lit, vec3(1.08)) * clamp(dot(lit, vec3(0.42)), 0.35, 1.0)), foam * 0.86);

    return vec4(airFog(toDisplay(c), dist), 1.0);
}

void main() {
#ifdef FALLS
    if (worldNormal.y < 0.5) {
        finalColor = fallingWater(length(viewPos - worldPos), waterLight());

        return;
    }
#endif

    float rangeToEye = length(viewPos - worldPos);
    vec3 light = waterLight();
#if WATER_PLACE == 1
    // Match the distant surface exactly on either side of the CPU capture
    // boundary. Use the depth-aware shader throughout the shoreline.
    if (seaClip.w > 0.5 && rangeToEye > 96.0) {
        finalColor = seaSurface(rangeToEye, light);
        if (rangeToEye < 120.0 && seaClip.z > 0.5)
            finalColor = mix(deepWater(rangeToEye, light), finalColor, smoothstep(96.0, 120.0, rangeToEye));
        return;
    }
#endif
    finalColor = deepWater(rangeToEye, light);
}
