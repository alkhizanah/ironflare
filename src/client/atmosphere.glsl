// Shared by lit props, terrain and vehicles. Inputs and outputs are in the
// existing display space. Keep the lamp texture on the daytime probe unit.
uniform highp vec4 lampGrid; // half extent, cell size, inverse size, intensity
uniform highp float rainTime;
vec3 skyTint(vec3 d) {
    return mix(fogColor,reflectedAir.rgb,smoothstep(0.02,0.76,abs(d.y)));
}
vec3 localLight(vec3 col) {
    if (lampGrid.z <= 0.0) return col;
    highp vec2 grid = (worldPos.xz + lampGrid.x) * lampGrid.z;
    highp ivec2 cell = ivec2(floor(grid));
    if (any(lessThan(cell,ivec2(0))) || any(greaterThanEqual(cell,ivec2(256)))) return col;
    highp vec4 data = floor(texelFetch(probeMap,cell,0) * 255.0 + 0.5);
    if (data.w < 32.0) return col;
    float kind = floor(data.w / 32.0);
    vec3 l;
    l.xz = (data.xy - 128.0) * 0.1 + (0.5 - fract(grid)) * lampGrid.y;
    l.y = mod(data.w,32.0) * 16.0 + data.z * 0.0625 - 128.0 - worldPos.y;
    float rr = dot(l.xz,l.xz);
    float power = kind == 3.0 ? 1.0 : kind == 1.0 ? 0.26 : 0.78;
    float cone = max(0.0,1.0 - rr / (3.0 + power * 19.0 + max(l.y,0.0) * 2.4));
    float face = max(0.0,dot(worldNormal,l) * inversesqrt(dot(l,l) + 0.22));
    float above = smoothstep(-0.45,0.38,l.y);
    float pool = cone * cone * above * (0.26 + 0.74 * face) * power;
    if (kind == 4.0) pool = pool * 1.55 + 0.36 * cone * (1.0-smoothstep(0.2,1.7,abs(l.y)));
    pool *= 1.0 - smoothstep(6.0,10.0,abs(l.y));
    // Limit luminous glass to the bright lenses at the top of an actual
    // fixture. Recessed canopy lights pick out only the underside of beams.
    float lens = (1.0-smoothstep(0.18,0.53,abs(l.y))) * (1.0-smoothstep(0.7,1.9,rr));
    if (kind == 4.0) {
        // Allow a little spill on the fascia, keeping the beam itself dark.
        lens *= 0.19 + 0.81 * step(worldNormal.y,-0.55);
        lens *= (1.0-smoothstep(0.04,0.29,rr)) * (1.0-smoothstep(0.095,0.18,abs(l.y)));
    }
    else {
        float threshold = mix(0.15,0.33,skyResponse.w);
        lens *= smoothstep(threshold - 0.04,threshold+0.035,max(col.g,col.r)) * (1.0-smoothstep(0.45,0.88,worldNormal.y));
    }
    vec3 lit = vec3(1.0,0.47,0.145) * (0.24 + min(col * 2.8,vec3(0.70)));
    lit *= 1.0 - min(col * 0.78,vec3(0.52));
    return col + lampGrid.w * (lit * pool + vec3(1.28,0.75,0.30) * lens);
}

// Rings have independent birth times and positions in a fixed world grid.
float drops(highp vec2 p, float dist) {
    highp vec2 k = floor(p);
    highp vec3 a = fract(k.xyx * vec3(0.1031,0.11369,0.13787));
    a += dot(a,a.yzx + 19.19);
    a = fract((a.xxy+a.yzz)*a.zyx);
    float age = fract(rainTime * 1.57 + a.z);
    float radius = length(fract(p) - (0.25 + 0.5*a.xy));
    float wave = 1.0 - smoothstep(0.0,0.035 + dist*0.001,abs(radius-0.27*age));
    return wave*(1.0-age)*(1.0-smoothstep(6.0,17.0,dist));
}

vec3 wetSurface(vec3 col, vec3 normal, float dist, float road, float open) {
    float amount = skyResponse.w * smoothstep(0.65,0.975,normal.y) * open;
    if (amount <= 0.0) return col;
    vec3 v = (viewPos - worldPos) / max(dist,0.001);
    float angle = clamp(1.0-dot(v,normal),0.0,1.0);
    highp vec2 q = worldPos.xz;
    float film = textureLod(matLib,vec3(q*0.026,44.0),1.0).r;
    float grit = textureLod(matLib,vec3(q.yx*0.087,44.0),clamp((dist-8.0)*0.11,0.0,4.0)).r;
    float puddle = smoothstep(0.45,0.509,film + (grit-0.5)*0.55);
    float water = puddle * mix(0.79,1.0,road);
    float ring = drops(q*1.42,dist);
    vec3 r = reflect(-v,normal);
    r.y += (grit-0.5)*0.54 + ring*0.16;
    float fresnel = angle * angle * (0.075 + 0.90*water);
    float shine = max(0.0,dot(r,sunDir));
    float slot = smoothstep(0.38,0.62,grit + (film-0.5)*0.5);
    vec3 glint = skyTint(r) * (0.20 + 0.88*film + 0.78*grit + ring*1.28);
    glint *= 0.60 + 0.46*slot + 1.45*slot*pow(shine,14.0);
    vec3 damp = col * mix(0.86,0.34,water);
    return mix(col,mix(damp,glint,fresnel) + water*ring*0.18,amount);
}
