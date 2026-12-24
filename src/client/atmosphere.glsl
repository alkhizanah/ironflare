// Shared by lit props, terrain and vehicles. Inputs and outputs are in the
// existing display space. Keep the lamp texture on the daytime probe unit.
uniform highp float rainTime;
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
        source += vec3(2.7,1.55,0.62) * (glare*puddle*(1.0-smoothstep(30.0,110.0,dot(l.xz,l.xz))));
    }
#endif
    if (lampGrid.w > 1.0) source *= vec3(1.18,0.88,0.57);
    float intensity = lampGrid.w;
    return col + intensity * source;
}

// The same world-space impact contracts to a brief splash on hard surfaces.
// Different repeat periods keep nearby cells from pulsing in lockstep.
float drops(highp vec2 p, float dist, float water) {
    if (dist >= 15.0) return 0.0;
    // A single integer hash supplies independent bytes for position and
    // phase. Keep cell selection and elapsed time precise on GLES.
    highp uvec2 k = uvec2(ivec2(floor(p)));
    highp uint h = (k.x * 0x9e3779b9u) ^ (k.y * 0x85ebca6bu);
    h = (h ^ (h >> 16u)) * 0x7feb352du;
    vec3 a = vec3(uvec3(h, h >> 8u, h >> 16u) & 255u) * (1.0/256.0);
    float age = fract(rainTime * (1.19 + 0.68*a.x) + a.z);
    vec2 offset = fract(p);
    float radius = length(offset - (0.25 + 0.5*a.xy));
    float wave = 1.0 - smoothstep(0.0,0.027 + dist*0.001,abs(radius-water*0.27*age));
    return wave*max(0.0,1.0-age*(3.7-2.42*water))*(1.0-smoothstep(5.0,15.0,dist));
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

vec3 wetSurface(vec3 col, vec3 normal, float dist, float road, float open) {
    float amount = RAIN_AMOUNT * smoothstep(0.65,0.975,normal.y) * open;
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
    float water = smoothstep(0.434,0.482,basin) * smoothstep(0.96,0.998,normal.y);
#else
    float water = smoothstep(0.426,0.498,basin) * smoothstep(0.96,0.998,normal.y);
#endif
    puddle = amount * water;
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
    vec3 wet = col * mix(1.0, damp*(1.0-fresnel), amount) + glint * (amount*fresnel);
#if !defined(FRONTIER_RECEIVER) || defined(FRONTIER_BAKED_DETAIL)
    // Finish the reflection before hashing the impact cell to limit live registers.
    float splash = 0.057*road + 0.22*water;
#ifdef RAIN_FILM
    if (splash > 0.0 && dist < 15.0) {
        // Whole cycles per 16 seconds keep the wrap continuous. A filtered
        // phase can shift a ring slightly but cannot accumulate timing drift.
        float impact = tile.a * (255.0/64.0);
        float rate = (20.0 + 3.0*floor(impact)) * (1.0/16.0);
        float age = fract(mod(rainTime,16.0)*rate + fract(impact));
        float wave = 1.0 - smoothstep(0.0,0.027 + dist*0.001,abs(tile.b*0.5-water*0.27*age));
        wet += amount*splash*wave*max(0.0,1.0-age*(3.7-2.42*water))*(1.0-smoothstep(5.0,15.0,dist));
    }
#else
    if (splash > 0.0) wet += amount * splash * drops(q*1.42,dist,water);
#endif
#endif
    return wet;
}
