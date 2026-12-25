in vec3 vertexPosition;
in vec4 vertexColor;
in vec2 vertexTexCoord;
uniform mat4 mvp;
uniform float time;
uniform vec2 heading;
out vec3 tone;
void main() {
    vec3 p = vertexPosition;
    vec3 d = vec3(p.x*heading.x - p.z*heading.y, p.y, p.x*heading.y + p.z*heading.x);
    vec4 c = mvp*vec4(200.0*d, 1.0);
    float low = 1.0 - smoothstep(0.05,0.45,p.y);
    float blink = 1.0 + (0.12+0.35*low)*sin(time*(1.7 + 3.0*fract(vertexTexCoord.y*7.0)) + vertexTexCoord.y*40.0);
    tone = vertexColor.rgb*blink*smoothstep(0.02,0.22,p.y);
    gl_PointSize = 4.8*vertexTexCoord.x;
    gl_Position = c.xyww;
}
