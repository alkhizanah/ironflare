const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const glproc = @import("glproc.zig");

const weak_at: f32 = 1.5;
const side = 512;
const rounds = 40;

pub var weak = false;
pub var cost: f32 = 0;
var known = false;

const probe_vs =
    \\#version 330
    \\in vec3 vertexPosition;
    \\in vec2 vertexTexCoord;
    \\out vec2 uv;
    \\uniform mat4 mvp;
    \\void main() {
    \\    uv = vertexTexCoord;
    \\    gl_Position = mvp * vec4(vertexPosition, 1.0);
    \\}
;

const probe_fs =
    \\#version 330
    \\in vec2 uv;
    \\uniform sampler2D texture0;
    \\out vec4 finalColor;
    \\void main() {
    \\    vec4 s = vec4(0.0);
    \\    vec2 p = uv;
    \\    for (int i = 0; i < 32; i++) {
    \\        s += texture(texture0, p);
    \\        p = fract(p * 1.37 + s.xy * 0.013 + vec2(0.31, 0.17));
    \\        s.w += inversesqrt(1.0 + dot(p, p)) * sin(p.x * 7.0);
    \\    }
    \\    finalColor = s * 0.03;
    \\}
;

pub fn probe() void {
    weak = weakHardware();
}

// Selecting the initial map detail must not change the renderer flags of
// maps which don't normally run the compatibility probe.
pub fn weakHardware() bool {
    measure();
    return cost > weak_at;
}

fn measure() void {
    if (known) return;

    known = true;

    const sh = rl.LoadShaderFromMemory(probe_vs, probe_fs);
    const from = rl.LoadRenderTexture(side, side);
    const into = rl.LoadRenderTexture(side, side);

    defer rl.UnloadShader(sh);
    defer rl.UnloadRenderTexture(from);
    defer rl.UnloadRenderTexture(into);

    if (from.id == 0 or into.id == 0) return;

    var query: c_uint = 0;
    var best: f32 = 1e9;

    glproc.genQueries(1, @ptrCast(&query));
    defer glproc.deleteQueries(1, @ptrCast(&query));

    for (0..rounds) |_| {
        var ns: c_uint = 0;

        rlgl.rlDrawRenderBatchActive();
        glproc.beginQuery(0x88BF, query);
        rl.BeginTextureMode(into);
        rl.BeginShaderMode(sh);
        rl.DrawTexture(from.texture, 0, 0, rl.WHITE);
        rl.EndShaderMode();
        rl.EndTextureMode();
        glproc.endQuery(0x88BF);
        glproc.getQueryObjectuiv(query, 0x8866, &ns);
        best = @min(best, @as(f32, @floatFromInt(ns)) / 1e6);

        if (best < weak_at) break;
    }

    cost = if (std.c.getenv("DF_STRONG") != null) 0 else best;
    std.debug.print("card test {d:.2} ms\n", .{best});
}
