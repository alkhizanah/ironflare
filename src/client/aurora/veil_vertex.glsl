in vec3 vertexPosition;
uniform mat4 mvp;
uniform float time;
uniform vec2 heading;
out highp vec2 at;
out highp vec3 way;
out float breath;
void main() {
    float a = 6.2831853*vertexPosition.x;
    vec2 p = vec2(cos(a), sin(a));
    way = vec3(p.x, vertexPosition.y, p.y);
    vec4 c = mvp*vec4(100.0*vec3(p.x*heading.x - p.y*heading.y, vertexPosition.y, p.x*heading.y + p.y*heading.x), 1.0);
    float lift = vertexPosition.y;
    float drift = 0.0011*sin(5.0*a + 0.11*time) + 0.0007*sin(11.0*a - 0.17*time) + 0.0010*lift*sin(7.0*a + 0.23*time);
    at = vec2(vertexPosition.x + 0.5183 + drift, 0.005*sin(4.0*a - 0.07*time) + 0.003*sin(9.0*a + 0.13*time));
    breath = 1.0 + 0.10*sin(6.0*a + 0.21*time) + 0.07*sin(13.0*a - 0.34*time);
    gl_Position = c.xyww;
}
