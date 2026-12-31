// Shared by GL 330 and GLES 300. The pass blends ONE, ONE_MINUS_SRC_ALPHA.
// Palette values are display RGB as in the other post-lighting sword effects.
out vec4 finalColor;
in vec2 uv;
in vec4 dataFX;
uniform sampler2D texture0;
in vec3 baseTint;
uniform vec4 phaseGain;

void main() {
    float phase = phaseGain.x;
    float u = uv.x, v = uv.y, power = dataFX.r, hit = dataFX.g;
    float kind = dataFX.b, seed = dataFX.a;
    vec3 rose = vec3(193.,91.,104.) / 255.;
    vec3 tint = mix(baseTint, rose, hit);
    vec3 silver = vec3(.965,.975,1.);
    float alpha, light;
    // Whole texture periods at the phase wrap keep the noise continuous.
    vec2 flow = vec2(u*1.41-phase, v*1.03+phase);
    if (kind > .2) flow += seed;
    float cloud = texture(texture0,flow).r;
    float curl = texture(texture0,vec2(u*3.95+phase,v*2.82-phase)+.39*cloud).r;
    float gas = .58*cloud + .42*curl;
    if (kind < .2) {
        float age = 1.-smoothstep(.01,1.,v);
        float drift = 1.-smoothstep(.0,.17,v);
        float head = smoothstep(.0,.085,v+.045*(gas-.55));
        float fringe = u + .23*(gas-.49) + .08*(curl-.5);
        float body = smoothstep(.02,.33,fringe)*(1.-smoothstep(.79,1.10,fringe));
        float density = smoothstep(.14+.26*v,.79,gas);
        float smoke = body*(.065+.91*density)*(.36+.59*u)*age;
        smoke *= mix(.52,1.,head)*(1.-.25*seed);
        // Keep each strand approximately one antialiased pixel wide at range.
        float aa = clamp(fwidth(u)*.66,.003,.019);
        vec3 offsets = vec3(1.01,.958,.906)+vec3(cloud-.5,curl-.5,gas-.5)*vec3(.014,.024,.036);
        vec3 dist = abs(vec3(u)-offsets);
        vec3 arc = 1.-smoothstep(vec3(.001),vec3(.008,.006,.005)+aa,dist);
        vec3 fade = vec3(age,age*age,age*age*age) * vec3(.82+.18*cloud,.41+.59*curl,smoothstep(.38,.67,curl));
        float thread = dot(arc*fade,vec3(1.,.73,.46));
        float halo = (1.-smoothstep(.0,.165,dist.x))*(.30+.70*density)*age;
        thread *= 1.-drift*(1.-head);
        tint = mix(tint, silver, seed*(.12+.28*thread)*(1.-hit));
        alpha = power*(smoke+.19*halo+.52*thread);
        light = power*(.10*smoke+.19*halo+.24*thread)*(1.-.60*hit);
        tint = mix(tint,silver,thread*.44*(1.-.70*hit));
    } else if (kind < .74) {
        vec2 xy = uv*2.-1.;
        float r = dot(xy,xy);
        if (kind < .5) {
            float vapor = (1.-smoothstep(.01,.93,r)) * smoothstep(.22,.77,gas);
            alpha = power*vapor*.55;
            light = power*vapor*.11;
        } else {
            float fleck = 1.-smoothstep(.0,.90,r);
            tint = mix(tint,silver,.28);
            alpha = power*fleck*.73;
            light = power*fleck*.51;
        }
    } else {
        bool cap = kind < .92;
        float r = cap ? length(uv*2.-1.) : abs(v*2.-1.);
        float ends = cap ? 1. : smoothstep(.0,.115,u)*(1.-smoothstep(.92,1.,u));
        float core = 1.-smoothstep(.018,.096,r);
        float middle = 1.-smoothstep(.016,.38,r+.17*(gas-.5));
        float shell = (1.-smoothstep(.02,.93,r+.41*(gas-.5)))*(1.-smoothstep(.78,1.,r));
        float k = power*ends;
        alpha = k*(.33*shell*(.35+gas)+.39*middle+.29*core);
        light = k*(.19*shell*gas+.11*middle+.11*core);
        tint = mix(mix(baseTint,rose,.69*hit), silver,core*.91);
    }
    float coverage = min(.96,alpha);
    finalColor = vec4(tint*(coverage+light*phaseGain.y),coverage);
}
