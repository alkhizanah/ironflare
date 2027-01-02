const std = @import("std");
const table = @import("lights.zig");
const emblems = @import("emblems.zig");

const Json = std.json.Value;

pub const gpa = std.heap.c_allocator;

pub const Vertex = struct { p: [3]f32, n: [3]f32, uv: [2]f32, c: [3]f32, layer: u8, board: u8 = 0, pane: u8 = 0 };
pub const Light = struct { at: [3]f32, tone: Tone, w: f32, h: f32, power: f32 };
pub const Tone = enum { warm, teal, blue, white, pink, yellow, green, red, violet, orange };
pub const Board = struct { lo: [3]f32, hi: [3]f32, at: [3]f32, id: u8 = 0 };
pub const Shape = struct { verts: []Vertex, index: []u16, boards: []Board = &.{}, panes: u8 = 0 };

pub fn pictured(layer: u8) bool {
    return layer == 22 or layer == 23 or layer == 27;
}

pub const Piece = struct {
    name: []const u8,
    first: usize,
    lights: usize,
    near: Shape,
    mid: Shape,
    far: Shape,
};

var pieces: std.StringHashMapUnmanaged(*Piece) = .empty;
var found: std.ArrayList(Light) = .empty;

pub var reader: *const fn ([:0]const u8) ?[]u8 = undefined;
pub var free: *const fn ([]u8) void = undefined;
pub var phone = false;
pub var detail: u8 = 2;

fn at(comptime T: type, bytes: []const u8, off: usize) T {
    return @bitCast(bytes[off..][0..@sizeOf(T)].*);
}

fn vector(value: Json) [3]f32 {
    var out: [3]f32 = undefined;
    for (&out, value.array.items) |*c, v| {
        c.* = if (v == .integer) @floatFromInt(v.integer) else @floatCast(v.float);
    }
    return out;
}

fn shape(path: [:0]const u8) ?Shape {
    const bytes = reader(path) orelse return null;

    defer free(bytes);

    const json_len = at(u32, bytes, 12);
    const bin = bytes[28 + json_len ..];
    const root = std.json.parseFromSlice(Json, gpa, bytes[20 .. 20 + json_len], .{}) catch return null;

    defer root.deinit();

    const doc = root.value.object;
    const prim = doc.get("meshes").?.array.items[0].object.get("primitives").?.array.items[0].object;
    const attributes = prim.get("attributes").?.object;
    const accessors = doc.get("accessors").?.array.items;
    const views = doc.get("bufferViews").?.array.items;
    const start = struct {
        fn f(acc: []Json, vw: []Json, id: Json) struct { off: usize, n: usize, kind: i64, stride: usize } {
            const a = acc[@intCast(id.integer)].object;
            const v = vw[@intCast(a.get("bufferView").?.integer)].object;
            const base: i64 = if (v.get("byteOffset")) |o| o.integer else 0;
            const more: i64 = if (a.get("byteOffset")) |o| o.integer else 0;

            return .{
                .off = @intCast(base + more),
                .n = @intCast(a.get("count").?.integer),
                .kind = a.get("componentType").?.integer,
                .stride = if (v.get("byteStride")) |s| @intCast(s.integer) else 0,
            };
        }
    }.f;
    const pos = start(accessors, views, attributes.get("POSITION").?);
    const nor = start(accessors, views, attributes.get("NORMAL").?);
    const tex = start(accessors, views, attributes.get("TEXCOORD_0").?);
    const col = start(accessors, views, attributes.get("COLOR_0").?);
    const idx = start(accessors, views, prim.get("indices").?);
    // assetpack stores signed short triples in padded records. Neon welds
    // these meshes directly, so recover the node transform here as well.
    const quant = pos.kind == 5122;
    if (quant) {
        if (nor.kind != 5122 or pos.stride != 8 or nor.stride != 8) return null;
    } else if (pos.kind != 5126 or nor.kind != 5126) return null;
    if ((tex.kind != 5123 and tex.kind != 5126) or col.kind != 5121 or idx.kind != 5123) return null;
    if (nor.n != pos.n or tex.n != pos.n or col.n != pos.n or idx.n % 3 != 0) return null;
    const node = doc.get("nodes").?.array.items[0].object;
    const translation = if (quant) vector(node.get("translation") orelse return null) else @as([3]f32, @splat(0));
    const scale = if (quant) vector(node.get("scale") orelse return null) else @as([3]f32, @splat(1));
    const verts = gpa.alloc(Vertex, pos.n) catch return null;
    const index = gpa.alloc(u16, idx.n) catch {
        gpa.free(verts);
        return null;
    };

    for (verts, 0..) |*v, i| {
        if (quant) {
            const p = at([3]i16, bin, pos.off + i * pos.stride);
            const n = at([3]i16, bin, nor.off + i * nor.stride);
            for (0..3) |k| {
                v.p[k] = translation[k] + scale[k] * @as(f32, @floatFromInt(p[k]));
                v.n[k] = @as(f32, @floatFromInt(n[k])) / 32767.0;
            }
        } else {
            v.p = at([3]f32, bin, pos.off + i * 12);
            v.n = at([3]f32, bin, nor.off + i * 12);
        }
        if (tex.kind == 5123) {
            const uv = at([2]u16, bin, tex.off + i * 4);
            for (&v.uv, uv) |*o, u| o.* = @as(f32, @floatFromInt(u)) / 65535.0;
        } else v.uv = at([2]f32, bin, tex.off + i * 8);

        const c = at([4]u8, bin, col.off + i * 4);

        for (&v.c, c[0..3]) |*o, x| o.* = @as(f32, @floatFromInt(x)) / 255;

        v.layer = c[3];
        v.board = 0;
        v.pane = 0;
    }

    for (index, 0..) |*o, i| o.* = at(u16, bin, idx.off + i * 2);

    return .{ .verts = verts, .index = index, .boards = boardsOf(path, verts, index), .panes = panesOf(verts, index) };
}

const Pane = struct {
    lo: [3]f32,
    hi: [3]f32,
    first: usize,

    fn touches(a: Pane, b: Pane) bool {
        for (0..3) |k| {
            if (a.lo[k] > b.hi[k] + pane_gap or b.lo[k] > a.hi[k] + pane_gap) return false;
        }

        return true;
    }

    fn before(_: void, a: Pane, b: Pane) bool {
        for ([_]usize{ 1, 0, 2 }) |k| {
            const x = @round(a.lo[k] + a.hi[k]);
            const y = @round(b.lo[k] + b.hi[k]);

            if (x != y) return x < y;
        }

        return a.first < b.first;
    }
};

const pane_gap: f32 = 0.05;

fn panesOf(verts: []Vertex, index: []const u16) u8 {
    var list: std.ArrayList(Pane) = .empty;
    defer list.deinit(gpa);

    var t: usize = 0;

    while (t < index.len) : (t += 3) {
        if (verts[index[t]].layer != 20) continue;

        var one: Pane = .{ .lo = verts[index[t]].p, .hi = verts[index[t]].p, .first = t };

        for (index[t..][0..3]) |i| {
            for (0..3) |k| {
                one.lo[k] = @min(one.lo[k], verts[i].p[k]);
                one.hi[k] = @max(one.hi[k], verts[i].p[k]);
            }
        }

        var at_pane: usize = 0;

        while (at_pane < list.items.len) {
            if (!one.touches(list.items[at_pane])) {
                at_pane += 1;
                continue;
            }

            const other = list.swapRemove(at_pane);

            for (0..3) |k| {
                one.lo[k] = @min(one.lo[k], other.lo[k]);
                one.hi[k] = @max(one.hi[k], other.hi[k]);
            }

            one.first = @min(one.first, other.first);
            at_pane = 0;
        }

        list.append(gpa, one) catch return 0;
    }

    std.mem.sort(Pane, list.items, {}, Pane.before);

    t = 0;

    while (t < index.len) : (t += 3) {
        const p = verts[index[t]].p;

        if (verts[index[t]].layer != 20) continue;

        for (list.items, 0..) |one, n| {
            const inside = for (0..3) |k| {
                if (p[k] < one.lo[k] or p[k] > one.hi[k]) break false;
            } else true;

            if (!inside) continue;

            for (index[t..][0..3]) |i| verts[i].pane = @intCast(n % 255 + 1);

            break;
        }
    }

    return @intCast(@min(list.items.len, 255));
}

fn boardsOf(path: []const u8, verts: []Vertex, index: []const u16) []Board {
    var out: std.ArrayList(Board) = .empty;
    var t: usize = 0;
    const file = std.fs.path.basename(path);
    const name = file[0 .. std.mem.indexOfScalar(u8, file, '.') orelse file.len];

    while (t < index.len) : (t += 3) {
        const a = verts[index[t]];

        if (!pictured(a.layer)) continue;

        var lo = a.p;
        var hi = a.p;

        for (index[t..][0..3]) |i| {
            for (0..3) |k| {
                lo[k] = @min(lo[k], verts[i].p[k]);
                hi[k] = @max(hi[k], verts[i].p[k]);
            }
        }

        const joined = for (out.items) |*b| {
            var touching = true;

            for (0..3) |k| touching = touching and lo[k] < b.hi[k] + 0.05 and hi[k] > b.lo[k] - 0.05;

            if (!touching) continue;

            for (0..3) |k| {
                b.lo[k] = @min(b.lo[k], lo[k]);
                b.hi[k] = @max(b.hi[k], hi[k]);
            }

            break true;
        } else false;

        if (!joined and out.items.len < 254) out.append(gpa, .{ .lo = lo, .hi = hi, .at = .{ 0, 0, 0 } }) catch break;
    }

    for (emblems.all, 1..) |e, id| {
        if (std.mem.eql(u8, e.piece, name)) out.append(gpa, .{ .lo = e.lo, .hi = e.hi, .at = .{ 0, 0, 0 }, .id = @intCast(id) }) catch break;
    }

    for (out.items) |*b| {
        for (0..3) |k| b.at[k] = (b.lo[k] + b.hi[k]) / 2;
    }

    t = 0;

    while (t < index.len) : (t += 3) {
        const tri = index[t..][0..3];

        for (out.items, 1..) |b, id| {
            var inside = b.id == 0 or verts[tri[0]].layer == 25;

            for (tri) |i| {
                for (0..3) |k| {
                    const room: f32 = if (b.hi[k] - b.lo[k] < 0.2) 0.32 else 0.42;

                    inside = inside and verts[i].p[k] > b.lo[k] - room and verts[i].p[k] < b.hi[k] + room;
                }
            }

            if (!inside) continue;

            for (tri) |i| verts[i].board = @intCast(id);

            break;
        }
    }

    return out.toOwnedSlice(gpa) catch &.{};
}

fn shining(s: Shape) f32 {
    var sum: f32 = 0;
    var t: usize = 0;

    while (t < s.index.len) : (t += 3) {
        const a = s.verts[s.index[t]];

        if (a.layer != 25) continue;

        const b = s.verts[s.index[t + 1]].p;
        const c = s.verts[s.index[t + 2]].p;
        const u = [3]f32{ b[0] - a.p[0], b[1] - a.p[1], b[2] - a.p[2] };
        const v = [3]f32{ c[0] - a.p[0], c[1] - a.p[1], c[2] - a.p[2] };
        const x = u[1] * v[2] - u[2] * v[1];
        const y = u[2] * v[0] - u[0] * v[2];
        const z = u[0] * v[1] - u[1] * v[0];

        sum += @sqrt(x * x + y * y + z * z) / 2;
    }

    return sum;
}

fn close(name: []const u8, mid: Shape) Shape {
    const share = ([_]usize{ 2, 3, 4 })[@min(detail, 2)];
    const thin = std.mem.startsWith(u8, name, "rail_");
    const limit = mid.index.len / 3 * (if (thin) @max(share, 4) else share) / 2;
    const bright = 0.75 * shining(mid);

    for ([_][]const u8{ "hd", "hd.lod1", "hd.lod2", "hd.lod3" }) |step| {
        var buf: [128]u8 = undefined;
        const s = shape(std.fmt.bufPrintSentinel(&buf, "props/neon/{s}.{s}.glb", .{ name, step }, 0) catch return mid) orelse continue;

        const bare = s.index.len * 10 < mid.index.len * 9 or s.panes != mid.panes;

        if (!bare and s.index.len / 3 <= limit and shining(s) >= bright) return s;

        drop(s);
    }

    return mid;
}

fn open(name: []const u8) ?Piece {
    var buf: [128]u8 = undefined;
    const mid = shape(std.fmt.bufPrintSentinel(&buf, "props/neon/{s}.glb", .{name}, 0) catch return null) orelse return null;
    const near = if (phone) mid else close(name, mid);
    const far = shape(std.fmt.bufPrintSentinel(&buf, "props/neon/{s}.far.glb", .{name}, 0) catch return null) orelse mid;
    const key = gpa.dupe(u8, name) catch return null;
    const from = found.items.len;

    for (table.rows) |r| {
        if (std.mem.eql(u8, r.name, name)) found.append(gpa, .{ .at = r.at, .tone = r.tone, .w = r.w, .h = r.h, .power = r.power }) catch return null;
    }

    return .{ .name = key, .first = from, .lights = found.items.len - from, .near = near, .mid = mid, .far = far };
}

pub fn get(name: []const u8) ?*const Piece {
    if (pieces.get(name)) |p| return p;

    const p = gpa.create(Piece) catch return null;

    p.* = open(name) orelse return null;
    pieces.put(gpa, p.name, p) catch return null;

    return p;
}

pub fn lightsOf(p: *const Piece) []const Light {
    return found.items[p.first..][0..p.lights];
}

fn drop(s: Shape) void {
    gpa.free(s.verts);
    gpa.free(s.index);
    gpa.free(s.boards);
}

pub fn release() void {
    var it = pieces.valueIterator();

    while (it.next()) |q| {
        const p = q.*;

        if (p.near.verts.ptr != p.mid.verts.ptr) drop(p.near);
        if (p.far.verts.ptr != p.mid.verts.ptr) drop(p.far);

        drop(p.mid);
        gpa.free(p.name);
        gpa.destroy(p);
    }

    pieces.clearAndFree(gpa);
    found.clearAndFree(gpa);
}

pub fn hueOf(t: Tone) [3]f32 {
    return switch (t) {
        .warm => .{ 1.0, 0.52, 0.20 },
        .teal => .{ 0.10, 0.80, 0.86 },
        .blue => .{ 0.14, 0.34, 1.0 },
        .white => .{ 0.62, 0.78, 1.0 },
        .pink => .{ 1.0, 0.12, 0.38 },
        .yellow => .{ 1.0, 0.66, 0.18 },
        .green => .{ 0.16, 0.96, 0.42 },
        .red => .{ 1.0, 0.14, 0.09 },
        .violet => .{ 0.46, 0.18, 1.0 },
        .orange => .{ 1.0, 0.30, 0.09 },
    };
}
