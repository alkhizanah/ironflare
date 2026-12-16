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

// Keep positions fixed on the celestial sphere. Transform the offset back
// to pixels so wide camera angles don't stretch point sources into streaks.
vec3 starlight(vec2 p, float population) {
    vec2 cell = floor(p);
    vec3 h = fract(cell.xyx * vec3(0.1031, 0.1030, 0.0973));
    h += dot(h, h.yzx + 33.33);
    h = fract((h.xxy + h.yzz) * h.zyx);
    vec2 q = fract(p) - (0.12 + h.xy * 0.76);
    vec2 dx = dFdx(p), dy = dFdy(p);
    vec2 offset = vec2(dy.y*q.x - dy.x*q.y, dx.x*q.y - dx.y*q.x);
    offset /= max(abs(dx.x*dy.y - dx.y*dy.x), 1e-7);
    float r2 = dot(offset,offset);
    float m = max(0.0, 1.0 - (1.0-h.z) / population);
    float rare = m*m*m*m;
    rare *= rare;
    float core = exp2(-r2 * (3.15 - rare * 1.75));
    float flux = core * (0.18*m + 1.04*rare*rare) + 0.105*rare*rare*exp2(-r2*0.28);
    float color = fract(dot(h.xy,vec2(17.2,41.3)));
    return mix(vec3(0.76,0.86,1.0),vec3(1.0,0.91,0.76),smoothstep(0.52,0.97,color)) * flux;
}

float basin(vec2 p, vec2 center, vec2 scale) {
    vec2 v = (p-center)*scale;
    return dot(v,v);
}

// Project the near face into a tangent frame aligned with the light.
// Only pixels on the disk need the lunar seas and highland detail.
vec3 moonlight(vec3 sky, vec3 d, vec2 axis, float angle) {
    const float radius = 0.027;
    float pixel = max(length(dFdx(d)),length(dFdy(d)));
    float aa = 0.65*pixel;
    float rim = max(angle-radius,0.0);
    float halo = 0.085*exp2(-39.0*angle*angle) + 0.21*exp2(-450.0*rim*rim) + 0.30*exp2(-rim*140.0);
    sky += vec3(0.54,0.69,0.92)*halo*(1.0-0.48*weather.z);
    if (angle >= radius+aa) return sky;

    vec2 uv = vec2(dot(d.xz,vec2(-axis.y,axis.x)),
                   d.y*length(sunDir.xz) - dot(d.xz,axis)*sunDir.y) / radius;
    uv = mat2(0.96,-0.28,0.28,0.96)*uv;
    float z = sqrt(max(0.0,1.0-dot(uv,uv)));
    float lod = log2(512.0*pixel/radius);
    vec2 warp = vec2(textureLod(cloudTex,uv*0.23,lod-2.1).r,
                     textureLod(cloudTex,uv.yx*0.42+0.33,lod-1.25).r)-0.5;
    float stone = textureLod(cloudTex,uv*0.87,lod-0.2).r-0.5;
    vec2 q = uv+warp*0.41;
    float west = min(basin(q,vec2(-0.59,0.10),vec2(3.85,2.3)),
                     basin(q,vec2(-0.31,0.48),vec2(2.95,3.4)));
    west = min(west,basin(q,vec2(-0.32,-0.28),vec2(4.3,5.9)));
    float east = min(basin(q,vec2(0.22,0.43),vec2(4.8,5.0)),
                     basin(q,vec2(0.46,0.15),vec2(4.35,4.55)));
    east = min(east,basin(q,vec2(0.68,-0.07),vec2(6.6,6.5)));
    east = min(east,basin(q,vec2(0.79,0.34),vec2(8.0,7.3)));
    float highland = smoothstep(0.35,1.42,min(west,east)+stone*2.2);
    float light = dot(vec3(uv,z),vec3(-0.27,0.18,0.94));
    float albedo = 0.74+0.23*highland+0.48*stone+0.23*warp.x;
    albedo += 0.22*exp2(-basin(uv,vec2(-0.14,-0.68),vec2(11.0)));
    vec3 disk = vec3(0.89,0.94,1.0)*albedo*(0.65+0.38*smoothstep(-0.15,0.42,light))
              + vec3(0.055,0.069,0.096);
    return mix(disk*(1.0-0.09*weather.z),sky,smoothstep(radius-aa,radius+aa,angle));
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
        float cluster = celestial.x > 0.0 ? dust : smoothstep(0.25,0.78,fbm(p*7.3));
        float population = (0.19+0.23*cluster+0.11*dust)*(1.0+h)*(1.0+h);
        vec3 dots = starlight(p*166.0,min(0.93,population*0.55));
        if (celestial.x > 0.0) {
            dots += starlight(p.yx*378.0+2.2,0.19+0.39*dust)*(0.31+0.62*dust);
        } else {
            float angle = length(d-sunDir);
            dots *= smoothstep(0.032,0.17,angle);
            if (weather.z > 0.0 && h < 0.94) sky += aurora(d) * (1.0-smoothstep(0.72,0.94,h));
            sky = moonlight(sky,d,axis,angle);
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
