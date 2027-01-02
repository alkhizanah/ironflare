uniform mediump sampler2DArray skin;
#ifndef PHONE
uniform mediump sampler2DArray relief;
uniform sampler2D storeImage;
#endif
uniform mediump sampler2D pools;
#ifdef WEAK_CARD
#define RAYS 8
#else
#define RAYS 12
#endif
#ifndef PHONE
uniform highp vec4 rayAt[RAYS];
uniform highp vec4 rayOut[RAYS];
uniform highp vec4 rayHue[RAYS];
#endif
uniform vec3 moon;
uniform vec3 moonColor;

in highp vec3 world;
in highp vec2 uv;
in mediump vec3 normal;
in mediump vec4 tint;
flat in mediump float layer;

out vec4 color;

vec3 skyline(highp float reach) {
    vec3 n = normalize(normal);
    float side = 0.50 + 0.50 * dot(n.xz, vec2(-0.84, 0.54));
    float night = 0.26 + 0.74 * tint.a;
    float high = smoothstep(10.0, 65.0, world.y);
    vec3 metal = tint.rgb * (vec3(0.009, 0.012, 0.030) + vec3(0.035, 0.069, 0.144) * side * (0.48 + high));
    vec3 c = metal;
    highp vec2 spread = clamp(fwidth(uv), 0.001, 1.0);

    if (uv.x < -2.0) {
        c = tint.rgb * tint.rgb * (2.1 * night);
    } else if (uv.x > 0.0) {
        highp vec2 bay = floor(uv);
        bay.y += floor(dot(world.xz, n.xz) * 0.8 + 0.07);
        highp vec2 suite = vec2(floor(bay.x * 0.25), bay.y);
        float tenant = dice(suite);
        float row = dice(vec2(floor(bay.x / 19.0), bay.y));
        float section = dice(vec2(suite.x, floor(suite.y / 4.0)) + 7.0);
        float room = dice(bay + 23.0);
        vec2 f = fract(uv);
        vec2 w = spread * 0.55;
        float sill = 0.20 + 0.10 * section;
        vec2 opening = smoothstep(vec2(0.065, sill) - w, vec2(0.065, sill) + w, f)
            * (1.0 - smoothstep(vec2(0.935, 0.89) - w, vec2(0.935, 0.89) + w, f));
        float pane = mix(opening.x * opening.y, 0.54, smoothstep(0.4, 1.0, max(spread.x, spread.y)));
        float ceiling = smoothstep(0.69 - w.y, 0.77 + w.y, f.y);
        float ledge = 1.0 - smoothstep(0.02, 0.07 + w.y, abs(f.y - 0.10));
        float on = step(0.898, tenant + 0.54 * row + 0.08 * room) * step(0.18, row);
        vec3 hue = mix(vec3(0.075, 0.52, 1.0), vec3(0.80, 0.91, 1.0), section);
        hue = mix(hue, vec3(1.0, 0.40, 0.10), step(0.69, section));
        float occupancy = on * (0.12 + 0.62 * room + 0.38 * row) * night;
        vec3 glass = metal * (0.18 + 0.36 * tenant) + vec3(0.002, 0.006, 0.016) * side;
        float blind = smoothstep(0.90 - 0.43 * room - w.y, 0.92 - 0.43 * room + w.y, f.y) * step(0.67, tenant);
        float fixture = 1.0 - smoothstep(0.03, 0.09 + w.x, abs(f.x - 0.53));
        vec3 glow = hue * occupancy * (0.11 + 0.48 * f.y + ceiling * (0.64 + 0.94 * fixture)) * (1.0 - blind * 0.78);
        glass += vec3(0.008, 0.020, 0.046) * section * (1.0 - f.y);
        c = mix(metal * (0.66 + 0.72 * ledge), glass + glow, pane);
    } else {
        highp vec2 q = abs(n.y) > 0.7 ? world.xz : vec2(dot(world.xz, vec2(n.z, -n.x)), world.y);
        float mip = clamp(2.0 + reach * 0.033, 2.0, 6.0);
        vec3 panel = textureLod(skin, vec3(q * 0.20, 2.0), mip).rgb;
        float seam = smoothstep(0.46, 0.495, abs(fract(q.y * 0.67) - 0.5));

        c *= (0.30 + 1.65 * panel) * (1.0 - seam * 0.41);
    }

    float distanceFog = smoothstep(18.0, 146.0, reach * (0.58 + 37.0 * fog.a));
    float mist = (0.028 + 0.97 * distanceFog) * (0.95 - high * 0.45);
    float district = smoothstep(-0.9, 0.8, sin(world.x * 0.044 + world.z * 0.022));
    vec3 scatter = mix(vec3(0.010, 0.088, 0.236), vec3(0.084, 0.028, 0.144), district);
    vec3 sky = mix(horizon, zenith, high);
    vec3 air = scatter * (0.51 - 0.18 * high) + fog.rgb * 0.80 + sky * 0.48;

    return mix(c, air, mist);
}

#ifndef PHONE
vec3 streaks(highp vec3 p, vec3 v, float tilt, float pool) {
    float horizontal = max(length(v.xz), 0.02);
    vec2 go = -v.xz / horizontal;
    float slope = v.y / horizontal;
    vec3 sum = vec3(0.0);
    float soft = mix(0.185, 0.050, pool);
    float thin = mix(0.027, 0.009, pool);

    for (int i = 0; i < RAYS; i++) {
        highp vec3 d = rayAt[i].xyz - p;
        float along = dot(d.xz, go);

        if (along < 0.25 || rayHue[i].w <= 0.0) continue;

        float shift = d.x * go.y - d.z * go.x + tilt * along;
        float side = abs(shift);
        float front = mix(clamp(-dot(rayOut[i].xy, go) * 1.6, 0.0, 1.0), 1.0, rayOut[i].w);
        float wide = rayOut[i].z * mix(clamp(abs(dot(rayOut[i].xy, go)), 0.12, 1.0), 1.0, rayOut[i].w);
        float blur = 0.03 + along * thin;
        float width = wide + blur;
        float flank = (1.0 - smoothstep(0.0, width * 1.2, side)) * wide / width;

        if (flank * front < 0.002) continue;

        float half_ = rayAt[i].w / along;
        float gap = d.y / along - slope;
        float off = gap / (half_ * 0.82 + soft);
        float tall = (half_ + 0.02) / ((1.0 + off * off * (1.0 + 0.24 * off * off)) * (half_ + 0.02 + soft * 0.45));

        sum += rayHue[i].rgb * (flank * front * tall);
    }

    return sum;
}
#endif

void main() {
    if (layer == 21.0) {
        color = graded(skyline(length(eye - world)));
        return;
    }

    highp vec2 across = dFdx(uv);
    highp vec2 along = dFdy(uv);
    float foot = sqrt(max(dot(across, across), dot(along, along)));
    float mip = log2(max(foot * float(textureSize(skin, 0).x), 0.001));
#if defined(WEAK_CARD) || defined(PHONE)
    highp vec2 st = uv;
    if (layer == 28.0 && mip < 0.0) {
        highp float span = float(textureSize(skin, 0).x);
        highp vec2 f = fract(uv * span - 0.5);
        st += (smoothstep(0.0, 1.0, f) - f) * (0.54 * smoothstep(0.0, 1.35, -mip) / span);
    }
#ifdef PHONE
    vec4 t = texture(skin, vec3(uv, layer));
    if (layer == 28.0 && mip < 0.0) t = textureGrad(skin, vec3(st, layer), across, along);
#else
    vec4 t = textureGrad(skin, vec3(st, layer), across, along);
#endif
#else
    vec4 t = texture(skin, vec3(uv, layer));
#endif
    vec3 n = normalize(normal);
    vec3 flatN = n;
    highp vec3 toEye = eye - world;
    float far = length(toEye);
    vec3 v = toEye / far;
    float rough = 0.85;
#ifndef PHONE
    bool retail = layer == 28.0 && uv.y < 0.625 && gain.w > 0.5;
#ifdef WEAK_CARD
    if (retail) {
        vec2 scale = vec2(1.0, 1.6);
        t.rgb = textureGrad(storeImage, uv * scale, across * scale, along * scale).rgb;
    }
#endif
#endif
    bool inside = layer == 20.0 || layer == 28.0;
    float glass = inside ? 1.0 : 1.0 - step(0.5, abs(layer - 12.0));
    bool walked = flatN.y > 0.7 && (abs(layer - 7.0) < 1.5 || layer == 13.0 || layer == 15.0 || layer == 19.0) && world.y > -0.6 && world.y < 5.0;
    vec3 wave = flatN;
    vec4 calm = t;

    if (walked) calm = textureLod(skin, vec3(uv, layer), max(mip, 0.0) + 2.5);

#ifndef PHONE
    vec4 r = texture(relief, vec3(uv, layer));

    rough = r.b;

#ifndef WEAK_CARD
    highp vec3 dx = dFdx(world);
    highp vec3 dy = dFdy(world);
    vec3 a = cross(dy, n);
    vec3 b = cross(n, dx);
    vec3 tu = a * across.x + b * along.x;
    vec3 tv = a * across.y + b * along.y;
    float k = inversesqrt(max(max(dot(tu, tu), dot(tv, tv)), 1e-12));
    vec2 bump = (r.rg * 2.0 - 1.0) * (1.0 - smoothstep(22.0, 55.0, far));

    n = normalize(n + (tu * bump.x - tv * bump.y) * k);

    if (walked) {
        wave = normalize(mix(flatN, n, 0.40));
    }
#endif
#endif

#if !defined(WEAK_CARD) && !defined(PHONE)
    if (inside) {
        vec2 side = layer == 20.0 ? vec2(0.25) : uv.y < 0.625 ? vec2(1.0, 0.625) : vec2(0.5, 0.375);
        vec2 corner = layer == 20.0 ? floor(uv * 4.0) * 0.25 : uv.y < 0.625 ? vec2(0.0) : vec2(step(0.5, uv.x) * 0.5, 0.625);
        vec2 slide = vec2(dot(v, tu), dot(v, tv)) * k / max(dot(v, flatN), 0.25);
        highp vec2 pane = (uv - corner) / side;
        if (layer == 28.0) {
            highp vec2 at = 0.06 + 0.88 * pane;
            vec2 travel = clamp(slide * vec2(0.067, 0.098), vec2(-0.052), vec2(0.052));
            float aisle = smoothstep(0.07, 0.31, min(at.x, 1.0 - at.x));
            float counter = smoothstep(0.51, 0.76, at.y);
            float depth = (0.43 + 0.57 * aisle) * (1.0 - 0.59 * counter);
            highp vec2 st = corner + (at - travel * depth) * side;
            vec2 gx = across * 0.88;
            vec2 gy = along * 0.88;

            if (retail) {
                vec2 scale = vec2(1.0, 1.6);
                t.rgb = textureGrad(storeImage, st * scale, gx * scale, gy * scale).rgb;
            } else {
                t = textureGrad(skin, vec3(st, layer), gx, gy);
            }
            if (!retail && mip < 0.5) {
                highp vec2 px = vec2(1.0 / float(textureSize(skin, 0).x), 0.0);
                vec4 around = textureLod(skin, vec3(st + px, layer), 0.0) + textureLod(skin, vec3(st - px, layer), 0.0)
                    + textureLod(skin, vec3(st + px.yx, layer), 0.0) + textureLod(skin, vec3(st - px.yx, layer), 0.0);
                vec4 reliefEdge = clamp(t - 0.25 * around, -0.075, 0.075);
                t = clamp(t + reliefEdge * (0.68 * (1.0 - smoothstep(-0.75, 0.5, mip))), 0.0, 1.0);
            }
        } else {
            vec2 at = 0.12 + 0.76 * pane - clamp(slide * 0.07, vec2(-0.12), vec2(0.12));
            t = textureGrad(skin, vec3(corner + clamp(at, 0.01, 0.99) * side, layer), across * 0.42, along * 0.42);
        }
    }
#endif

    float grey = dot(t.rgb, vec3(0.333));
    vec3 paint = t.rgb * mix(vec3(dot(tint.rgb, vec3(0.30, 0.45, 0.25))), tint.rgb, layer < 19.5 && layer != 16.0 && layer != 17.0 ? 0.32 : 1.0);
#ifndef PHONE
    bool rough_skin = layer < 19.5 && layer != 12.0;

    if (rough_skin && far < 26.0) {
        highp vec2 q = abs(flatN.y) > 0.6 ? world.xz : abs(flatN.x) > abs(flatN.z) ? vec2(world.z, -world.y) : vec2(world.x, -world.y);
        vec3 big = texture(skin, vec3(q * vec2(0.115, 0.115) + 0.37, 29.0)).rgb;
        vec3 small = vec3(big.b, big.g, big.r);
        float upright = 1.0 - smoothstep(0.3, 0.7, abs(flatN.y));
        float leak = max(big.g, small.g * 0.8) * upright;
        float dirt = (0.55 + 0.90 * big.r) * (0.75 + 0.50 * small.r);

        paint *= mix(1.0, dirt, 0.85) * (0.80 + 0.40 * small.b);
        paint = mix(paint, paint * vec3(0.42, 0.33, 0.27), clamp(leak * 0.95, 0.0, 0.9));

        if (walked && layer == 15.0) {
            float worn = smoothstep(0.46, 0.62, 0.55 * big.r + 0.65 * small.r + 0.25 * (small.b - 0.5));

            paint = mix(vec3(0.24, 0.245, 0.26) * (0.6 + 0.7 * small.r), paint * 0.78, worn);
        }
        rough = clamp(rough - 0.22 * leak + 0.25 * (0.5 - small.r), 0.1, 1.0);
        paint *= mix(1.0, 0.45 + 0.55 * smoothstep(0.0, 1.1, world.y + 0.35 * (big.r - 0.5)), upright * step(-0.2, world.y) * step(world.y, 2.0));
    }
#endif

    if (walked && abs(layer - 7.0) < 0.5) {
        highp vec2 q = vec2(world.x / 5.3, world.z / 3.7) + vec2(0.31, 0.17);
        highp vec2 cell = floor(q);
        vec2 f = fract(q);
        float pick = dice(cell + 40.0);
        float size = dice(cell + 71.0);
        vec2 lo = vec2(0.10, 0.12) + 0.12 * size;
        vec2 hi = vec2(0.62, 0.70) + 0.24 * size;
        vec2 e = min(f - lo, hi - f) * vec2(5.3, 3.7);
        float inner = min(e.x, e.y);
        float has = step(0.62, pick);

        paint = mix(paint, tint.rgb * 0.54, 0.35);
        paint *= 1.0 - has * (0.17 - 0.28 * step(0.84, pick)) * smoothstep(0.0, 0.03, inner) - 0.30 * has * (1.0 - smoothstep(0.008, 0.024, abs(inner)));
    }

#ifdef PHONE
    vec4 lit = lampsAt(world + flatN * 0.5 + n * 0.35);
#else
    highp vec3 stand = world + flatN * 0.42;
    vec4 lit = fineAt(stand);
    lit.rgb = vivid(lit.rgb) * 2.35;
    lit.rgb /= 1.0 + 0.22 * max(max(lit.r, max(lit.g, lit.b)) - 2.6, 0.0);
    vec4 direction = textureLod(lean, (stand - vec3(-56.0, -3.0, -56.0)) / vec3(112.0, 24.0, 112.0), 0.0);
    vec3 way = direction.xyz * 2.0 - 1.0;
    float shut = direction.a;
#endif
    float open = lit.a;
    float damp = 0.0;
    float pool = 0.0;
#ifndef PHONE
    float filmDepth = 0.0;
    vec2 grainUV = world.xz * vec2(0.47, 0.39);
    vec2 gradX = dFdx(grainUV);
    vec2 gradY = dFdy(grainUV);
#endif

    if (walked) {
        vec4 w = texture(pools, world.xz / 104.0 + 0.5);
        float still = dot(calm.rgb, vec3(0.333));
        float field = (world.y > 0.9 ? w.g : w.r) + (calm.r - 0.5) * 0.12 + (0.5 - still) * 0.22 + (wet - 0.35) * 0.58 + 0.05;

        damp = smoothstep(0.38, 0.56, field);
#ifdef PHONE
        pool = smoothstep(0.58, 0.91, field + 0.42 * (grey - still));
        paint *= 1.0 - 0.38 * damp - 0.22 * pool;
        n = normalize(mix(n, flatN, max(damp * 0.35, pool * 0.93)));
        wave = normalize(flatN + vec3(t.g - calm.g, 0.0, t.r - calm.r) * 0.28 * damp * (1.0 - pool * 0.65));
#else
        // The pool map describes drainage. Fine aggregate and paving joints
        // break the film even where the road is saturated.
        vec2 grit = textureGrad(skin, vec3(grainUV, 29.0), gradX, gradY).rb - vec2(0.49, 0.48);
        vec2 slope = r.rg - 0.5;
        float seam = smoothstep(-0.13, -0.01, grey - still);
        float broken = grit.x + 0.9 * (grey - still) + (slope.x - slope.y) * 0.8;

        pool = smoothstep(0.62, 1.0, field + broken * 0.46);
        filmDepth = smoothstep(-0.16, 0.24, broken + (pool - 0.6) * 0.18 + max(wet - 0.4, 0.0) * 0.125) * (0.20 + 0.80 * seam);
        paint *= 1.0 - 0.28 * damp - 0.18 * pool;
        n = normalize(mix(n, flatN, max(damp * 0.26, pool * 0.56)));
        wave = normalize(mix(wave, flatN, pool * 0.62) + vec3(grit * 0.072 + slope * 0.09, 0.0).xzy);
#ifndef WEAK_CARD
        if (wet > 0.9 && far < 22.0) wave = normalize(wave + vec3(drops(world.xz), 0.0).xzy * 0.2 * damp);
#endif
#endif
    }

    if (inside) paint *= 0.22;

    vec3 base = paint * paint * vec3(0.92, 0.93, 1.12);
    vec3 fill = mix(skyLow, skyHigh, n.y * 0.5 + 0.5) * (0.22 + 0.78 * open);
    float key = max(dot(n, moon), 0.0) * smoothstep(0.15, 0.75, open);
#ifdef PHONE
    float beam = max(lit.r, max(lit.g, lit.b));

    lit.rgb = lit.rgb * (beam + 0.08) / ((beam + 0.12) * (1.0 + 0.23 * beam));

    vec3 c = base * (fill + moonColor * key + lit.rgb);
#else
    float pull = min(length(way), 1.0);
    vec3 aim = way / max(pull, 0.001);
    float met = dot(n, aim);
    float shape = mix(0.50, max(met, 0.0) * 1.9 + 0.04, smoothstep(0.05, 0.75, pull));
    vec3 c = base * ((fill + moonColor * key) * shut + lit.rgb * shape * mix(shut, 1.0, 0.35 * pull));
    vec3 mid = normalize(aim + v);
    float tight = mix(90.0, 7.0, rough);

    c += lit.rgb * pull * step(0.0, met) * pow(max(dot(n, mid), 0.0), tight) * (1.0 - rough) * 0.22 * shut * (0.4 + 0.6 * grey);
#endif
    float facing = max(dot(n, v), 0.0);
    float edge = 1.0 - facing;
    float steep = edge * edge * edge * edge * edge;
    float graze = edge * edge * edge;

#ifndef PHONE
    if (!walked && layer < 20.0 && world.y > 0.3) rough = mix(rough, 0.20, smoothstep(0.35, 0.85, flatN.y) * 0.75);
#endif

    if (damp > 0.02) {
        facing = max(dot(wave, v), 0.0);
        edge = 1.0 - facing;
        graze = edge * edge * edge;
        steep = graze * edge * edge;

        vec3 m = reflect(-v, wave);

        m.y = max(m.y, 0.02);
        m = normalize(m);

        float film = mix(0.85 * damp * smoothstep(0.25, 0.55, dot(calm.rgb, vec3(0.333)) + 0.12), 1.0, pool);
        float spread = mix(0.16, 0.05, pool);
        vec3 seen;

#ifndef PHONE
        // Project actual lamp extents along the reflected ray, with a
        // tapered lobe across its width and a wet, broken tail at grazing angles.
        float tilt = dot(vec2(v.z, -v.x), wave.xz) * 0.45;
        film *= 0.13 + 0.95 * filmDepth;
        float share = film * (0.065 + 1.55 * graze) * gain.z;
        vec3 glint = share > 0.006 * thrift ? streaks(world, vec3(-m.x, m.y, -m.z), tilt, pool) : vec3(0.0);
        float peak = max(glint.r, max(glint.g, glint.b));

        seen = share > 0.02 * thrift ? trace(world + flatN * 0.12, m, spread) * mix(0.43, 0.64, pool) : skyLow * 0.1;
        seen += glint * mix(1.18, 0.65, pool) / (1.0 + 0.34 * peak);
#else
        // On tile GPUs, take two radiance samples along the ground
        // reflection instead of an eight-step 3D texture walk per pixel.
        highp vec3 origin = (world + flatN * 0.12 - vec3(-64.0, -2.5, -64.0)) / vec3(128.0, 16.0, 128.0);
        highp vec3 ray = m / vec3(128.0, 16.0, 128.0);
        vec4 nearLight = textureLod(mirror, origin + ray * 3.3, 0.35);
        vec4 farLight = textureLod(mirror, origin + ray * 8.2, 1.35);
        vec3 reflected = nearLight.rgb * nearLight.rgb * 8.0 + farLight.rgb * farLight.rgb * 13.0;
        seen = reflected / (1.0 + reflected * 0.42) + lit.rgb * 0.07 + skyHigh * 0.24;
#endif
#ifdef PHONE
        seen *= mix(0.25 + 1.15 * smoothstep(0.10, 0.42, mix(grey, dot(calm.rgb, vec3(0.333)), 0.5)), 0.9, pool);
#endif
        seen += skyHigh * (open * (0.06 + 0.46 * wet));
        c = c * (1.0 - film * steep * 0.6) + seen * film * (0.065 + 1.55 * graze) * gain.z;
    } else {
        rough = mix(rough, 0.12, glass);

        float gloss = (1.0 - rough) * (1.0 - rough);

        if (glass > 0.5) {
            vec3 m = reflect(-v, n);
            vec4 one = lampsAt(world + flatN * 0.4 + m * 1.6);
            vec4 two = lampsAt(world + flatN * 0.4 + m * 5.0);
            vec3 seen = one.rgb * 0.30 + two.rgb * 0.55;

            c += (seen / (1.0 + 0.5 * max(seen.r, max(seen.g, seen.b))) + airAt(m) * two.a) * (0.04 + 0.7 * steep * (1.0 - rough)) * gloss;
        }
    }

    vec3 fixture = tint.rgb;
#ifndef PHONE
    if (retail) {
        float white = max(fixture.r, max(fixture.g, fixture.b));
        fixture = mix(fixture, vec3(white), 0.56 * (1.0 - smoothstep(4.0, 14.0, far)));
    }
#endif
    vec3 shine = vivid(t.rgb * fixture * t.rgb * fixture) * t.a;

    // A single filtered radiance mask preserves the luminous edge of each
    // filament. Its broad scatter is already baked into the housing.
    if (layer == 22.0 || layer == 23.0 || layer == 27.0 || layer == 30.0) {
        float core = smoothstep(0.61, 0.87, t.a);
        shine = shine * (0.88 + 0.54 * (1.0 - t.a)) + vec3(0.12 * core * core);
    }

    float beat = tint.a;

    if (beat > 0.35 && beat < 0.75) beat = mix(layer == 28.0 ? 0.6 : 0.10, 1.0, smoothstep(-0.35, 0.05, sin(clock * 0.8 + beat * 97.0) + 0.45 * sin(clock * 2.9 + beat * 61.0)));

    if (layer == 25.0) {
        float f = abs(fract(uv.y * 8.0) - 0.5) * 2.0;
        float hot = pow(max(dot(n, v), 0.0), 2.0) * (1.0 - f * f);
        vec3 hue = tint.rgb * t.rgb;

        hue /= max(max(hue.r, max(hue.g, hue.b)), 0.05);

        float force = smoothstep(0.0, 0.7, max(tint.r, max(tint.g, tint.b)));

        hot *= force;
        shine = (hue * hue * 0.42 + vec3(0.42) * hot * hot * hot / (1.0 + far * 0.08)) * (0.75 + 0.25 * grey) * 0.76 * force / (1.0 + far * 0.010);
    }

    if (layer == 28.0) {
        float intensity = max(shine.r, max(shine.g, shine.b));
        shine *= 0.99 / (1.0 + 0.85 * intensity);
    }
    c += shine * gain.y * beat * (inside ? 1.32 : 1.0);
    c = veil(c, far, world.y);
#ifndef PHONE
    c += fineAt(eye - v * min(far * 0.5, 19.0)).rgb * min(far * 0.00048, 0.018);
#endif
    color = graded(c);
}
