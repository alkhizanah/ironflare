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

const most = 48;

var frame_meshes: [weapons.count][most]rl.Mesh = undefined;
var frame_mats: [weapons.count][most]c_int = undefined;
var part_meshes: [weapons.count][most]rl.Mesh = undefined;
var part_mats: [weapons.count][most]c_int = undefined;

pub var found: [weapons.count]bool = @splat(false);

const words = [_][]const u8{ "clip", "magazine", "magbox", "cartridge", "warhead" };
const bolt_words = [_][]const u8{"bolt"};

pub fn split(model: rl.Model, dir: []const u8, file: []const u8, weapon: usize) ?Mag {
    const mag = cut(model, dir, file, weapon, &words) orelse return null;

    found[weapon] = true;

    return mag;
}

pub fn bolt(model: rl.Model, dir: []const u8, file: []const u8, weapon: usize) ?Mag {
    return cut(model, dir, file, weapon, &bolt_words);
}

fn cut(model: rl.Model, dir: []const u8, file: []const u8, weapon: usize, list: []const []const u8) ?Mag {
    const count: usize = @intCast(model.meshCount);

    if (count < 2 or count > most) return null;

    var marks: [most]bool = @splat(false);

    if (!markByName(model, dir, file, list, &marks)) return null;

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

fn markByName(model: rl.Model, dir: []const u8, file: []const u8, wanted: []const []const u8, marks: *[most]bool) bool {
    var buf: [512]u8 = undefined;
    const path = std.fmt.bufPrintSentinel(&buf, "{s}/{s}.glb", .{ dir, file }, 0) catch return false;
    var size: c_int = 0;
    const raw = rl.LoadFileData(path.ptr, &size);

    if (raw == null) return false;

    defer rl.UnloadFileData(raw);

    const bytes = raw[0..@intCast(size)];

    if (bytes.len < 20) return false;

    const json_len = std.mem.readInt(u32, bytes[12..16], .little);

    if (20 + json_len > bytes.len) return false;

    var arena = std.heap.ArenaAllocator.init(std.heap.page_allocator);

    defer arena.deinit();

    const root = std.json.parseFromSliceLeaky(std.json.Value, arena.allocator(), bytes[20 .. 20 + json_len], .{}) catch return false;
    const materials = field(root, "materials");
    const meshes = field(root, "meshes");
    const nodes = field(root, "nodes") orelse return false;
    var any = false;

    for (0..@intCast(model.meshCount)) |k| {
        const index = model.meshMaterial[k] - 1;

        if (index < 0) continue;

        const mats = materials orelse break;

        if (@as(usize, @intCast(index)) >= mats.array.items.len) continue;

        if (named(mats.array.items[@intCast(index)], wanted)) {
            marks[k] = true;
            any = true;
        }
    }

    var k: usize = 0;

    for (nodes.array.items) |node| {
        const mesh_index = field(node, "mesh") orelse continue;
        const list = meshes orelse return any;
        const m = list.array.items[@intCast(mesh_index.integer)];
        const prims = field(m, "primitives") orelse continue;
        const hit = named(node, wanted) or named(m, wanted);

        for (prims.array.items) |_| {
            if (k >= most or k >= model.meshCount) return any;

            if (hit) {
                marks[k] = true;
                any = true;
            }

            k += 1;
        }
    }

    return any;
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
