in highp vec3 at;
in highp vec3 from;
out vec4 color;
uniform sampler2D silk;
uniform sampler2D plasma;
uniform sampler2D frost;
uniform sampler2D bolts;
uniform sampler2D streaks;
uniform highp vec4 state;
uniform highp vec4 look;
uniform vec4 sunCol;
uniform vec3 skyCol;

vec3 blazeOf(float t) {
    vec3 c = mix(vec3(.60,.040,.004),vec3(.90,.115,.010),smoothstep(.02,.30,t));
    c = mix(c,vec3(1.,.36,.030),smoothstep(.24,.52,t));
    c = mix(c,vec3(1.,.66,.17),smoothstep(.48,.76,t));
    return mix(c,vec3(1.,.93,.66),smoothstep(.74,1.02,t));
}

vec4 flame() {
    highp float u = (at.y-.101)/1.029, t = state.x;
    float px = fwidth(at.x)+fwidth(at.y)*.05;
    float w = mix(.0300,.0195,clamp((at.y-.101)/.95,0.,1.));
    w = mix(w,0.,smoothstep(.93,1.,u)*clamp((u-.93)/.07,0.,1.));
    float rim = max(0.,w-abs(at.x));
    float grip = smoothstep(.0,.05,u);
    float local = state.y*smoothstep(0.,.30,state.z*1.45-u);

    highp vec2 mark = vec2(at.x*3.1,at.y*.92);
    float coarse = texture(silk,mark+vec2(.13,t*.021)).r;
    float fine = texture(silk,mark*vec2(5.3,4.7)+.37).r;
    float drift = texture(silk,vec2(at.y*.55-t*.11,.5+t*.035)).r;
    float patch_ = texture(silk,vec2(at.y*2.3+.4*sign(at.x),.21+t*.017)).r;
    float alive = mix(smoothstep(.20,.78,.55*patch_+.50*drift),1.,max(local,smoothstep(.84,.97,u)));

    float width = (.0003+.0030*fine*alive)*(.45+.75*alive)+.30*px;
    float line = 1.-smoothstep(width,width+.0013+.8*px,rim);
    float fleck = smoothstep(.58,.82,.62*fine+.50*coarse)*(1.-smoothstep(.0015,.0130,rim))*alive;
    float soak = exp(-rim*330.)*(.35+1.1*coarse);
    float point_ = smoothstep(.86,1.,u);

    float hot = clamp(line*(.20+.46*alive+.16*point_)+.20*local,0.,1.);
    float face = local*(.30+.50*coarse+.40*drift);
    float lit = clamp(line*(.34+.66*alive)+.62*fleck,0.,1.);

    vec3 c = blazeOf(hot)*lit;
    c = max(c,vec3(.82,.085,.006)*soak*(.10+.62*alive+.25*point_));
    c += blazeOf(.16+.62*face)*clamp(face*1.15,0.,.90)*(1.-lit);

    float dark = mix(.38+.18*coarse,.58,local);
    float cover = max(dark,lit)*grip;
    return vec4(c*grip,cover);
}

vec3 film(vec3 c) {
    c = c*(1.+c*.18)/(1.+c*.82);
    return pow(max(c,0.),vec3(.4545));
}

vec3 skyAt(vec3 r) {
    float up = smoothstep(-.35,.65,r.y);
    return skyCol*mix(.28,1.9,up*up);
}

highp vec3 bentOf(vec2 tilt) {
    highp vec3 px = dFdx(from), py = dFdy(from);
    highp vec2 sx = dFdx(at.xy), sy = dFdy(at.xy);
    highp float turned = sx.x*sy.y-sx.y*sy.x < 0. ? -1. : 1.;
    highp vec3 t = (px*sy.y-py*sx.y)*turned, b = (py*sx.x-px*sy.x)*turned;
    t *= inversesqrt(max(dot(t,t),1e-20));
    b *= inversesqrt(max(dot(b,b),1e-20));
    highp vec3 n = cross(px,py);
    n *= inversesqrt(max(dot(n,n),1e-20));
    n *= dot(n,from) > 0. ? -1. : 1.;
    n = normalize(n*.8-.5*normalize(from))+t*tilt.x+b*tilt.y;
    return n*inversesqrt(max(dot(n,n),1e-20));
}

vec2 tiltOf(highp vec2 p, float wide) {
    return vec2(texture(silk,p-vec2(wide,0.)).r-texture(silk,p+vec2(wide,0.)).r,texture(silk,p-vec2(0.,wide)).r-texture(silk,p+vec2(0.,wide)).r);
}

vec3 shineOf(vec3 n, float gloss, float f0) {
    vec3 eye = vec3(-normalize(from)), sun = look.xyz;
    float fres = f0+(1.-f0)*pow(1.-max(dot(n,eye),0.),5.);
    float nh = max(dot(n,normalize(eye+sun)),0.);
    return skyAt(reflect(-eye,n))*fres*1.3+sunCol.rgb*pow(nh,gloss)*gloss*.045*fres;
}

vec4 over(vec4 under, vec4 top) { return top+under*(1.-top.a); }
vec4 lay(vec3 c, float a) { return vec4(c*a,a); }

vec4 coat(int tone) {
    highp float u = (at.y-.101)/1.029, t = state.x;
    float px = fwidth(at.x)+fwidth(at.y)*.05;
    float w = mix(.0300,.0195,clamp((at.y-.101)/.95,0.,1.));
    w = mix(w,0.,smoothstep(.93,1.,u)*clamp((u-.93)/.07,0.,1.));
    float rim = max(0.,w-abs(at.x));
    float grip = smoothstep(.0,.05,u);
    float local = state.y*smoothstep(0.,.30,state.z*1.45-u);
    float side = at.x > 0. ? 1. : -1.;
    float night = sunCol.w;
    highp vec2 mark = vec2(at.x*3.1,at.y*.92);
    float coarse = texture(silk,mark+vec2(.13,.21)).r;
    float fine = texture(silk,mark*vec2(5.3,4.7)+.37).r;
    float slow = texture(silk,vec2(at.y*.55-t*.11,.5+t*.035)).r;
    float patch_ = texture(silk,vec2(at.y*2.3+.4*side,.21+t*.017)).r;
    float alive = mix(smoothstep(.20,.78,.55*patch_+.50*slow),1.,max(local,smoothstep(.84,.97,u)));
    float width = (.0003+.0024*fine*alive)*(.45+.75*alive)+.30*px;
    float line = 1.-smoothstep(width,width+.0012+.8*px,rim);
    float soak = exp(-rim*300.);
    vec3 day = sunCol.rgb*.5+skyCol*1.4;
    vec4 o = vec4(0.);

    if (tone == 0) {
        vec2 a = texture(plasma,vec2(at.y*.62-t*.21,(.66+.085*at.x/max(w,.006)+4.)/12.)).rg;
        vec2 b = texture(plasma,vec2(at.y*1.05-t*.37+.4,(.64-.075*at.x/max(w,.006)+6.)/12.)).rg;
        float wire = smoothstep(.10,.55,max(a.r,.8*b.r));
        o = lay(vec3(.010,.016,.050),.34+.16*local);
        o.rgb += vec3(.04,.26,.95)*(soak*(.35+.55*alive)+.34*a.g*(.45+.9*local));
        o = over(o,lay(mix(vec3(.12,.54,1.),vec3(.88,.98,1.),wire*(.4+.6*local)),wire*(.42+.50*local)));
        o = over(o,lay(mix(vec3(.10,.50,1.),vec3(.90,.98,1.),.30+.55*alive),line*(.50+.48*alive)));
        o = over(o,lay(vec3(.62,.90,1.),.30*local*(.2+.8*a.g)));
    } else if (tone == 2) {
        float run_ = texture(silk,vec2(at.x*5.2+.35*coarse,at.y*.80-t*.55)).r;
        float run2 = texture(silk,vec2(at.x*9.+.4,at.y*1.7-t*.83)).r;
        float h = smoothstep(.35,.85,.62*run_+.38*run2);
        vec2 lean = tiltOf(vec2(at.x*5.2+.35*coarse,at.y*.80-t*.55),.022)*1.5;
        vec3 n = vec3(bentOf(lean+vec2(at.x/max(w,.006)*.35,0.)));
        o = lay(film(vec3(.030,.045,.050)*day),.30+.20*h+.10*local);
        o.rgb += film(shineOf(n,120.,.05)*(.34+1.0*h)+vec3(.045,.055,.058)*h*day)*(.55+.25*local);
        float foam = smoothstep(.62,.86,run2)*(line+.6*local*smoothstep(.55,.8,run_));
        o = over(o,lay(film(vec3(.60,.72,.76)*day),.55*clamp(foam,0.,1.)));
        o.rgb += vec3(.30,.36,.38)*line*(.24+.2*local);

        for (int i = 0; i < 2; i++) {
            float q = float(i);
            highp float lane = at.x*mix(92.,150.,q)+.37*q, id = floor(lane);
            float luck = fract(sin(id*12.9+q*4.1)*437.58);
            highp float fall = at.y*mix(44.,82.,q)+t*(.10+.55*luck*luck)+.22*sin(t*(.5+luck)+id*2.1)+luck*9.;
            highp float step_ = floor(fall);
            vec3 roll = fract(sin(vec3(id*17.1+step_*7.7,id*3.3+step_*23.1,id*9.1+step_*13.7)+q*5.)*437.58);
            float size = .16+.24*roll.z;
            vec2 off = (vec2(lane-id,fall-step_)-vec2(.5+.24*(roll.x-.5),.5+.24*(roll.y-.5)))/size;
            off.y *= off.y > 0. ? .74 : 1.;
            float d = length(off), here = step(.50-.18*q,roll.y*.6+roll.x*.4)*(1.-.75*local);
            float bead = here*smoothstep(1.,1.-clamp(3.*px/size*60.,.08,.5),d);
            float bowl = smoothstep(-.9,.9,-off.y+.25*off.x);
            vec3 c = mix(vec3(.030,.040,.042),vec3(.40,.47,.49),bowl*bowl)*day+vec3(.05,.06,.06)*smoothstep(.55,1.,d)*day;
            float spot = smoothstep(.34,.14,length(off-vec2(-.28,.36)));
            o = over(o,lay(film(c),.88*bead));
            o.rgb += vec3(.95,.98,1.)*spot*bead*mix(1.,.6,night);
        }
    } else if (tone == 3) {
        vec2 a = texture(plasma,vec2(at.y*.44+t*.06,(.66+.10*at.x/max(w,.006)+7.)/12.)).rg;
        float veil_ = smoothstep(.25,.8,a.g);
        o = lay(vec3(.010,.005,.022),.80+.14*local);
        o.rgb += vec3(.16,.045,.48)*(.22*veil_+soak*(.45+.4*alive));
        float vein = smoothstep(.14,.55,a.r)*(.30+.45*local);
        o = over(o,lay(vec3(.36,.14,.92),vein*.60));
        o = over(o,lay(mix(vec3(.38,.14,.98),vec3(.86,.78,1.),.25+.5*alive*local),line*(.66+.32*alive)));
    } else if (tone == 4) {
        float creep = texture(silk,vec2(at.x*4.2+.2,at.y*1.25-t*.030)).r;
        float lump = texture(silk,vec2(at.x*10.,at.y*3.1-t*.045)).r;
        float level = creep*.72+.34*lump+.20*soak-mix(.47,.10,local)+.16*(1.-u);
        float in_ = smoothstep(.0,.035,level), body_ = smoothstep(.0,.30,level);
        vec2 lean = tiltOf(vec2(at.x*4.2+.2,at.y*1.25-t*.030),.024)*2.2;
        vec3 n = vec3(bentOf(lean+vec2(at.x/max(w,.006)*.45,0.)));
        float wrap = clamp((dot(n,look.xyz)+.4)/1.4,0.,1.);
        vec3 c = mix(vec3(.008,.165,.098),vec3(.0012,.040,.027),smoothstep(.02,.20,level));
        o = lay(film(vec3(.022,.042,.035)*day),.34);
        o = over(o,lay(film(c*(sunCol.rgb*wrap*.7+skyAt(n)*vec3(.60,1.20,.85))),.94*in_));
        o.rgb += film(shineOf(n,70.,.05)*vec3(.62,1.25,.90))*in_*.75;
        float bead = smoothstep(.80,.93,lump)*body_;
        o.rgb += vec3(.02,.30,.18)*bead*.5;
        o.rgb += vec3(.01,.20,.12)*line*(.30+.35*local);
    } else if (tone == 5) {
        float lamp = mix(1.,.70,night);
        highp vec2 p = vec2(at.y*1.45+.37*side,.772-rim*6.2);
        vec4 f = texture(frost,p), g = texture(frost,p*vec2(1.8,1.)+vec2(.29,-.01));
        float cold = smoothstep(.15,.75,.6*patch_+.55*coarse);
        float grown = .36+.50*cold+.9*local, k = rim/.030;
        float fern = max(smoothstep(.06,.62,f.r)*smoothstep(0.,.14,grown-k),.75*smoothstep(.08,.66,g.r)*smoothstep(0.,.14,grown*.85-k));
        float crust = smoothstep(.35,.85,.55*fine+.45*coarse+1.1*soak-.25+.35*local);
        float facet = texture(silk,vec2(at.x*7.,at.y*1.9)).b;
        vec2 lean = tiltOf(vec2(at.x*7.,at.y*1.9),.016)*1.6;
        vec3 n = vec3(bentOf(lean));
        float wrap = clamp((dot(n,look.xyz)+.5)/1.5,0.,1.);
        vec3 light = sunCol.rgb*wrap*.5+skyAt(n)*1.35;
        o = lay(film(vec3(.045,.145,.215)*light),.52);
        o = over(o,lay(film(vec3(.42,.62,.74)*light),.66*crust));
        o.rgb += film(shineOf(n,90.,.06))*.55;
        o = over(o,lay(mix(film(vec3(.62,.82,.92)*light),vec3(.72,.94,1.)*lamp,.45),.88*fern));
        o.rgb += vec3(.10,.36,.58)*(line*.45+soak*.22+.20*local);
        highp vec2 cell = vec2(at.x*260.,at.y*260.), id = floor(cell);
        float luck = fract(sin(dot(id,vec2(12.99,78.23)))*43758.5);
        o.rgb += vec3(.8,.95,1.)*step(.975,luck)*(.4+.6*smoothstep(.3,1.,sin(luck*900.+t*1.3+dot(vec3(normalize(from)),vec3(31.)))))*.8*lamp;
    } else if (tone == 6) {
        highp float beat = t*mix(.9,4.,local);
        float b0 = floor(beat), k = smoothstep(.25,.75,float(beat-b0));
        float y = .66+.13*at.x/max(w,.006);
        vec2 a = texture(bolts,vec2(at.y*1.1+.31*b0,(y+mod(b0,4.))*.25)).rg, b = texture(bolts,vec2(at.y*1.1+.31*(b0+1.),(y+mod(b0+1.,4.))*.25)).rg;
        vec2 z = mix(a,b,k)*(.35+.65*max(local,alive));
        o = lay(vec3(.045,.034,.020),.34);
        o.rgb += vec3(1.,.55,.12)*(soak*(.24+.34*alive)+.55*z.g);
        o = over(o,lay(vec3(1.,.95,.74),smoothstep(.10,.42,z.r)*.92));
        o = over(o,lay(mix(vec3(1.,.66,.18),vec3(1.,.97,.84),.30+.60*alive),line*(.56+.42*alive)));
        o = over(o,lay(vec3(1.,.80,.42),.24*local));
    } else if (tone == 7) {
        float sheen = texture(silk,vec2(at.x*1.6+.2,at.y*.55-t*.05)).g;
        float fold = smoothstep(.35,.85,sheen);
        o = lay(film(vec3(.110,.016,.044)*day),.46+.20*fold);
        o.rgb += film(vec3(.34,.050,.115)*day)*fold*.34+vec3(.80,.10,.30)*soak*(.26+.40*alive);
        o = over(o,lay(mix(vec3(.92,.20,.44),vec3(1.,.78,.86),.20+.60*alive),line*(.46+.50*alive)));
        o = over(o,lay(vec3(.90,.26,.46),.18*local*fold));
    } else if (tone == 8) {
        vec2 s = texture(streaks,vec2(at.y*.36-t*.05,.70+at.x*6.)).rg;
        o = lay(vec3(.022,.006,.008),.80);
        o.rgb += vec3(.34,.004,.010)*(.36*smoothstep(.45,1.,s.g)+soak*.95);
        float cut = smoothstep(.10,.55,s.r);
        o = over(o,lay(vec3(1.,.10,.08),cut*(.34+.55*local)));
        float keen = 1.-smoothstep(.0007+.35*px,.0019+1.1*px,rim);
        o = over(o,lay(mix(vec3(1.,.060,.055),vec3(1.,.72,.64),.16+.62*local),keen*(.84+.14*alive)));
        o = over(o,lay(vec3(.95,.06,.06),.24*local*smoothstep(.4,1.,s.g)));
    } else {
        float hair = texture(silk,vec2(at.x*6.5+.02*fine,at.y*.085)).a;
        float wet = .80+.55*local*.8-u+.62*(hair-.5)+.16*(coarse-.5)+.4*local;
        highp vec2 cell = vec2(at.x*420.,at.y*420.-t*34.*(.4+hair));
        highp vec2 id = floor(cell);
        vec3 roll = fract(sin(vec3(dot(id,vec2(12.989,78.233)),dot(id,vec2(39.346,11.135)),dot(id,vec2(73.156,52.235))))*4375.85);
        float far = smoothstep(.5,1.4,fwidth(float(at.y*420.)));
        float grain = mix(roll.x,.5,far), ball = mix(smoothstep(.62,.20,length(vec2(cell-id)-.5)),.7,far);
        wet += .42*(grain-.5);
        float in_ = smoothstep(.0,.045,wet);
        float pool = smoothstep(.0,.35,wet);
        vec2 lean = tiltOf(vec2(at.x*3.5+.2,at.y*.9-t*.04),.024)*2.;
        vec3 n = vec3(bentOf(lean+vec2(at.x/max(w,.006)*.40,0.)));
        vec3 c = mix(vec3(.020,.0205,.026),vec3(.0028,.0028,.0038),pool)*(.45+1.1*ball)*(.5+grain);
        o = lay(film(vec3(.030,.031,.040)*day),.30*smoothstep(-.34,.05,wet));
        o = over(o,lay(film(c*day),.97*in_));
        o.rgb += film(shineOf(n,26.,.045)*.30)*in_*.30*ball+vec3(.34,.35,.40)*step(.965,roll.z)*ball*in_*(1.-far);
    }

    return o*grip;
}

void main() {
    int tone = int(look.w+.5);
    color = tone == 1 ? flame() : coat(tone);
}
