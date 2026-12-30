// Source display RGB before lighting. mk is roughness, metallic and AO.
// Shared atlases retain the authored lights, unpainted trim and mechanicals.
float paintMask(float mode, vec3 base, vec3 mk, vec4 tint, vec2 uv, vec3 p) {
    if (mode < 0.5 || tint.a < 0.20 || uv.x < -1023.0) return 0.0;
    if (mode >= 10.0) {
        // Every vertex of a joined flat primitive has the same texel centre.
        // Smallest centre spacing is 1/38, including on mediump hardware.
        if (abs(uv.x - fract(mode)) > 0.010) return 0.0;
        if (mode < 11.0) return 1.0;
        mode = 5.0;
    }
    if (mode < 1.5) return 1.0;
    float hi = max(base.r, max(base.g, base.b));
    float lo = min(base.r, min(base.g, base.b));
    if (mode < 2.5) {
        // Clearcoat and matte inserts share the same diffuse map.
        return (1.0 - smoothstep(0.14, 0.38, mk.r)) * smoothstep(0.055, 0.14, hi);
    }
    if (mode < 3.5) {
        // Coloured fairings, painted stripes and white panels over dark trim.
        return max(smoothstep(0.10, 0.21, hi - lo), smoothstep(0.53, 0.73, lo));
    }
    if (mode < 4.5) {
        // The Chiron carries both midnight blue and brighter blue enamel.
        return smoothstep(0.010, 0.044, base.b - base.r) * (1.0 - smoothstep(0.19, 0.47, mk.r));
    }
    if (mode < 5.5) {
        // The black motorcycle tanks share paint or an atlas with the engine.
        float tank = smoothstep(0.48, 0.56, p.y) * (1.0 - smoothstep(0.30, 0.37, abs(p.z - 0.10)));
        return tank * (1.0 - smoothstep(0.38, 0.58, hi));
    }
    if (mode < 6.5) {
        // Ivory composite panels, excluding the rough, dusty underside.
        return smoothstep(0.54, 0.75, lo) * (1.0 - smoothstep(0.58, 0.74, mk.r));
    }
    if (mode < 7.5) {
        // Red-orange cladding on the Ridgeback.
        return smoothstep(0.16, 0.32, base.r - base.g) * (1.0 - smoothstep(0.47, 0.72, mk.r));
    }
    if (mode < 8.5) {
        // Sandviper's warm sand shell is rougher than the road car finishes.
        return smoothstep(0.36, 0.56, base.r) * smoothstep(0.035, 0.10, base.r - base.b)
            * (1.0 - smoothstep(0.74, 0.84, mk.r));
    }
    // Silver paint with black trim and coloured reflectors on the same slot.
    return smoothstep(0.25, 0.47, lo) * (1.0 - smoothstep(0.13, 0.25, hi - lo));
}
