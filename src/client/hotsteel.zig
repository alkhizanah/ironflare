const std = @import("std");
const rl = @import("raylib");
const gl = @import("skygl.zig");

pub const slots = 8;

const Heat = struct { model: ?rl.Model = null, pose: [16]f32 = @splat(0), held: bool = false, tone: u8 = 1 };

var heats: [slots]Heat = @splat(.{});
var program: gl.Id = 0;
var tried = false;
var locs: [6]c_int = @splat(-1);

const vs =
    \\layout(location = 0) in highp vec3 vertexPosition;
    \\uniform highp mat4 project;
    \\uniform highp mat4 pose;
    \\uniform highp vec4 state;
    \\out highp vec3 at;
    \\out highp vec3 from;
    \\void main() {
    \\    at = vertexPosition;
    \\    highp vec4 seen = pose * vec4(vertexPosition, 1.0);
    \\    from = seen.xyz;
    \\    gl_Position = project * seen;
    \\    gl_Position.z -= (gl_Position.z + gl_Position.w) * mix(0.0003, 0.0604, state.w);
    \\}
    \\
;

pub fn warm() void {
    if (tried) return;

    tried = true;
    program = gl.program(&.{vs}, &.{@embedFile("sworddata/hotsteel.fs")});

    if (program == 0) return;

    gl.use(program);

    for (&locs, [_][:0]const u8{ "project", "pose", "state", "look", "sunCol", "skyCol" }) |*at, name| at.* = gl.locate(program, name);


    for ([_][:0]const u8{ "silk", "plasma", "frost", "bolts", "streaks" }, 0..) |name, i| gl.set1i(gl.locate(program, name), @intCast(i));

    gl.use(0);
}

pub fn put(slot: u8, model: rl.Model, pose: rl.Matrix, held: bool, tone: u8) void {
    if (slot >= slots) return;

    heats[slot] = .{
        .model = model,
        .held = held,
        .tone = tone,
        .pose = .{ pose.m0, pose.m1, pose.m2, pose.m3, pose.m4, pose.m5, pose.m6, pose.m7, pose.m8, pose.m9, pose.m10, pose.m11, pose.m12, pose.m13, pose.m14, pose.m15 },
    };
}

pub fn busy() bool {
    for (heats) |h| if (h.model != null) return true;

    return false;
}

pub fn forget() void {
    heats = @splat(.{});
}

pub fn draw(project: *const [16]f32, eye: [3]f32, clock: f32, sheets: [5]gl.Id, fire: *const [slots][2]f32, light: @import("bladesweep.zig").Light) void {
    defer forget();

    if (program == 0 or sheets[0] == 0 or !busy()) return;

    gl.use(program);
    gl.setMatrix(locs[0], project);
    gl.set4(locs[4], &.{.{ light.color[0], light.color[1], light.color[2], light.night }});
    gl.set3(locs[5], &.{light.sky});

    for (0..sheets.len) |i| {
        const n = sheets.len - 1 - i;

        gl.bind(@intCast(n), gl.flat, sheets[n]);
    }

    gl.blendMode(1, 0x0303);

    for (&heats, fire) |*h, heat| {
        const model = h.model orelse continue;

        for (0..3) |i| h.pose[12 + i] -= eye[i];

        gl.setMatrix(locs[1], &h.pose);
        gl.set4(locs[2], &.{.{ @mod(clock, 1000), heat[0], heat[1], if (h.held) 1 else 0 }});
        gl.set4(locs[3], &.{.{ light.sun.x, light.sun.y, light.sun.z, @floatFromInt(h.tone) }});

        for (model.meshes[0..@intCast(model.meshCount)]) |m| {
            gl.array(m.vaoId);
            gl.drawElements(0, m.triangleCount * 3, false);
        }
    }

    gl.array(0);
}
