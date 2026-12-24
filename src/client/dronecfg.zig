const std = @import("std");
const rl = @import("raylib");
const assets = @import("assets.zig");
const settings = @import("settings.zig");
const drone = @import("shared").drone;

const phone = assets.mobile;

pub const Values = struct {
    fov: f32 = if (phone) 74 else 84,
    climb_look: bool = true,
    smoothing: f32 = 0.4,
    bank: f32 = 0.6,
    stick_size: f32 = 1,
    stick_opacity: f32 = 0.8,
    move_sens: f32 = 1,
    look_sens: f32 = 1,
    motor: f32 = 0.8,
    wind: f32 = 0.7,
    ambient: f32 = 0.7,
    show_speed: bool = true,
    show_height: bool = true,
    show_signal: bool = true,
    show_battery: bool = true,
    show_map: bool = true,
    replays: bool = true,
    title: bool = true,
    faction: u8 = 0,
    distortion: f32 = if (phone) 0.35 else 0.5,
    rolling: f32 = 0.35,
    vibration: f32 = 0.35,
    exposure: f32 = 0.5,
    noise: f32 = if (phone) 0 else 0.35,
    blocks: f32 = if (phone) 0 else 0.4,
    blur: f32 = if (phone) 0 else 0.35,
    drone: u8 = drone.racer,
};

pub var v: Values = .{};

var path_buf: [512]u8 = undefined;
var loaded = false;

fn file() ?[:0]const u8 {
    if (phone) return "/data/data/com.dronefire.game/files/drone_view.ini";

    return settings.configFile(&path_buf, "drone_view.ini");
}

pub fn load() void {
    if (loaded) return;

    loaded = true;

    const f = file() orelse return;

    if (!rl.FileExists(f.ptr)) return;

    const data = rl.LoadFileText(f.ptr) orelse return;

    defer rl.UnloadFileText(data);

    parse(std.mem.span(data));
}

fn parse(text: []const u8) void {
    var lines = std.mem.tokenizeAny(u8, text, "\r\n");

    while (lines.next()) |line| {
        const eq = std.mem.indexOfScalar(u8, line, '=') orelse continue;
        const name = std.mem.trim(u8, line[0..eq], " ");
        const word = std.mem.trim(u8, line[eq + 1 ..], " ");

        inline for (@typeInfo(Values).@"struct".field_names) |field| {
            if (std.mem.eql(u8, name, field)) take(field, word);
        }
    }

    tidy();
}

fn take(comptime field: []const u8, word: []const u8) void {
    const slot = &@field(v, field);

    switch (@TypeOf(slot.*)) {
        bool => slot.* = std.mem.eql(u8, word, "1"),
        u8 => slot.* = std.fmt.parseInt(u8, word, 10) catch return,
        else => {
            const got = std.fmt.parseFloat(f32, word) catch return;

            if (std.math.isFinite(got)) slot.* = got;
        },
    }
}

fn tidy() void {
    if (v.drone >= drone.class_count) v.drone = drone.racer;

    v.fov = std.math.clamp(v.fov, 70, 105);
    v.stick_size = std.math.clamp(v.stick_size, 0.7, 1.4);
    v.stick_opacity = std.math.clamp(v.stick_opacity, 0.2, 1);
    v.move_sens = std.math.clamp(v.move_sens, 0.4, 2);
    v.look_sens = std.math.clamp(v.look_sens, 0.3, 2.5);

    inline for (.{ "smoothing", "bank", "motor", "wind", "ambient", "distortion", "rolling", "vibration", "exposure", "noise", "blocks", "blur" }) |field| {
        @field(v, field) = std.math.clamp(@field(v, field), 0, 1);
    }
}

pub fn write(buf: []u8) [:0]const u8 {
    var at: usize = 0;

    inline for (@typeInfo(Values).@"struct".field_names) |field| {
        const value = @field(v, field);
        const line = switch (@TypeOf(value)) {
            bool => std.fmt.bufPrint(buf[at..], "{s}={d}\n", .{ field, @intFromBool(value) }),
            u8 => std.fmt.bufPrint(buf[at..], "{s}={d}\n", .{ field, value }),
            else => std.fmt.bufPrint(buf[at..], "{s}={d:.3}\n", .{ field, value }),
        } catch break;

        at += line.len;
    }

    const end = @min(at, buf.len - 1);

    buf[end] = 0;

    return buf[0..end :0];
}

pub fn save() void {
    if (!loaded) return;

    const f = file() orelse return;
    var buf: [1024]u8 = undefined;

    _ = rl.SaveFileText(f.ptr, write(&buf).ptr);
}

pub fn reset() void {
    v = .{ .drone = v.drone };
}

test "drone view settings survive a save and a load" {
    const before = v;

    defer v = before;

    v = .{ .fov = 99, .noise = 0.25, .show_map = false, .climb_look = false, .drone = drone.warhead };

    const want = v;
    var buf: [1024]u8 = undefined;
    const text = write(&buf);

    v = .{};
    parse(text);

    try std.testing.expectEqual(want, v);

    parse("fov=900\nnoise=nan\nblur=4\n");

    try std.testing.expect(v.fov == 105 and v.noise == 0.25 and v.blur == 1);

    for ([_][]const u8{ "drone=6\n", "drone=99\n" }) |old| {
        parse(old);

        try std.testing.expectEqual(drone.racer, v.drone);
    }

    parse("drone=2\ndrone=lite\n");

    try std.testing.expectEqual(drone.kamikaze, v.drone);
}
