in vec3 tone;
out vec4 finalColor;
void main() {
    vec2 at = 4.8*gl_PointCoord - 2.4;
    float r = dot(at,at);
    finalColor = vec4(tone*exp2(-r*1.6), 1.0);
}
