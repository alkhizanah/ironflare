out vec4 finalColor;
in vec3 world;

#ifdef FLOOR
uniform vec4 body;
uniform vec4 axles;

float box(vec2 p, vec2 half_size, float r) {
    vec2 q = abs(p) - half_size + r;
    return length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - r;
}

void main() {
    vec2 p = world.xz;
    float r = length(p) / body.z;
    float px = fwidth(r);
    float slim = mix(1.0, 0.45, body.w);
    float under = 1.0 - smoothstep(-0.42, 0.5, box(p, vec2(body.x * 0.94 * slim, body.y * 0.95), 0.35 * slim));
    float core = 1.0 - smoothstep(-0.5, 0.12, box(p, vec2(body.x * 0.86 * slim, body.y * 0.86), 0.3 * slim));
    vec2 q = vec2(abs(p.x), p.y);
    float front = length((q - vec2(axles.x, axles.y)) / vec2(0.24, 0.32));
    float rear = length((q - vec2(axles.z, axles.w)) / vec2(0.24, 0.32));
    float tread = 1.0 - smoothstep(0.35, 1.25, min(front, rear));
    float pool = mix(0.30, 0.115, smoothstep(0.1, 1.0, r));
    float lit = pool * (1.0 - 0.72 * under) * (1.0 - 0.6 * core) * (1.0 - 0.75 * tread);
    float line = smoothstep(0.945 - px, 0.945 + px, r) * (1.0 - smoothstep(0.975 - px, 0.975 + px, r));
    lit = mix(lit, 0.34, line * 0.8);
    float cover = 1.0 - smoothstep(1.0 - 2.0 * px, 1.0, r);
    finalColor = vec4(vec3(1.0, 1.0, 1.015) * pow(lit, 1.0 / 2.2), cover);
}
#else
in vec2 uv;
in vec3 nrm;
in vec4 tint;
uniform sampler2D texture0;
uniform sampler2D texture1;
uniform sampler2D texture2;
uniform vec4 colDiffuse;
uniform vec3 eye;
uniform vec4 look;
uniform vec3 coat;
uniform vec2 mode;
uniform float drama;
uniform float pane;

float band(float x, float half_width, float blur) {
    float k = 0.5 / blur;
    return clamp((x + half_width) * k + 0.5, 0.0, 1.0) - clamp((x - half_width) * k + 0.5, 0.0, 1.0);
}

float slab(vec2 p, vec2 half_size, float blur) {
    return band(p.x, half_size.x, blur) * band(p.y, half_size.y, blur);
}

vec3 room(vec3 d, float blur) {
    float shell = mix(0.012, 0.075, smoothstep(-0.10 - blur, 0.14 + blur, d.y));
    shell = mix(shell, 0.028, smoothstep(0.22 - blur, 0.6 + blur, d.y));
    vec3 lit = vec3(0.95, 0.98, 1.0) * shell;

    float up = max(d.y, 0.06);
    vec2 q = d.xz / up;
    float bq = (0.055 + blur) * (1.0 + 0.35 * dot(q, q));
    float roof = slab(vec2(abs(q.x) - 0.62, q.y), vec2(0.34, 1.9), bq);
    lit += vec3(1.0, 0.995, 0.985) * (1.7 * roof * smoothstep(0.16, 0.42, d.y));

    vec2 w = d.zy / max(abs(d.x), 0.06);
    float bw = (0.05 + blur) * (1.0 + 0.35 * dot(w, w));
    float side = slab(vec2(w.x, w.y - 0.50), vec2(1.7, 0.17), bw) * smoothstep(0.14, 0.4, abs(d.x));
    lit += vec3(0.98, 0.995, 1.0) * (1.7 * side * (0.55 + 0.45 * smoothstep(0.3, 0.68, w.y)));

    vec2 f = d.xy / max(abs(d.z), 0.06);
    float bf = (0.05 + blur) * (1.0 + 0.35 * dot(f, f));
    float gate = slab(vec2(f.x, f.y - 0.52), vec2(0.95, 0.12), bf) * smoothstep(0.2, 0.5, abs(d.z));
    lit += vec3(1.0, 0.995, 0.985) * (1.3 * gate);

    return lit;
}

vec3 irradiance(vec3 n) {
    float key = max(dot(n, vec3(0.42, 0.68, 0.60)) * 0.92 + 0.08, 0.0);
    float fill = max(dot(n, vec3(-0.70, 0.35, -0.62)) * 0.85 + 0.15, 0.0);
    return vec3(0.92, 1.0, 0.99) * ((0.68 + 0.29 * n.y) + 1.77 * key + 0.86 * fill);
}

vec2 split(float rough, float nv) {
    vec4 r = rough * vec4(-1.0, -0.0275, -0.572, 0.022) + vec4(1.0, 0.0425, 1.04, -0.04);
    float a = min(r.x * r.x, exp2(-9.28 * nv)) * r.x + r.y;
    return vec2(-1.04, 1.04) * a + r.zw;
}

vec3 show(vec3 c) {
    c = max(c, 0.0);
    vec3 over = max(c - 0.88, 0.0);
    c = c - over + over / (1.0 + over * 6.0);
    c = min(c, 1.0);
    return mix(c * 12.92, 1.055 * pow(c, vec3(0.41667)) - 0.055, step(0.0031308, c));
}

void main() {
    vec4 texel = texture(texture0, uv);
    vec3 g = normalize(nrm);
    vec3 v = normalize(eye - world);
    if (dot(g, v) < 0.0) g = -g;
    vec3 n = g;

    if (mode.x > 0.5) {
        vec3 t = texture(texture2, uv).xyz * 2.0 - 1.0;
        if (mode.x > 1.5) {
            if (dot(t, t) > 0.04) n = normalize(t);
        } else {
            vec3 dp1 = dFdx(world);
            vec3 dp2 = dFdy(world);
            vec2 du1 = dFdx(uv);
            vec2 du2 = dFdy(uv);
            vec3 p2 = cross(dp2, g);
            vec3 p1 = cross(g, dp1);
            vec3 tt = p2 * du1.x + p1 * du2.x;
            vec3 bb = p2 * du1.y + p1 * du2.y;
            float im = inversesqrt(max(max(dot(tt, tt), dot(bb, bb)), 1e-12));
            n = normalize(tt * im * t.x - bb * im * t.y + g * max(t.z, 0.2));
        }
        if (dot(n, v) < 0.02) n = normalize(n + v * (0.04 - dot(n, v)));
    }

    if (mode.y > 1.5) {
        vec3 beam = texel.rgb * texel.a * tint.rgb;
        float hot = dot(beam, vec3(0.333));
        beam *= smoothstep(0.04, 0.5, hot);
        float weight = sqrt(clamp(max(beam.r, max(beam.g, beam.b)), 0.0, 1.0));
        if (weight < 0.06) discard;
        finalColor = vec4(beam / weight, weight);
        return;
    }

    float nv = max(dot(n, v), 0.001);
    vec3 r = reflect(-v, n);
    vec3 rg = reflect(-v, g);
    float spread = clamp(0.6 * length(fwidth(rg)), 0.0, 0.25);
    float turned = clamp(0.6 * length(fwidth(r)), 0.0, 0.25);
    float height = world.y;
    float ground = smoothstep(-0.05, 0.75, height);

    if (mode.y > 0.5) {
        float fc = 0.04 + 0.96 * pow(1.0 - max(dot(g, v), 0.0), 5.0);
        vec3 mirror = room(rg, 0.006 + spread) * fc * 0.8;
        float body_alpha = colDiffuse.a > 0.9 ? 0.85 : min(colDiffuse.a, 0.55) * 1.1;
        float cover = body_alpha + (1.0 - body_alpha) * clamp(fc * 1.5, 0.0, 1.0);
        vec3 smoked = pow(colDiffuse.rgb, vec3(2.2)) * mix(vec3(0.05), irradiance(g) * 0.42, pane);
        finalColor = vec4(show((smoked * body_alpha + mirror) / max(cover, 0.05)), cover);
        return;
    }

    if (texel.a * colDiffuse.a < 0.3) discard;

    vec2 mask_uv = vec2(uv.x, coat.x < -0.5 ? 1.0 - uv.y : uv.y);
    vec3 mk = texture(texture1, mask_uv).rgb;
    float paint = coat.x > 0.5 ? coat.y : 1.0 - smoothstep(0.1, 0.5, mk.r);
    float lacquer = paint * (coat.x > 0.5 ? 1.0 : look.y);
    float rough = look.x < 0.0 ? mk.r : mix(mk.r, look.x, paint);
    rough = clamp(rough, 0.05, 1.0);
    float metal = clamp(mk.g * mix(1.0, look.w, paint), 0.0, 1.0);
    vec3 alb = pow(wrapColor(tint.rgb * colDiffuse.rgb * texel.rgb, mk, tint, uv), vec3(2.2));
    vec3 f0 = mix(vec3(0.04), alb, metal);
    float down = max(-g.y, 0.0);
    float occ = mk.b * mix(0.62, 1.0, ground) * mix(1.0, mix(0.35, 0.8, ground), down);
    vec2 ab = split(rough, nv);
    vec3 spec = f0 * ab.x + ab.y * (1.0 - 0.9 * lacquer);
    vec3 soft = irradiance(r);
    soft = mix(soft, vec3(0.02 + 3.4 * smoothstep(0.3, 0.95, r.y + 0.25 * r.z)), drama);
    vec3 crisp = room(r, 0.004 + rough * rough * 0.9 + turned);
    float bare = (1.0 - lacquer) * (1.0 - smoothstep(0.25, 0.6, rough));
    vec3 env = mix(crisp * (1.0 + mix(1.9, 1.2, metal) * bare) + soft * mix(0.6, 0.16, bare), soft * 0.7, smoothstep(0.3, 0.8, rough)) * mix(1.0 - 0.7 * lacquer, 1.0, metal);
    float spec_occ = clamp(occ * 1.15, 0.0, 1.0);
    vec3 col = alb * (1.0 - metal) * (1.0 - spec) * irradiance(n) * occ + env * spec * spec_occ;

    vec3 lamp = normalize(vec3(0.42, 0.62, 0.66));
    vec3 h = normalize(lamp + v);
    float nh = max(dot(n, h), 0.0);
    float a2 = pow(max(rough, 0.35), 4.0);
    float lobe = a2 / (3.1416 * pow(nh * nh * (a2 - 1.0) + 1.0, 2.0));
    col += alb * metal * min(lobe, 3.0) * 3.2 * smoothstep(0.0, 0.35, dot(n, lamp)) * spec_occ * smoothstep(0.35, 0.6, rough);

    float cv = max(dot(g, v), 0.0);
    float fc = (0.04 + 0.96 * pow(1.0 - cv, 5.0)) * lacquer;
    col = col * (1.0 - fc) + room(rg, 0.005 + spread) * fc * spec_occ;
    finalColor = vec4(show(col * look.z), 1.0);
}
#endif
