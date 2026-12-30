in mediump vec2 at;
in mediump vec3 hue;
in highp vec2 place;
flat in mediump vec2 size;

uniform highp float clock;

out vec4 color;

float dice(highp vec2 i) {
    highp vec3 q = fract(i.xyx * 0.1031);

    q += dot(q, q.yzx + 33.33);

    return fract((q.x + q.y) * q.z);
}

float speck(highp vec2 p) {
    highp vec2 i = floor(p);
    vec2 f = fract(p);

    f = f * f * (3.0 - 2.0 * f);

    return mix(mix(dice(i), dice(i + vec2(1.0, 0.0)), f.x), mix(dice(i + vec2(0.0, 1.0)), dice(i + vec2(1.0, 1.0)), f.x), f.y);
}

void main() {
    if (size.x < -1.5) {
        float k = clamp(at.x, 0.0, 1.0);
        float f = max(1.0 - abs(at.y) / (size.y * (0.10 + 0.90 * k)), 0.0);

        color = vec4(hue * f * f * (3.0 - 2.0 * f) * (1.0 - k) * (1.0 - k) * 0.30, 0.0);
    } else if (size.x < -0.5) {
        highp vec2 q = place * 1.7 - vec2(0.0, clock * 0.55);
        float smoke = speck(q) * 0.55 + speck(q * 2.3 + 9.0) * 0.30 + speck(q * 5.1 + 3.0) * 0.15;
        float k = clamp(at.x, 0.0, 1.0);
        float f = max(1.0 - abs(at.y) / (size.y * (0.35 + 0.65 * k)), 0.0);

        color = vec4(hue * smoothstep(0.34, 0.80, smoke) * f * f * smoothstep(0.0, 0.10, k) * (1.0 - k) * 1.5, 0.0);
    } else {
        vec2 d = vec2(max(abs(at.x) - size.x, 0.0), at.y);
        float f = max(1.0 - length(d) / size.y, 0.0);
        float g = f * f;

        color = vec4(hue * (g * 0.24 + g * g * g * g * 0.60), 0.0);
    }
}
