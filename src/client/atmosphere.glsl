// Shared by lit props, terrain and vehicles. Inputs and outputs are in the
// existing display space. Keep the lamp texture on the daytime probe unit.
uniform highp vec2 rainTime;
float puddle = 0.0;
vec3 skyTint(vec3 d) {
    return mix(fogColor,reflectedAir.rgb,smoothstep(0.02,0.76,abs(d.y)));
}
#ifdef VERTEX_SKY
in mediump float lampAt;
#endif
vec3 localLight(vec3 col) {
#ifdef VERTEX_SKY
    float pool = lampAt;
    float lens = 0.0;
#else
#ifdef GROUND_RECEIVER
    if (puddle <= 0.01) return col;
#endif
    vec3 l;
    float kind = fixture(worldPos, l);
    if (kind == 0.0) return col;
#ifndef GROUND_RECEIVER
    float pool = diffusePool(l,kind,worldNormal);
    float rr = dot(l.xz,l.xz);
    float lens = 0.0;
    float height = abs(l.y);
    if (kind == 4.0 || kind == 5.0) {
        float underside = max(0.0,-worldNormal.y);
        float core = 1.0 - smoothstep(0.038,0.108,rr);
        lens = core * (1.0-smoothstep(0.07,0.20,height)) * (0.55 + 0.45*underside);
    } else if (kind == 6.0) {
        lens = (1.0-smoothstep(0.06,0.34,rr)) * (1.0-smoothstep(0.16,0.47,height));
    } else if (rr < 2.0 && height < 0.54) {
        float threshold = mix(0.152,0.30,skyResponse.w);
        lens = (1.0-smoothstep(0.2,0.53,height)) * (1.0-smoothstep(0.7,1.9,rr));
        lens *= smoothstep(threshold-0.045,threshold+0.045,max(col.g,col.r)) * (1.0-smoothstep(0.45,0.88,worldNormal.y));
    }
#endif
#endif
#ifdef GROUND_RECEIVER
    vec3 source = vec3(0.0);
#else
    vec3 pigment = mix(col,vec3(dot(col,vec3(0.3,0.5,0.2))),0.55);
    vec3 lit = vec3(1.0,0.49,0.15) * (0.05 + min(pigment * 4.3,vec3(0.88)));
    lit *= 1.0 - min(col * 0.82,vec3(0.55));
    col *= 1.0 - min(pool * lampGrid.w,1.0) * vec3(0.0,0.10,0.48);
    vec3 source = lit * pool + vec3(1.36,0.80,0.32) * lens;
#endif
#if !defined(NO_RAIN) && !defined(VERTEX_SKY)
    // Specular alignment with the virtual lamp below the water plane.
    // A wider lobe along the viewing ray gives the broken vertical streak.
    if (puddle > 0.01 && l.y > 0.0) {
        vec3 v = viewPos - worldPos;
        vec2 e = normalize(v.xz + vec2(0.0001));
        float crossRay = dot(l.xz,vec2(e.y,-e.x));
        float along = dot(l.xz,e) + l.y * length(v.xz) / max(v.y,0.2);
        float glare = exp2(-5.2*crossRay*crossRay - 0.045*along*along);
        float graze = 1.0 - max(v.y,0.0) / max(length(v),0.01);
        source += vec3(1.5,0.86,0.34) * (glare*puddle*graze*graze*(1.0-smoothstep(30.0,110.0,dot(l.xz,l.xz))));
    }
#endif
    if (lampGrid.w > 1.0) source *= lampGrid.w > 1.2 ? vec3(1.16,0.79,0.60) : vec3(1.18,0.88,0.57);
    float intensity = lampGrid.w;
    return col + intensity * source;
}

vec2 dropAway(highp vec2 p) {
    highp vec2 cell = floor(p);
    highp vec2 h = fract(cell * vec2(0.1031,0.1130));
    h += dot(h,h.yx + 19.19);
    return p - cell - 0.3 - 0.4*fract((h.x + h.y) * h);
}

vec2 drops(highp vec2 p, vec2 away, float dist, float water) {
    highp float seed = fract(dot(floor(p),vec2(0.7549,0.5698)));
    highp float beat = rainTime.x * (0.8 + 0.7*seed) + 91.7*seed*seed;
    float age = fract(beat);
    float turn = fract(7.3*seed + 0.618*(beat - age));
    float reach = (0.07 + 0.21*turn) * (0.6 + 0.4*water);
    float rr = dot(away,away) + 0.0001;
    float inv = inversesqrt(rr);
    float x = (rr*inv - reach*age*(2.0 - age)) / (0.022 + 0.05*reach + 0.0022*dist);
    float bell = max(1.0 - 0.22*x*x,0.0);
    float fall = (1.0 - age) * (1.0 - 0.6*turn);
    return away * (inv*x*bell*bell*fall*(1.0 - dist*(1.0/13.0)));
}

#ifdef RAIN_FILM
// Unbaked solids use skyVol on the groundCode unit. Use the vacant
// lightmap unit there, and the classifier unit on baked receivers.
#if defined(LIT_SOLID) && !defined(ROAD_LIGHTMAP)
uniform sampler2D groundLit;
#define FILM_MAP groundLit
#else
uniform sampler2D groundCode;
#define FILM_MAP groundCode
#endif
#endif

#if !defined(GL_ES) && defined(NO_RAIN)
vec3 wetSky(vec3 ray, float turned, float still, float ragged) { return fogColor; }
#elif !defined(GL_ES)
uniform sampler2D stormSky;
vec3 wetSky(vec3 ray, float turned, float still, float ragged) {
    vec2 level = vec2(dot(ray.xz,sunDir.xz) + 1e-6,dot(ray.xz,vec2(sunDir.z,-sunDir.x)));
    vec2 size = abs(level);
    float ratio = min(size.x,size.y)/max(max(size.x,size.y),1e-6);
    float sweep = ratio*(1.0584 - 0.273*ratio);

    if (size.y > size.x) sweep = 1.5708 - sweep;
    if (level.x < 0.0) sweep = 3.14159 - sweep;
    if (level.y < 0.0) sweep = -sweep;

    float h = clamp(ray.y,0.012,0.98);
    float around = (0.1875 - sweep)*0.159155 + 0.5;
    vec3 seen = textureLod(stormSky,vec2(around,h),mix(5.0,2.0,still)).rgb;
    float glow = dot(seen,vec3(0.3,0.59,0.11));
    seen = mix(vec3(glow)*vec3(0.94,1.0,1.06),seen,0.45)*(0.95 + 0.35*still + 2.1*still*smoothstep(0.20,0.52,glow));
    seen = min(seen,vec3(0.78,0.80,0.82));
#ifdef NEON_ROAD
    seen = min(seen*0.9,vec3(0.46))*vec3(0.72,0.92,1.28) + fogColor*0.25;
#endif
    float land = 0.07 + 0.30*abs(ragged - 0.5);
    return mix(seen,fogColor*0.42,0.72*still*(1.0 - smoothstep(land*0.6,land,ray.y))*smoothstep(0.55,0.9,turned));
}
#endif

vec3 wetSurface(vec3 col, vec3 normal, float dist, float road, float open) {
#ifndef GL_ES
    float lying = smoothstep(0.65,0.975,normal.y);
#ifndef NEON_ROAD
    col *= 1.0 - (1.0 - lying)*RAIN_AMOUNT*open*vec3(0.27,0.25,0.21);
#endif
    float amount = RAIN_AMOUNT * lying * open;
#else
    float amount = RAIN_AMOUNT * smoothstep(0.65,0.975,normal.y) * open;
#endif
    if (amount <= 0.0) return col;
    vec3 v = (viewPos - worldPos) / max(dist,0.001);
    float nv = dot(v,normal);
    float angle = clamp(1.0-nv,0.0,1.0);
    // Reuse the sediment mips at two scales. Rain darkens sloping surfaces
    // too, but only near-level patches collect a reflective film.
    highp vec2 q = worldPos.xz;
#ifdef RAIN_FILM
    vec4 tile = textureLod(FILM_MAP, q*0.032, clamp((dist - 7.0)*0.13,0.0,4.0));
    float basin = tile.r + road*0.025;
    float grit = tile.g;
#else
    float film = textureLod(matLib,vec3(q*0.032,44.0),2.0).r;
#if defined(FRONTIER_RECEIVER) && !defined(FRONTIER_BAKED_DETAIL)
    // Far chunks start beyond 85 m. Grit reaches mip 4 at 38 m.
    float grit = textureLod(matLib,vec3(q.yx*0.097,44.0),5.0).r;
#else
    float grit = textureLod(matLib,vec3(q.yx*0.097,44.0),clamp((dist-7.0)*0.13,0.0,4.0)+1.0).r;
#endif
    float basin = film + (grit-0.5)*0.49 + road*0.025;
#endif
#ifdef MUD_GROUND
    float water = smoothstep(0.48,0.635,basin) * smoothstep(0.97,0.999,normal.y);
#else
    float water = smoothstep(0.465,0.642,basin + 0.018*road) * smoothstep(0.971,0.999,normal.y);
#endif
#if defined(POROUS_SAND) || defined(FRONTIER_RECEIVER)
    water *= 0.22 + 0.25 * smoothstep(0.56,0.81,basin);
#endif
#ifdef WET_SNOW
    water *= 0.15;
#endif
#if defined(BIG_GROUND) && defined(CLEAN_ROAD)
    float beach = (1.0 - smoothstep(3.6,6.2,worldPos.y)) * (1.0 - smoothstep(0.0,0.055,col.g - col.r));
    water *= 1.0 - 0.88 * beach * (1.0 - road);
#endif
#ifndef GL_ES
    float turf = smoothstep(0.0,0.045,col.g - max(col.r,col.b)) * (1.0 - 0.8*max(road,0.0));
#ifndef RAIN_FILM
    float shape = film + (grit-0.5)*0.15 + 0.020*road;
#else
    float shape = basin;
#endif
    float shore = 0.016 + 0.0005*min(dist,80.0);
    vec3 even = normalize(worldNormal);
    water = smoothstep(0.560 - shore,0.560 + shore,shape) * smoothstep(0.971,0.999,even.y) * (1.0 - 0.7*turf);
#if defined(BIG_GROUND) && defined(CLEAN_ROAD)
    water *= 1.0 - 0.88 * beach * (1.0 - road);
#endif
#if defined(POROUS_SAND) || defined(FRONTIER_RECEIVER)
    water *= 0.62;
#endif
#ifdef WET_SNOW
    float snowy = smoothstep(0.10,0.22,col.b) * smoothstep(-0.02,0.03,col.b - col.r);
    water *= 1.0 - 0.85*snowy;
#endif
    normal = normalize(mix(normal,even,water));
    nv = dot(v,normal);
    angle = clamp(1.0-nv,0.0,1.0);
    float glance = angle*angle;
    float mirror = mix(0.02 + 0.17*glance,0.15 + 0.74*glance,water) * (1.0 - 0.72*turf) * (1.0 - 0.6*smoothstep(60.0,170.0,dist));
#ifdef WET_SNOW
    mirror *= 1.0 - 0.7*snowy;
#endif
    vec3 ray = (2.0*nv)*normal - v;
    ray.y += (grit-0.5)*(0.50 - 0.42*water);
    if (water > 0.0 && dist < 13.0) {
        highp vec2 at = q*4.096;
        vec2 ring = drops(at,dropAway(at),dist,1.0)*water;
        ray.xz += 0.45*ring;
        ray.y += 0.30*dot(ring,v.xz);
    }
    vec3 seen = wetSky(ray,angle,water,grit);
    vec3 soak = max(mix(vec3(dot(col,vec3(0.3,0.59,0.11))),col,1.25),vec3(0.0));
    float dark = mix(0.66 - 0.10*smoothstep(0.44,0.55,shape) - 0.20*water,0.80,turf);
#if defined(POROUS_SAND) || defined(FRONTIER_RECEIVER)
    soak *= vec3(1.0,0.90,0.80);
    dark *= 0.86;
#endif
#ifdef WET_SNOW
    dark = mix(dark,0.93 - 0.2*water,snowy);
#endif
    soak = mix(soak,fogColor*0.55,0.6*water);
    puddle = amount*(0.25 + 0.60*water)*(1.0 - 0.6*turf);
    return mix(col,soak*dark*(1.0 - mirror) + seen*mirror,amount);
#endif
    float soaked = smoothstep(0.29,0.53,basin);
    puddle = amount * water * (0.37 + 1.02*grit*grit);
    vec3 r = (2.0*nv)*normal - v;
    float shine = clamp(dot(r,sunDir) + (grit-0.5)*0.17,0.0,1.0);
    shine *= shine;
    shine *= shine;
    shine *= shine;
    shine *= shine;
    shine *= shine;
    // At grazing angles a broken film catches the bright horizon. The
    // deeper water between highlights shows less of the pale ground.
#ifdef MUD_GROUND
    r.y += (grit-0.5)*(0.86 - 0.76*water);
#else
    r.y += (grit-0.5)*(0.86 - 0.56*water);
#endif
    float slant = angle*angle;
#ifdef MUD_GROUND
    float fresnel = slant * (0.046 + water*(0.66 + (0.18 + 0.16*road)*slant)) + 0.09*water;
#else
    float fresnel = slant * (0.046 + water*(0.42 + (0.36 + 0.16*road)*slant)) + 0.07*water;
#endif
    vec3 glint = skyTint(r) * (0.10 + mix(1.05*grit, 0.55, 0.7*water) + (0.9 + 1.5*water)*(0.25 + 1.5*grit)*shine);
#ifdef MUD_GROUND
    float damp = (0.75 - 0.27*water - 0.04*road) * (0.92 + 0.10*smoothstep(0.18,0.46,col.b));
#else
    float damp = (0.75 - 0.15*water - 0.04*road) * (0.92 + 0.10*smoothstep(0.18,0.46,col.b));
#endif
#ifdef WET_SNOW
    damp = mix(damp, 0.93 - 0.24*water, smoothstep(0.10,0.22,col.b) * smoothstep(-0.02,0.03,col.b - col.r));
#endif
#ifdef FOREST_GRANITE
    // Reflect the overcast sky in the broken film between the aggregate.
    // Keep the painted lines and the shaded strip under trees readable.
    glint = mix(glint, fogColor, road * (0.22 + 0.28 * water) * slant);
    fresnel = mix(fresnel, 0.84, road * (0.07 + 0.18 * water) * slant);
#endif
#if defined(POROUS_SAND) || defined(FRONTIER_RECEIVER)
    damp = 0.78 - 0.11 * water;
    fresnel *= 0.79;
#endif
    damp *= 1.025 - 0.085*soaked;
    glint = mix(glint, fogColor, 0.18*slant);
    vec3 wet = col * mix(1.0, damp*(1.0-fresnel), amount) + glint * (amount*fresnel);
#if !defined(FRONTIER_RECEIVER) || defined(FRONTIER_BAKED_DETAIL)
    // Finish the reflection before hashing the impact cell to limit live registers.
    float splash = (0.48*road + 0.94*water) * smoothstep(0.96,0.998,normal.y) * rainTime.y;
    if (splash > 0.0 && dist < 13.0) {
        highp vec2 p = q*4.096;
#ifdef RAIN_FILM
        vec2 away = fract(p) - tile.ba;
#else
        vec2 away = dropAway(p);
#endif
        if (dot(away,away) < 0.04) {
            float ring = dot(drops(p,away*1.5,dist,water),v.xz + vec2(0.12,0.05));
            wet += fogColor * (amount*splash*max(1.1*ring,0.12*ring));
        }
    }
#endif
    return wet;
}
