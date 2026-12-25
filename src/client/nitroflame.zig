const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const gfx = @import("gfx.zig");

const Vec3 = shared.math.Vec3;

const flame_vs =
    \\#version 330
    \\in vec3 vertexPosition;
    \\in vec2 vertexTexCoord;
    \\in vec4 vertexColor;
    \\uniform mat4 mvp;
    \\out highp vec2 uv;
    \\out vec4 col;
    \\void main() {
    \\    uv = vertexTexCoord;
    \\    col = vertexColor;
    \\    gl_Position = mvp * vec4(vertexPosition, 1.0);
    \\}
;

const flame_fs =
    \\#version 330
    \\in highp vec2 uv;
    \\in vec4 col;
    \\out vec4 finalColor;
    \\uniform sampler2D texture0;
    \\uniform highp float clock;
    \\void main() {
    \\    float v = uv.y;
    \\    highp float seed = floor(uv.x * 0.5);
    \\    float x = uv.x - seed * 2.0;
    \\    float u = x * 2.0 - 1.0;
    \\    float n = texture(texture0, vec2(x * 0.3 + seed * 0.37, uv.y * 0.9 - clock)).r - 0.5;
    \\    float d = u + n * 0.3 * smoothstep(0.02, 0.3, v);
    \\    float dd = d * d;
    \\    float thick = mix(0.27, 0.12, smoothstep(0.0, 0.26, v)) + 0.1 * exp(-v * 24.0);
    \\    float w = thick * thick;
    \\    float core = exp(-min(dd * 1.5 / w, 20.0)) * (1.0 - smoothstep(0.08, 0.4, v + n * 0.4));
    \\    float body = exp(-min(dd * 0.4 / w, 20.0)) * (1.0 - smoothstep(0.35, 1.0, v + n * 0.3));
    \\    float veil = exp(-u * u * 4.0) * (1.0 - v) * (0.8 + 0.6 * n);
    \\    float side = (1.0 - smoothstep(0.7, 1.0, abs(u))) * smoothstep(0.0, 0.022, v);
    \\    vec3 c = col.rgb * veil * 0.5 + mix(col.rgb, vec3(1.0), 0.22) * body * (0.9 - 0.3 * v) + vec3(1.0, 0.97, 0.98) * core * 1.15;
    \\    float a = clamp(veil * 0.22 + body * 0.5 + core, 0.0, 1.0);
    \\    finalColor = vec4(min(c, 1.0), a) * (side * col.a);
    \\}
;

var program: ?struct { shader: rl.Shader, clock: c_int } = null;

pub fn warm() void {
    if (program != null) return;

    const shader = gfx.mediumShader(flame_vs, flame_fs);

    program = .{ .shader = shader, .clock = rl.GetShaderLocation(shader, "clock") };
}

pub fn begin(clock: f32, noise: rl.Texture2D) void {
    warm();

    const p = program.?;
    const flow = @mod(clock * 2.6, 1);

    rlgl.rlDrawRenderBatchActive();
    rl.BeginShaderMode(p.shader);
    rl.SetShaderValue(p.shader, p.clock, &flow, rl.SHADER_UNIFORM_FLOAT);
    rlgl.rlSetBlendMode(rl.BLEND_ALPHA_PREMULTIPLY);
    rlgl.rlSetTexture(noise.id);
}

pub fn end() void {
    rlgl.rlDrawRenderBatchActive();
    rlgl.rlSetTexture(0);
    rl.EndShaderMode();
    rlgl.rlSetBlendMode(rl.BLEND_ADDITIVE);
}

pub const beam_steps = 5;
pub const Beam = struct { path: [beam_steps]Vec3, half: f32, color: [2][3]f32, level: f32, seed: f32 };

pub fn beam(eye: Vec3, noise: rl.Texture2D, b: Beam) void {
    const base = b.seed * 2;
    var sides: [beam_steps]Vec3 = undefined;

    for (&sides, 0..) |*side, i| {
        const along = b.path[@min(i + 1, beam_steps - 1)].sub(b.path[@max(i, 1) - 1]);

        side.* = along.cross(eye.sub(b.path[i])).normalize().scale(b.half);
    }

    _ = rlgl.rlCheckRenderBatchLimit(4 * beam_steps);
    rlgl.rlSetTexture(noise.id);
    rlgl.rlBegin(rlgl.RL_QUADS);

    for (0..beam_steps - 1) |i| {
        for ([4][2]usize{ .{ i, 0 }, .{ i, 1 }, .{ i + 1, 1 }, .{ i + 1, 0 } }) |c| {
            const v = run(c[0]);
            const at = if (c[1] == 0) b.path[c[0]].sub(sides[c[0]]) else b.path[c[0]].add(sides[c[0]]);
            const near = b.color[0];
            const far = b.color[1];

            rlgl.rlColor4ub(byte(near[0] + (far[0] - near[0]) * v), byte(near[1] + (far[1] - near[1]) * v), byte(near[2] + (far[2] - near[2]) * v), byte(b.level * 255));
            rlgl.rlTexCoord2f(base + @as(f32, @floatFromInt(c[1])), v);
            rlgl.rlVertex3f(at.x, at.y, at.z);
        }
    }

    rlgl.rlEnd();
}

pub fn run(i: usize) f32 {
    return ([beam_steps]f32{ 0, 0.1, 0.3, 0.6, 1 })[i];
}

fn byte(c: f32) u8 {
    return @intFromFloat(@min(@max(c, 0), 255));
}
