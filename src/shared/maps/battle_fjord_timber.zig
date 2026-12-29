const std = @import("std");
const api = @import("api.zig");
const land = @import("battle_fjord_land.zig");
const parts = @import("battle_parts.zig");
const forms = @import("battle_fjord_forms.zig");
const ledger = @import("battle_fjord_ledger.zig");

const vec = api.vec;

pub const Frame = parts.Frame;
pub const Gap = parts.Gap;
pub const Mat = parts.Mat;
const How = parts.How;

pub const red = [3]f32{ 128, 45, 37 };
pub const barn = [3]f32{ 101, 38, 33 };
pub const ochre = [3]f32{ 172, 122, 54 };
pub const cream = [3]f32{ 186, 180, 166 };
pub const white = [3]f32{ 206, 206, 200 };
pub const tar = [3]f32{ 58, 50, 44 };
pub const pine = [3]f32{ 136, 104, 70 };
pub const bark = [3]f32{ 82, 70, 60 };
pub const grey_wood = [3]f32{ 122, 116, 108 };
pub const soaked = [3]f32{ 36, 43, 39 };
pub const snow = [3]f32{ 198, 211, 228 };
pub const snow_edge = [3]f32{ 152, 174, 196 };
pub const slate = [3]f32{ 66, 68, 74 };
pub const concrete = [3]f32{ 136, 136, 134 };
pub const pale_concrete = [3]f32{ 128, 131, 133 };
pub const slab = [3]f32{ 166, 180, 202 };
pub const steel = [3]f32{ 96, 102, 106 };
pub const iron = [3]f32{ 52, 54, 58 };
pub const rust = [3]f32{ 122, 74, 50 };
pub const tin = [3]f32{ 138, 146, 150 };
pub const signal = [3]f32{ 196, 88, 36 };
pub const frozen = [3]f32{ 150, 198, 222 };
pub const gloom = [3]f32{ 34, 34, 36 };
pub const lamp = [3]f32{ 240, 196, 120 };

const Rect = struct { x0: f32, z0: f32, x1: f32, z1: f32 };

const gpa = std.heap.page_allocator;

var claimed: std.ArrayList(Rect) = .empty;

fn rect(x: f32, z: f32, q: u2, w: f32, d: f32) Rect {
    const hx = if (q % 2 == 0) w / 2 else d / 2;
    const hz = if (q % 2 == 0) d / 2 else w / 2;

    return .{ .x0 = x - hx, .z0 = z - hz, .x1 = x + hx, .z1 = z + hz };
}

pub fn reset() void {
    claimed.clearRetainingCapacity();
}

pub fn claim(x: f32, z: f32, q: u2, w: f32, d: f32) void {
    claimed.append(gpa, rect(x, z, q, w, d)) catch {};
}

pub fn covered(x: f32, z: f32, gap: f32) bool {
    for (claimed.items) |t| {
        if (x > t.x0 - gap and x < t.x1 + gap and z > t.z0 - gap and z < t.z1 + gap) return true;
    }

    return false;
}

pub fn swap(kind: parts.Craft) parts.Craft {
    const before = parts.craft;

    parts.craft = kind;

    return before;
}

pub const Lie = struct { low: f32, high: f32 };

pub fn lie(x: f32, z: f32, q: u2, w: f32, d: f32) Lie {
    const r = rect(x, z, q, w, d);
    var out: Lie = .{ .low = 1e9, .high = -1e9 };

    for (0..5) |i| {
        for (0..5) |j| {
            const h = land.height(r.x0 + (r.x1 - r.x0) * @as(f32, @floatFromInt(i)) / 4, r.z0 + (r.z1 - r.z0) * @as(f32, @floatFromInt(j)) / 4);

            out.low = @min(out.low, h);
            out.high = @max(out.high, h);
        }
    }

    return out;
}

pub fn stand(x: f32, z: f32, q: u2, w: f32, d: f32) Frame {
    const ground = lie(x, z, q, w, d);

    claim(x, z, q, w, d);
    parts.owner += 1;

    return .{ .x = x, .z = z, .y = ground.high + 0.08, .q = q };
}

pub fn both(f: Frame, a: [3]f32, c: [3]f32, mat: Mat, color: [3]f32) void {
    f.put(a, c, mat, color, .{});
    f.put(a, c, mat, color, parts.distant);
}

pub const Cabin = struct {
    x: f32,
    z: f32,
    q: u2 = 0,
    w: f32 = 7,
    d: f32 = 9,
    tall: f32 = 2.9,
    pitch: f32 = 0.78,
    wall: [3]f32 = red,
    trim: [3]f32 = white,
    mat: Mat = .planks,
    level: ?f32 = null,
    place: u8,
    smoke: bool = true,
};

const Face = enum { front, back, left, right };

fn frame(f: Frame, face: Face, half: [2]f32, at: f32, wide: f32, low: f32, high: f32, trim: [3]f32) void {
    const t: f32 = 0.07;
    const b: f32 = 0.13;
    const strips = [4][4]f32{
        .{ at - wide - b, low - b, at + wide + b, low },
        .{ at - wide - b, high, at + wide + b, high + b },
        .{ at - wide - b, low, at - wide, high },
        .{ at + wide, low, at + wide + b, high },
    };

    for (strips) |s| {
        switch (face) {
            .front => f.put(.{ s[0], s[1], half[1] }, .{ s[2], s[3], half[1] + t }, .trim, trim, parts.deco),
            .back => f.put(.{ s[0], s[1], -half[1] - t }, .{ s[2], s[3], -half[1] }, .trim, trim, parts.deco),
            .left => f.put(.{ -half[0] - t, s[1], s[0] }, .{ -half[0], s[3], s[2] }, .trim, trim, parts.deco),
            .right => f.put(.{ half[0], s[1], s[0] }, .{ half[0] + t, s[3], s[2] }, .trim, trim, parts.deco),
        }
    }
}

pub fn cabin(c: Cabin) Frame {
    const hw = c.w / 2;
    const hd = c.d / 2;
    const t: f32 = 0.24;
    var f = stand(c.x, c.z, c.q, c.w, c.d);

    if (c.level) |y| f.y = y;

    const wall = worn(c.wall, c.x, c.z);
    const outer = swap(.kept);

    defer parts.craft = outer;
    ledger.note(.{ .cabin = .{ .of = c, .f = f } });

    if (c.level != null) {
        f.put(.{ -hw, -0.3, -hd }, .{ hw, 0.05, hd }, .planks, grey_wood, .{});
    } else {
        f.put(.{ -hw - 0.09, -1.6, -hd - 0.09 }, .{ hw + 0.09, 0.05, hd + 0.09 }, .stone, .{ 104, 104, 106 }, .{});
        banked(f, hw, hd, 0);
        firewood(f, hw, hd);
    }

    f.put(.{ -hw, 0, -hd }, .{ hw, c.tall, hd }, c.mat, wall, parts.distant);

    const door = -hw * 0.42;
    const pane = hw * 0.46;
    const front = [2]Gap{ .{ .at = door, .half = 0.62, .low = 0, .high = 2.25 }, .{ .at = pane, .half = 0.6, .low = 0.95, .high = 2.1 } };
    const back = [1]Gap{.{ .at = 0, .half = 0.7, .low = 0.95, .high = 2.1 }};
    const sides = [2]Gap{ .{ .at = -hd * 0.45, .half = 0.6, .low = 0.95, .high = 2.1 }, .{ .at = hd * 0.45, .half = 0.6, .low = 0.95, .high = 2.1 } };

    parts.wall(f, true, -hw, hw, hd - t / 2, t, 0.05, c.tall, &front, c.mat, wall);
    parts.wall(f, true, -hw, hw, -hd + t / 2, t, 0.05, c.tall, &back, c.mat, wall);

    for ([_]f32{ -1, 1 }) |k| {
        parts.wall(f, false, -hd + t, hd - t, k * (hw - t / 2), t, 0.05, c.tall, &sides, c.mat, wall);

        parts.craft = .swapped;

        for ([_]f32{ -1, 1 }) |e| f.put(.{ k * hw - 0.11, 0, e * hd - 0.11 }, .{ k * hw + 0.11, c.tall, e * hd + 0.11 }, .trim, c.trim, parts.deco);

        parts.craft = .kept;
    }

    parts.craft = .swapped;

    frame(f, .front, .{ hw, hd }, door, 0.62, 0.08, 2.25, c.trim);
    frame(f, .front, .{ hw, hd }, pane, 0.6, 1.0, 2.15, c.trim);
    sash(f, .front, .{ hw, hd }, pane, 0.6, 1.0, 2.15, c.trim);
    sash(f, .back, .{ hw, hd }, 0, 0.7, 1.0, 2.15, c.trim);
    glint(f, .front, .{ hw, hd }, door, 0.62, 0.08, 2.25, 0.09, forms.distantOnly(forms.paint(forms.glass, .{ 54, 64, 72 })));
    frame(f, .back, .{ hw, hd }, 0, 0.7, 1.0, 2.15, c.trim);

    for (sides) |g| {
        frame(f, .left, .{ hw, hd }, g.at, 0.6, 1.0, 2.15, c.trim);
        frame(f, .right, .{ hw, hd }, g.at, 0.6, 1.0, 2.15, c.trim);
        sash(f, .left, .{ hw, hd }, g.at, 0.6, 1.0, 2.15, c.trim);
        sash(f, .right, .{ hw, hd }, g.at, 0.6, 1.0, 2.15, c.trim);
    }

    parts.craft = .kept;
    roof(f, hw, hd, c.tall, c.pitch, c.mat, wall, slate, c.trim);
    f.room(.{ -hw + t, 0.05, -hd + t }, .{ hw - t, c.tall + 1, hd - t });
    f.door(door, 0.05, hd);
    f.drop(hw * 0.4, 0.1, -hd * 0.5, c.place);

    if (c.d > 8) f.drop(-hw * 0.4, 0.1, -hd * 0.3, c.place);

    if (c.smoke) {
        const up = c.tall + hw * c.pitch;

        parts.craft = .swapped;
        f.put(.{ hw * 0.28, c.tall + 0.4, -hd * 0.5 - 0.36 }, .{ hw * 0.28 + 0.7, up + 0.7, -hd * 0.5 + 0.36 }, .stone, concrete, .{});
        f.put(.{ hw * 0.28 - 0.08, up + 0.7, -hd * 0.5 - 0.44 }, .{ hw * 0.28 + 0.78, up + 0.88, -hd * 0.5 + 0.44 }, .plaster, snow, parts.deco);
    }

    return f;
}

pub fn roof(f: Frame, hw: f32, hd: f32, tall: f32, pitch: f32, mat: Mat, wall: [3]f32, cover: [3]f32, trim: [3]f32) void {
    const over: f32 = 0.45;
    const rise = hw * pitch;
    const drop = over * pitch;
    const deep = hd + over;
    const salt: usize = @intFromFloat(@abs(f.x) * 7 + @abs(f.z) * 3);

    for ([_]f32{ -1, 1 }) |k| {
        const lean: api.geom.Rise = if (k < 0) .pos_x else .neg_x;
        const x0 = if (k < 0) -hw - over else 0;
        const x1 = if (k < 0) 0 else hw + over;
        const slid: f32 = if (k < 0) 0.0 else 0.12 + 0.2 * forms.jag(salt, 81);
        const reach = (hw + over) * (1 - slid);

        f.put(.{ -hw, tall, @min(k * hd, k * (hd - 0.24)) }, .{ hw, tall + rise, @max(k * hd, k * (hd - 0.24)) }, mat, wall, .{ .shape = .gable, .rise = .pos_x, .solid = false });
        f.put(.{ x0, tall - drop, -deep }, .{ x1, tall + rise, deep }, .corrugated, cover, .{ .shape = .slope, .rise = lean });
        const before = swap(if (parts.craft == .plain) .plain else .swapped);

        defer parts.craft = before;
        blanket(f, k, reach, tall + rise, pitch, deep - 0.08, salt);
        forms.icicles(f.at(k * (hw + over), tall - drop - 0.14, -deep + 0.1), f.at(k * (hw + over), tall - drop - 0.14, deep - 0.1), salt);

        for ([_]f32{ -1, 1 }) |e| f.put(.{ x0, tall - drop - 0.16, e * deep - 0.06 }, .{ x1, tall + rise - 0.04, e * deep + 0.06 }, .trim, trim, .{ .shape = .slope, .rise = lean, .solid = false, .fine = true });
    }
}

fn blanket(f: Frame, k: f32, reach: f32, ridge: f32, pitch: f32, deep: f32, salt: usize) void {
    const rows = 5;
    const cols = 5;
    const out = [cols]f32{ 0, 0.5, 0.9, 1, 1.01 };
    const lift = [cols]f32{ 0.28, 0.34, 0.31, 0.2, 0.0 };
    const coat = forms.paint(forms.drifted, snow);
    var g: forms.Grid(rows, cols) = .{};

    for (0..rows) |r| {
        const z = (@as(f32, @floatFromInt(r)) / (rows - 1) * 2 - 1) * deep;
        const sag = 0.86 + 0.3 * forms.jag(r + salt, 83);
        const edge = 1 + 0.05 * (forms.jag(r + salt, 85) - 0.5);

        for (0..cols) |c| {
            const o = out[c] * reach * (if (c > 1) edge else 1);

            const depth = lift[c] * (if (c == 0) 1 else sag);
            g.p[r][c] = f.at(k * o, ridge - o * pitch + depth + 0.01, z);
            g.c[r][c] = api.mix3(snow_edge, snow, api.terrain.smooth(0, 0.35, depth));
        }
    }

    g.lay(vec(0, 1, 0), 1, coat);

    for ([_]usize{ 0, rows - 1 }) |r| {
        const z = (@as(f32, @floatFromInt(r)) / (rows - 1) * 2 - 1) * deep;
        const away = f.at(0, 0, z).sub(f.at(0, 0, 0));

        for (0..cols - 2) |c| {
            const lo = f.at(k * out[c] * reach, ridge - out[c] * reach * pitch, z);
            const hi = f.at(k * out[c + 1] * reach, ridge - out[c + 1] * reach * pitch, z);

            forms.flat(.{ lo, hi, g.p[r][c + 1], g.p[r][c] }, away, forms.small(forms.paint(forms.drifted, .{ 176, 196, 218 })));
        }
    }

    forms.flat(.{ f.at(0, ridge + 0.3, -deep), f.at(0, ridge + 0.3, deep), f.at(k * reach, ridge - reach * pitch + 0.28, deep), f.at(k * reach, ridge - reach * pitch + 0.28, -deep) }, vec(0, 1, 0), forms.distantOnly(coat));
}

pub const stack_high: f32 = 0.86;
pub const stack_deep: f32 = 0.42;

fn firewood(f: Frame, hw: f32, hd: f32) void {
    const salt: usize = @intFromFloat(@abs(f.x) * 13 + @abs(f.z) * 5);

    if (forms.jag(salt, 141) < 0.3) return;

    const side = Frame{ .x = f.x, .z = f.z, .y = f.y, .q = f.q +% if (forms.jag(salt, 143) < 0.5) @as(u2, 1) else 3 };
    const long = 1.8 + 1.4 * forms.jag(salt, 145);
    const from = -hd * 0.8 + (hd * 1.6 - long) * forms.jag(salt, 147);
    const before = swap(.swapped);

    defer parts.craft = before;
    side.put(.{ from, -0.4, hw }, .{ from + long, stack_high, hw + stack_deep }, .log, .{ 128, 104, 78 }, .{});
    side.put(.{ from - 0.05, stack_high, hw }, .{ from + long + 0.05, stack_high + 0.1, hw + stack_deep + 0.05 }, .plaster, snow, .{ .solid = false });
    ledger.note(.{ .stack = .{ .f = side, .x0 = from, .x1 = from + long, .z = hw, .tall = stack_high, .deep = stack_deep } });
}

fn banked(f: Frame, hw: f32, hd: f32, clear: f32) void {
    const salt: usize = @intFromFloat(@abs(f.x) * 5 + @abs(f.z) * 11);
    const before = swap(.swapped);

    defer parts.craft = before;

    for (0..4) |i| {
        if (i == 0) continue;

        const q: u2 = @intCast(i);
        const half = if (i == 2) hw else hd;
        const wall = if (i == 2) hd else hw;

        forms.drift(.{ .x = f.x, .z = f.z, .y = f.y, .q = f.q +% q }, if (i == 2) -half * 1.04 + clear else -half * 1.04, half * 1.04, wall - 0.05, 1.1 + 0.8 * forms.jag(salt + i, 87), 0.45 + 0.5 * forms.jag(salt + i, 89));
    }
}

fn glint(f: Frame, face: Face, half: [2]f32, at: f32, wide: f32, low: f32, high: f32, out: f32, coat: forms.Coat) void {
    const x = half[0] + out;
    const z = half[1] + out;
    const q: [4]api.Vec3 = switch (face) {
        .front => .{ f.at(at - wide, low, z), f.at(at + wide, low, z), f.at(at + wide, high, z), f.at(at - wide, high, z) },
        .back => .{ f.at(at - wide, low, -z), f.at(at + wide, low, -z), f.at(at + wide, high, -z), f.at(at - wide, high, -z) },
        .left => .{ f.at(-x, low, at - wide), f.at(-x, low, at + wide), f.at(-x, high, at + wide), f.at(-x, high, at - wide) },
        .right => .{ f.at(x, low, at - wide), f.at(x, low, at + wide), f.at(x, high, at + wide), f.at(x, high, at - wide) },
    };

    forms.flat(q, q[0].sub(f.at(0, low, 0)), coat);
}

fn glazing(f: Frame, face: Face, at: f32) forms.Coat {
    const home = forms.spot(f.x + at * 1.7, f.z + 5.3 * @as(f32, @floatFromInt(@backingInt(face))), 97);

    return forms.paint(forms.glass, if (home > 0.34) .{ 56, 78, 100 } else .{ 54, 64, 72 });
}

fn sash(f: Frame, face: Face, half: [2]f32, at: f32, wide: f32, low: f32, high: f32, trim: [3]f32) void {
    const w: f32 = 0.025;
    const inset: f32 = 0.1;
    const third = (high - low) / 3;
    const bars = [3][4]f32{
        .{ at - w, low, at + w, high },
        .{ at - wide, low + third - w, at + wide, low + third + w },
        .{ at - wide, low + third * 2 - w, at + wide, low + third * 2 + w },
    };

    glint(f, face, half, at, wide, low, high, 0.09, forms.distantOnly(glazing(f, face, at)));
    glint(f, face, half, at, wide, low, high, -0.11, glazing(f, face, at));

    for (bars) |s| {
        switch (face) {
            .front => f.put(.{ s[0], s[1], half[1] - inset }, .{ s[2], s[3], half[1] - inset + 0.04 }, .trim, trim, parts.deco),
            .back => f.put(.{ s[0], s[1], -half[1] + inset - 0.04 }, .{ s[2], s[3], -half[1] + inset }, .trim, trim, parts.deco),
            .left => f.put(.{ -half[0] + inset - 0.04, s[1], s[0] }, .{ -half[0] + inset, s[3], s[2] }, .trim, trim, parts.deco),
            .right => f.put(.{ half[0] - inset, s[1], s[0] }, .{ half[0] - inset + 0.04, s[3], s[2] }, .trim, trim, parts.deco),
        }
    }
}

pub fn worn(c: [3]f32, x: f32, z: f32) [3]f32 {
    const k = 0.85 + 0.26 * forms.spot(x, z, 91);
    const age = forms.spot(x, z, 113);
    const old = api.mix3(c, grey_wood, 0.22 * age * age);

    return .{ old[0] * k, old[1] * k, old[2] * k };
}

pub fn decking(x: f32, z: f32) [3]f32 {
    return api.mix3(.{ 95, 86, 77 }, .{ 140, 135, 125 }, forms.spot(x, z, 135));
}

pub fn piling(x: f32, z: f32) [3]f32 {
    return api.mix3(tar, .{ 96, 82, 70 }, 0.7 * forms.spot(x, z, 153));
}

pub const Hall = struct {
    x: f32,
    z: f32,
    q: u2 = 0,
    w: f32,
    d: f32,
    h: f32,
    pitch: f32 = 0.36,
    open: f32,
    mat: Mat = .planks,
    wall: [3]f32,
    cover: [3]f32 = slate,
    trim: [3]f32 = white,
    level: ?f32 = null,
    place: u8,
    drops: u8 = 3,
};

pub fn hall(s: Hall) Frame {
    const hw = s.w / 2;
    const hd = s.d / 2;
    const t: f32 = 0.3;
    var f = stand(s.x, s.z, s.q, s.w, s.d);

    if (s.level) |y| f.y = y;

    const wall = worn(s.wall, s.x, s.z);
    const outer = swap(.kept);

    defer parts.craft = outer;
    ledger.note(.{ .hall = .{ .of = s, .f = f } });

    f.put(.{ -hw - 0.1, if (s.level != null) -0.4 else -1.6, -hd - 0.1 }, .{ hw + 0.1, 0.04, hd + 0.1 }, .concrete, concrete, .{});
    f.put(.{ -hw, 0, -hd }, .{ hw, s.h, hd }, s.mat, wall, parts.distant);

    if (s.level == null) banked(f, hw, hd, hw * 0.85);

    f.put(.{ -s.open, 0.04, hd }, .{ s.open, s.h - 0.7, hd + 0.05 }, .dark, gloom, parts.distant);
    f.door(0, 0.04, hd);

    const front = [1]Gap{.{ .at = 0, .half = s.open, .low = 0, .high = s.h - 0.7 }};
    const back = [1]Gap{.{ .at = hw * 0.5, .half = 0.7, .low = 0, .high = 2.35 }};

    parts.wall(f, true, -hw, hw, hd - t / 2, t, 0.04, s.h, &front, s.mat, wall);
    parts.wall(f, true, -hw, hw, -hd + t / 2, t, 0.04, s.h, &back, s.mat, wall);

    var lights: [12]Gap = undefined;
    const bays: usize = @min(lights.len, @max(2, @as(usize, @intFromFloat(@round(s.d / 5.5)))));
    const pitch = s.d / @as(f32, @floatFromInt(bays));

    for (lights[0..bays], 0..) |*g, i| g.* = .{ .at = -hd + pitch * (@as(f32, @floatFromInt(i)) + 0.5), .half = pitch * 0.24, .low = s.h * 0.45, .high = s.h * 0.75 };

    for ([_]f32{ -1, 1 }) |k| {
        parts.wall(f, false, -hd + t, hd - t, k * (hw - t / 2), t, 0.04, s.h, lights[0..bays], s.mat, wall);

        parts.craft = .swapped;

        for (lights[0..bays]) |g| {
            frame(f, if (k < 0) .left else .right, .{ hw, hd }, g.at, g.half, g.low, g.high, s.trim);
            sash(f, if (k < 0) .left else .right, .{ hw, hd }, g.at, g.half, g.low, g.high, s.trim);
        }

        for ([_]f32{ -1, 1 }) |e| f.put(.{ k * hw - 0.14, 0, e * hd - 0.14 }, .{ k * hw + 0.14, s.h, e * hd + 0.14 }, .trim, s.trim, parts.deco);

        parts.craft = .kept;
    }

    parts.craft = .swapped;
    frame(f, .front, .{ hw, hd }, 0, s.open, 0.08, s.h - 0.7, s.trim);
    parts.craft = .kept;
    roof(f, hw, hd, s.h, s.pitch, s.mat, wall, s.cover, s.trim);
    f.room(.{ -hw + t, 0.04, -hd + t }, .{ hw - t, s.h + 1, hd - t });

    for (0..s.drops) |i| {
        const k: f32 = if (i % 2 == 0) -1 else 1;
        const cz = -hd + 1.6 + (s.d - 4) * (@as(f32, @floatFromInt(i)) + 0.5) / @as(f32, @floatFromInt(s.drops));

        f.put(.{ k * (hw - 1.7) - 0.6, 0.04, cz - 0.6 }, .{ k * (hw - 1.7) + 0.6, 1.2, cz + 0.6 }, .planks, pine, .{ .inside = true });
        f.drop(k * (hw - 3.4), 0.08, cz, s.place);
    }

    return f;
}
