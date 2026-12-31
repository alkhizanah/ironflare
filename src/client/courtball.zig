const rl = @import("raylib");
const rlgl = @import("rlgl");
const gfx = @import("gfx.zig");
const style = @import("courtstyle.zig");
const tennis = @import("tennis.zig");
const Vec3 = @import("shared").math.Vec3;

pub const radius = 0.091;
const vert =
    \\#version 330
    \\in vec3 vertexPosition;
    \\in vec2 vertexTexCoord;
    \\uniform mat4 mvp;
    \\out vec2 disk;
    \\void main() {
    \\    disk = (2.0 * vertexTexCoord - 1.0) * 1.04;
    \\    gl_Position = mvp * vec4(vertexPosition, 1.0);
    \\}
;
const frag =
    \\#version 330
    \\in vec2 disk;
    \\uniform mat4 mvp;
    \\uniform sampler2D texture0;
    \\uniform vec4 scene[14];
    \\out vec4 finalColor;
    \\float star(vec2 delta, float pixel) {
    \\    vec2 a = abs(delta);
    \\    float ray = min(a.x,a.y) / (0.005 + pixel*0.38);
    \\    float len = max(a.x,a.y);
    \\    float spot = dot(delta,delta);
    \\    return 1.50*exp2(-spot/(0.00053+pixel*pixel)) + 0.65*exp2(-ray*ray-32.0*len) + 0.23*exp2(-140.0*spot);
    \\}
    \\void main() {
    \\    float r2 = dot(disk,disk);
    \\    float edge = max(0.001, fwidth(r2));
    \\    float pixel = fwidth(disk.x);
    \\    if (r2 > 1.0) discard;
    \\    float z = sqrt(max(0.0, 1.0-r2));
    \\    vec3 V = scene[1].xyz;
    \\    vec3 U = normalize(cross(V,scene[2].xyz));
    \\    vec3 N = cross(U,V)*disk.x + U*disk.y + V*z;
    \\    vec3 D = reflect(-V,N);
    \\    vec4 hit = mvp * vec4(scene[0].xyz + N*scene[0].w,1.0);
    \\    gl_FragDepth = 0.5 + 0.5*hit.z/hit.w;
    \\    float bearing = atan(D.z, dot(D.xz,D.xz) < 0.000001 ? 1.0 : D.x);
    \\    vec2 uv = vec2(fract((bearing-scene[1].w)*0.159155 + 0.5),acos(clamp(D.y,-1.0,1.0))*0.31831);
    \\    vec3 env = textureLod(texture0,uv,0.65).rgb;
    \\    vec3 sky = mix(scene[4].rgb*1.27,scene[4].rgb*vec3(0.51,0.65,0.84),smoothstep(0.04,1.0,D.y));
    \\    vec3 floorLight = scene[5].rgb*(0.15+0.62*smoothstep(0.0,0.85,-D.y));
    \\    vec3 ambient = mix(floorLight,sky,smoothstep(-0.015,0.024,D.y));
    \\    vec3 steel = mix(ambient,env,scene[2].w);
    \\    vec3 tint = mix(scene[9].rgb,scene[8].rgb,smoothstep(0.08,0.94,D.y));
    \\    float lum = dot(steel,vec3(0.2126,0.7152,0.0722));
    \\    vec3 tinted = mix(steel,vec3(lum),0.75) * (0.50 + 0.97*tint);
    \\    steel = mix(steel,tinted,scene[8].w);
    \\    vec2 pt = scene[6].xy + scene[5].w * vec2(dot(D.xz,scene[6].zw),dot(D.xz,scene[7].xy))/max(-D.y,0.01);
    \\    vec2 bounds = scene[7].zw-abs(pt);
    \\    float service = abs(pt.y) - scene[9].w;
    \\    float line = min(min(abs(bounds.x),abs(bounds.y)),min(abs(service),max(-service,abs(pt.x))));
    \\    float court = smoothstep(0.0,0.15,min(bounds.x,bounds.y)+0.1)*step(D.y,-0.01);
    \\    steel = mix(steel,steel*vec3(0.63,0.73,0.81)+vec3(0.24,0.29,0.34)*(1.0-smoothstep(0.02,0.08,line)),court);
    \\    steel = max(vec3(0.025), (steel-0.43)*1.26+0.44);
    \\    float fresnel = pow(1.0-z,3.0);
    \\    float sun = max(0.0,dot(D,scene[3].xyz));
    \\    float glint = 2.7*pow(sun,480.0) + 0.45*pow(sun,39.0);
    \\    steel += vec3(1.0,0.97,0.88)*glint*scene[3].w;
    \\    float pulse = scene[4].w;
    \\    float power = scene[10].w;
    \\    float ready = scene[11].w;
    \\    vec3 hue = scene[13].rgb;
    \\    if (scene[12].w>0.0) {
    \\        // A reflective shell over an emitting core. Leave the dark reflection
    \\        // band intact, with a broad rise in transmission at grazing angles.
    \\        float rim = (1.0-z)*(1.0-z);
    \\        vec3 metal = min(steel,vec3(1.3));
    \\        vec3 body = metal*(0.33+0.38*hue) + hue*scene[12].w*(0.36+0.18*z+0.31*rim);
    \\        body += (0.11*pulse+0.05*ready)*hue + 0.14*rim;
    \\        body += vec3(0.98,0.99,1.0)*0.60*star(disk-scene[11].xy,pixel)*scene[11].z;
    \\        // The shell writes depth and hides the rear halo even on fractional
    \\        // pixels. Carry its edge radiance into that pixel instead of
    \\        // blending with the unilluminated background beneath the halo.
    \\        float cover = smoothstep(-0.44*edge,0.58*edge,1.0-r2);
    \\        finalColor=vec4(mix(hue*0.75,body,cover),0.64+0.36*cover);
    \\        return;
    \\    }
    \\    vec3 radiance = mix(hue, vec3(0.91,0.97,1.0), 0.21 + 0.19*ready);
    \\    float shine = power*(0.67 + 0.15*z + 0.16*fresnel + 0.13*ready);
    \\    vec3 light = radiance*shine;
    \\    steel = light + steel*(vec3(1.0) - 0.68*light);
    \\    vec3 hot = mix(vec3(0.86,0.96,1.0),vec3(1.0,0.81,0.48),scene[13].w);
    \\    steel += hot * (pulse * (0.23 + 0.22*z) + 0.06*ready);
    \\    vec2 facets = disk + vec2(0.10,-0.18)*z;
    \\    vec2 cell = facets*10.0 + scene[10].xy;
    \\    vec2 id = floor(cell);
    \\    vec3 hash = fract(id.xyx*vec3(0.1031,0.1030,0.0973));
    \\    hash += dot(hash,hash.yzx+33.33);
    \\    vec3 jitter = fract((hash.xxy+hash.yzz)*hash.zyx);
    \\    vec2 fleck = fract(cell)-0.20-jitter.xy*0.60;
    \\    float glitter = max(0.0,1.0-abs(fract(jitter.z+scene[10].z)-0.5)*9.6);
    \\    float dust = glitter*glitter*exp2(-dot(fleck,fleck)*160.0)*(1.0-smoothstep(0.008,0.044,pixel));
    \\    float sparkle = star(disk-scene[11].xy,pixel)*scene[11].z + star(disk-scene[12].xy,pixel)*scene[12].z;
    \\    steel += vec3(0.86,1.00,1.13)*power*(sparkle+0.82*dust);
    \\    finalColor = vec4(steel,smoothstep(0.0,edge*0.72,1.0-r2));
    \\}
;

var material: ?rl.Shader = null;
var scene: c_int = -1;

pub fn deinit() void {
    if (material) |shader| rl.UnloadShader(shader);
    material = null;
    scene = -1;
}

fn vertex(at: Vec3, u: f32, v: f32) void {
    rlgl.rlTexCoord2f(u, v);
    rlgl.rlVertex3f(at.x, at.y, at.z);
}

// Only separate the rendered shell from the strings during the hold. The
// projectile, hit tests, scoring and network snapshots keep the real centre.
pub fn visual(at: Vec3) Vec3 {
    const st = &tennis.state;
    if (style.legacy or st.phase != .rally) return at;
    if (st.hit_age < st.held_for + 0.075) return @import("stringfx.zig").contactCentre(st.hit_by, at, radius);
    // The flight ends at the floor plane, but the sphere rests on its surface.
    if (st.due() < 0.10) {
        const f = @import("shared").math.clamp01(1 - st.due() / 0.10);
        const h = tennis.floorY(st.landing);
        return at.add(.{ .y = (h + radius - st.landing.y) * f * f * (3 - 2 * f) });
    }
    return at;
}
pub fn draw(r: *gfx.Renderer, at: Vec3, eye: Vec3, forward: Vec3, up: Vec3) void {
    const st = &tennis.state;
    const rim = if (style.legacy and st.phase == .serve) [3]f32{ 70, 196, 255 } else st.prism.tint;
    drawBody(r, visual(at), eye, forward, up, 1, 1, rim);
}

pub fn init() void {
    if (material == null) {
        material = gfx.shader(vert, frag);
        scene = rl.GetShaderLocation(material.?, "scene[0]");
    }
}
pub fn drawBody(r: *gfx.Renderer, at: Vec3, eye: Vec3, forward: Vec3, up: Vec3, w: f32, h: f32, rim: [3]f32) void {
    if (!gfx.sphereVisible(at, radius)) return;
    init();
    const c = tennis.state.court;
    const local = c.local(at);
    const probe = @import("lightbake.zig").probeFor(c.at);
    const v = eye.sub(at).normalize();
    const right = forward.cross(up).normalize();
    const sun = r.sun_dir;
    const sky = r.sky_fill;
    const ground = r.ground_fill;
    const air = r.environment;
    const time = r.sea_time;
    const phase = @mod(time, 512);
    const st = &tennis.state;
    const hit = if (st.phase == .rally) @max(0, 1 - st.hit_age / 0.155) else 0;
    const pulse = hit * hit * @as(f32, if (st.prism.perfect) 1.22 else 0.65);

    const a = @sin(time * 2.6);
    const b = @cos(time * 3.1);
    const data = [_][4]f32{
        .{ at.x, at.y, at.z, radius * @min(w, h) },
        .{ v.x, v.y, v.z, if (probe != 0) 0 else r.envYaw() },
        .{ right.x, right.y, right.z, if (probe != 0) 0.78 else 0.36 },
        .{ sun.x, sun.y, sun.z, (1 - 0.63 * air.night) * (1 - 0.6 * air.rain) },
        .{ sky[0], sky[1], sky[2], pulse },
        .{ ground[0], ground[1], ground[2], @max(radius, at.y - c.at.y) },
        .{ local[0], local[1], c.across.x, c.across.z },
        .{ c.along.x, c.along.z, tennis.half_width, tennis.half_length },
        .{ air.top[0], air.top[1], air.top[2], if (air.id == .midday) 0 else 0.90 },
        .{ air.rim[0], air.rim[1], air.rim[2], tennis.short_line * (tennis.half_length - tennis.line_half) },
        .{ 0.61 * a, 0.42 * b, phase * 0.50, 1 + 0.085 * @sin(time * 5.6) },
        .{ -0.48 + 0.24 * a, 0.44 + 0.20 * b, 0.64 + 0.35 * @cos(time * 6.1), tennis.returnLight() },
        .{ 0.55 + 0.18 * b, -0.24 - 0.29 * a, 0.52 + 0.44 * @sin(time * 7.7), if (style.legacy) 0 else 1 - 0.14 * air.night - 0.06 * air.rain },
        .{ rim[0] / 255, rim[1] / 255, rim[2] / 255, if (st.prism.perfect) 1 else 0 },
    };
    const rx = right.scale(radius * 1.04 * w);
    const uy = up.scale(radius * 1.04 * h);
    r.blend(true);
    rl.BeginShaderMode(material.?);
    rl.SetShaderValueV(material.?, scene, &data, rl.SHADER_UNIFORM_VEC4, data.len);
    rlgl.rlSetTexture(if (probe != 0) probe else r.env.id);
    rlgl.rlBegin(rlgl.RL_QUADS);
    rlgl.rlColor4ub(255, 255, 255, 255);
    vertex(at.sub(rx).sub(uy), 0, 0);
    vertex(at.add(rx).sub(uy), 1, 0);
    vertex(at.add(rx).add(uy), 1, 1);
    vertex(at.sub(rx).add(uy), 0, 1);
    rlgl.rlEnd();
    rlgl.rlSetTexture(0);
    rl.EndShaderMode();
    r.blend(false);
}
