// Shared by GL 330 and GLES 300. The pass blends ONE, ONE_MINUS_SRC_ALPHA.
// Palette values are display RGB as in the other post-lighting sword effects.
out vec4 finalColor;
in highp vec3 uv;
in vec4 dataFX;
in vec4 styleFX;
uniform sampler2D texture0;
uniform sampler2D silk;
uniform sampler2D firetrail;
uniform sampler2D fireline;
uniform sampler2D plasma;
uniform sampler2D water;
uniform sampler2D voids;
uniform sampler2D venom;
uniform sampler2D frost;
uniform sampler2D bolts;
uniform sampler2D petals;
uniform sampler2D streaks;
uniform sampler2D inks;
in vec3 baseTint;
uniform highp vec4 phaseGain;
in highp vec3 from;
uniform vec4 sunDir;
uniform vec3 sunCol;
uniform vec3 skyCol;

float sq(float x) { return x*x; }

vec3 ramp(float h, vec3 deep, vec3 mid, vec3 top) {
    return mix(mix(deep,mid,smoothstep(.06,.46,h)),top,smoothstep(.44,.92,h));
}

float chance(highp float n) {
    n = fract(n*.1031);
    n *= n+33.33;
    n *= n+n;
    return fract(n);
}

float zigzag(highp float x, float seed) {
    highp float i = floor(x);
    return mix(chance(i+seed),chance(i+1.+seed),float(x-i))-.5;
}

vec3 slope(highp vec2 at, float step_) {
    float h = texture(silk,at).r;
    float x = texture(silk,at+vec2(step_,0.)).r;
    float y = texture(silk,at+vec2(0.,step_)).r;
    return vec3(h-x,h-y,h);
}

float petal(highp float x, highp float y, float v, float grain, out float vein) {
    highp vec2 p = vec2(x,y)/grain;
    highp vec2 id = floor(p);
    vec2 f = vec2(p-id)-.5;
    highp float n = id.x*17.+id.y*131.;
    float a = chance(n+3.), b = chance(n+57.), c = chance(n+91.);
    f -= (vec2(b,c)-.5)*.34;
    float turn = 6.283*a+v*(2.4*b-1.2);
    vec2 q = vec2(cos(turn)*f.x-sin(turn)*f.y,sin(turn)*f.x+cos(turn)*f.y);
    q.x /= .34+.66*abs(cos(5.*c+v*3.));
    float w = .23*(1.-pow(abs(q.y*2.5+.10),2.2));
    float notch = .10*smoothstep(.20,.38,q.y)*(1.-smoothstep(.0,.10,abs(q.x)));
    float d = min(w-abs(q.x),.36-notch-abs(q.y));
    vein = clamp(.5+1.3*q.y,0.,1.);
    float soft = clamp(fwidth(p.x)+fwidth(p.y),.02,.4);
    return smoothstep(0.,soft,d)*step(.86*v+.10,c+.10)*(1.-smoothstep(.30,.55,soft));
}

float drift(highp float run, float u, float v, float scale, out float fine) {
    highp vec2 p = vec2(run*.155,u*.62-.20*v)*scale;
    vec2 w = vec2(texture(texture0,p*.55+vec2(.13,.07*v)).r,texture(texture0,p*.60+vec2(.61,.37)).r)-.5;
    w *= .16+.42*v;
    float a = texture(texture0,p+w).r;
    float b = texture(texture0,p*2.35+w*1.7+.37).r;
    fine = texture(texture0,p*5.3+w*2.6+.71).r;
    return clamp((.56*a+.30*b+.14*fine-.5)*1.75+.5,0.,1.);
}

highp vec3 surfaceOf(float h, float bump) {
    highp vec3 px = dFdx(from), py = dFdy(from);
    highp vec3 n = cross(px,py);
    n *= inversesqrt(max(dot(n,n),1e-20));
    n *= dot(n,from) > 0. ? -1. : 1.;
    highp vec3 r1 = cross(py,n), r2 = cross(n,px);
    highp float det = dot(px,r1);
    highp vec3 g = (det < 0. ? -1. : 1.)*(dFdx(h)*r1+dFdy(h)*r2)*bump;
    float most = 1.6*abs(float(det));
    highp float m = length(g);
    g *= min(1.,most/max(m,1e-20));
    n = abs(det)*n-g;
    return n*inversesqrt(max(dot(n,n),1e-24));
}

float bolt(highp float x, float y, float seed, out float halo) {
    float at = .17*zigzag(x*2.3,seed)+.075*zigzag(x*6.1,seed+31.)+.028*zigzag(x*15.,seed+67.);
    float d = abs(y-at);
    halo = exp(-d*17.);
    return 1.-smoothstep(.006,.011+1.2*fwidth(y),d);
}

vec3 heatOf(float t) {
    float t2 = t*t;
    return vec3(1.05*t2,.20*t2*t2*t,.022*t2*t2*t2*t2)+vec3(.0,.35,.55)*sq(max(0.,t-1.));
}

vec3 fireOf(float t) {
    float t2 = t*t;
    return vec3(2.9*t*sqrt(t),.80*t2*t,.20*t2*t2*t2);
}

vec2 burning(highp float u, highp float run, float v) {
    highp vec2 at = vec2(run*.41667,(u+.35)*.58824);
    highp vec2 gx = dFdx(at)*vec2(1.,.083333), gy = dFdy(at)*vec2(1.,.083333);
    float n = clamp(v,0.,.999)*11., i = floor(n);
    at.y = clamp(at.y,.012,.988);
    vec4 a = textureGrad(firetrail,vec2(at.x,(at.y+i)*.083333),gx,gy);
    vec4 b = textureGrad(firetrail,vec2(at.x,(at.y+i+1.)*.083333),gx,gy);
    return mix(a.rg,b.rg,n-i)*smoothstep(1.,.86,v);
}

vec3 blazeOf(float t) {
    vec3 c = mix(vec3(.60,.040,.004),vec3(.90,.115,.010),smoothstep(.02,.30,t));
    c = mix(c,vec3(1.,.36,.030),smoothstep(.24,.52,t));
    c = mix(c,vec3(1.,.66,.17),smoothstep(.48,.76,t));
    return mix(c,vec3(1.,.93,.66),smoothstep(.74,1.02,t));
}

vec3 streaming(highp float u, highp float run, float v) {
    highp vec2 at = vec2(run*.41667,(u+.35)*.58824);
    highp vec2 gx = dFdx(at)*vec2(1.,.083333), gy = dFdy(at)*vec2(1.,.083333);
    float n = clamp(v,0.,.999)*11., i = floor(n), k = n-i;
    at.y = clamp(at.y,.03,.97);
    vec2 one = vec2(at.x,(at.y+i)*.083333), two = vec2(at.x,(at.y+i+1.)*.083333);
    vec2 wide = vec2(.018,0.), high = vec2(0.,.0042);
    vec2 a = mix(textureGrad(firetrail,one,gx,gy).rg,textureGrad(firetrail,two,gx,gy).rg,k);
    float soft = mix(textureGrad(firetrail,one,gx+wide,gy+high).r,textureGrad(firetrail,two,gx+wide,gy+high).r,k);
    return vec3(a,soft)*smoothstep(1.,.86,v);
}

vec3 tongues(highp float x, float up, float beat) {
    highp vec2 at = vec2(x,(1.-up)*.0625);
    highp vec2 gx = dFdx(at), gy = dFdy(at);
    highp float n = fract(phaseGain.z*1.5+beat)*16.;
    float i = floor(float(n)), k = float(n)-i;
    at.y = clamp(at.y,.0012,.0613);
    vec2 one = vec2(at.x,at.y+i*.0625), two = vec2(at.x,at.y+mod(i+1.,16.)*.0625);
    vec2 a = textureGrad(fireline,one,gx,gy).rg;
    vec2 b = textureGrad(fireline,two,gx,gy).rg;
    vec2 wide = vec2(.022,0.), high = vec2(0.,.0042);
    float soft = textureGrad(fireline,one,gx+wide,gy+high).r*(1.-k)+textureGrad(fireline,two,gx+wide,gy+high).r*k;
    return vec3(mix(a,b,k),soft)*step(up,1.);
}

vec3 skyAt(vec3 r) {
    float up = smoothstep(-.35,.65,r.y);
    return skyCol*mix(.28,1.9,up*up);
}

vec3 film(vec3 c) {
    c = c*(1.+c*.18)/(1.+c*.82);
    return pow(max(c,0.),vec3(.4545));
}

vec4 reel(sampler2D sheet, highp vec2 at, float v, float shots) {
    float inv = 1./shots;
    highp vec2 gx = dFdx(at)*vec2(1.,inv), gy = dFdy(at)*vec2(1.,inv);
    float n = clamp(v,0.,.999)*(shots-1.), i = floor(n);
    float y = clamp(float(at.y),.012,.988);
    vec4 a = textureGrad(sheet,vec2(at.x,(y+i)*inv),gx,gy);
    vec4 b = textureGrad(sheet,vec2(at.x,(y+i+1.)*inv),gx,gy);
    return mix(a,b,n-i);
}

highp vec3 bentNormal(vec2 tilt, highp vec2 at) {
    highp vec3 px = dFdx(from), py = dFdy(from);
    highp vec2 sx = dFdx(at), sy = dFdy(at);
    highp float det = sx.x*sy.y-sx.y*sy.x;
    highp float s = det < 0. ? -1. : 1.;
    highp vec3 t = (px*sy.y-py*sx.y)*s, b = (py*sx.x-px*sy.x)*s;
    t *= inversesqrt(max(dot(t,t),1e-20));
    b *= inversesqrt(max(dot(b,b),1e-20));
    highp vec3 n = cross(px,py);
    n *= inversesqrt(max(dot(n,n),1e-20));
    n *= dot(n,from) > 0. ? -1. : 1.;
    highp vec3 eye = -normalize(from);
    n = normalize(n*.55+eye)+t*tilt.x+b*tilt.y;
    return n*inversesqrt(max(dot(n,n),1e-20));
}

vec4 wetOf(vec4 w, highp vec3 n, vec3 deep, vec3 thin, float clear, float gloss) {
    vec3 eye = vec3(-normalize(from)), sun = sunDir.xyz, nn = vec3(n);
    float lamp = mix(1.,.84,sunDir.w);
    float face = max(dot(nn,eye),0.);
    float steep = 1.-smoothstep(.50,.96,face);
    float full = smoothstep(.04,.60,w.r);
    float wrap = clamp((dot(nn,sun)+.55)/1.55,0.,1.);
    float fold = smoothstep(-.30,.75,nn.y);
    vec3 inner = mix(thin,deep,full)*(.40+.66*wrap+.40*fold);
    vec3 mirror = mix(thin*.55,vec3(.74,.86,.92),sq(fold))*(.09+.74*pow(1.-face,2.2));
    float nh = max(dot(nn,normalize(eye+sun)),0.);
    float over_ = max(dot(nn,normalize(eye+vec3(.25,.95,.1))),0.);
    float gleam = smoothstep(.10,.75,pow(nh,gloss))+.60*smoothstep(.15,.85,pow(over_,gloss*.55));
    float in_ = smoothstep(.34,.58,w.a);
    float cover = clamp(clear+(1.-clear)*(.34*full+.72*steep)+.5*gleam,0.,1.);
    return vec4((inner*cover+mirror*(.35+.65*cover)+vec3(.94,.98,1.)*gleam*.82)*lamp,cover)*in_;
}

vec4 slimeOf(vec4 w, highp vec3 n, highp vec2 grid, float dim) {
    vec3 eye = vec3(-normalize(from)), sun = sunDir.xyz, nn = vec3(n);
    float lamp = mix(1.,.78,sunDir.w);
    highp vec2 cell = floor(grid);
    vec3 roll = fract(sin(vec3(dot(cell,vec2(12.7,31.1)),dot(cell,vec2(26.9,18.3)),dot(cell,vec2(7.3,41.9))))*437.58);
    vec2 into = vec2(grid-cell)-(.30+.40*roll.xy);
    float size = .07+.20*roll.z*roll.z, d = length(into)/size;
    float full = smoothstep(.18,.90,w.r);
    float bubble = step(.55,roll.z+.35*roll.x)*smoothstep(.30,.60,w.r);
    float ring = bubble*smoothstep(.55,.92,d)*smoothstep(1.12,.96,d), dot_ = bubble*smoothstep(.34,.12,length(into/size+vec2(.32,.34)));
    float wrap = clamp((dot(nn,sun)+.65)/1.65,0.,1.);
    float fold = smoothstep(-.60,.80,nn.y);
    vec3 meat = mix(vec3(.010,.245,.150),vec3(.0015,.060,.040),full);
    vec3 c = meat*(.42+.62*wrap+.42*fold);
    c += vec3(.008,.190,.110)*(1.-full)*(.45+.55*clamp(-dot(nn,sun)*.5+.5,0.,1.));
    float nh = max(dot(nn,normalize(eye+sun)),0.), no = max(dot(nn,normalize(eye+vec3(.25,.95,.1))),0.);
    c += vec3(.10,.52,.34)*(.34*pow(nh,14.)+.26*pow(no,12.));
    c += vec3(.72,1.,.88)*(.80*smoothstep(.30,.85,pow(nh,70.))+.45*smoothstep(.30,.9,pow(no,60.)));
    c = mix(c,vec3(.030,.330,.200)*(.6+.5*fold),.75*ring)+vec3(.60,1.,.82)*.50*dot_;
    float in_ = smoothstep(.36,.56,w.a);
    return vec4(c*lamp*dim,1.)*in_*.97;
}

vec4 fumesOf(highp vec2 at, float v, float k) {
    vec2 s = reel(voids,at,v,12.).rg;
    vec2 f = reel(plasma,at*vec2(.7,1.)+vec2(.3,0.),v,12.).rg;
    float body = smoothstep(.05,.85,.65*s.r+.55*f.g);
    return vec4(mix(vec3(.008,.060,.042),vec3(.025,.190,.120),f.g)*mix(1.,.62,sunDir.w),1.)*body*k;
}

struct Air { float lane; float thread; float veil; float keen; float aura; float skin; };

Air airAt(highp float u, float v, highp float run, float n, float thin, float aa) {
    Air a;
    float left = 1.-v, rag = n-.5;
    highp float bend = run+.35*u*u;
    a.lane = texture(silk,vec2(u*.55+.015*rag+.05*v,bend*.014)).g;
    a.thread = texture(silk,vec2(u*1.15+.4+.03*v,bend*.010)).g;
    float silky = .82+.26*smoothstep(.22,.78,a.lane)+.14*(smoothstep(.40,.80,a.thread)-.5);
    a.skin = smoothstep(.02+.34*v,.97,u);
    float sweep = (.30*smoothstep(.02+.30*v,.45+.2*v,u)+.70*a.skin*a.skin)*(1.-smoothstep(.965,.995,u));
    float tear = smoothstep(.0,.34,1.02-v*(1.42-.72*a.lane)-.12*v*(1.-n));
    a.veil = clamp(sweep*silky*tear*(.50+.50*left)*1.18,0.,1.);
    float snap = smoothstep(.0,.16,1.-v*1.18-.55*v*(1.-a.thread));
    a.keen = exp(-sq((u-.965)/(mix(thin,thin*.45,smoothstep(0.,.5,v))+aa)))*snap;
    a.aura = exp(-abs(u-.965)*13.)*left*left;
    return a;
}

vec4 over(vec4 under, vec4 top) { return top+under*(1.-top.a); }
vec4 lay(vec3 c, float a) { return vec4(c*a,a); }

vec3 sandOf(highp vec2 p, float much, float soft) {
    float cover = 0., pale = 0., glint = 0.;
    for (int i = 0; i < 2; i++) {
        highp vec2 cell = floor(p);
        vec3 roll = fract(sin(vec3(dot(cell,vec2(12.989,78.233)),dot(cell,vec2(39.346,11.135)),dot(cell,vec2(73.156,52.235))))*4375.85);
        float size = .20+.24*roll.z;
        float d = length(vec2(p-cell)-(.30+.40*roll.xy));
        float on = step(fract(roll.x*7.31+roll.y*3.17),much)*smoothstep(size+soft,size-soft*.5,d);
        pale = mix(pale,roll.z,on);
        glint = mix(glint,step(.955,fract(roll.z*9.7+roll.x)),on);
        cover = max(cover,on);
        p = p*1.63+vec2(17.3,5.1);
    }
    float packed_ = smoothstep(.86,1.10,much);
    float fade = smoothstep(.55,1.3,soft);
    return vec3(mix(max(cover,packed_),clamp(much*.85,0.,1.),fade),pale,glint*(1.-fade));
}

vec4 sandLay(vec3 g, vec3 light) {
    return lay(film(mix(vec3(.0016,.0016,.0018),vec3(.0165,.0160,.0160),g.y*g.y)*light)+vec3(.42,.44,.50)*g.z*.55,.97*g.x);
}

vec4 clearOf(vec4 w, highp vec3 n, float gloss) {
    vec3 eye = vec3(-normalize(from)), sun = sunDir.xyz, nn = vec3(n);
    float lamp = mix(1.,.74,sunDir.w);
    float face = max(dot(nn,eye),0.);
    float steep = 1.-smoothstep(.42,.97,face), full = smoothstep(.04,.60,w.r);
    vec3 seen = reflect(-eye,nn);
    float up = smoothstep(-.30,.65,seen.y);
    vec3 world = mix(vec3(.105,.130,.105),vec3(.84,.90,.92),up*up);
    float fres = .05+.85*pow(1.-face,2.1);
    float nh = max(dot(nn,normalize(eye+sun)),0.);
    float over_ = max(dot(nn,normalize(eye+vec3(.25,.95,.1))),0.);
    float gleam = smoothstep(.05,.55,pow(nh,gloss*.62))+.85*smoothstep(.08,.62,pow(over_,gloss*.34));
    float in_ = smoothstep(.34,.58,w.a);
    float lens = smoothstep(.20,.75,steep)*(1.-up);
    float cover = clamp(.17+.20*full+.34*lens+.78*fres*up+.9*gleam,0.,.96);
    vec3 c = mix(vec3(.66,.76,.78),vec3(.20,.275,.285),clamp(lens*1.05+.15*full,0.,1.));
    c = mix(c,world,clamp(fres*1.3,0.,1.));
    c = mix(c,vec3(1.),clamp(gleam,0.,1.));
    return vec4(c*cover*lamp,cover)*in_;
}

vec4 stroke(int mode, highp float u, float v, highp float run, float power, float hit, float phase, vec3 ink, float len) {
    int tone = mode == 10 ? int(styleFX.y*63.75+.5) : mode;
    float left = 1.-v;
    float fine, n = drift(run,u,v,mode == 10 ? .62 : 1.,fine);
    float rag = (n-.5);
    float aa = clamp(fwidth(u),.002,.05);
    float night = sunDir.w;

    if (mode == 10) {
        float warm = exp(-sq((u-.60)/.26))*sq(left)*smoothstep(0.,.06,v)*power;
        vec3 hue = tone == 1 ? vec3(1.,.30,.05)
            : tone == 0 ? vec3(.10,.36,1.)
            : tone == 6 ? vec3(1.,.66,.20)
            : tone == 7 ? vec3(.90,.12,.34)
            : tone == 8 ? vec3(.80,.03,.05)
            : tone == 3 ? vec3(.34,.10,.80)
            : vec3(0.);
        return vec4(hue*(.07*warm*(.6+.8*n)),0.);
    }

    highp vec2 at = vec2(run*.41667,(u+.35)*.58824);

    if (tone == 1) {
        float lead = exp(-v*7.);
        highp float bend = run+.35*u*u;
        float lane = texture(silk,vec2(u*.55+.015*rag+.05*v,bend*.014)).g;
        float thread = texture(silk,vec2(u*1.15+.4+.03*v,bend*.010)).g;
        float silky = .82+.26*smoothstep(.22,.78,lane)+.14*(smoothstep(.40,.80,thread)-.5);
        float skin = smoothstep(.02+.34*v,.97,u);
        float sweep = (.30*smoothstep(.02+.30*v,.45+.2*v,u)+.70*skin*skin)*(1.-smoothstep(.965,.995,u));
        float tear = smoothstep(.0,.34,1.02-v*(1.42-.72*lane)-.12*v*(1.-n));
        float air = clamp(sweep*silky*tear*(.50+.50*left)*1.18,0.,1.);
        float warm = clamp(1.15*lead+.55*skin*skin*left*lane+.12,0.,1.);
        vec3 hue = mix(mix(vec3(.72,.085,.030),vec3(1.,.27,.085),smoothstep(0.,.45,warm)),vec3(1.,.66,.34),smoothstep(.45,1.,warm));

        float thick = mix(.0150,.0065,smoothstep(0.,.5,v));
        float keen = exp(-sq((u-.965)/(thick+aa)));
        float snap = smoothstep(.0,.16,1.-v*1.18-.55*v*(1.-thread));
        float core = keen*snap;
        vec3 blaze = mix(vec3(1.,.26,.03),vec3(1.,.88,.52),smoothstep(.42,.04,v));
        float aura = exp(-abs(u-.965)*13.)*left*left;

        vec3 gas = streaming(u,run,.06+.80*v);
        float q = v/.58;
        float gust = texture(silk,vec2(u*.45+.1,run*.10)).r-.5;
        float body_ = smoothstep(.16+.34*q,.56+.26*q,u+.16*gust)*(1.-smoothstep(.955,1.0,u));
        float heat = max(gas.x*1.16*body_-.05-.26*q*q,0.)*smoothstep(1.,.62,q);
        float solid = .90*smoothstep(.02,.46,heat)*mix(1.,.80,q);
        float glowing = clamp(.66*gas.z+.34*gas.x-.06+.10*exp(-q*5.)+.10*(u-.7)-.34*q,0.,1.);

        vec3 c = hue*air*.92+vec3(1.,.30,.07)*aura*.30;
        float cover = air*.74;
        c += vec3(1.,.24,.03)*(.26*body_*smoothstep(1.,.0,q));
        c = mix(c,blazeOf(glowing),solid);
        cover = mix(cover,.93,solid);
        c = mix(c,blaze,core);
        cover = mix(cover,.97,core);

        return vec4(c,cover)*power;
    }

    vec4 o = vec4(0.);

    if (tone == 0) {
        Air a = airAt(u,v,run,n,.0140,aa);
        vec4 p = reel(plasma,at,.04+.90*v,12.);
        float gas = p.g*smoothstep(1.,.55,v);
        float flow = smoothstep(.10,.62,gas+.30*a.lane*a.skin-.42*v);
        vec3 hue = mix(vec3(.030,.055,.46),vec3(.05,.34,1.),smoothstep(.08,.55,gas+.35*a.aura));
        o = vec4(hue*a.veil*.95,a.veil*.62);
        vec3 body = mix(vec3(.02,.10,.72),vec3(.10,.56,1.),smoothstep(.10,.50,gas));
        body = mix(body,vec3(.56,.90,1.),smoothstep(.46,.86,gas+.16*left));
        o = over(o,lay(body,.66*flow*(.35+.65*left)));
        float wire = smoothstep(.10,.55,p.r)*smoothstep(1.,.5,v);
        float wide = smoothstep(.02,.30,p.r)*smoothstep(1.,.4,v);
        o.rgb += vec3(.08,.42,1.)*wide*.42;
        o = over(o,lay(mix(vec3(.30,.74,1.),vec3(.93,.99,1.),wire*left),.92*wire*(.35+.65*left)));
        o.rgb += vec3(.06,.36,1.)*a.aura*.46;
        o = over(o,lay(mix(vec3(.16,.56,1.),vec3(.94,.99,1.),smoothstep(.55,.05,v)),.97*a.keen));
        return o*power;
    } else if (tone == 2) {
        Air a = airAt(u,v,run,n,.0100,aa);
        vec4 w = reel(water,at,.02+.86*v,10.);
        vec4 w2 = reel(water,at*vec2(1.31,1.)+vec2(.37,-.045),.20+.78*v,10.);
        float spray = smoothstep(.56,.80,texture(silk,vec2(u*2.1+.6*v,run*.74)).r)*smoothstep(.50,.72,fine);
        vec3 mistC = (vec3(.66,.76,.79)*mix(1.,.6,night));
        o = vec4(mistC*a.veil*.27,a.veil*.27);
        o = over(o,lay((vec3(.90,.93,.94)*mix(1.,.7,night)),spray*a.veil*.62*left));
        highp vec3 nb = bentNormal((w2.gb-.50196)*2.,vec2(run,u*len));
        o = over(o,.62*clearOf(w2,nb,120.)*smoothstep(.02,.20,v));
        highp vec3 na = bentNormal((w.gb-.50196)*2.3,vec2(run,u*len));
        vec4 front = clearOf(w,na,130.);
        float lace = smoothstep(.30,.50,w.a)*(1.-smoothstep(.10,.40,w.r))*smoothstep(.36,.62,fine);
        float crest = smoothstep(.34,.66,w.b)*smoothstep(.55,.95,w.r)*smoothstep(.40,.68,texture(silk,vec2(run*.9,u*3.1+v)).r);
        front = over(front,lay((vec3(.95,.97,.975)*mix(1.,.7,night)),clamp(.62*lace+.62*crest*(.35+.65*left),0.,.86)*w.a));
        o = over(o,front);
    } else if (tone == 3) {
        Air a = airAt(u,v,run,n,.0100,aa);
        vec4 s = reel(voids,at,.03+.95*v,12.);
        vec4 s2 = reel(voids,at*vec2(.77,1.)+vec2(.41,.02),.18+.80*v,12.);
        float dark = max(s.r,.72*s2.r);
        float rim = max(s.g,.60*s2.g);
        o = vec4(vec3(.055,.018,.155)*a.veil*.80,a.veil*.66);
        o = over(o,lay(mix(vec3(.030,.010,.075),vec3(.004,.002,.012),smoothstep(.2,.85,dark)),.93*smoothstep(.04,.60,dark)));
        float live = rim*(.22+.90*left*left);
        o.rgb += vec3(.34,.10,.98)*live*.72+vec3(.62,.50,1.)*pow(live,3.)*.85;
        o.rgb += vec3(.26,.08,.80)*a.aura*.32;
        float gap = exp(-sq((u-.935)/.020))*smoothstep(.75,.1,v);
        o = over(o,lay(vec3(.002,.001,.006),.94*gap));
        o = over(o,lay(mix(vec3(.38,.13,.98),vec3(.88,.80,1.),smoothstep(.40,.03,v)),.95*a.keen));
        return o*power;
    } else if (tone == 4) {
        Air a = airAt(u,v,run,n,.0100,aa);
        vec4 w = reel(venom,at,.16+.80*v,10.);
        vec4 w2 = reel(venom,at*vec2(1.23,1.)+vec2(.57,-.07),.34+.62*v,10.);
        o = vec4((vec3(.008,.100,.064)*mix(1.,.6,night))*a.veil*.50,a.veil*.44);
        o = over(o,fumesOf(at+vec2(0.,.02*v),.20+.66*v,.62*smoothstep(0.,.18,v)*(.55+.45*a.veil)));
        highp vec3 nb = bentNormal((w2.gb-.50196)*1.8,vec2(run,u*len));
        o = over(o,slimeOf(w2,nb,vec2(run*13.+3.,u*9.),.52)*smoothstep(.02,.16,v));
        highp vec3 na = bentNormal((w.gb-.50196)*2.1,vec2(run,u*len));
        o = over(o,slimeOf(w,na,vec2(run*10.,u*7.),1.));
    } else if (tone == 5) {
        Air a = airAt(u,v,run,n,.0085,aa);
        vec4 f = texture(frost,at+vec2(0.,.010*rag));
        vec4 g = texture(frost,at*vec2(1.37,1.)+vec2(.53,-.010+.02*v));
        float cold = .16+4.2*v, keepA = smoothstep(.0,.30,1.10-1.16*v-.30*n), keepB = smoothstep(.0,.25,.96-1.16*v-.30*fine);
        float born = smoothstep(.0,.07,cold-(1.-f.g)*1.5), bornB = smoothstep(.0,.09,cold-.25-(1.-g.g)*1.5);
        float grove = smoothstep(.34,.62,texture(silk,vec2(run*.31+.2,u*.8+.1)).r), glade = smoothstep(.36,.64,texture(silk,vec2(run*.23+.6,u*.6+.5)).g);
        float line = smoothstep(.06,.62,f.r)*born*keepA*(.10+.90*max(grove,smoothstep(.86,.97,u))), under = smoothstep(.06,.70,g.r)*bornB*keepB*(.12+.88*glade);
        float facet = texture(silk,vec2(u*1.5+.2,run*.48)).b;
        float plate = smoothstep(.04,.55,f.b)*born*keepA;
        float lamp = mix(1.,.60,night);
        float flare = pow(clamp(1.-abs(facet-.5-.42*sin(run*2.3+u*3.+v*2.2))*2.1,0.,1.),9.);
        o = vec4(vec3(.16,.44,.66)*lamp*a.veil*.42,a.veil*.30);
        float vapour = reel(plasma,at*vec2(.8,1.)+vec2(.2,0.),.35+.6*v,12.).g*a.veil;
        o = over(o,lay(vec3(.52,.76,.90)*lamp,.30*vapour));
        o = over(o,lay(mix(vec3(.05,.26,.44),vec3(.42,.76,.94),facet)*lamp,plate*(.26+.34*facet)));
        o = over(o,lay(vec3(.32,.68,.92)*lamp,.50*under));
        o = over(o,lay(mix(vec3(.50,.84,1.),vec3(.90,.98,1.),f.r)*mix(1.,.78,night),.90*line));
        o.rgb += vec3(.80,.95,1.)*flare*plate*.85*lamp;
        highp vec2 cell = vec2(run*27.,u*len*27.);
        highp vec2 id = floor(cell);
        float luck = chance(id.x*13.+id.y*157.);
        vec2 d = vec2(cell-id)-.5;
        float star = exp(-dot(d,d)*60.)+.5*exp(-abs(d.x)*34.)*exp(-abs(d.y)*9.)+.5*exp(-abs(d.y)*34.)*exp(-abs(d.x)*9.);
        o.rgb += vec3(.82,.96,1.)*star*step(.93,luck)*smoothstep(.1,.5,plate+line)*(.5+.5*sin(luck*400.+v*9.));
        o.rgb += vec3(.14,.48,.78)*a.aura*.20;
        o = over(o,lay(mix(vec3(.46,.80,1.),vec3(.94,.99,1.),left*left),.90*a.keen));
        return o*smoothstep(.0,.5,power);
    } else if (tone == 6) {
        Air a = airAt(u,v,run,n,.0110,aa);
        highp float spot = floor(run*.41667);
        float beat = v*2.6, k = smoothstep(.30,.70,beat-floor(beat)), b0 = floor(beat);
        float rowA = mod(spot+b0,4.), rowB = mod(spot+b0+1.,4.);
        float y = clamp(float(at.y),.02,.98);
        highp vec2 gx = dFdx(at)*vec2(1.,.25), gy = dFdy(at)*vec2(1.,.25);
        vec2 one = textureGrad(bolts,vec2(at.x,(y+rowA)*.25),gx,gy).rg;
        vec2 two = textureGrad(bolts,vec2(at.x+.31,(y+rowB)*.25),gx,gy).rg;
        vec2 far = textureGrad(bolts,vec2(at.x*1.6+.17,(clamp(y*1.12-.10,.02,.98)+mod(rowA+2.,4.))*.25),gx*1.6,gy*1.12).rg;
        float fade = sq(left)*(.55+.45*a.lane)+.25*left;
        float core = max(mix(one.r,two.r,k),.55*far.r), halo = mix(one.g,two.g,k)+.45*far.g;
        o = vec4(mix(vec3(.62,.34,.07),vec3(1.,.74,.30),a.aura+.4*a.lane)*a.veil*.34,a.veil*.24);
        o.rgb += vec3(1.,.56,.12)*halo*fade*.72;
        o.a = max(o.a,.25*halo*fade);
        float hot = smoothstep(.10,.46,core);
        o = over(o,lay(mix(vec3(1.,.80,.30),vec3(1.,.985,.88),smoothstep(.2,.7,core*left)),hot*clamp(fade*1.6,0.,1.)));
        o.rgb += vec3(1.,.58,.16)*a.aura*.42;
        o = over(o,lay(mix(vec3(1.,.70,.22),vec3(1.,.985,.90),smoothstep(.5,.02,v)),.97*a.keen));
        return o*power;
    } else if (tone == 7) {
        Air a = airAt(u,v,run,n,.0110,aa);
        float glow_ = 0.;
        for (int i = 0; i < 3; i++) {
            float q = float(i);
            highp float wave = .80-.17*q+(.050+.030*q)*sin(run*(2.1-.35*q)+q*2.4+v*1.6)+.018*sin(run*5.3+q*4.);
            float wide = (.013+.020*v)*(1.+.5*sin(run*1.3+q*1.9));
            float d = (float(u)-wave)/(wide+aa);
            glow_ += (exp(-d*d)+.30*exp(-abs(d)*.55))*(1.-.24*q)*smoothstep(1.,.30,v+.14*q);
        }
        float lamp = mix(1.,.62,night);
        vec3 hue = mix(vec3(.34,.012,.115),vec3(.88,.13,.34),smoothstep(.1,.8,a.lane*a.skin+.5*a.aura));
        o = vec4(hue*a.veil*.62,a.veil*.58);
        o = over(o,lay(mix(vec3(.86,.11,.33),vec3(1.,.56,.68),smoothstep(.5,1.2,glow_)),clamp(glow_*.50*(.35+.65*left),0.,.86)));
        highp vec2 pt = vec2(run*.625,at.y);
        vec2 back = reel(petals,pt*vec2(1.45,1.45)+vec2(.33,-.285),.04+.90*v,8.).rg;
        vec2 near = reel(petals,pt,.02+.94*v,8.).rg;
        float show = smoothstep(.02,.14,v);
        vec3 b = mix(vec3(.17,.006,.060),vec3(.74,.15,.34),smoothstep(.16,.72,back.r/max(back.g,.05)));
        o = over(o,lay(b*lamp,.86*smoothstep(.35,.65,back.g)*show));
        float tone_ = near.r/max(near.g,.05);
        vec3 p = mix(mix(vec3(.24,.010,.085),vec3(.84,.20,.42),smoothstep(.16,.58,tone_)),vec3(1.,.72,.80),smoothstep(.56,.98,tone_));
        o = over(o,lay(p*lamp,.97*smoothstep(.35,.65,near.g)*show));
        o.rgb += vec3(.86,.09,.30)*a.aura*.28;
        o = over(o,lay(mix(vec3(.92,.16,.40),vec3(1.,.84,.89),smoothstep(.45,.04,v)),.92*a.keen));
        return o*power;
    } else if (tone == 8) {
        Air a = airAt(u,v,run,n,.0075,aa);
        vec2 s = texture(streaks,vec2(at.x*.5,at.y)).rg;
        float s2 = texture(streaks,vec2(at.x*.5+.43,at.y-.012*sin(run*.7)+.006)).r;
        float body_ = smoothstep(.24+.22*v,.70,u)*(1.-smoothstep(.958,.975,u));
        float cut = smoothstep(.0,.05,s.g*1.05+.10-v*1.18);
        float deep = body_*cut;
        o = lay(mix(vec3(.050,.000,.004),vec3(.46,.006,.016),smoothstep(.42,.95,s.g+.20*left)),deep*(.50+.34*left));
        float shine = deep*pow(smoothstep(.50,1.,s.g),3.);
        o.rgb += vec3(.72,.020,.030)*shine*.40*left;
        float lines = max(s.r,.7*s2)*smoothstep(.97,.72,u*.0+v)*smoothstep(.20,.34,u);
        float long_ = smoothstep(.0,.20,lines-.55*v);
        o.rgb += vec3(.72,.016,.026)*smoothstep(.06,.45,lines)*long_*.34;
        o = over(o,lay(mix(vec3(.96,.045,.050),vec3(1.,.70,.62),smoothstep(.35,.95,lines*left+.12*left)),.92*smoothstep(.24,.66,lines)*long_));
        float second = exp(-sq((u-.905)/(.0035+aa)))*smoothstep(.72,.20,v);
        o.rgb += vec3(.90,.018,.028)*a.aura*.46;
        o = over(o,lay(vec3(1.,.13,.11),.80*second));
        o = over(o,lay(mix(vec3(1.,.07,.07),vec3(1.,.90,.84),smoothstep(.45,.04,v)),.98*a.keen));
        return o*power;
    } else {
        Air a = airAt(u,v,run,n,.0100,aa);
        vec4 s = reel(inks,at,.01+.94*v,12.);
        vec2 lanes = texture(streaks,vec2(at.x*.34,at.y*1.25-.1)).rg;
        float hair = clamp(.16+.85*lanes.g-.12*lanes.r,0.,1.);
        vec3 light = sunCol*.5+skyCol*1.4;
        highp vec2 blow = texture(silk,vec2(run*.45+.1*v,u*.8-.15*v)).rg-.5;
        highp vec2 dust = vec2(run+.10*v*hair,u*len)+blow*.16*v*v;
        highp vec2 grid = dust*vec2(150.,205.);
        float soft = clamp(.75*fwidth(float(u*len))*205.,.10,1.6);
        float loose = smoothstep(.04,.62,v);
        float body_ = smoothstep(.04,.60,s.r)*(1.22-.35*loose-.75*loose*(1.-hair))*smoothstep(1.,.62,v);
        float haze = s.g*smoothstep(1.,.45,v)*(.55+.45*a.lane);
        o = lay(film(vec3(.055,.056,.064)*light),.46*a.veil*(.45+.55*a.lane));
        o = over(o,lay(film(vec3(.020,.020,.026)*light),clamp(.62*haze,0.,.55)));
        o = over(o,sandLay(sandOf(grid*.62+31.,clamp(.55*haze+.30*body_,0.,.8),soft*.62),light*1.5));
        o = over(o,sandLay(sandOf(grid,max(body_,.34*haze),soft),light));
        float lip = exp(-sq((u-.958)/(.010+aa)))*smoothstep(.95,.3,v);
        o = over(o,sandLay(sandOf(grid*1.3,1.15*lip,soft*1.3),light));
    }

    return o*smoothstep(.0,.34,power);
}

vec4 splash(int mode, highp vec2 p, float v, float seed) {
    float left = 1.-v;
    float grow = 1.-left*left*left;
    highp vec2 q = vec2(p.x+.80,p.y);
    highp float rad = length(q)/1.75;
    highp float turn = atan(q.y,q.x)/6.28318;
    float open = .150;
    float side = float(turn)/open;
    float fan = max(0.,1.-side*side);
    float aa = clamp(fwidth(rad)*1.3,.004,.08);

    highp float far = length(q);
    float lobe = texture(silk,vec2(turn*1.9+seed,seed*3.)).r, fork = texture(silk,vec2(turn*6.3+seed,seed*7.+.1*v)).g;
    float edge = smoothstep(.0,.35,fan);
    float reach = .16+1.50*grow*(.30+.80*lobe+.25*(fork-.5))*sqrt(fan);
    float back = (reach-float(far))/max(.45+.75*grow,.1);
    highp vec2 at = vec2(turn*2.7+seed*7.,.800-.50*back);
    float room = edge*smoothstep(.0,.22,left)*smoothstep(.02+.55*v*v,.12+.9*v*v,float(far));
    float lamp = mix(1.,.60,sunDir.w);
    vec4 o = vec4(0.);

    if (mode == 1) {
        float cone = .09+.20*max(float(q.x),0.);
        float bend = texture(silk,vec2(q.x*.3+seed,seed*3.)).g-.5;
        float across = (float(p.y)+.22*bend*float(q.x))/max(cone,.05);
        vec3 gas = streaming(.52+.44*across,q.x*.62-.9*v+seed*9.,.14+.80*v);
        float reach = .30+1.45*grow;
        float env = smoothstep(reach,reach*.45,float(q.x))*smoothstep(-.05,.18,float(q.x)-.55*v*v)*smoothstep(1.05,.55,abs(across));
        float heat = gas.x*env*(1.15-.55*v);
        float soot = gas.y*env;
        vec3 fire = blazeOf(clamp(.62*gas.z+.34*heat+.06-.22*v,0.,1.));
        float solid = .88*smoothstep(.02,.40,heat);
        float cover = max(solid,.45*soot)*smoothstep(0.,.25,left);
        return vec4(fire*solid*smoothstep(0.,.25,left)+vec3(.15,.13,.12)*max(0.,cover-solid),cover);
    } else if (mode == 2 || mode == 4) {
        vec4 w = mode == 2 ? reel(water,at,.12+.82*v,10.) : reel(venom,at,.20+.76*v,10.);
        highp vec3 n = bentNormal((w.gb-.50196)*2.3,vec2(turn*6.3,far));
        if (mode == 2) {
            o = lay(vec3(.90,.93,.94)*lamp,.42*room*left*left*smoothstep(.9,.0,abs(back-.35))*fork);
            o = over(o,clearOf(w,n,110.)*room);
        } else {
            o = fumesOf(at,.25+.6*v,.60*smoothstep(0.,.2,v)*room);
            o = over(o,slimeOf(w,n,vec2(q*7.+seed*5.),1.)*room);
        }
    } else if (mode == 9) {
        highp vec2 wash = vec2(q.y*.66+.08*q.x+seed*7.+.06*(fork-.5),at.y);
        vec2 s = reel(inks,wash,.30+.66*v,12.).rg, s2 = reel(inks,wash*vec2(.7,1.)+vec2(.4,-.04),.55+.44*v,12.).rg;
        highp vec2 grid = (q*(1.-.20*v)+vec2(0.,.10*v*v))*150.;
        float soft = clamp(.75*fwidth(float(q.x))*150.,.10,1.6);
        vec3 light = vec3(1.9)*lamp;
        float loose = .55*max(s.g,s2.g)+.25*s2.r;
        o = lay(vec3(.060,.061,.070)*lamp,clamp(.55*loose,0.,.42)*room);
        o = over(o,sandLay(sandOf(grid*.66+9.,clamp(loose,0.,.75)*room*(1.-.5*v),soft*.66),light*1.4));
        o = over(o,sandLay(sandOf(grid,1.15*smoothstep(.08,.60,s.r)*room*(1.-.75*v),soft),light));
    } else if (mode == 0) {
        vec2 s = reel(plasma,at,.06+.90*v,12.).rg;
        float flash = exp(-dot(vec2(q),vec2(q))*26.)*pow(left,5.);
        o = lay(mix(vec3(.02,.12,.80),vec3(.30,.74,1.),smoothstep(.12,.6,s.g)),.84*smoothstep(.06,.55,s.g)*room*left);
        o = over(o,lay(mix(vec3(.30,.74,1.),vec3(.95,.99,1.),left),.94*smoothstep(.10,.55,s.r)*room));
        o.rgb += vec3(.45,.78,1.)*flash;
    } else if (mode == 3) {
        float back2 = max(0.,float(far)-.02)/max(.95*left+.10,.05);
        highp vec2 in2 = vec2(turn*2.7+seed*7.+.35*back2*v,.795-.42*(1.-clamp(back2,0.,1.)));
        vec2 s = reel(voids,in2,.10+.55*v,12.).rg;
        float near = edge*smoothstep(1.05,.55,back2)*smoothstep(0.,.3,left);
        o = lay(vec3(.10,.03,.30),.36*near*s.r);
        o = over(o,lay(vec3(.006,.003,.016),.94*smoothstep(.06,.6,s.r)*near));
        o.rgb += (vec3(.36,.12,1.)*s.g*.95+vec3(.62,.50,1.)*pow(s.g,3.))*near;
    } else if (mode == 5) {
        highp vec2 spot = vec2(q.y*.62+.10*q.x+seed*7.,.775-.30*clamp(back,-.1,1.4));
        vec4 f = texture(frost,spot), g = texture(frost,spot*vec2(1.7,1.)+vec2(.3,.03));
        float gone = smoothstep(.0,.30,1.15-1.25*v-.35*fork);
        float bare = smoothstep(.40,.66,texture(silk,vec2(q.x*.5+seed,q.y*.9+seed)).r);
        float line = max(smoothstep(.08,.6,f.r),.7*smoothstep(.1,.6,g.r))*room*gone*(.10+.90*bare);
        float pane = smoothstep(.05,.55,f.b)*room*gone;
        float facet = texture(silk,vec2(turn*3.+seed,far*.6)).b;
        vec2 mist = reel(plasma,vec2(spot.x*.9,at.y),.30+.6*v,12.).rg;
        o = lay(vec3(.60,.83,.95)*lamp,.66*smoothstep(.05,.7,mist.g)*room);
        o = over(o,lay(mix(vec3(.05,.27,.46),vec3(.52,.84,.98),facet)*lamp,pane*(.18+.30*facet)));
        o = over(o,lay(mix(vec3(.50,.84,1.),vec3(.95,1.,1.),f.r)*mix(1.,.8,sunDir.w),.90*line));
        o.rgb += vec3(.75,.93,1.)*exp(-dot(vec2(q),vec2(q))*34.)*pow(left,6.)*.8;
    } else if (mode == 6) {
        float across = side*.5/.75;
        float row = mod(floor(seed*97.+v*3.),4.), row2 = mod(row+1.,4.);
        float hop = smoothstep(.3,.7,fract(seed*97.+v*3.));
        highp vec2 path = vec2(far*.55+seed*5.,clamp(.70+.30*across,.02,.98));
        vec2 one = texture(bolts,vec2(path.x,(path.y+row)*.25)).rg, two = texture(bolts,vec2(path.x+.31,(path.y+row2)*.25)).rg;
        vec2 z = mix(one,two,hop)*smoothstep(reach+.15,reach-.15,float(far))*smoothstep(1.,.7,abs(side))*pow(left,.8);
        float flash = exp(-dot(vec2(q),vec2(q))*22.)*pow(left,5.);
        o = lay(vec3(.66,.38,.09),.30*edge*left*left*smoothstep(reach,.0,float(far)));
        o.rgb += vec3(1.,.58,.14)*z.g*.80;
        o = over(o,lay(vec3(1.,.97,.84),smoothstep(.08,.42,z.r)));
        o.rgb += vec3(1.,.86,.52)*flash;
    } else if (mode == 7) {
        vec2 a7 = reel(petals,vec2(turn*2.1+seed*5.,.5-.42*(float(far)-.55*grow)),.08+.86*v,8.).rg;
        vec2 b7 = reel(petals,vec2(turn*3.1+seed*3.+.4,.52-.60*(float(far)-.40*grow)),.20+.76*v,8.).rg;
        float in_ = edge*smoothstep(reach+.20,reach-.05,float(far))*smoothstep(.0,.25,left)*smoothstep(.0,.15,float(far)-.45*v*v);
        float tb = b7.r/max(b7.g,.05), ta = a7.r/max(a7.g,.05);
        o = lay(vec3(.62,.07,.22),.42*in_*left*left*lobe);
        o = over(o,lay(mix(vec3(.20,.008,.07),vec3(.76,.16,.36),smoothstep(.16,.72,tb))*lamp,.9*smoothstep(.35,.65,b7.g)*in_));
        o = over(o,lay(mix(mix(vec3(.26,.012,.09),vec3(.86,.22,.44),smoothstep(.16,.58,ta)),vec3(1.,.74,.82),smoothstep(.56,.98,ta))*lamp,.97*smoothstep(.35,.65,a7.g)*in_));
    } else {
        float wide = 1.-pow(1.-min(1.,v*5.),3.);
        float along = 1.-smoothstep(.30*wide,1.05*wide+.01,abs(float(p.x)));
        float bow = float(p.y)+.04*float(p.x*p.x);
        vec2 s = texture(streaks,vec2(p.x*.24-.5*v+seed*5.,.5+bow*.55)).rg;
        float haze = exp(-abs(bow)*8.)*along*left;
        float w = .020*pow(left,1.4)*along;
        float core = smoothstep(w+aa,w-aa*.3,abs(bow));
        o = lay(mix(vec3(.05,.0,.004),vec3(.50,.008,.018),s.g),.66*haze*smoothstep(.25,.8,s.g));
        o = over(o,lay(vec3(.98,.08,.07),.9*smoothstep(.12,.5,s.r)*haze));
        o.rgb += vec3(.9,.02,.03)*exp(-abs(bow)*16.)*along*left*left*.6;
        o = over(o,lay(mix(vec3(1.,.10,.08),vec3(1.,.88,.82),left),core));
    }

    return o;
}

vec2 dripAt(float x, float down, float pace, float density, float size, float hang) {
    highp float t = phaseGain.z;
    float best = 9., tall = 0.;
    for (int i = 0; i < 2; i++) {
        float q = float(i);
        highp float cell = x*(density*(1.+.37*q))+.37*q+t*.02;
        highp float id = floor(cell);
        float luck = chance(id+13.+31.*q), other = chance(id+71.+17.*q);
        float turn = fract(t*pace*(.6+.8*other)+luck);
        float swell_ = smoothstep(.0,.55,turn), fall = max(0.,turn-.62)/.38;
        float at = .085+.05*swell_+1.5*fall*fall*hang;
        float side = (float(cell-id)-.5-.28*(other-.5))/(density*(1.+.37*q));
        float r = size*(.55+.65*luck)*swell_*(1.-.35*fall);
        float d = length(vec2(side,(down-at)*mix(.85,.55,fall)))-r;
        float neck = max(abs(side)-r*mix(.55,.05,smoothstep(.0,1.,(down-.06)/max(at-.06,.01))),max(down-at,.04-down));
        d = fall > 0. ? d : min(d,neck);
        d = luck < .25 ? 9. : d;
        if (d < best) { best = d; tall = (side)/max(r,.001); }
    }
    return vec2(best,tall);
}

float steelR = .09;

vec4 sheath(int mode, highp float u, float y, float power, float lit, vec3 ink, float len, float lift, float lean) {
    highp float t = phaseGain.z, x = u*len*3.6;
    float aa = fwidth(y)*1.3, r = abs(y);
    float ends = smoothstep(-.02,.05,u)*(1.-smoothstep(1.02,1.09,u));
    float taper = smoothstep(-.02,.14,u)*mix(1.,.35,smoothstep(.82,1.06,u));
    float grip_ = smoothstep(.02,.10,u);
    float local = power*smoothstep(0.,.30,lit*1.45-u);
    float strong = smoothstep(.10,.75,local);
    float side = y > 0. ? 1. : -1.;
    float night = sunDir.w;

    if (mode == 1) {
        float rise = side*(lift*(1.-.75*strong)+1.5*lean*strong);
        float billow = texture(silk,vec2(u*.55+.21*side,t*.55)).r;
        float tall = (.16+.74*smoothstep(-.45,.75,rise))*(.40+1.15*billow)*.52*smoothstep(0.,.55,local)*grip_*mix(1.,.45,smoothstep(.86,1.06,u));
        float seat = step(.5,u), spot = mix(.275,.690,seat)+.007*sin(t*1.7+seat*2.6);
        float pilot = exp(-sq((u-spot-.02*max(r-.08,0.)*side)*len/.046))*smoothstep(-.10,.45,side*lift);
        pilot *= 1.-.8*strong;
        tall = max(tall,(.17+.20*texture(silk,vec2(t*.43,.2+.4*seat)).r-.03*seat)*smoothstep(0.,.3,pilot));
        float up = max(r-.065*taper,0.)/max(tall,.02);
        float curl = texture(silk,vec2(u*.7+.3*side,up*.30-t*.6)).r-.5;
        vec3 gas = tongues(u*len*.52-.13*up+.10*curl*up+(side > 0. ? 0. : .43),clamp(up*.93+.07,0.,1.01),.3*side);
        float thin = mix(.34,1.,smoothstep(.04,.15,r));
        float body_ = mix(gas.x,.5*gas.x+.5*gas.z,max(strong,.6*pilot));
        float sway = (u-spot)*len+(.026*curl+.008*sin(t*6.+seat*3.-up*3.))*up;
        float lone = pilot*(1.-smoothstep(.25,1.,abs(sway)/(.004+.022*sqrt(max(0.,1.-up))*smoothstep(-.35,.25,up))))*(1.-smoothstep(.80,1.,up));
        body_ = max(body_,lone*(.40+.75*gas.z));
        float here = max(smoothstep(.03,.30,local),smoothstep(.25,.75,pilot));
        float cover = .94*smoothstep(mix(.09,.20,strong),mix(.46,.78,strong),body_)*thin*here;
        float soot = .22*gas.y*(1.-cover)*strong;
        float warmth = clamp(mix(.74*gas.z+.24*gas.x,.34+.56*gas.z,strong)+.34*exp(-up*3.2)-.20*up,0.,1.);
        float halo = exp(-sq((r-.07)/.075))*grip_;
        vec3 c1 = vec3(1.,.20,.02)*halo*(.10+.03*sin(t*2.1+u*9.)+.22*strong+.20*pilot);
        c1 = mix(c1,blazeOf(warmth),cover)+vec3(.08,.06,.05)*soot;

        return vec4(c1,max(cover,soot))*ends;
    }

    float trailing = smoothstep(-.45,.75,side*lean)*strong;
    float q = max(r-steelR*.80*taper,0.);
    float off = smoothstep(steelR*.62,steelR*1.12,r/max(taper,.35));
    float down = y*(lift > 0. ? -1. : 1.);
    float hang = abs(lift);
    highp float m = u*len;
    float tipward = mix(1.,.40,smoothstep(.86,1.05,u))*grip_;
    float halo = exp(-sq((r-.06)/.085))*grip_*((mode == 2 || mode == 4 || mode == 5) ? 1. : mix(.42,1.,smoothstep(steelR*.45,steelR*1.05,r)));
    vec4 o = vec4(0.);

    if (mode == 0) {
        float reach = (.15+.62*trailing+.12*strong)*tipward;
        float k = q/max(reach,.03);
        vec2 a = reel(plasma,vec2(m*.52-t*.33+.37*side,.765-.33*k),.42,12.).rg;
        vec2 b = reel(plasma,vec2(m*.83-t*.55+.61*side,.755-.30*k),.62,12.).rg;
        float near = smoothstep(1.,.25,k)*off;
        float gas = max(a.g,.8*b.g)*near;
        float wire = smoothstep(.12,.60,max(a.r,b.r))*near;
        o.rgb = vec3(.05,.34,1.)*halo*(.24+.36*strong);
        o = over(o,lay(mix(vec3(.03,.16,.86),vec3(.22,.66,1.),gas),smoothstep(.10,.60,gas)*(.24+.56*strong)));
        o = over(o,lay(mix(vec3(.26,.72,1.),vec3(.94,.99,1.),wire),wire*(.62+.34*strong)));
    } else if (mode == 2) {
        float reach = (.03+.66*trailing+.10*strong)*tipward;
        float k = q/max(reach,.02);
        highp vec2 at = vec2(m*.55-t*.80+.41*side,.775-.36*k);
        vec4 w = reel(water,at,.16+.20*k,10.);
        w.a *= smoothstep(1.05,.70,k)*smoothstep(.02,.35,strong);
        w.r *= smoothstep(1.1,.3,k);
        highp vec3 n = bentNormal((w.gb-.50196)*2.1,vec2(m,-r*.28));
        o = clearOf(w,n,120.);
        vec2 d = dripAt(x*.28,down*.28,.42,7.,.0085,hang*.28);
        float in_ = (1.-smoothstep(-aa*.28-.0006,.0006,d.x))*(1.-strong)*step(0.,down)*smoothstep(.15,.5,hang);
        float rim = smoothstep(-.0050,-.0008,d.x);
        float glint = smoothstep(.45,.15,length(vec2(d.y+.35,(d.x+.0048)*160.)));
        vec3 c = film(mix(vec3(.05,.15,.18),vec3(.30,.44,.48),rim)*(sunCol*.45+skyCol*1.5));
        o = over(o,lay(mix(c,vec3(1.),glint*.9*(1.-.4*night)),in_*(.50+.40*rim+.4*glint)));
        float fog = exp(-q*9.)*texture(silk,vec2(m*.9-t*.3,t*.11+.3*side)).r*strong;
        o = over(lay(film(vec3(.45,.56,.60)*(sunCol*.5+skyCol*1.5)),.26*fog),o);
    } else if (mode == 3) {
        float reach = (.17+.52*trailing+.10*strong)*tipward;
        float k = q/max(reach,.03);
        vec2 a = reel(voids,vec2(m*.45+.37*side-t*.10,.70-.28*k+.02*sin(m*9.+t)),.34+.16*sin(t*.5+side),12.).rg;
        vec2 b = reel(voids,vec2(m*.70+.71*side+t*.13,.72-.26*k),.62,12.).rg;
        float near = smoothstep(1.,.15,k);
        float dark = max(smoothstep(.05,.65,max(a.r,b.r)),exp(-q*22.))*near;
        float rim = max(a.g,b.g)*near;
        o.rgb = vec3(.18,.05,.58)*exp(-sq((r-.10)/.11))*grip_*(.26+.22*strong);
        o.a = .30*halo;
        o = over(o,lay(vec3(.007,.003,.018),max(dark*(.66+.28*strong),.72*strong*(1.-smoothstep(.045,.085,r))*grip_)));
        float off = smoothstep(.045,.12,r);
        o.rgb += (vec3(.34,.11,.92)*rim*(.26+.44*strong)+vec3(.62,.52,1.)*pow(rim,3.)*.5)*mix(.22,1.,off);
        float ring = exp(-sq((r-.078*taper)/(.010+aa)))*grip_;
        o.rgb += vec3(.44,.17,1.)*ring*(.50+.40*strong);
    } else if (mode == 4) {
        float reach = (.03+.58*trailing+.08*strong)*tipward;
        float k = q/max(reach,.02);
        highp vec2 at = vec2(m*.48-t*.42+.41*side,.775-.36*k);
        vec4 w = reel(venom,at,.30+.30*k,10.);
        w.a *= smoothstep(1.05,.70,k)*smoothstep(.02,.35,strong);
        w.r *= smoothstep(1.1,.3,k);
        highp vec3 n = bentNormal((w.gb-.50196)*2.,vec2(m,-r*.28));
        o.rgb = vec3(.008,.160,.095)*halo*(.42+.3*strong);
        float fume = smoothstep(.26,.03,r)*grip_;
        o = over(o,fumesOf(vec2(m*.50-t*.030+.3*side,.60-.42*down-.05*sin(t*.6)),.45+.15*sin(t*.37),.40*fume));
        o = over(o,slimeOf(w,n,vec2(m*12.,r*12.),1.));
        vec2 d = dripAt(x*.28,down*.28,.17,8.5,.0100,hang*.28);
        float in_ = (1.-smoothstep(-aa*.28-.0006,.0006,d.x))*(1.-strong)*step(0.,down)*smoothstep(.15,.5,hang);
        float rim = smoothstep(-.0060,-.0006,d.x);
        float glint = smoothstep(.45,.12,length(vec2(d.y+.35,(d.x+.0055)*140.)));
        vec3 c = film(mix(vec3(.004,.055,.024),vec3(.012,.230,.130),rim)*(sunCol*.55+skyCol*1.6));
        o = over(o,lay(mix(c,vec3(.74,1.,.88),glint*.85),in_*.95));
    } else if (mode == 5) {
        float lamp = mix(1.,.64,night);
        float patch_ = smoothstep(.25,.70,texture(silk,vec2(m*.9+.3*side,.37)).r);
        float reach = (.045+.10*patch_+.05*strong)*tipward;
        float k = q/max(reach,.03);
        highp vec2 at = vec2(m*1.25+.37*side+.06*k,.772-.10*k);
        vec4 f = texture(frost,at);
        vec4 g = texture(frost,at*vec2(1.63,1.)+vec2(.41,0.));
        float grown = (.30+.50*patch_)*+.6*strong;
        float line = max(smoothstep(.08,.60,f.r)*smoothstep(0.,.10,grown-k),.7*smoothstep(.10,.6,g.r)*smoothstep(0.,.10,grown*.8-k));
        float film_ = smoothstep(.05,.6,f.b)*smoothstep(0.,.25,grown-k);
        float flow = reel(plasma,vec2(m*.42+.3*side-t*.05,.74-.42*clamp(down/.75,0.,1.)-.02*sin(t*.7)),.55+.2*sin(t*.31),12.).g;
        float sink = flow*smoothstep(.02,.14,down)*smoothstep(.85,.15,down)*grip_*(.35+.65*hang);
        o = lay(vec3(.55,.77,.90)*lamp,.26*sink*(1.-.3*strong));
        float far = q/max((.10+.62*trailing)*tipward,.03);
        vec2 cold = reel(plasma,vec2(m*.50-t*.45+.37*side,.765-.33*far),.44,12.).rg;
        o = over(o,lay(mix(vec3(.24,.56,.78),vec3(.80,.94,1.),smoothstep(.2,.8,cold.g))*lamp,.62*smoothstep(.08,.7,cold.g+.5*cold.r)*smoothstep(1.,.3,far)*strong));
        float puffA = reel(plasma,vec2(m*.52+t*.045+.11*side,.66-.50*down+.035*sin(t*.55+m*2.)),.50+.18*sin(t*.29),12.).g;
        float puffB = reel(plasma,vec2(m*.83-t*.060+.43,.63-.38*down-.030*sin(t*.71)),.62+.16*sin(t*.41+2.),12.).g;
        float cloud = smoothstep(.06,.52,.62*puffA+.58*puffB)*smoothstep(.50,.06,r)*grip_*mix(.22,1.,off);
        o = over(o,lay(mix(vec3(.40,.66,.82),vec3(.84,.95,1.),smoothstep(.3,.9,puffA))*lamp,.66*cloud));
        o.rgb += vec3(.16,.50,.80)*halo*(.13+.16*strong);
        o = over(o,lay(vec3(.26,.58,.80)*lamp,film_*.24));
        o = over(o,lay(mix(vec3(.54,.85,1.),vec3(.93,.99,1.),f.r)*mix(1.,.80,night),line*(.82+.12*strong)));
    } else if (mode == 6) {
        float wide = (.12+.20*strong+.30*trailing)*tipward+.02;
        highp float beat = t*mix(1.1,5.,strong);
        float b0 = floor(beat), k = smoothstep(.25,.75,float(beat-b0));
        float y0 = .70+clamp(y/wide,-1.,1.)*.155;
        float rowA = mod(b0,4.), rowB = mod(b0+1.,4.);
        vec2 one = texture(bolts,vec2(m*.62+.37*b0,(y0+rowA)*.25)).rg, two = texture(bolts,vec2(m*.62+.37*(b0+1.),(y0+rowB)*.25)).rg;
        float in_ = smoothstep(1.,.75,r/wide);
        float show = mix(smoothstep(.10,.55,sin(m*5.5-t*1.7)*.6+.5*sin(m*2.3+t*.9)+.25),1.,strong);
        float core = mix(one.r,two.r,k)*in_*show, glow_ = mix(one.g,two.g,k)*in_*show;
        o.rgb = vec3(1.,.62,.16)*halo*(.17+.34*strong)+vec3(1.,.60,.14)*glow_*(.55+.35*strong);
        o = over(o,lay(mix(vec3(1.,.82,.36),vec3(1.,.99,.92),smoothstep(.15,.6,core)),smoothstep(.08,.38,core)));
        o.rgb *= mix(mix(1.,.62,strong),1.,smoothstep(.030,.085,r));
    } else if (mode == 7) {
        float lamp = mix(1.,.66,night);
        float reach = (.10+.60*trailing+.10*strong)*tipward;
        o.rgb = vec3(.86,.10,.32)*halo*(.15+.24*strong);
        o.a = .10*halo;
        float ribbon = exp(-sq((y-side*trailing*.20-.055*sin(m*8.-t*2.3))/(.020+.03*strong)))*grip_;
        float ribbon2 = exp(-sq((y+.060*sin(m*6.1-t*1.7+1.9))/.016))*grip_;
        float veil_ = smoothstep(1.,0.,q/max(reach,.03))*texture(silk,vec2(m*.5-t*.2,.3*side+t*.07)).g;
        o = over(o,lay(vec3(.62,.05,.20),.55*veil_*strong));
        o = over(o,lay(vec3(1.,.44,.60),.42*max(ribbon*strong,0.)));
        o.rgb += vec3(.95,.20,.42)*ribbon2*.16*(1.-strong);
        highp vec2 at = vec2(m*.80+.13-t*mix(.015,.55,strong),.60+y*.17/mix(1.,1.7,strong));
        vec2 p = reel(petals,at,.10+.12*sin(t*.6)*0.+.15*strong,8.).rg;
        float keep = smoothstep(mix(.19,.62,trailing),mix(.13,.40,trailing),r)*grip_;
        float tone_ = p.r/max(p.g,.05);
        vec3 c = mix(mix(vec3(.24,.010,.085),vec3(.84,.20,.42),smoothstep(.16,.58,tone_)),vec3(1.,.72,.80),smoothstep(.56,.98,tone_));
        o = over(o,lay(c*lamp,.97*smoothstep(.35,.65,p.g)*keep));
    } else if (mode == 8) {
        float reach = (.10+.20*trailing+.05*strong)*tipward;
        float k = q/max(reach,.03);
        vec2 s = texture(streaks,vec2(m*.30-t*.24+.37*side,.77-.20*k)).rg;
        float body_ = sq(smoothstep(1.,.0,k))*grip_;
        float deep = body_*smoothstep(.30,.80,s.g+.25*strong);
        o = lay(mix(vec3(.045,.000,.004),vec3(.50,.006,.016),s.g),deep*(.46+.40*strong));
        o.rgb += vec3(.95,.020,.030)*halo*(.20+.30*strong);
        float line = smoothstep(.18,.62,s.r)*body_*mix(.30,1.,smoothstep(.040,.10,r));
        o = over(o,lay(mix(vec3(.96,.05,.05),vec3(1.,.70,.62),line*strong),line*(.34+.30*strong)));
    } else {
        float reach = (.05+.62*trailing+.08*strong)*tipward;
        float k = q/max(reach,.02);
        float hair = texture(streaks,vec2(m*.20-t*.05,.5+.30*k*side)).g;
        vec2 s = reel(inks,vec2(m*.40-t*.25+.37*side,.77-.30*k),.12+.50*k,12.).rg;
        vec3 light = sunCol*.5+skyCol*1.4;
        float body_ = smoothstep(.06,.5,s.r)*smoothstep(.0,.30,1.05-k-.55*hair);
        float soft = clamp(.75*fwidth(float(r))*210.,.10,1.6);
        highp vec2 swept = vec2(m*150.-t*36.,r*210.*side);
        o = lay(film(vec3(.045,.046,.055)*light),.34*s.g*smoothstep(1.,.2,k)*strong);
        o = over(o,sandLay(sandOf(swept,(1.18*body_+.30*s.g*smoothstep(1.,.3,k))*smoothstep(.02,.3,strong),soft),light));
        float thread = texture(silk,vec2(m*2.3+.3,.2+t*.013)).r;
        float pour = smoothstep(.50,.74,thread)*smoothstep(.0,.02,down)*smoothstep(.34+.30*hang,.04,down)*(1.-strong)*grip_;
        o = over(o,sandLay(sandOf(vec2(m*190.+2.*sin(down*9.),down*120./(1.+1.6*down)-t*62.),.72*pour,soft),light*1.3));
        float smear = reel(plasma,vec2(m*.5-t*.06+.3*side,.76-.40*clamp(q/.20,0.,1.)),.6,12.).g*smoothstep(.20,.02,q)*grip_;
        o = over(o,sandLay(sandOf(vec2(m*170.-t*9.,y*190.-t*14.),.46*smear*(1.-strong),soft),light*1.3));
    }

    return o*smoothstep(.02,.18,max(power,.26))*ends;
}

void main() {
    float phase = phaseGain.x;
    float u = uv.x, v = uv.y, power = dataFX.r, hit = dataFX.g;
    float kind = dataFX.b, seed = dataFX.a;
    vec3 white = vec3(.97,.985,1.);
    vec3 tint = baseTint;
    float alpha, light;
    if (kind < .2) {
        finalColor = stroke(int(kind*63.75+.5),uv.x,v,uv.z,power,hit,phase,baseTint,styleFX.z*2.);
        return;
    } else if (kind > .70 && kind < .74) {
        finalColor = splash(int(styleFX.y*63.75+.5),uv.xy*2.-1.,uv.z,seed);
        return;
    } else if (kind < .74) {
        vec2 flow = vec2(u*1.41-phase,v*1.03+phase)+seed;
        float gas = .58*texture(texture0,flow).r + .42*texture(texture0,vec2(u*3.95+phase,v*2.82-phase)+seed).r;
        vec2 xy = vec2(u,v)*2.-1.;
        float r = dot(xy,xy);
        if (kind < .5) {
            float vapor = (1.-smoothstep(.01,.93,r)) * smoothstep(.22,.77,gas);
            alpha = power*vapor*.62;
            light = power*vapor*.13;
        } else {
            float fleck = 1.-smoothstep(.0,.90,r);
            tint = mix(tint,white,.12);
            alpha = power*fleck*.85;
            light = power*fleck*.60;
        }
    } else {
        if (kind < .92) {
            float round_ = length(vec2(u,v)*2.-1.);
            float cover = .55*exp(-round_*round_*6.)*(1.-smoothstep(.8,1.,round_))*smoothstep(.02,.3,power);
            finalColor = vec4(baseTint*cover*1.3,cover*.6);
            return;
        }
        steelR = kind > .99 ? .130 : .088;
        finalColor = sheath(int(styleFX.y*63.75+.5),uv.x,v*2.-1.,power,hit,baseTint,styleFX.z*2.,styleFX.w*2.-1.,seed*2.-1.);
        return;
    }
    float coverage = min(.97,alpha);
    finalColor = vec4(tint*(coverage+light*phaseGain.y),coverage);
}
