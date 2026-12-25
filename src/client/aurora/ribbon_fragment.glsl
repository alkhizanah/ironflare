in highp vec3 ray;
in vec3 veil;
out vec4 finalColor;
uniform sampler2D texture0;
uniform vec3 tint[5];
void main() {
    vec4 t = texture(texture0, ray.xy);
    float slope = fwidth(ray.z);
    float a = max(gl_FrontFacing ? -ray.z : ray.z, 0.0);
    float soft = min(clamp(a*veil.y - 0.05, 0.0, 1.0), a/(14.0*slope + 0.0001))*clamp(1.5 - 9.0*slope, 0.0, 1.0);
    float e = veil.x*(0.05 + 0.95*soft*soft*(3.0 - 2.0*soft))/(a + 0.18);
    e = 1.938*e/(1.0 + 0.62*e);
    vec3 c = mix(tint[0], tint[1], clamp(ray.y*3.2 - 0.50, 0.0, 1.0))*t.r;
    c += mix(tint[2], tint[3], veil.z)*t.g;
    c += tint[4]*(t.b*min(e*0.614, 1.0));
    highp float n = fract(52.9829189*fract(dot(gl_FragCoord.xy, vec2(0.06711056,0.00583715)))) - 0.5;
    finalColor = vec4(max(c*e, 0.0) + n/255.0, 1.0);
}
