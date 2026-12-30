layout(location = 0) in vec3 spot;

uniform mat4 mvp;
uniform vec3 eye;

out highp vec3 ray;

void main() {
    ray = spot;

    vec4 p = mvp * vec4(eye + spot * 60.0, 1.0);

    gl_Position = vec4(p.xy, p.w * 0.999999, p.w);
}
