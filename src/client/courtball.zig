const rl = @import("raylib");
const rlgl = @import("rlgl");
const gfx = @import("gfx.zig");
const tennis = @import("tennis.zig");
const Vec3 = @import("shared").math.Vec3;

pub const radius = 0.13;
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
    \\uniform vec4 scene[10];
    \\out vec4 finalColor;
    \\void main() {
    \\    float r2 = dot(disk,disk);
    \\    float edge = max(0.001, fwidth(r2));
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
    \\    steel += vec3(0.38,0.69,0.96)*fresnel*(0.67+scene[4].w);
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

pub fn draw(r: *gfx.Renderer, at: Vec3, eye: Vec3, forward: Vec3, up: Vec3) void {
    if (!gfx.sphereVisible(at, radius)) return;
    if (material == null) {
        material = gfx.shader(vert, frag);
        scene = rl.GetShaderLocation(material.?, "scene[0]");
    }
    const c = tennis.state.court;
    const local = c.local(at);
    const probe = @import("lightbake.zig").probeFor(c.at);
    const v = eye.sub(at).normalize();
    const right = forward.cross(up).normalize();
    const sun = r.sun_dir;
    const sky = r.sky_fill;
    const ground = r.ground_fill;
    const air = r.environment;
    const pulse = if (tennis.state.hits == 0) 0 else @max(0, 1 - tennis.state.hit_age * 4);
    const data = [_][4]f32{
        .{ at.x, at.y, at.z, radius },
        .{ v.x, v.y, v.z, if (probe != 0) 0 else r.envYaw() },
        .{ right.x, right.y, right.z, if (probe != 0) 0.78 else 0.36 },
        .{ sun.x, sun.y, sun.z, (1 - 0.63 * air.night) * (1 - 0.6 * air.rain) },
        .{ sky[0], sky[1], sky[2], pulse },
        .{ ground[0], ground[1], ground[2], @max(radius, at.y - c.at.y) },
        .{ local[0], local[1], c.across.x, c.across.z },
        .{ c.along.x, c.along.z, tennis.half_width, tennis.half_length },
        .{ air.top[0], air.top[1], air.top[2], if (air.id == .midday) 0 else 0.90 },
        .{ air.rim[0], air.rim[1], air.rim[2], tennis.short_line * (tennis.half_length - tennis.line_half) },
    };
    const rx = right.scale(radius * 1.04);
    const uy = up.scale(radius * 1.04);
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
