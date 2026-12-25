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
    \\    float n = texture(texture0, vec2(x * 0.45 + seed * 0.37, uv.y * 0.62 - clock)).r - 0.5;
    \\    float cool = smoothstep(0.3, 0.6, col.b);
    \\    float left = 1.0 - v;
    \\    float ph = abs(fract(v * 5.2 + 0.42) - 0.5) * 2.0;
    \\    float swell = 1.0 - ph * ph;
    \\    float wide = (0.22 + 0.13 * smoothstep(0.0, 0.2, v)) * pow(left, mix(0.5, 0.8, cool)) * (1.0 + 0.16 * swell * left) + 0.004;
    \\    float d = max(abs(u + n * 0.75 * v) / wide + n * 0.9 * v, 0.0);
    \\    float dd = min(d * d, 30.0);
    \\    float fade = 1.0 - smoothstep(mix(0.5, 0.22, cool), mix(1.0, 0.9, cool), v + n * mix(0.6, 0.35, cool));
    \\    float veil = exp(-dd * 0.4) * fade;
    \\    float body = exp(-dd * 1.35) * fade * (mix(1.2, 0.95, cool) + 0.9 * n * smoothstep(0.0, 0.4, v) + 0.2 * swell * left);
    \\    float core = exp(-dd * 4.5) * (1.0 - smoothstep(0.06, mix(0.3, 0.62, cool), v));
    \\    float bead = mix(exp(-ph * ph * 3.2), 0.45 + 0.4 * swell, cool) * exp(-dd * 5.0) * left * smoothstep(0.04, 0.14, v) * fade;
    \\    vec3 tip = mix(vec3(0.85, 0.16, 0.03), vec3(0.42, 0.16, 0.95), col.b);
    \\    vec3 c = mix(col.rgb, tip, smoothstep(0.2, 0.85, v)) * veil * mix(0.78, 0.4, cool) + mix(col.rgb, tip, smoothstep(0.5, 1.0, v)) * body * 0.95;
    \\    c += mix(col.rgb, vec3(1.0), 0.85) * (core * 1.1 + bead * mix(0.55, 0.34, cool));
    \\    float a = clamp(veil * 0.25 + body * 0.5 + core, 0.0, 1.0) * (1.0 - smoothstep(0.8, 1.0, abs(u)));
    \\    c *= (1.0 - smoothstep(0.8, 1.0, abs(u)));
    \\    finalColor = vec4(min(c, 1.0) * col.a, a * col.a);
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
    const flow = @mod(clock * 3.1, 1);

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

pub const Jet = struct { from: Vec3, to: Vec3, half: f32, color: [3]f32, level: f32, seed: f32 };

pub fn jet(eye: Vec3, noise: rl.Texture2D, j: Jet) void {
    const along = j.to.sub(j.from);
    const side = along.cross(eye.sub(j.from.lerp(j.to, 0.35))).normalize().scale(j.half);
    const p = [4]Vec3{ j.from.sub(side), j.from.add(side), j.to.add(side), j.to.sub(side) };
    const base = j.seed * 2;
    const uv = [4][2]f32{ .{ base, 0 }, .{ base + 1, 0 }, .{ base + 1, 1 }, .{ base, 1 } };

    _ = rlgl.rlCheckRenderBatchLimit(4);
    rlgl.rlSetTexture(noise.id);
    rlgl.rlBegin(rlgl.RL_QUADS);
    rlgl.rlColor4ub(byte(j.color[0]), byte(j.color[1]), byte(j.color[2]), byte(j.level * 255));

    for (p, uv) |q, t| {
        rlgl.rlTexCoord2f(t[0], t[1]);
        rlgl.rlVertex3f(q.x, q.y, q.z);
    }

    rlgl.rlEnd();
}

fn byte(c: f32) u8 {
    return @intFromFloat(@min(@max(c, 0), 255));
}
