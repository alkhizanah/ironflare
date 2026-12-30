in highp vec3 wrapPoint;
uniform highp vec4 wrapFit;
float bandFill(float x, float w, float aa) {
    return 1.0 - smoothstep(w-aa,w+aa,abs(x));
}
vec3 wrapColor(vec3 base, vec3 mk, vec4 ink, vec2 chart) {
    if (wrapFit.w < 1.0) return base;
    vec3 p = wrapPoint * wrapFit.xyz;
    float mask = paintMask(mod(wrapFit.w,16.0),base,mk,ink,chart,p);
    float x = abs(p.x);
    float aa = clamp(0.62 * (fwidth(p.x)+fwidth(p.y)+fwidth(p.z)),0.002,0.043);
    vec3 dark = vec3(0.033,0.051,0.093);
    vec3 ice = vec3(0.08,0.88,1.0);
    vec3 paint;
    if (wrapFit.w < 32.0) {
        float stripe = x - 0.122;
        paint = mix(vec3(0.78,0.91,0.97),dark,bandFill(stripe,0.098,aa));
        paint = mix(paint,ice,bandFill(stripe-0.122,0.012,aa));
        float sill = p.y - 0.29 + 0.12*p.z;
        paint = mix(paint,dark,smoothstep(0.7,0.9,x)*smoothstep(0.0,aa,-sill));
        paint = mix(paint,ice,bandFill(sill,0.016,aa)*smoothstep(0.7,0.9,x));
    } else if (wrapFit.w < 48.0) {
        float line = p.z + 0.65*x - 0.76*p.y + 0.21;
        paint = mix(dark,vec3(0.96,0.19,0.042),smoothstep(-aa,aa,line));
        float trim = max(bandFill(line+0.052,0.014,aa),bandFill(line-0.21,0.013,aa));
        paint = mix(paint, dark, bandFill(line-0.115,0.048,aa));
        paint = mix(paint,vec3(1.0,0.68,0.18),trim);
    } else {
        float sweep = x + 0.55*p.y + 0.29*p.z;
        float dart = sweep - 0.99 - 0.12*sin(5.2*p.z + 3.0*p.y);
        paint = mix(vec3(0.21,0.044,0.40),vec3(0.62,0.09,0.92),smoothstep(-0.46,0.08,dart));
        paint = mix(paint,dark,bandFill(dart,0.149,aa));
        paint = mix(paint,ice,max(bandFill(dart-0.111,0.026,aa),bandFill(dart+0.21,0.014,aa)));
        paint = mix(paint,vec3(0.94,0.98,1.0),bandFill(dart+0.035,0.053,aa));
    }
    return mix(base,paint*(0.82+0.18*max(base.r,max(base.g,base.b))),mask);
}
