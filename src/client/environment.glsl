// The view direction is world-space. Stereographic coordinates cover the
// visible hemisphere without an azimuth seam or a pole at the zenith.
uniform vec4 weather; // cloud cover, night, aurora, rain
uniform vec3 celestial; // Milky Way, sunset, fitted daylight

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
    float shade = smoothstep(edge + 0.032, edge + 0.17, field + 0.14 * (bank - wisps));
    vec3 cloud = mix(vec3(0.98, 0.985, 1.0), vec3(0.53, 0.61, 0.74), shade);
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
    float falloff = 3.15 - rare * 1.75;
#ifdef CLOUD_BAKE
    // Compensate for the footprint of the cubemap's reconstruction filter.
    // A narrower Gaussian needs proportionally more peak flux.
    float core = 1.30 * exp2(-r2 * (1.30 * falloff));
#else
    float core = exp2(-r2 * falloff);
#endif
    float flux = core * (0.155*m + 0.89*rare*rare) + 0.082*rare*rare*exp2(-r2*0.28);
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
    float radius = 0.0385 - weather.z*0.0025;
    float pixel = max(length(dFdx(d)),length(dFdy(d)));
    float aa = 0.65*pixel;
    float rim = max(angle-radius,0.0);
    float halo = (0.115 - 0.071*weather.z)*exp2(-38.0*angle*angle) + 0.125*exp2(-580.0*rim*rim) + 0.20*exp2(-rim*168.0);
    sky += mix(vec3(0.54,0.69,0.92),vec3(0.04,0.43,0.55),weather.z)*halo;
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
    float albedo = 0.638+0.242*highland+0.41*stone+0.17*warp.x;
    albedo += 0.12*exp2(-basin(uv,vec2(-0.14,-0.68),vec2(11.0)));
    vec3 disk = vec3(0.965,0.982,1.0)*albedo*(0.70+0.30*smoothstep(-0.12,0.57,light))
              + vec3(0.018,0.028,0.048);
    disk = mix(disk, disk*vec3(0.80,0.90,0.90),weather.z);
    return mix(disk,sky,smoothstep(radius-aa,radius+aa,angle));
}

vec3 skyLow(vec2 uv, vec2 dx, vec2 dy, float rise) {
    float low = 1.0 - smoothstep(-0.13,0.03,rise);
    if (low <= 0.0) return textureGrad(photoSky,uv,dx,dy).rgb;
    dx.x += 0.035*low;
    uv.y = max(uv.y,0.08*low);
    vec3 sum = vec3(0.0);
    for (float i = -1.5; i < 2.0; i += 1.0) sum += textureGrad(photoSky,uv + vec2(i*0.04*low,0.0),dx,dy).rgb;
    return sum * 0.25;
}

// A direction lookup in the same frame as the moon. The fitted map stores
// extended emission only.
vec3 nightField(vec2 p, float h, float rise) {
    // The calibration camera is 0.1875 radians east of the Alpine moon.
    float az = 0.1875 - atan(p.x, p.y + 1e-7);
    vec2 uv = vec2(az*(0.5/PI) + 0.5, h);
    // Only longitude repeats. Fold the derivative across the date line
    // before filtering, and keep both ends of the latitude range inside.
    vec2 dx = dFdx(uv), dy = dFdy(uv);
    dx.x -= round(dx.x);
    dy.x -= round(dy.x);
    uv.y = clamp(uv.y, 0.006, 0.985);
    vec3 field = skyLow(uv,dx,dy,rise);
    return mix(field,vec3(0.043,0.071,0.149),smoothstep(0.927,0.995,h));
}

float grain() {
    return fract(52.9829189*fract(dot(gl_FragCoord.xy, vec2(0.06711056,0.00583715)))) - 0.5;
}

vec3 borealAir(vec3 d, float h, vec2 axis) {
    vec3 p = vec3(dot(d.xz,axis), d.y, dot(d.xz,vec2(-axis.y,axis.x)));
    vec3 sky = mix(vec3(0.024,0.075,0.105), vec3(0.016,0.046,0.108), smoothstep(0.0,0.42,h));
    sky = mix(sky, vec3(0.018,0.032,0.088), smoothstep(0.35,1.0,h));
    sky += vec3(0.020,0.085,0.062)*exp2(-h*9.0);
    float low = (h-0.30)*4.2, high = (h-0.62)*3.6;
    vec2 q = p.xz/(1.0+h);
    float veil = fbm(q*2.6 + vec2(0.7,3.1));
    sky += vec3(0.006,0.100,0.096)*exp2(-low*low)*smoothstep(0.25,0.8,veil)*(0.8+0.2*p.x);
    sky += vec3(0.046,0.012,0.062)*exp2(-high*high)*smoothstep(0.75,0.25,veil);
    float band = dot(p, vec3(0.5214,0.4212,0.7421));
    float cloud = fbm(q*7.0 + 2.3);
    float dust = fbm(q.yx*21.0);
    float lane = (band+0.2*(cloud-0.5))*13.0;
    float way = exp2(-26.0*band*band)*(0.35+0.9*cloud)*(0.6+0.8*dust)*(1.0-0.62*exp2(-lane*lane));
    sky += way*vec3(0.075,0.085,0.140)*smoothstep(0.03,0.4,h);
    return sky + grain()/255.0;
}

vec3 dayField(vec2 p, float h, float rise) {
    float az = 0.1875 - atan(p.x, p.y + 1e-7);
    vec2 uv = vec2(az*(0.5/PI) + 0.5, h);
    vec2 dx = dFdx(uv), dy = dFdy(uv);
    dx.x -= round(dx.x);
    dy.x -= round(dy.x);
    uv.y = clamp(uv.y, 0.004, 0.996);
    return skyLow(uv,dx,dy,rise);
}

vec3 environmentSky(vec3 d, float h) {
    float s = max(dot(d,sunDir),0.0);
    vec2 axis = normalize(sunDir.xz);
    vec2 p = vec2(dot(d.xz, vec2(axis.y,-axis.x)), dot(d.xz,axis)) / (1.0+h);
    vec3 sky = mix(fogColor,skyZenith,1.0-exp2(-h*4.6));
    if (weather.y > 0.5) {
        if (weather.z > 0.0) return moonlight(borealAir(d,h,axis),d,axis,length(d-sunDir));
        float fade = smoothstep(0.025,0.26,h);
        bool galaxy = celestial.x > 0.0;
        if (galaxy) sky = nightField(p,h,d.y);
        float dust = galaxy ? smoothstep(0.16,0.53,sky.b) : 0.0;
        float cluster = galaxy ? dust : smoothstep(0.25,0.78,fbm(p*7.3));
        float population = (0.19+0.23*cluster+0.11*dust)*(1.0+h)*(1.0+h);
        vec3 dots = starlight(p*166.0,min(0.93,population*0.82));
        if (galaxy) {
            dots += starlight(p.yx*378.0+2.2,0.25+0.32*dust)*(0.24+0.35*dust);
        } else {
            float angle = length(d-sunDir);
            dots *= smoothstep(0.027,0.15,angle);
            dots *= 1.9;
            sky = moonlight(sky,d,axis,angle);
        }
        return sky + dots * fade;
    }
    if (celestial.z > 0.0) {
        sky = dayField(p,h,d.y);
        if (weather.w > 0.0) return sky;
        float angle = length(d-sunDir);
        float aa = max(0.00025,0.55*fwidth(angle));
        float disc = 1.0-smoothstep(0.024-aa,0.024+aa,angle);
        vec3 glow = mix(vec3(1.0,0.91,0.70),vec3(1.0,0.74,0.28),celestial.y);
        sky = mix(sky,glow,0.36*exp2(-106.0*angle*angle));
        return mix(sky,vec3(1.0,0.993,0.914),disc);
    }
    if (weather.x > 0.8 && weather.w == 0.0) {
        float layer = fbm(d.xz * (1.75 / (h + 0.23)));
        return sky + smoothstep(0.0,0.23,h) * (0.026 + 0.090*smoothstep(0.22,0.76,layer));
    }
    vec2 uv = d.xz / (h + 0.21);
    vec2 q = uv * 1.36 + 0.66 * fbm(uv * 0.86 + 3.7);
    if (weather.w == 0.0) {
        // Windshear stretches the high layer, with fine warm wisps along its edge.
        q += vec2(0.05,0.21) * fbm(uv * 3.0 + 1.35);
        q = vec2(dot(q,vec2(1.14,0.37)),dot(q,vec2(-0.62,1.88)));
    }
    float bank = fbm(q);
    float billow = fbm(q * 3.76 + 1.3);
    float field = 0.65*bank + 0.25*billow + 0.10*fbm(q.yx * 10.0);
    float s4 = s*s;
    s4 *= s4;
    if (weather.w > 0.0) {
        float light = smoothstep(0.30,0.73,field);
        return mix(sky,mix(skyZenith,fogColor,light),smoothstep(0.0,0.21,h))
            + vec3(0.43,0.45,0.49) * smoothstep(0.47,0.73,billow) * s4*s4;
    }
    float evening = celestial.y;
    float across = smoothstep(-0.94,0.88,dot(d.xz,axis));
    vec3 rose = mix(vec3(0.995,0.755,0.802),vec3(1.0,0.43,0.26),evening);
    vec3 low = mix(fogColor,rose,smoothstep(0.02,0.24,h));
    sky = mix(low,skyZenith,smoothstep(0.065,0.69,h));
    sky = mix(sky,skyZenith,0.21*(1.0-across));
    vec3 glow = mix(vec3(1.0,0.91,0.70),vec3(1.0,0.74,0.28),evening);
    sky = mix(sky,glow,(0.52+0.31*evening)*s4*s4);
    // Use angular distance for a narrow antialiased limb at any resolution.
    float angle = length(d-sunDir);
    float aa = max(0.00025,0.55*fwidth(angle));
    float disc = 1.0-smoothstep(0.024-aa,0.024+aa,angle);
    sky = mix(sky,vec3(1.0,0.91,0.67),0.36*exp2(-106.0*angle*angle));
    float veil = smoothstep(0.435,0.675,field+0.19*(weather.x-0.45)) * smoothstep(0.055,0.24,h);
    vec3 cloud = mix(vec3(1.0,0.70,0.80),vec3(1.0,0.435,0.195),evening);
    cloud = mix(cloud,glow,0.86*s4);
    float shade = smoothstep(0.55,0.82,bank + 0.18*(field-billow));
    cloud = mix(cloud,skyZenith,shade*0.62);
    cloud += vec3(0.11,0.062,0.026) * smoothstep(0.46,0.75,billow) * (1.0-shade);
    sky = mix(sky,vec3(1.0,0.993,0.914),disc);
    return mix(sky,cloud,veil*0.94);
}
