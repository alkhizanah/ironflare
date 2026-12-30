layout(location = 0) in vec3 spot;
layout(location = 1) in vec2 corner;
layout(location = 2) in vec4 along;
layout(location = 3) in vec4 paint;

uniform mat4 mvp;
uniform vec3 eye;
uniform vec4 gain;
uniform mediump sampler3D lamps;

out mediump vec2 at;
out mediump vec3 hue;
out highp vec2 place;
flat out mediump vec2 size;

void main() {
    vec3 toEye = normalize(eye - spot);
    vec3 across = normalize(cross(along.xyz, toEye) + vec3(0.0, 0.0001, 0.0));
    float far = length(eye - spot);
    vec3 p = spot + across * corner.y + toEye * min(0.35, far * 0.2);

    at = corner;
    size = vec2(along.w * 127.0 / 16.0, paint.a * 2.55);
    hue = paint.rgb * (paint.a < 0.2 ? 3.2 : 1.0) * gain.x * exp(-far * gain.y) * smoothstep(0.4, 2.2, far);
    place = vec2(corner.y, corner.x) + spot.xz * 0.37;

    if (size.x < -0.5 && size.x > -1.5) {
        vec4 v = textureLod(lamps, (spot - vec3(-64.0, -3.0, -64.0)) / vec3(128.0, 32.0, 128.0), 0.0);

        hue = (v.rgb * v.rgb * 6.0 + vec3(0.03, 0.04, 0.05)) * paint.rgb * gain.x * smoothstep(1.0, 4.0, far);
    }

    gl_Position = mvp * vec4(p, 1.0);
}
