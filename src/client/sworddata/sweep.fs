// Full Fight Kit sword.fs, shared between GLSL 330 and GLES 300.
// The renderer supplies the version, per-vertex palette and packed clock/gain.
out vec4 finalColor;
in vec2 uv;
in vec4 dataFX;
uniform sampler2D texture0;
in vec3 baseTint;
uniform vec4 phaseGain;

void main(){
    float phase=phaseGain.x, gain=phaseGain.y;
    float u=uv.x, v=uv.y;
    float p=dataFX.r, hit=dataFX.g;
    float noiseValue=texture(texture0,vec2(u*1.65-phase,v*1.24+phase)).r;
    float ends=smoothstep(0.0,.12,u)*(1.0-smoothstep(.94,1.0,u));
    vec3 rose=vec3(.757,.357,.408);
    vec3 tint=mix(baseTint,rose,hit);
    float alpha;
    if(dataFX.b<.5){
        float fade=(1.0-v)*(1.0-.24*v);
        float smoke=ends*(.19+.46*u)*(.53+.78*noiseValue);
        float rim=1.0-smoothstep(.0,.025,abs(u-.964+.013*(noiseValue-.5)));
        // Break up the smoke on wide sweeps, keeping the kit rim continuous.
        // Reuse the same mask. No second sampler or framebuffer pass.
        float curl=texture(texture0,vec2(u*4.2+phase,v*2.7-phase+.31*noiseValue)).r;
        smoke*=mix(.45,1.52,smoothstep(.20,.79,.56*noiseValue+.44*curl));
        alpha=fade*(smoke+.39*rim)*p;
        tint+=rim*vec3(.12,.09,.08);
    }else{
        float r=abs(v*2.0-1.0);
        float core=1.0-smoothstep(.035,.19,r);
        float shell=1.0-smoothstep(.05,1.0,r+.19*(noiseValue-.5));
        tint=mix(mix(baseTint,rose,.50*hit),vec3(.94,.97,1.0),core);
        alpha=ends*p*(.41*shell+.50*core);
    }
    // Premultiply the kit output here so a small local emission can be
    // added in the same pass. Preserve coverage on the crimson follow-through.
    float coverage=clamp(alpha*gain*dataFX.a,0.0,.94);
    float emission=mix(.49,.23,hit);
    finalColor=vec4(tint*coverage*(1.0+emission),coverage);
}
