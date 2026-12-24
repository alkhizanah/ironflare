const std = @import("std");
const rl = @import("raylib");
const shared = @import("shared");

const weapons = shared.weapons;
const Vec3 = shared.math.Vec3;

pub const Mag = struct {
    frame: rl.Model,
    part: rl.Model,
    seat: Vec3,
    lo: Vec3,
    hi: Vec3,
};

pub const Turning = struct {
    whole: [*c]rl.Mesh,
    frame: rl.Model,
    part: rl.Model,
    axis: Vec3,
};

const most = 48;

var frame_meshes: [weapons.count][most]rl.Mesh = undefined;
var frame_mats: [weapons.count][most]c_int = undefined;
var part_meshes: [weapons.count][most]rl.Mesh = undefined;
var part_mats: [weapons.count][most]c_int = undefined;

pub var found: [weapons.count]bool = @splat(false);

const words = [_][]const u8{ "clip", "magazine", "magbox", "cartridge", "warhead" };
const bolt_words = [_][]const u8{"bolt"};

// Keep only mesh indices from the material pass. The GLB and its JSON
// arena can be released before normalization and the first-person split.
pub const Parts = struct {
    magazine: [most]bool = @splat(false),
    bolt: [most]bool = @splat(false),

    pub fn identify(parts: *Parts, model: rl.Model, root: std.json.Value) void {
        if (model.meshCount < 2 or model.meshCount > most) return;
        markByName(model, root, &words, &parts.magazine);
        markByName(model, root, &bolt_words, &parts.bolt);
    }
};

pub fn split(model: rl.Model, parts: *const Parts, weapon: usize) ?Mag {
    const mag = cut(model, weapon, &parts.magazine) orelse return null;
    found[weapon] = true;
    return mag;
}

pub fn bolt(model: rl.Model, parts: *const Parts, weapon: usize) ?Mag {
    return cut(model, weapon, &parts.bolt);
}

fn cut(model: rl.Model, weapon: usize, marks: *const [most]bool) ?Mag {
    const count: usize = @intCast(model.meshCount);
    if (count < 2 or count > most or std.mem.indexOfScalar(bool, marks[0..count], true) == null) return null;

    var frame = model;
    var part = model;
    var nf: usize = 0;
    var np: usize = 0;
    var lo: Vec3 = .{ .x = 1e9, .y = 1e9, .z = 1e9 };
    var hi: Vec3 = .{ .x = -1e9, .y = -1e9, .z = -1e9 };

    for (0..count) |k| {
        const m = model.meshes[k];

        if (!marks[k]) {
            frame_meshes[weapon][nf] = m;
            frame_mats[weapon][nf] = model.meshMaterial[k];
            nf += 1;

            continue;
        }

        part_meshes[weapon][np] = m;
        part_mats[weapon][np] = model.meshMaterial[k];
        np += 1;

        if (m.vertices == null) return null;

        const v = m.vertices[0..@intCast(m.vertexCount * 3)];
        var i: usize = 0;

        while (i < v.len) : (i += 3) {
            lo = .{ .x = @min(lo.x, v[i]), .y = @min(lo.y, v[i + 1]), .z = @min(lo.z, v[i + 2]) };
            hi = .{ .x = @max(hi.x, v[i]), .y = @max(hi.y, v[i + 1]), .z = @max(hi.z, v[i + 2]) };
        }
    }

    if (np == 0 or nf == 0) return null;

    frame.meshes = &frame_meshes[weapon];
    frame.meshMaterial = &frame_mats[weapon];
    frame.meshCount = @intCast(nf);
    part.meshes = &part_meshes[weapon];
    part.meshMaterial = &part_mats[weapon];
    part.meshCount = @intCast(np);

    return .{ .frame = frame, .part = part, .seat = lo.add(hi).scale(0.5), .lo = lo, .hi = hi };
}

fn markByName(model: rl.Model, root: std.json.Value, wanted: []const []const u8, marks: *[most]bool) void {
    const materials = field(root, "materials");
    const meshes = field(root, "meshes");
    const nodes = field(root, "nodes") orelse return;

    for (0..@intCast(model.meshCount)) |k| {
        const index = model.meshMaterial[k] - 1;

        if (index < 0) continue;

        const mats = materials orelse break;

        if (@as(usize, @intCast(index)) >= mats.array.items.len) continue;

        if (named(mats.array.items[@intCast(index)], wanted)) {
            marks[k] = true;
        }
    }

    var k: usize = 0;

    for (nodes.array.items) |node| {
        const mesh_index = field(node, "mesh") orelse continue;
        const list = meshes orelse return;
        const m = list.array.items[@intCast(mesh_index.integer)];
        const prims = field(m, "primitives") orelse continue;
        const hit = named(node, wanted) or named(m, wanted);

        for (prims.array.items) |_| {
            if (k >= most or k >= model.meshCount) return;

            if (hit) {
                marks[k] = true;
            }

            k += 1;
        }
    }
}

fn field(v: std.json.Value, key: []const u8) ?std.json.Value {
    if (v != .object) return null;

    return v.object.get(key);
}

fn named(v: std.json.Value, list: []const []const u8) bool {
    const name = field(v, "name") orelse return false;

    if (name != .string) return false;

    var low: [96]u8 = undefined;
    const n = @min(name.string.len, low.len);
    const text = std.ascii.lowerString(low[0..n], name.string[0..n]);

    for (list) |w| {
        if (std.mem.indexOf(u8, text, w) != null) return true;
    }

    return false;
}
