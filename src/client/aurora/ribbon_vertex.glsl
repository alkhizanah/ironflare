in vec3 vertexPosition;
uniform mat4 mvp;
uniform float time;
uniform vec2 heading;
uniform sampler2D texture0;
out highp vec3 ray;
out vec3 veil;
const float reach = 13.0;
const vec4 lane[5] = vec4[5](
    vec4( 2.50, 1.00, 1.00, 0.0),
    vec4( 5.40, 0.55, 1.10, 2.1),
    vec4(-0.70, 0.95, 0.95, 4.4),
    vec4(-3.30, 0.80, 1.00, 1.2),
    vec4(-7.00, 0.45, 1.15, 5.3));
const vec4 bend[5] = vec4[5](
    vec4(0.80, 0.62, 0.10, 0.10),
    vec4(1.05, 0.44, 0.12, -0.16),
    vec4(0.80, 0.62, 0.07, 0.12),
    vec4(1.00, 0.55, 0.10, -0.07),
    vec4(1.30, 0.36, 0.13, 0.12));
void main() {
    int k = int(vertexPosition.z + 0.5);
    vec4 l = lane[k], b = bend[k];
    float q = vertexPosition.x;
    float s = reach*q*(0.30 + 0.70*q*q);
    float a0 = 0.31*s + l.w + 0.013*time;
    float env = 0.60 + 0.40*sin(a0);
    float k1 = b.y*2.1, k2 = b.y*5.7, k3 = b.y*14.0;
    float a1 = 0.23*s + l.w, a2 = 1.7*a0;
    float p1 = k1*s + l.w*3.0 - 0.045*time + 0.7*sin(a1);
    float p2 = k2*s + l.w*1.7 + 0.075*time + 0.9*sin(a2);
    float p3 = k3*s + l.w*2.3 - 0.16*time + 1.4*sin(0.6*p2);
    k1 += 0.161*cos(a1);
    k2 += 0.4743*cos(a2);
    k3 += 0.84*k2*cos(0.6*p2);
    float A1 = b.x*env, A2 = 0.15*b.x*(1.35 - env), A3 = 0.013*b.x;
    float grow = 0.124*b.x*cos(a0);
    vec2 s1 = sin(vec2(p1, 2.0*p1)), c1 = cos(vec2(p1, 2.0*p1));
    vec2 s2 = sin(vec2(p2, 2.0*p2)), c2 = cos(vec2(p2, 2.0*p2));
    vec2 at = vec2(s - 0.50*A1*s1.y - 0.45*A2*s2.y, l.x + b.w*s + A1*s1.x + A2*s2.x + A3*sin(p3));
    vec2 tan = vec2(1.0 - A1*k1*c1.y - 0.90*A2*k2*c2.y, b.w + A1*k1*c1.x + A2*k2*c2.x + A3*k3*cos(p3));
    tan += grow*vec2(0.0675*s2.y - 0.50*s1.y, s1.x - 0.15*s2.x);
    vec2 turn = vec2(2.0*A1*k1*k1*s1.y + 1.8*A2*k2*k2*s2.y, -A1*k1*k1*s1.x - A2*k2*k2*s2.x - A3*k3*k3*sin(p3));
    float curl = abs(tan.x*turn.y - tan.y*turn.x)/pow(dot(tan,tan) + 0.02, 1.5);
    float tall = 3.1*l.z*(0.85 + 0.25*sin(1.3*s + l.w - 0.05*time));
    float run = 0.5 + 0.5*sin(0.75*s + 0.15*time + 2.0*l.w)*sin(0.43*s - 0.08*time + l.w);
    run = 0.22 + 0.78*run*run*(3.0 - 2.0*run);
    float far = smoothstep(reach, reach*0.45, abs(s));
    float gust = textureLod(texture0, vec2(s*0.031 - 0.0010*time + l.w*0.17, 0.5), 0.0).a;
    float glow = l.y*run*far*(0.25 + 1.5*gust);
    float up = 0.055 + (0.70 + 0.185*smoothstep(0.04, 0.30, glow))*vertexPosition.y;
    vec3 p = vec3(at.x, 0.72 + 0.05*sin(1.1*s + l.w) + up*tall, at.y - 0.17*up*tall);
    float climb = 0.055*cos(1.1*s + l.w);
    vec3 n = vec3(-tan.y - 0.17*climb, 0.17*tan.x, tan.x);
    float across = dot(n,p)/(length(n)*(length(p.xz) + 0.35));
    ray = vec3(s*0.09 + 0.0014*time + l.w*0.31, up, across);
    veil = vec3(glow, 1.0/clamp(0.30*curl, 0.20, 1.0), smoothstep(0.1,0.9,0.5+0.5*sin(0.6*s + 1.7*l.w + 0.02*time)));
    vec3 d = vec3(p.x*heading.x - p.z*heading.y, p.y, p.x*heading.y + p.z*heading.x);
    vec4 c = mvp*vec4(200.0*d, 1.0);
    gl_Position = c.xyww;
}
