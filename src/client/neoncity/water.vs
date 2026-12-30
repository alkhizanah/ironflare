layout(location = 0) in vec3 spot;

uniform mat4 mvp;

out highp vec3 world;

void main() {
    world = spot;
    gl_Position = mvp * vec4(spot, 1.0);
}
