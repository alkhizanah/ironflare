layout(location = 0) in vec3 spot;
layout(location = 1) in vec2 wrap;
layout(location = 2) in vec4 face;
layout(location = 3) in vec4 paint;

uniform mat4 mvp;
uniform vec3 shift;

out highp vec3 world;
out highp vec2 uv;
out mediump vec3 normal;
out mediump vec4 tint;
flat out mediump float layer;

invariant gl_Position;

void main() {
    vec3 p = spot + shift;

    world = p;
    uv = wrap;
    normal = face.xyz;
    tint = paint;
    layer = floor(face.w * 127.0 + 0.5);
    gl_Position = mvp * vec4(p, 1.0);
}
