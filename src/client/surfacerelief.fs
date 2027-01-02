uniform int kind;
uniform highp sampler2D heights;
out highp vec4 made;

void main() {
    const float steep[13] = float[13](1.3, 1.1, 2.4, 1.3, 0.8, 0.45, 0.4, 1.3, 1.0, 0.45, 0.9, 2.2, 0.5);
    const float across[13] = float[13](1.6, 1.6, 1.2, 0.9, 0.9, 1.4, 1.2, 0.9, 0.9, 0.24, 0.5, 1.6, 0.9);
    ivec2 side = textureSize(heights, 0);
    ivec2 c = ivec2(gl_FragCoord.xy);
    vec3 s = texelFetch(heights, c, 0).xyz;
    vec2 slope = vec2(texelFetch(heights, (c + ivec2(1, 0)) % side, 0).x - texelFetch(heights, (c + ivec2(side.x - 1, 0)) % side, 0).x,
                      texelFetch(heights, (c + ivec2(0, 1)) % side, 0).x - texelFetch(heights, (c + ivec2(0, side.y - 1)) % side, 0).x);
    slope *= 0.0005 * steep[kind] * float(side.x) / across[kind];
    slope /= sqrt(1.0 + dot(slope, slope));
    made = vec4(slope * 0.5 + 0.5, 0.5 + 0.5 * clamp(s.yz, -1.0, 1.0));
}
