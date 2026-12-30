const std = @import("std");
const api = @import("api.zig");

const Vec3 = api.Vec3;
const vec = api.vec;
const Rise = api.geom.Rise;

pub const Mat = enum { plaster, stucco, stone, trim, wood, planks, shutter, floor, tile, screed, concrete, metal, corrugated, canvas, sandbag, paving, log, dark, glass };
pub const Shape = enum { box, slope, steps, gable, hidden, mass };

pub const Part = struct {
    shape: Shape = .box,
    min: Vec3,
    max: Vec3,
    rise: Rise = .pos_x,
    mat: Mat,
    color: [3]f32,
    solid: bool = true,
    fine: bool = false,
    inside: bool = false,
    far: bool = false,
    owner: u16 = 0,
    crafted: Craft = .plain,
};

pub const Craft = enum(u8) { plain, kept, swapped };
pub const Wall = struct { mat: Mat, color: [3]f32 };
pub const Skin = struct {
    q: [4]Vec3,
    n: [4][3]i8,
    c: [4][3]u8,
    layer: u8,
    fine: bool,
    near: bool,
    far: bool,
    runway: bool = false,
    crafted: Craft = .plain,
};

pub const Room = struct { min: Vec3, max: Vec3, owner: u16 };
pub const Drop = struct { pos: Vec3, place: u8 };
pub const Door = struct { pos: Vec3, yaw: f32 };

const gpa = std.heap.page_allocator;

pub var list: std.ArrayList(Part) = .empty;
pub var rooms: std.ArrayList(Room) = .empty;
pub var drops: std.ArrayList(Drop) = .empty;
pub var doors: std.ArrayList(Door) = .empty;
pub var skins: std.ArrayList(Skin) = .empty;

pub var owner: u16 = 0;
pub var craft: Craft = .plain;
var built: ?api.terrain.Map = null;

pub fn begin(map: api.terrain.Map) bool {
    if (built == map) return false;

    built = map;
    owner = 0;
    craft = .plain;
    list.clearRetainingCapacity();
    rooms.clearRetainingCapacity();
    drops.clearRetainingCapacity();
    doors.clearRetainingCapacity();
    skins.clearRetainingCapacity();

    return true;
}

pub fn add(p: Part) void {
    var q = p;

    q.owner = owner;
    q.crafted = craft;
    list.append(gpa, q) catch {};
}

pub fn cover(s: Skin) void {
    var q = s;

    q.crafted = craft;
    skins.append(gpa, q) catch {};
}

pub const Frame = struct {
    x: f32,
    z: f32,
    y: f32,
    q: u2 = 0,

    pub fn at(f: Frame, lx: f32, ly: f32, lz: f32) Vec3 {
        const p: [2]f32 = switch (f.q) {
            0 => .{ lx, lz },
            1 => .{ lz, -lx },
            2 => .{ -lx, -lz },
            3 => .{ -lz, lx },
        };

        return vec(f.x + p[0], f.y + ly, f.z + p[1]);
    }

    pub fn yaw(f: Frame) f32 {
        return @as(f32, @floatFromInt(f.q)) * api.half_pi;
    }

    pub fn turn(f: Frame, r: Rise) Rise {
        const order = [4]Rise{ .pos_z, .pos_x, .neg_z, .neg_x };
        const k: usize = switch (r) {
            .pos_z => 0,
            .pos_x => 1,
            .neg_z => 2,
            .neg_x => 3,
        };

        return order[(k + f.q) % 4];
    }

    pub fn span(f: Frame, a: [3]f32, c: [3]f32) [2]Vec3 {
        const p = f.at(a[0], a[1], a[2]);
        const q = f.at(c[0], c[1], c[2]);

        return .{
            vec(@min(p.x, q.x), @min(p.y, q.y), @min(p.z, q.z)),
            vec(@max(p.x, q.x), @max(p.y, q.y), @max(p.z, q.z)),
        };
    }

    pub fn put(f: Frame, a: [3]f32, c: [3]f32, mat: Mat, color: [3]f32, how: How) void {
        const s = f.span(a, c);

        add(.{ .shape = how.shape, .min = s[0], .max = s[1], .rise = f.turn(how.rise), .mat = mat, .color = color, .solid = how.solid, .fine = how.fine, .inside = how.inside, .far = how.far });
    }

    pub fn room(f: Frame, a: [3]f32, c: [3]f32) void {
        const s = f.span(a, c);

        rooms.append(gpa, .{ .min = s[0], .max = s[1], .owner = owner }) catch {};
    }

    pub fn drop(f: Frame, lx: f32, ly: f32, lz: f32, place: u8) void {
        drops.append(gpa, .{ .pos = f.at(lx, ly, lz), .place = place }) catch {};
    }

    pub fn door(f: Frame, lx: f32, ly: f32, lz: f32) void {
        doors.append(gpa, .{ .pos = f.at(lx, ly, lz), .yaw = f.yaw() }) catch {};
    }
};

pub const How = struct {
    shape: Shape = .box,
    rise: Rise = .pos_x,
    solid: bool = true,
    fine: bool = false,
    inside: bool = false,
    far: bool = false,
};

pub const distant: How = .{ .solid = false, .far = true };
pub const deco: How = .{ .solid = false, .fine = true };

pub const Gap = struct { at: f32, half: f32, low: f32, high: f32 };

pub fn wall(f: Frame, along_x: bool, from: f32, to: f32, across: f32, thick: f32, low: f32, high: f32, gaps: []const Gap, mat: Mat, color: [3]f32) void {
    var x = from;

    for (gaps) |g| {
        piece(f, along_x, x, g.at - g.half, across, thick, low, high, mat, color);

        if (g.low > 0.02) piece(f, along_x, g.at - g.half, g.at + g.half, across, thick, low, low + g.low, mat, color);
        if (low + g.high < high - 0.02) piece(f, along_x, g.at - g.half, g.at + g.half, across, thick, low + g.high, high, mat, color);

        x = g.at + g.half;
    }

    piece(f, along_x, x, to, across, thick, low, high, mat, color);
}

fn piece(f: Frame, along_x: bool, a: f32, c: f32, across: f32, thick: f32, low: f32, high: f32, mat: Mat, color: [3]f32) void {
    if (c - a < 0.01) return;

    const n = thick / 2;

    if (along_x) f.put(.{ a, low, across - n }, .{ c, high, across + n }, mat, color, .{}) else f.put(.{ across - n, low, a }, .{ across + n, high, c }, mat, color, .{});
}

pub fn solids(b: *api.Builder) void {
    for (list.items) |p| {
        if (!p.solid or p.far) continue;

        switch (p.shape) {
            .box, .mass => b.solid(.{ .box = .{ .min = p.min, .max = p.max } }),
            .slope, .steps, .hidden => b.solid(.{ .ramp = .{ .min = p.min, .max = p.max, .rise = p.rise } }),
            .gable => {},
        }
    }
}
