uniform highp vec4 lampGrid; // half extent, cell size, inverse size, intensity

// The grid extends beyond the diffuse cone to catch puddle reflections.
float fixture(highp vec3 point, out vec3 l) {
    if (lampGrid.z <= 0.0) return 0.0;
    highp vec2 grid = (point.xz + lampGrid.x) * lampGrid.z;
    if (any(lessThan(grid,vec2(0.0))) || any(greaterThanEqual(grid,vec2(256.0)))) return 0.0;
    // The grid is nonnegative here. Truncation selects the containing cell.
    // RGBA8 codes fit exactly in mediump after rounding.
    vec4 data = floor(texelFetch(probeMap,ivec2(grid),0) * 255.0 + 0.5);
    if (data.w < 32.0) return 0.0;
    l.xz = (data.xy - 128.0) * 0.1 + (0.5 - fract(grid)) * lampGrid.y;
    highp float baseY = mod(data.w,32.0) * 16.0 - 128.0;
    l.y = baseY + data.z * 0.0625 - point.y;
    return floor(data.w / 32.0);
}

float diffusePool(vec3 l, float kind, vec3 normal) {
    float rr = dot(l.xz,l.xz);
    float power = kind == 3.0 ? 1.0 : kind == 1.0 ? 0.26 : 0.78;
    float radius2 = (3.0 + power * 22.0 + max(l.y,0.0) * 3.6) * max(lampGrid.w - 0.14, 1.0);
    if (rr >= radius2) return 0.0;
    float cone = max(0.0,1.0 - rr / radius2);
    float face = max(0.0,dot(normal,l) * inversesqrt(dot(l,l) + 0.22));
    float above = smoothstep(-0.45,0.38,l.y);
    float pool = cone * cone * above * (0.20 + 0.80 * face) * power;
    float height = abs(l.y);
    if (kind == 4.0 || kind == 5.0) {
        pool = pool * 1.43 + 0.47 * cone * (1.0-smoothstep(0.18,1.95,height));
        if (kind == 5.0) pool *= 0.68;
    } else if (kind == 6.0) {
        pool *= 1.17;
    }
    pool *= 1.0 - smoothstep(6.0,10.0,height);
    return pool / (1.0 + 0.40 * pool * pool);
}
