// The view direction is world-space. Stereographic coordinates cover the
// visible hemisphere without an azimuth seam or a pole at the zenith.
uniform vec4 weather; // cloud cover, night, aurora, rain
uniform vec2 celestial; // Milky Way, sunset

// Break up clear daytime panoramas in world space. Shade the dense cores
// slightly cooler than their sunlit edges, keeping the original solar halo.
vec3 scatteredDaylight(vec3 sky, vec3 d, float h) {
    vec2 uv = d.xz / (h + 0.24) * 2.20 + vec2(0.7, 3.5);
    float bank = fbm(uv);
    float billow = fbm(uv * 3.33 + bank * 0.68);
    float wisps = fbm(uv.yx * 13.35 + billow * 0.73);
    float field = 0.61 * bank + 0.25 * billow + 0.14 * wisps;
    float edge = 0.648 - weather.x * 0.42;
    float cover = smoothstep(edge, edge + 0.083, field) * smoothstep(0.07, 0.34, h);
    float shade = smoothstep(edge + 0.048, edge + 0.15, field);
    vec3 cloud = mix(vec3(0.98, 0.985, 1.0), vec3(0.61, 0.68, 0.79), shade);
    return mix(sky, max(sky, cloud), cover * 0.87);
}

vec3 starlight(vec2 p, float population, float dust) {
    vec2 cell = floor(p);
    vec3 h = fract(cell.xyx * vec3(0.1031, 0.1030, 0.0973));
    h += dot(h, h.yzx + 33.33);
    h = fract((h.xxy + h.yzz) * h.zyx);
    vec2 q = fract(p) - (0.12 + h.xy * 0.76);
    float px = max(length(fwidth(p)) * 0.59, 0.025);
    float rare = smoothstep(0.942, 1.0, h.z);
    float r = 0.048 + 0.061 * rare;
    // Reduce peak energy as the projected star becomes subpixel.
    float w = max(px, r);
    float flux = (0.31 + 1.1 * rare) * min(1.0, r / px);
    float point = exp2(-dot(q,q) * 2.4 / (w * w));
    vec3 tint = mix(vec3(0.78,0.88,1.0), vec3(1.0,0.88,0.73), smoothstep(0.75,1.0,h.x));
    return tint * point * flux * step(1.0 - population - 0.32 * dust, h.z);
}

// Reuse the mipmapped cloud field. Independent, warped fields erode the
// stellar clouds, cut through them and add knots of finer dust.
vec3 milkyWay(vec2 p, out float stars) {
    vec2 v = vec2(p.x - 0.015, p.y - 0.565);
    vec2 warp = vec2(fbm(v * 4.1 + 2.0), fbm(v.yx * 5.3 - 1.7)) - 0.48;
    vec2 q = v + warp * 0.17;
    float cloud = fbm(q * vec2(5.1,8.6) + vec2(4.8,1.2));
    float detail = fbm(q.yx * 32.0 + warp * 1.6);
    float grain = fbm(v * 172.0 + warp * 4.0);
    float fissure = fbm(q * 12.5 + 1.3 * warp + detail * 0.76);
    float lanes = smoothstep(0.015,0.14,abs(fissure - 0.49 + 0.11 * (grain - 0.5)));
    vec2 a = vec2(q.x, q.y - 0.19 * q.x);
    vec2 b = vec2(q.x - 0.42, q.y + 0.08);
    vec2 c = vec2(q.x + 0.47, q.y - 0.10);
    float bulk = exp2(-dot(a*a,vec2(3.6,23.0))) + 0.56 * exp2(-dot(b*b,vec2(12.0,14.0)))
               + 0.45 * exp2(-dot(c*c,vec2(8.0,18.0)));
    float field = clamp(0.47 * cloud + 0.31 * detail + 0.22 * grain,0.0,1.0);
    float dust = bulk * smoothstep(0.25,0.74,field) * (0.54 + 0.46 * lanes);
    float knots = smoothstep(0.51,0.72,field) * (0.4 + grain);
    float violet = smoothstep(0.49,0.73,cloud + warp.y * 0.5);
    vec3 hue = mix(vec3(0.30,0.39,0.66), vec3(0.61,0.49,0.81), violet);
    vec3 core = mix(vec3(0.59,0.70,0.98), vec3(1.0,0.77,0.55), smoothstep(0.41,0.63,detail - warp.x));
    stars = min(dust * 1.9,1.0);
    return dust * (hue * (0.45 + 0.36 * grain) + core * knots * 0.53);
}

vec3 aurora(vec3 d) {
    vec2 axis = normalize(d.xz);
    float a = atan(axis.y,axis.x);
    float drift = sin(time * 0.049) * 0.17;
    float fold = 6.0*a + 1.47*sin(3.0*a + drift) + 0.52*sin(9.0*a - drift);
    float billow = fbm(axis * 4.6 + drift);
    float edge = 0.25 + 0.096*sin(2.0*a + 1.6) + 0.066*sin(fold)
        + 0.021*sin(3.0*fold + 0.6) + 0.083*(billow-0.5);
    float y = (d.y - edge) / (0.074 + 0.25 * billow);
    vec2 lean = vec2(-axis.y,axis.x) * (y + drift);
    float folds = fbm(axis * 17.0 + 1.2 * lean + drift);
    float ray = fbm(axis * 94.0 + 3.3 * lean);
    float arc = smoothstep(-0.72,0.67,sin(3.0*a - 0.6) + 0.48*sin(fold) + billow - 0.49);
    float foot = y + 0.08 * (folds - 0.5);
    float glow = smoothstep(-0.14,0.055,foot) * exp2(-max(0.0,foot) * 2.35);
    float second = y - 0.74 - 0.55*sin(fold + billow);
    glow += 0.27 * smoothstep(-0.11,0.09,second) * exp2(-max(0.0,second)*3.5) * (1.0-arc*0.64);
    vec3 color = mix(vec3(0.10,1.0,0.58), vec3(0.06,0.74,0.79),smoothstep(0.04,0.65,y));
    color = mix(color,vec3(0.56,0.34,0.88),smoothstep(0.65,1.5,y));
    return color * (0.085 + 0.96 * arc) * glow * (0.15 + folds * (0.60 + 1.47*ray));
}

vec3 environmentSky(vec3 d, float h) {
    float s = max(dot(d,sunDir),0.0);
    vec2 axis = normalize(sunDir.xz);
    vec2 p = vec2(dot(d.xz, vec2(axis.y,-axis.x)), dot(d.xz,axis)) / (1.0+h);
    vec3 sky = mix(fogColor,skyZenith,1.0-exp2(-h*4.6));
    if (weather.y > 0.5) {
        float dust = 0.0;
        float fade = smoothstep(0.025,0.28,h);
        if (celestial.x > 0.0) sky += milkyWay(p,dust) * fade;
        vec3 dots = starlight(p * 136.0,0.31,dust);
        if (celestial.x > 0.0) {
            dots += starlight(p.yx * 378.0 + 2.2,0.34,dust) * (0.81 + dust * 1.54);
        } else {
            float moon = 1.0 - weather.z * 0.49;
            float angle = length(d-sunDir);
            float mask = 1.0 - smoothstep(0.033,0.036,angle);
            float rock = fbm(p * 145.0) + 0.36 * fbm(p.yx * 394.0);
            sky += vec3(0.21,0.34,0.53) * (0.22*pow(s,54.0)+0.54*pow(s,570.0)) * moon;
            vec3 disk = vec3(0.83,0.92,1.0) * (0.79 + 0.32*smoothstep(0.43,0.94,rock));
            sky = mix(sky,disk,mask * moon);
            dots *= smoothstep(0.037,0.13,angle);
            if (weather.z > 0.0 && h < 0.94) sky += aurora(d) * (1.0-smoothstep(0.72,0.94,h));
        }
        return sky + dots * fade;
    }
    if (weather.x > 0.8 && weather.w == 0.0) {
        return mix(fogColor,skyZenith,1.0-exp2(-4.15*h)) + 0.085 * (fbm(p * 6.0) - 0.5);
    }
    vec2 uv = d.xz / (h + 0.21);
    vec2 q = uv * 1.36 + 0.66 * fbm(uv * 0.86 + 3.7);
    if (weather.w == 0.0) q += vec2(0.05,0.21) * fbm(uv * 3.0 + 1.35);
    float field = 0.70*fbm(q) + 0.21*fbm(q * 3.76 + 1.3) + 0.09*fbm(q.yx * 10.0);
    if (weather.w > 0.0) {
        float light = smoothstep(0.18,0.83,field);
        return mix(sky,mix(skyZenith,fogColor,light),smoothstep(0.0,0.21,h))
            + vec3(0.30,0.32,0.33) * smoothstep(0.54,0.74,field) * pow(s,4.0);
    }
    float evening = celestial.y;
    float across = smoothstep(-0.94,0.88,dot(d.xz,axis));
    vec3 rose = mix(vec3(0.90,0.72,0.84),vec3(0.90,0.37,0.28),evening);
    vec3 low = mix(fogColor,rose,smoothstep(0.02,0.24,h));
    sky = mix(low,skyZenith,smoothstep(0.045,0.70,h));
    sky = mix(sky,skyZenith,0.21*(1.0-across));
    vec3 glow = mix(vec3(1.0,0.91,0.70),vec3(1.0,0.74,0.28),evening);
    sky = mix(sky,glow,0.67*pow(s,12.0));
    float veil = smoothstep(0.47,0.74,field+0.19*(weather.x-0.45)) * smoothstep(0.055,0.24,h);
    vec3 cloud = mix(vec3(1.0,0.78,0.84),vec3(1.0,0.44,0.23),evening);
    cloud = mix(cloud,glow,0.78*pow(s,4.0));
    cloud = mix(cloud,skyZenith,smoothstep(0.64,0.93,field)*0.82);
    sky = mix(sky,vec3(1.0,0.97,0.79),smoothstep(0.99945,0.99968,s));
    return mix(sky,cloud,veil*0.94);
}
