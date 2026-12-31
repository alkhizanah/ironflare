const std = @import("std");
const rl = @import("raylib");
const shared = @import("shared");
const gfx = @import("gfx.zig");
const vehicleart = @import("vehicleart.zig");
const game_mod = @import("game.zig");

const vehicle = shared.vehicle;
const Vec3 = shared.math.Vec3;

var requested = false;

pub fn active() bool {
    return gfx.car_lab or requested;
}

pub fn init() void {
    gfx.car_lab = std.c.getenv("DF_NEUTRALCAR") != null;
    requested = std.c.getenv("DF_LABREQ") != null;
}

var target: ?rl.RenderTexture2D = null;
var buf: [8192]u8 = undefined;

fn field(text: []const u8, key: []const u8) ?[]const u8 {
    var lines = std.mem.tokenizeScalar(u8, text, '\n');

    while (lines.next()) |line| {
        if (line.len > key.len and std.mem.startsWith(u8, line, key) and line[key.len] == '=') return std.mem.trim(u8, line[key.len + 1 ..], " \r");
    }

    return null;
}

fn floats(comptime n: usize, text: []const u8) [n]f32 {
    var out: [n]f32 = @splat(0);
    var it = std.mem.tokenizeScalar(u8, text, ',');
    var i: usize = 0;

    while (it.next()) |tok| : (i += 1) {
        if (i >= n) break;

        out[i] = std.fmt.parseFloat(f32, tok) catch 0;
    }

    return out;
}

fn readRequest(path: [:0]const u8) ?[]const u8 {
    const f = std.c.fopen(path.ptr, "rb") orelse return null;

    defer _ = std.c.fclose(f);

    const n = std.c.fread(&buf, 1, buf.len, f);

    if (n == 0) return null;

    return buf[0..n];
}

pub fn frame(r: *gfx.Renderer, cars: *const vehicleart.Art, g: *const game_mod.Game) void {
    const req_path = std.mem.sliceTo(std.c.getenv("DF_LABREQ") orelse return, 0);
    var path_buf: [512]u8 = undefined;
    const req = std.fmt.bufPrintSentinel(&path_buf, "{s}", .{req_path}, 0) catch return;
    const text = readRequest(req) orelse return;

    if (field(text, "end") == null) return;

    var copy: [8192]u8 = undefined;
    const body = copy[0..text.len];

    @memcpy(body, text);
    _ = std.c.unlink(req.ptr);

    const out = field(body, "out") orelse "/tmp";
    const tag = field(body, "tag") orelse "lab";
    const kind = std.fmt.parseInt(u8, field(body, "kind") orelse "1", 10) catch 1;
    const size = floats(2, field(body, "size") orelse "1600,1120");
    const w: c_int = @intFromFloat(size[0]);
    const h: c_int = @intFromFloat(size[1]);

    if (field(body, "fit")) |spec| gfx.setCarFit(spec);

    if (target) |t| {
        if (t.texture.width != w or t.texture.height != h) {
            rl.UnloadRenderTexture(t);
            target = null;
        }
    }

    if (target == null) target = rl.LoadRenderTexture(w, h);

    const rt = target.?;
    // Capture directly into our transparent target, even on the first frame.
    const post = r.post;
    r.post = false;
    defer r.post = post;

    if (kind >= g.vehicles.len) return;

    var car = g.vehicles[kind];
    const at = car.pos;

    car.pos = at;
    car.prev = at;
    car.yaw = 0;
    car.pitch = 0;
    car.roll = 0;
    car.steer = 0;
    car.spin = 0;
    car.ground_pitch = 0;
    car.ground_roll = 0;
    car.body_pitch = 0;
    car.body_roll = 0;
    car.before.set = false;
    if (field(body, "marine")) |travel| {
        const t = floats(3, travel);
        car.marine.front = shared.math.clamp01(t[0]);
        car.marine.rear = shared.math.clamp01(t[1]);
        car.marine.hull = shared.math.clamp01(t[2]);
    }
    vehicleart.pose_steer = 0;

    var lines = std.mem.tokenizeScalar(u8, body, '\n');

    while (lines.next()) |line| {
        if (!std.mem.startsWith(u8, line, "cam=")) continue;

        var parts = std.mem.splitScalar(u8, line[4..], ':');
        const name = parts.next() orelse continue;
        const c = floats(7, parts.next() orelse continue);
        const cam = rl.Camera3D{
            .position = .{ .x = at.x + c[0], .y = at.y + c[1], .z = at.z + c[2] },
            .target = .{ .x = at.x + c[3], .y = at.y + c[4], .z = at.z + c[5] },
            .up = .{ .x = 0, .y = 1, .z = 0 },
            .fovy = c[6],
            .projection = rl.CAMERA_PERSPECTIVE,
        };

        rl.BeginTextureMode(rt);
        rl.ClearBackground(.{ .r = 0, .g = 0, .b = 0, .a = 0 });
        r.keep_color = true;
        r.begin(cam, g.time);
        vehicleart.soft_on = false;
        vehicleart.eye = .{ .x = cam.position.x, .y = cam.position.y, .z = cam.position.z };
        vehicleart.draw_slot = kind;
        vehicleart.draw(r, cars, car, 1);
        vehicleart.flushShadows(r);
        r.end();
        r.keep_color = false;
        rl.EndTextureMode();

        var img = rl.LoadImageFromTexture(rt.texture);

        rl.ImageFlipVertical(&img);

        var name_buf: [600]u8 = undefined;
        const file = std.fmt.bufPrintSentinel(&name_buf, "{s}/{s}_{s}.png", .{ out, tag, name }, 0) catch continue;

        _ = rl.ExportImage(img, file.ptr);
        rl.UnloadImage(img);
    }

    var done_buf: [600]u8 = undefined;
    const done = std.fmt.bufPrintSentinel(&done_buf, "{s}/{s}.done", .{ out, tag }, 0) catch return;

    if (std.c.fopen(done.ptr, "wb")) |f| _ = std.c.fclose(f);

    if (field(body, "quit") != null) std.c.exit(0);
}
