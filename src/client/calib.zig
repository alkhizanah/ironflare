const std = @import("std");
const rl = @import("raylib");
const assets = @import("assets.zig");
const settings = @import("settings.zig");
const theme = @import("theme.zig");
const touch = @import("touch.zig");
const walkcam = @import("walkcam.zig");
const kit = @import("kit.zig");

const Point = [2]f32;
const cap = 3000;

const Pool = struct {
    points: [cap]Point = undefined,
    count: usize = 0,

    fn add(p: *Pool, x: f32, y: f32) void {
        if (p.count >= cap) return;

        p.points[p.count] = .{ x, y };
        p.count += 1;
    }

    fn all(p: *const Pool) []const Point {
        return p.points[0..p.count];
    }
};

const Step = enum { rest, comfort, stretch, done };

const step_time = [_]f32{ 0, 12, 8, 0 };
const rest_taps = 4;

var path_buf: [512]u8 = undefined;

fn path() ?[:0]const u8 {
    if (assets.mobile) return "/data/data/com.dronefire.game/files/thumbs.ini";
    return settings.configFile(&path_buf, "thumbs.ini");
}
const names = [_][]const u8{ "rest_x", "rest_y", "pivot_x", "pivot_y", "near", "far", "reach" };

fn field(t: *touch.Thumb, i: usize) *f32 {
    return switch (i) {
        0 => &t.rest_x,
        1 => &t.rest_y,
        2 => &t.pivot_x,
        3 => &t.pivot_y,
        4 => &t.near,
        5 => &t.far,
        else => &t.reach,
    };
}

pub fn load() void {
    const file = path() orelse return;

    if (!rl.FileExists(file.ptr)) return;

    const data = rl.LoadFileText(file.ptr);

    if (data == null) return;

    defer rl.UnloadFileText(data);

    const text: [*:0]const u8 = @ptrCast(data);
    var lines = std.mem.splitScalar(u8, std.mem.sliceTo(text, 0), '\n');
    var read = touch.thumbs;

    while (lines.next()) |raw| {
        const line = std.mem.trim(u8, raw, " \r\t");
        const eq = std.mem.indexOfScalar(u8, line, '=') orelse continue;
        const key = std.mem.trim(u8, line[0..eq], " ");
        const value = std.fmt.parseFloat(f32, std.mem.trim(u8, line[eq + 1 ..], " ")) catch continue;

        if (key.len < 3 or key[1] != '_') continue;

        const side: usize = if (key[0] == 'l') 0 else if (key[0] == 'r') 1 else continue;

        for (names, 0..) |name, i| {
            if (std.mem.eql(u8, key[2..], name)) field(&read[side], i).* = value;
        }
    }

    for (read) |t| {
        if (!sane(t)) return;
    }

    touch.thumbs = read;
    touch.relayout();
}

fn sane(t: touch.Thumb) bool {
    return t.rest_x > 8 and t.rest_x < 60 and t.rest_y > 8 and t.rest_y < 60 and t.near > 0 and t.near < t.far and t.far < t.reach and t.reach < 120;
}

fn save(fit: [2]touch.Thumb) void {
    const file = path() orelse return;
    var buf: [1024]u8 = undefined;
    var len: usize = 0;

    for (fit, 0..) |t, side| {
        var copy = t;

        for (names, 0..) |name, i| {
            const line = std.fmt.bufPrint(buf[len..], "{c}_{s}={d:.2}\n", .{ "lr"[side], name, field(&copy, i).* }) catch return;

            len += line.len;
        }
    }

    buf[len] = 0;
    _ = rl.SaveFileText(file.ptr, @ptrCast(&buf));
}

fn percentile(values: []f32, q: f32) f32 {
    if (values.len == 0) return 0;

    std.mem.sort(f32, values, {}, std.sort.asc(f32));

    const at: usize = @intFromFloat(@round(q * @as(f32, @floatFromInt(values.len - 1))));

    return values[at];
}

fn circle(points: []const Point) ?[3]f32 {
    if (points.len < 6) return null;

    var sx: f64 = 0;
    var sy: f64 = 0;

    for (points) |p| {
        sx += p[0];
        sy += p[1];
    }

    const n: f64 = @floatFromInt(points.len);
    const mx = sx / n;
    const my = sy / n;
    var suu: f64 = 0;
    var svv: f64 = 0;
    var suv: f64 = 0;
    var suuu: f64 = 0;
    var svvv: f64 = 0;
    var suvv: f64 = 0;
    var svuu: f64 = 0;

    for (points) |p| {
        const a = p[0] - mx;
        const b = p[1] - my;

        suu += a * a;
        svv += b * b;
        suv += a * b;
        suuu += a * a * a;
        svvv += b * b * b;
        suvv += a * b * b;
        svuu += b * a * a;
    }

    const det = suu * svv - suv * suv;

    if (@abs(det) < 1e-6) return null;

    const r1 = 0.5 * (suuu + suvv);
    const r2 = 0.5 * (svvv + svuu);
    const uc = (r1 * svv - r2 * suv) / det;
    const vc = (suu * r2 - suv * r1) / det;
    const radius = @sqrt(uc * uc + vc * vc + (suu + svv) / n);

    return .{ @floatCast(uc + mx), @floatCast(vc + my), @floatCast(radius) };
}

fn envelope(points: []const Point, pivot: Point, out: []Point) []Point {
    const bins = out.len;
    var best: [64]f32 = @splat(0);
    var count: usize = 0;

    for (points) |p| {
        const a = std.math.atan2(p[1] - pivot[1], p[0] - pivot[0]);
        const k: usize = @intFromFloat(std.math.clamp((a + 0.2) / (std.math.pi / 2.0 + 0.4) * @as(f32, @floatFromInt(bins)), 0, @as(f32, @floatFromInt(bins - 1))));
        const r = std.math.hypot(p[0] - pivot[0], p[1] - pivot[1]);

        if (r > best[k]) {
            best[k] = r;
            out[k] = p;
        }
    }

    for (0..bins) |k| {
        if (best[k] > 0) {
            out[count] = out[k];
            count += 1;
        }
    }

    return out[0..count];
}

fn fitThumb(rest: []const Point, comfort: []const Point, stretch: []const Point) touch.Thumb {
    var t: touch.Thumb = .{};

    if (rest.len > 0) {
        var x: f32 = 0;
        var y: f32 = 0;

        for (rest) |p| {
            x += p[0];
            y += p[1];
        }

        t.rest_x = x / @as(f32, @floatFromInt(rest.len));
        t.rest_y = y / @as(f32, @floatFromInt(rest.len));
    }

    var hull: [24]Point = undefined;
    const outer = envelope(stretch, .{ t.pivot_x, t.pivot_y }, &hull);

    if (circle(outer)) |c| {
        if (c[0] > -45 and c[0] < 20 and c[1] > -45 and c[1] < 30 and c[2] > 30 and c[2] < 110) {
            t.pivot_x = c[0];
            t.pivot_y = c[1];
        }
    }

    var dist: [cap]f32 = undefined;

    for (stretch, 0..) |p, i| dist[i] = std.math.hypot(p[0] - t.pivot_x, p[1] - t.pivot_y);

    if (stretch.len > 10) t.reach = percentile(dist[0..stretch.len], 0.95);

    for (comfort, 0..) |p, i| dist[i] = std.math.hypot(p[0] - t.pivot_x, p[1] - t.pivot_y);

    if (comfort.len > 10) {
        t.near = percentile(dist[0..comfort.len], 0.1);
        t.far = percentile(dist[0..comfort.len], 0.9);
    }

    const home = std.math.hypot(t.rest_x - t.pivot_x, t.rest_y - t.pivot_y);

    t.near = @min(t.near, home - 4);
    t.far = @max(t.far, home + 4);
    t.reach = @max(t.reach, t.far + 4);

    if (!sane(t)) return .{};

    return t;
}

const Session = struct {
    step: Step = .rest,
    clock: f32 = 0,
    rest: [2]Pool = .{ .{}, .{} },
    comfort: [2]Pool = .{ .{}, .{} },
    stretch: [2]Pool = .{ .{}, .{} },
    seen: [10]i32 = @splat(-1),
    taps: [2]usize = .{ 0, 0 },
    fit: [2]touch.Thumb = .{ .{}, .{} },
};

fn local(p: rl.Vector2, w: f32, h: f32, mm: f32) struct { side: usize, x: f32, y: f32 } {
    const side: usize = if (p.x < w / 2) 0 else 1;
    const x = if (side == 0) p.x else w - p.x;

    return .{ .side = side, .x = x / mm, .y = (h - p.y) / mm };
}

fn heat(t: touch.Thumb, side: usize, w: f32, h: f32, mm: f32) void {
    const cell = 3 * mm;
    var y: f32 = 0;

    while (y < h) : (y += cell) {
        var x: f32 = 0;

        while (x < w / 2) : (x += cell) {
            const c = t.comfort((x + cell / 2) / mm, (h - y - cell / 2) / mm);

            if (c <= 0) continue;

            const tint = if (c >= 0.8) rl.Color{ .r = 70, .g = 200, .b = 110, .a = 90 } else if (c >= 0.45) rl.Color{ .r = 240, .g = 200, .b = 60, .a = 80 } else rl.Color{ .r = 235, .g = 90, .b = 70, .a = 70 };
            const sx = if (side == 0) x else w - x - cell;

            rl.DrawRectangleV(.{ .x = sx, .y = y }, .{ .x = cell, .y = cell }, tint);
        }
    }

    const rx = if (side == 0) t.rest_x * mm else w - t.rest_x * mm;

    rl.DrawCircleV(.{ .x = rx, .y = h - t.rest_y * mm }, 2.5 * mm, theme.fade(theme.cream, 0.9));
}

fn frame(s: *Session, w: f32, h: f32, dt: f32) bool {
    const mm = touch.pxPerMm();
    const mouse = !assets.mobile and rl.GetTouchPointCount() == 0 and rl.IsMouseButtonDown(rl.MOUSE_BUTTON_LEFT);
    const count: usize = if (mouse) 1 else @intCast(@min(10, rl.GetTouchPointCount()));
    var now: [10]i32 = @splat(-1);

    for (0..count) |i| {
        const id = if (mouse) 0 else rl.GetTouchPointId(@intCast(i));
        const p = if (mouse) rl.GetMousePosition() else rl.GetTouchPosition(@intCast(i));
        const at = local(p, w, h, mm);
        const fresh = std.mem.indexOfScalar(i32, &s.seen, id) == null;

        now[i] = id;

        switch (s.step) {
            .rest => if (fresh and s.taps[at.side] < rest_taps * 2) {
                s.rest[at.side].add(at.x, at.y);
                s.taps[at.side] += 1;
                rl.TraceLog(rl.LOG_INFO, "CALIB rest %c %.1f %.1f", @as(c_int, "lr"[at.side]), @as(f64, at.x), @as(f64, at.y));
            },
            .comfort => s.comfort[at.side].add(at.x, at.y),
            .stretch => s.stretch[at.side].add(at.x, at.y),
            .done => if (fresh) return false,
        }
    }

    s.seen = now;

    switch (s.step) {
        .rest => if (s.taps[0] >= rest_taps and s.taps[1] >= rest_taps and count == 0) {
            s.step = .comfort;
            s.clock = 0;
        },
        .comfort, .stretch => {
            if (count > 0) s.clock += dt;

            if (s.clock >= step_time[@backingInt(s.step)] and count == 0) {
                s.step = if (s.step == .comfort) .stretch else .done;
                s.clock = 0;

                if (s.step == .done) finish(s);
            }
        },
        .done => {},
    }

    rl.BeginDrawing();
    rl.ClearBackground(kit.navy);

    const title: [:0]const u8 = switch (s.step) {
        .rest => "Hold the phone the way you play",
        .comfort => "Slide both thumbs where it feels easy",
        .stretch => "Now reach as far as you can",
        .done => "Saved",
    };
    const note: [:0]const u8 = switch (s.step) {
        .rest => "Rest both thumbs where they sit naturally, lift, and repeat 4 times",
        .comfort => "Keep your grip. Lift when the bar is full",
        .stretch => "Keep your grip, do not slide your hands. Lift when the bar is full",
        .done => "Tap to close. Green is comfortable, yellow is a stretch",
    };

    if (s.step == .done) {
        heat(s.fit[0], 0, w, h, mm);
        heat(s.fit[1], 1, w, h, mm);
    }

    for (0..2) |side| {
        const pool = switch (s.step) {
            .rest, .done => &s.rest[side],
            .comfort => &s.comfort[side],
            .stretch => &s.stretch[side],
        };

        for (pool.all()) |p| {
            const x = if (side == 0) p[0] * mm else w - p[0] * mm;

            rl.DrawCircleV(.{ .x = x, .y = h - p[1] * mm }, if (s.step == .rest) 2 * mm else 0.5 * mm, theme.fade(theme.sun, 0.7));
        }
    }

    const v = theme.view();
    const text_h = kit.pairHeight(v, .section, .body, title);
    const text_top = @round(h * 0.3 - kit.cap(v, .section) / 2);

    kit.headingCenter(w / 2, text_top + text_h / 2, w - kit.pad(v) * 2, .section, title, .body, note, 1);

    const limit = step_time[@backingInt(s.step)];
    const done: f32 = if (s.step == .rest) @as(f32, @floatFromInt(@min(s.taps[0], rest_taps) + @min(s.taps[1], rest_taps))) / (2 * rest_taps) else if (limit > 0) @min(1, s.clock / limit) else 1;
    const bar_w = @round(@min(50 * mm, w - kit.pad(v) * 2));
    const bar: rl.Rectangle = .{ .x = @round(w / 2 - bar_w / 2), .y = text_top + text_h + kit.section(v), .width = bar_w, .height = kit.sliderTrackHeight(v) };

    kit.pill(bar, kit.line, 1);

    if (done > 0) kit.pill(.{ .x = bar.x, .y = bar.y, .width = @max(bar.height, @round(bar.width * done)), .height = bar.height }, kit.cream, 1);

    rl.EndDrawing();

    return true;
}

fn finish(s: *Session) void {
    for (0..2) |side| {
        s.fit[side] = fitThumb(s.rest[side].all(), s.comfort[side].all(), s.stretch[side].all());

        for (s.comfort[side].all(), 0..) |p, i| {
            if (i % 4 == 0) rl.TraceLog(rl.LOG_INFO, "CALIB comfort %c %.1f %.1f", @as(c_int, "lr"[side]), @as(f64, p[0]), @as(f64, p[1]));
        }

        for (s.stretch[side].all(), 0..) |p, i| {
            if (i % 4 == 0) rl.TraceLog(rl.LOG_INFO, "CALIB stretch %c %.1f %.1f", @as(c_int, "lr"[side]), @as(f64, p[0]), @as(f64, p[1]));
        }

        const t = s.fit[side];

        rl.TraceLog(rl.LOG_INFO, "CALIB fit %c rest %.1f %.1f pivot %.1f %.1f near %.1f far %.1f reach %.1f", @as(c_int, "lr"[side]), @as(f64, t.rest_x), @as(f64, t.rest_y), @as(f64, t.pivot_x), @as(f64, t.pivot_y), @as(f64, t.near), @as(f64, t.far), @as(f64, t.reach));
    }

    rl.TraceLog(rl.LOG_INFO, "CALIB screen %.1f x %.1f mm at %.0f dpi", @as(f64, @as(f32, @floatFromInt(rl.GetScreenWidth())) / touch.pxPerMm()), @as(f64, @as(f32, @floatFromInt(rl.GetScreenHeight())) / touch.pxPerMm()), @as(f64, touch.pxPerMm() * 25.4));
    save(s.fit);
    touch.thumbs = s.fit;
    touch.relayout();
}

var session: Session = .{};

pub fn run() void {
    load();

    if ((walkcam.setting("DF_CALIB", "debug.df.calib") orelse 0) <= 0) return;

    rl.EnableCursor();

    while (!rl.WindowShouldClose()) {
        const w: f32 = @floatFromInt(rl.GetScreenWidth());
        const h: f32 = @floatFromInt(rl.GetScreenHeight());

        if (!frame(&session, w, h, rl.GetFrameTime())) break;
    }

    rl.DisableCursor();
}
