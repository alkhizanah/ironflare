uniform int part;
uniform vec3 mean;
uniform float span;
uniform float rest;
uniform highp sampler2D heights;
in highp vec2 at;
out highp vec4 made;

void main() {
    ivec2 side = textureSize(heights, 0);
    ivec2 c = ivec2(gl_FragCoord.xy);
    vec4 here = texelFetch(heights, c, 0);

    if (part == 0) {
        made = vec4(here.rgb * mean / textureLod(heights, vec2(0.5), 12.0).rgb, 1.0);

        return;
    }

    float texel = span / float(side.x);
    vec2 slope = vec2(texelFetch(heights, (c + ivec2(1, 0)) % side, 0).a - texelFetch(heights, (c + ivec2(side.x - 1, 0)) % side, 0).a,
                      texelFetch(heights, (c + ivec2(0, 1)) % side, 0).a - texelFetch(heights, (c + ivec2(0, side.y - 1)) % side, 0).a) / (2.0 * texel);
    slope /= sqrt(1.0 + dot(slope, slope));
    float shut = 0.0;

    for (int k = 2; k < 7; k++) {
        float reach = texel * exp2(float(k));
        shut += clamp((textureLod(heights, at, float(k)).a - here.a) / reach, 0.0, 0.6) * 0.55;
    }

    made = vec4(0.5 - 0.5 * slope.x, 0.5 + 0.5 * slope.y, clamp(rest * (1.0 - 1.25 * shut), 0.05, 1.0), 1.0);
}
