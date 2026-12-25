in highp vec2 at;
in highp vec3 way;
in float breath;
uniform sampler2D texture0;
out vec4 finalColor;
void main() {
    highp float h = way.y/length(way);
    finalColor = vec4(texture(texture0, vec2(at.x, 1.25*h + at.y)).rgb*breath, 1.0);
}
