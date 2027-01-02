const std = @import("std");
const png = @import("png.zig");

const Io = std.Io;
const Allocator = std.mem.Allocator;
const Value = std.json.Value;
const ObjectMap = std.json.ObjectMap;

const float_type = 5126;
const u32_type = 5125;
const u16_type = 5123;
const i16_type = 5122;
const i8_type = 5120;
const u8_type = 5121;
const array_buffer = 34962;
const element_buffer = 34963;

pub const Options = struct {
    io: Io,
    src: Io.Dir,
    drop_etc_images: bool,
};

const Glb = struct {
    json: []const u8,
    bin: []const u8,
};

fn readGlb(data: []const u8) !Glb {
    if (data.len < 20 or !std.mem.eql(u8, data[0..4], "glTF")) return error.NotGlb;

    const json_len = std.mem.readInt(u32, data[12..16], .little);

    if (std.mem.readInt(u32, data[16..20], .little) != 0x4E4F534A or 20 + json_len > data.len) return error.BadJson;

    const json = data[20 .. 20 + json_len];
    const at = 20 + json_len;

    if (at + 8 > data.len) return .{ .json = json, .bin = &.{} };

    const bin_len = std.mem.readInt(u32, data[at..][0..4], .little);

    if (std.mem.readInt(u32, data[at + 4 ..][0..4], .little) != 0x004E4942 or at + 8 + bin_len > data.len) return error.BadBin;

    return .{ .json = json, .bin = data[at + 8 .. at + 8 + bin_len] };
}

pub fn largestPicture(arena: Allocator, data: []const u8) usize {
    const file = readGlb(data) catch return 0;
    const root = std.json.parseFromSliceLeaky(Value, arena, file.json, .{}) catch return 0;
    const views = items(root, "bufferViews");
    var largest: usize = 0;

    for (items(root, "images")) |image| {
        const view = int(image, "bufferView") orelse continue;

        if (view < 0 or view >= views.len) continue;

        largest = @max(largest, @as(usize, @intCast(@max(0, int(views[@intCast(view)], "byteLength") orelse 0))));
    }

    return largest;
}

fn field(v: Value, key: []const u8) ?Value {
    if (v != .object) return null;

    return v.object.get(key);
}

fn int(v: Value, key: []const u8) ?i64 {
    const f = field(v, key) orelse return null;

    return switch (f) {
        .integer => |i| i,
        .float => |x| @intFromFloat(x),
        else => null,
    };
}

fn num(v: Value) f64 {
    return switch (v) {
        .integer => |i| @floatFromInt(i),
        .float => |x| x,
        else => 0,
    };
}

fn index(v: Value) usize {
    return switch (v) {
        .integer => |i| if (i >= 0) @intCast(i) else std.math.maxInt(usize),
        else => std.math.maxInt(usize),
    };
}

fn items(v: Value, key: []const u8) []Value {
    const f = field(v, key) orelse return &.{};

    return if (f == .array) f.array.items else &.{};
}

fn typeCount(t: []const u8) usize {
    if (std.mem.eql(u8, t, "SCALAR")) return 1;
    if (std.mem.eql(u8, t, "VEC2")) return 2;
    if (std.mem.eql(u8, t, "VEC3")) return 3;
    if (std.mem.eql(u8, t, "VEC4")) return 4;
    if (std.mem.eql(u8, t, "MAT4")) return 16;

    return 0;
}

fn componentSize(t: i64) usize {
    return switch (t) {
        5120, 5121 => 1,
        5122, 5123 => 2,
        else => 4,
    };
}

const Role = enum { none, position, normal, texcoord, color, index, other };

const Accessor = struct {
    view: ?usize,
    offset: usize,
    ctype: i64,
    count: usize,
    comps: usize,
    sparse: bool,
    role: Role = .none,
    mesh: ?usize = null,
    shared_mesh: bool = false,
    replaced: ?[]u8 = null,
    repacked: bool = false,
    stride: usize = 0,
    target: i64 = array_buffer,
};

const View = struct {
    offset: usize,
    length: usize,
    stride: usize,
};

const Reader = struct {
    bin: []const u8,
    base: usize,
    stride: usize,
    ctype: i64,

    fn get(r: Reader, k: usize, c: usize) f32 {
        const at = r.base + k * r.stride + c * componentSize(r.ctype);

        return switch (r.ctype) {
            float_type => @bitCast(std.mem.readInt(u32, r.bin[at..][0..4], .little)),
            u16_type => @floatFromInt(std.mem.readInt(u16, r.bin[at..][0..2], .little)),
            u8_type => @floatFromInt(r.bin[at]),
            i8_type => @floatFromInt(@as(i8, @bitCast(r.bin[at]))),
            i16_type => @floatFromInt(std.mem.readInt(i16, r.bin[at..][0..2], .little)),
            u32_type => @floatFromInt(std.mem.readInt(u32, r.bin[at..][0..4], .little)),
            else => 0,
        };
    }

    fn getIndex(r: Reader, k: usize) u32 {
        const at = r.base + k * r.stride;

        return switch (r.ctype) {
            u32_type => std.mem.readInt(u32, r.bin[at..][0..4], .little),
            u16_type => std.mem.readInt(u16, r.bin[at..][0..2], .little),
            else => r.bin[at],
        };
    }
};

fn reader(a: Accessor, views: []const View, bin: []const u8) !Reader {
    const vi = a.view orelse return error.NoView;
    const v = views[vi];
    const elem = componentSize(a.ctype) * a.comps;
    const stride = if (v.stride != 0) v.stride else elem;
    const base = v.offset + a.offset;

    if (a.count > 0 and base + (a.count - 1) * stride + elem > bin.len) return error.OutOfRange;

    return .{ .bin = bin, .base = base, .stride = stride, .ctype = a.ctype };
}

const Quant = struct {
    center: [3]f64,
    scale: f64,
};

const Doc = struct {
    root: Value,
    bin: []const u8,
    views: []View,
    accessors: []Accessor,
    meshes: []Value,
    nodes: []Value,
};

pub fn convert(options: Options, arena: Allocator, rel: []const u8, data: []const u8) !?[]const u8 {
    var doc = try parse(arena, data);
    const quants = try planMeshes(arena, &doc);

    try quantizeAccessors(arena, &doc, quants);
    try repackInterleaved(arena, &doc);
    try moveNodes(arena, &doc, quants);

    const dropped = options.drop_etc_images and try dropEtcImages(options, arena, &doc.root, rel);
    const weapon = !options.drop_etc_images and std.mem.startsWith(u8, rel, "guns/Mid_") and
        std.mem.count(u8, rel, ".") == 1 and try weaponImages(arena, &doc.root);
    const stripped = std.mem.startsWith(u8, rel, "characters/") and try dropTangents(arena, &doc);
    const quantized = anyReplaced(doc.accessors);

    if (!quantized and !dropped and !stripped and !weapon) return null;

    if (quantized) try markQuantized(arena, &doc.root);

    return try rebuild(arena, &doc.root, doc.accessors, doc.views, doc.bin, true);
}

// Raylib splits metallic/roughness into two CPU images, uploads both, then
// gunart replaces them with the original packed map. Keep the embedded images
// intact and let gunart decode each material's maps together on desktop.
fn weaponImages(arena: Allocator, root: *Value) !bool {
    const images = items(root.*, "images");
    const textures = items(root.*, "textures");
    var changed = false;
    for (items(root.*, "materials")) |*mat| {
        const pbr = mat.object.getPtr("pbrMetallicRoughness") orelse continue;
        if (pbr.* != .object) continue;
        const occlusion = if (field(mat.*, "occlusionTexture")) |o| int(o, "index") orelse continue else null;
        const mr = if (field(pbr.*, "metallicRoughnessTexture")) |m| int(m, "index") orelse continue else null;
        if (occlusion != null and occlusion != mr) continue;

        const keys = [_][]const u8{ "baseColorTexture", "normalTexture", "metallicRoughnessTexture" };
        const holders = [_]*Value{ pbr, mat, pbr };
        var refs: std.json.Array = .init(arena);
        var any = false;
        for (keys, holders) |key, holder| {
            const ref = field(holder.*, key) orelse {
                try refs.append(.{ .integer = -1 });
                continue;
            };
            const ti = int(ref, "index") orelse break;
            if (ti < 0 or ti >= textures.len) break;
            const ii = int(textures[@intCast(ti)], "source") orelse break;
            if (ii < 0 or ii >= images.len or field(images[@intCast(ii)], "bufferView") == null) break;
            try refs.append(.{ .integer = ti });
            any = true;
        } else {
            if (!any) continue;
            try refs.append(.{ .bool = occlusion != null });
            var extras = field(mat.*, "extras") orelse Value{ .object = .empty };
            if (extras != .object) continue;
            try extras.object.put(arena, "ironflareMaps", .{ .array = refs });
            // Removing a material key can move its other entries, including pbr.
            _ = pbr.object.orderedRemove(keys[0]);
            _ = pbr.object.orderedRemove(keys[2]);
            _ = mat.object.orderedRemove(keys[1]);
            _ = mat.object.orderedRemove("occlusionTexture");
            try mat.object.put(arena, "extras", extras);
            changed = true;
        }
    }
    return changed;
}

const GeometryRange = struct { offset: u32, count: u32, padding: bool };
const padding_flag: u32 = 1 << 31;
const index_chunk = 512;

/// Pack-only prefilter. The original GLB length stays in the header and the
/// appended table records (byte offset, element count) pairs in offset order.
/// DFI2 uses the count's high bit for a padded 16-bit VEC3 range.
pub fn filterGeometry(arena: Allocator, data: []const u8) !?[]u8 {
    if (data.len < 28 or data.len > std.math.maxInt(u32)) return null;
    if (std.mem.readInt(u32, data[4..8], .little) != 2 or
        std.mem.readInt(u32, data[8..12], .little) != data.len) return null;

    const json_size: usize = std.mem.readInt(u32, data[12..16], .little);
    if (json_size > data.len - 28 or json_size % 4 != 0) return null;

    const doc = parse(arena, data) catch return null;
    const bin_start = 28 + json_size;
    if (doc.bin.len == 0 or doc.bin.len != data.len - bin_start) return null;

    var ranges: std.ArrayList(GeometryRange) = .empty;
    for (doc.accessors) |a| {
        if (a.role == .none or a.count < 128 or a.count >= padding_flag or a.sparse) continue;
        const vi = a.view orelse continue;
        if (vi >= doc.views.len) return null;

        const v = doc.views[vi];
        const offset = bin_start + v.offset + a.offset;
        if (offset % 2 != 0) continue;

        if (a.role == .index) {
            if (a.ctype != u16_type or a.comps != 1 or (v.stride != 0 and v.stride != 2)) continue;
            if (a.offset > v.length or a.count > (v.length - a.offset) / 2) return null;
            try ranges.append(arena, .{ .offset = @intCast(offset), .count = @intCast(a.count), .padding = false });
        } else {
            if ((a.ctype != i16_type and a.ctype != u16_type) or a.comps != 3 or v.stride != 8 or
                a.offset != 0 or a.count != v.length / 8 or v.length % 8 != 0) continue;

            if (!hasZeroPadding(data[offset..][0..v.length])) continue;
            try ranges.append(arena, .{ .offset = @intCast(offset), .count = @intCast(a.count), .padding = true });
        }
    }
    if (ranges.items.len == 0) return null;

    std.mem.sort(GeometryRange, ranges.items, {}, geometryRangeLessThan);
    var unique: usize = 0;
    var end: usize = bin_start;
    var padded = false;

    for (ranges.items) |range| {
        if (unique != 0 and std.meta.eql(ranges.items[unique - 1], range)) continue;
        if (range.offset < end) return null;
        const stride: usize = if (range.padding) 8 else 2;
        end = @as(usize, range.offset) + stride * @as(usize, range.count);
        ranges.items[unique] = range;
        unique += 1;
        padded = padded or range.padding;
    }

    const out = try arena.alloc(u8, data.len + unique * 8);
    @memcpy(out[0..data.len], data);
    @memcpy(out[0..4], if (padded) "DFI2" else "DFI1");

    for (ranges.items[0..unique], 0..) |range, i| {
        const first: usize = range.offset;
        const stride: usize = if (range.padding) 8 else 2;
        const last = first + stride * @as(usize, range.count);

        if (range.padding) {
            separatePadding(data[first..last], out[first..last]);
        } else {
            encodeIndices(data[first..last], out[first..last]);
        }

        const row = out[data.len + i * 8 ..][0..8];
        std.mem.writeInt(u32, row[0..4], range.offset, .little);
        std.mem.writeInt(u32, row[4..8], range.count | if (range.padding) padding_flag else 0, .little);
    }

    return out;
}

fn geometryRangeLessThan(_: void, a: GeometryRange, b: GeometryRange) bool {
    return a.offset < b.offset;
}

fn hasZeroPadding(data: []const u8) bool {
    for (0..data.len / 8) |i| {
        if (data[i * 8 + 6] != 0 or data[i * 8 + 7] != 0) return false;
    }

    return true;
}

fn separatePadding(src: []const u8, dst: []u8) void {
    const count = src.len / 8;
    for (0..count) |i| @memcpy(dst[i * 6 ..][0..6], src[i * 8 ..][0..6]);
    @memset(dst[count * 6 ..], 0);
}

fn encodeIndices(src: []const u8, dst: []u8) void {
    var previous: u16 = 0;
    var offset: usize = 0;
    while (offset < src.len) {
        const count: usize = @min(index_chunk, (src.len - offset) / 2);
        const block = dst[offset..][0 .. 2 * count];

        for (0..count) |i| {
            const value = std.mem.readInt(u16, src[offset + 2 * i ..][0..2], .little);
            const delta = value -% previous;
            const sign: i16 = @as(i16, @bitCast(delta)) >> 15;
            const zigzag = (delta << 1) ^ @as(u16, @bitCast(sign));
            block[i] = @truncate(zigzag);
            block[count + i] = @truncate(zigzag >> 8);
            previous = value;
        }
        offset += 2 * count;
    }
}

const ImageHash = [32]u8;
const SharedImage = struct {
    first_model: usize,
    shared: bool = false,
    written: bool = false,
};
const ImageMap = std.AutoHashMapUnmanaged(ImageHash, SharedImage);
const png_signature = "\x89PNG\r\n\x1a\n";

pub fn shareImages(gpa: Allocator, io: Io, dir: Io.Dir, models: []const []const u8) !void {
    var index_arena = std.heap.ArenaAllocator.init(gpa);
    defer index_arena.deinit();
    const arena = index_arena.allocator();
    var images: ImageMap = .empty;

    for (models, 0..) |name, model| {
        var scratch = std.heap.ArenaAllocator.init(gpa);
        defer scratch.deinit();
        const file_arena = scratch.allocator();
        const data = try dir.readFileAlloc(io, name, file_arena, .unlimited);
        const doc = parse(file_arena, data) catch continue;
        if (!shareable(doc)) continue;

        const embedded = try requiredEmbeddedImages(file_arena, io, dir, name, doc.root);
        for (items(doc.root, "images"), embedded) |image, keep| {
            if (keep) continue;
            const bytes = imageBytes(doc, image) orelse continue;
            const entry = try images.getOrPut(arena, imageHash(bytes));
            if (entry.found_existing) {
                if (entry.value_ptr.first_model != model) entry.value_ptr.shared = true;
            } else {
                entry.value_ptr.* = .{ .first_model = model };
            }
        }
    }

    var indexed = images.valueIterator();
    while (indexed.next()) |image| {
        if (image.shared) break;
    } else return;

    for (models) |name| {
        var scratch = std.heap.ArenaAllocator.init(gpa);
        defer scratch.deinit();
        const file_arena = scratch.allocator();
        const data = try dir.readFileAlloc(io, name, file_arena, .unlimited);
        var doc = parse(file_arena, data) catch continue;
        if (!shareable(doc)) continue;

        var changed = false;
        const embedded = try requiredEmbeddedImages(file_arena, io, dir, name, doc.root);
        for (items(doc.root, "images"), embedded) |*image, keep| {
            if (keep) continue;
            const bytes = imageBytes(doc, image.*) orelse continue;
            const hash = imageHash(bytes);
            const entry = images.getPtr(hash) orelse continue;
            if (!entry.shared) continue;

            const hex = std.fmt.bytesToHex(hash, .lower);
            const uri = try std.fmt.allocPrint(file_arena, "_image_{s}.png", .{hex});
            if (!entry.written) {
                try dir.writeFile(io, .{ .sub_path = uri, .data = bytes });
                entry.written = true;
            }

            _ = image.object.orderedRemove("bufferView");
            try image.object.put(file_arena, "uri", .{ .string = uri });
            changed = true;
        }

        if (changed) {
            const shared = try rebuild(file_arena, &doc.root, doc.accessors, doc.views, doc.bin, false);
            try dir.writeFile(io, .{ .sub_path = name, .data = shared });
        }
    }
}

fn requiredEmbeddedImages(arena: Allocator, io: Io, dir: Io.Dir, name: []const u8, root: Value) ![]bool {
    const textures = items(root, "textures");
    const embedded = try arena.alloc(bool, items(root, "images").len);
    @memset(embedded, false);

    // gunart.surface reads MR from the packed sidecar or directly from the
    // GLB bytes. Its fallback must retain the embedded image.
    const stem = name[0 .. name.len - ".glb".len];
    for (items(root, "materials"), 1..) |material, i| {
        const pbr = field(material, "pbrMetallicRoughness") orelse continue;
        const mr = field(pbr, "metallicRoughnessTexture") orelse continue;
        const ti = index(field(mr, "index") orelse continue);
        if (ti >= textures.len) continue;

        const ii = index(field(textures[ti], "source") orelse continue);
        if (ii >= embedded.len) continue;

        const sidecar = try std.fmt.allocPrint(arena, "{s}.m{d}r.etc", .{ stem, i });
        dir.access(io, sidecar, .{}) catch {
            embedded[ii] = true;
        };
    }

    return embedded;
}

fn imageHash(bytes: []const u8) ImageHash {
    var hash: ImageHash = undefined;
    std.crypto.hash.sha2.Sha256.hash(bytes, &hash, .{});
    return hash;
}

fn imageBytes(doc: Doc, image: Value) ?[]const u8 {
    const view_idx = int(image, "bufferView") orelse return null;
    if (view_idx < 0 or view_idx >= doc.views.len or field(image, "uri") != null) return null;
    const mime = field(image, "mimeType") orelse return null;
    if (mime != .string or !std.mem.eql(u8, mime.string, "image/png")) return null;
    const view = doc.views[@intCast(view_idx)];
    if (view.stride != 0 or view.length < 64 * 1024) return null;
    const bytes = doc.bin[view.offset .. view.offset + view.length];
    return if (std.mem.startsWith(u8, bytes, png_signature)) bytes else null;
}

fn shareable(doc: Doc) bool {
    for (items(doc.root, "extensionsUsed")) |ext| {
        if (ext != .string or !std.mem.eql(u8, ext.string, "KHR_mesh_quantization")) return false;
    }

    // The rebuild path supports standard accessor, sparse and image views.
    for (items(doc.root, "bufferViews")) |view| {
        if (view != .object) return false;
        var keys = view.object.iterator();
        while (keys.next()) |key| {
            const supported = [_][]const u8{ "buffer", "byteOffset", "byteLength", "byteStride", "target" };
            for (supported) |candidate| {
                if (std.mem.eql(u8, key.key_ptr.*, candidate)) break;
            } else return false;
        }
    }

    return true;
}

fn dropTangents(arena: Allocator, doc: *Doc) !bool {
    const dead = try arena.alloc(bool, doc.accessors.len);
    var any = false;

    @memset(dead, false);

    for (doc.meshes) |*m| {
        for (items(m.*, "primitives")) |*p| {
            const attrs = p.object.getPtr("attributes") orelse continue;
            const t = attrs.object.get("TANGENT") orelse continue;
            const i = index(t);

            if (i >= dead.len) continue;

            dead[i] = true;
            _ = attrs.object.orderedRemove("TANGENT");
            any = true;
        }
    }

    if (!any) return false;

    for (doc.meshes) |m| {
        for (items(m, "primitives")) |p| {
            if (field(p, "attributes")) |attrs| {
                var it = attrs.object.iterator();

                while (it.next()) |e| {
                    const i = index(e.value_ptr.*);

                    if (i < dead.len) dead[i] = false;
                }
            }

            if (int(p, "indices")) |i| {
                if (i >= 0 and i < dead.len) dead[@intCast(i)] = false;
            }

            for (items(p, "targets")) |target| {
                var it = target.object.iterator();

                while (it.next()) |e| {
                    const i = index(e.value_ptr.*);

                    if (i < dead.len) dead[i] = false;
                }
            }
        }
    }

    for (items(doc.root, "skins")) |skin| {
        if (int(skin, "inverseBindMatrices")) |i| {
            if (i >= 0 and i < dead.len) dead[@intCast(i)] = false;
        }
    }

    for (items(doc.root, "animations")) |anim| {
        for (items(anim, "samplers")) |sampler| {
            for ([_][]const u8{ "input", "output" }) |key| {
                if (int(sampler, key)) |i| {
                    if (i >= 0 and i < dead.len) dead[@intCast(i)] = false;
                }
            }
        }
    }

    for (doc.accessors, items(doc.root, "accessors"), dead) |*a, *ja, d| {
        if (!d) continue;

        a.view = null;
        a.replaced = null;
        a.repacked = false;
        a.sparse = false;
        _ = ja.object.orderedRemove("bufferView");
        _ = ja.object.orderedRemove("byteOffset");
        _ = ja.object.orderedRemove("sparse");
    }

    return true;
}

fn parse(arena: Allocator, data: []const u8) !Doc {
    const glb = try readGlb(data);
    const root = try std.json.parseFromSliceLeaky(Value, arena, glb.json, .{});

    if (root != .object) return error.BadJson;
    if (items(root, "buffers").len != 1) return error.Buffers;
    if (field(items(root, "buffers")[0], "uri") != null) return error.ExternalBuffer;

    var doc: Doc = .{
        .root = root,
        .bin = glb.bin,
        .views = try arena.alloc(View, items(root, "bufferViews").len),
        .accessors = try arena.alloc(Accessor, items(root, "accessors").len),
        .meshes = items(root, "meshes"),
        .nodes = items(root, "nodes"),
    };

    for (items(root, "bufferViews"), doc.views) |jv, *v| {
        v.* = .{
            .offset = @intCast(int(jv, "byteOffset") orelse 0),
            .length = @intCast(int(jv, "byteLength") orelse 0),
            .stride = @intCast(int(jv, "byteStride") orelse 0),
        };

        if (v.offset + v.length > glb.bin.len) return error.OutOfRange;
    }

    for (items(root, "accessors"), doc.accessors) |ja, *a| {
        const t = field(ja, "type") orelse return error.BadAccessor;

        a.* = .{
            .view = if (int(ja, "bufferView")) |i| @intCast(i) else null,
            .offset = @intCast(int(ja, "byteOffset") orelse 0),
            .ctype = int(ja, "componentType") orelse return error.BadAccessor,
            .count = @intCast(int(ja, "count") orelse 0),
            .comps = if (t == .string) typeCount(t.string) else 0,
            .sparse = field(ja, "sparse") != null,
        };
    }

    try tagAccessors(&doc);

    return doc;
}

fn roleOf(name: []const u8) Role {
    if (std.mem.eql(u8, name, "POSITION")) return .position;
    if (std.mem.eql(u8, name, "NORMAL")) return .normal;
    if (std.mem.eql(u8, name, "TEXCOORD_0") or std.mem.eql(u8, name, "TEXCOORD_1")) return .texcoord;
    if (std.mem.eql(u8, name, "COLOR_0")) return .color;

    return .other;
}

fn tagAccessors(doc: *Doc) !void {
    for (doc.meshes, 0..) |m, mi| {
        for (items(m, "primitives")) |p| {
            const attrs = field(p, "attributes") orelse continue;

            if (attrs != .object) continue;

            var it = attrs.object.iterator();

            while (it.next()) |kv| {
                const ai = index(kv.value_ptr.*);

                if (ai >= doc.accessors.len) return error.BadAccessor;

                claim(&doc.accessors[ai], roleOf(kv.key_ptr.*), mi);
            }

            if (field(p, "indices")) |iv| {
                const ii = index(iv);

                if (ii >= doc.accessors.len) return error.BadAccessor;

                claim(&doc.accessors[ii], .index, mi);
            }
        }
    }
}

fn planMeshes(arena: Allocator, doc: *Doc) ![]?Quant {
    const animated = items(doc.root, "skins").len > 0 or items(doc.root, "animations").len > 0;
    const ok = try arena.alloc(bool, doc.meshes.len);
    const used = try arena.alloc(bool, doc.meshes.len);
    const quants = try arena.alloc(?Quant, doc.meshes.len);

    @memset(ok, !animated);
    @memset(used, false);
    @memset(quants, null);

    for (doc.nodes) |n| {
        const m = index(field(n, "mesh") orelse continue);

        if (m >= doc.meshes.len) return error.BadMesh;

        used[m] = true;

        if (field(n, "skin") != null) ok[m] = false;
    }

    for (doc.meshes, 0..) |m, mi| {
        for (items(m, "primitives")) |p| {
            if (field(p, "targets") != null or (int(p, "mode") orelse 4) != 4) ok[mi] = false;
        }

        if (ok[mi] and used[mi]) quants[mi] = try meshQuant(doc.accessors, doc.views, doc.bin, m);
    }

    return quants;
}

fn quantizeAccessors(arena: Allocator, doc: *Doc, quants: []const ?Quant) !void {
    for (doc.accessors) |*a| {
        if (a.sparse or a.view == null or a.role == .none or a.role == .other) continue;

        const r = try reader(a.*, doc.views, doc.bin);

        switch (a.role) {
            .position => {
                if (a.shared_mesh or a.ctype != float_type or a.comps != 3) continue;

                const q = quants[a.mesh.?] orelse continue;

                try quantPositions(arena, a, r, q);
            },
            .normal => {
                if ((a.ctype != float_type and a.ctype != i8_type) or a.comps != 3) continue;

                try quantNormals(arena, a, r);
            },
            .texcoord => {
                if (a.ctype != float_type or a.comps != 2) continue;

                try quantTexcoords(arena, a, r);
            },
            .color => {
                if (a.ctype != float_type and a.ctype != u16_type) continue;
                if (a.comps != 3 and a.comps != 4) continue;

                try quantColors(arena, a, r);
            },
            .index => {
                if (a.ctype != u32_type or a.comps != 1) continue;

                try shrinkIndices(arena, a, r);
            },
            else => {},
        }
    }
}

fn repackInterleaved(arena: Allocator, doc: *Doc) !void {
    const touched = try arena.alloc(bool, doc.views.len);

    @memset(touched, false);

    for (doc.accessors) |a| {
        if (a.replaced != null) touched[a.view.?] = true;
    }

    for (doc.accessors) |*a| {
        const vi = a.view orelse continue;

        if (a.replaced != null or a.sparse or !touched[vi] or doc.views[vi].stride == 0) continue;

        try repack(arena, a, try reader(a.*, doc.views, doc.bin));
    }
}

fn moveNodes(arena: Allocator, doc: *Doc, quants: []const ?Quant) !void {
    for (doc.nodes) |*n| {
        const m = index(field(n.*, "mesh") orelse continue);
        const q = quants[m] orelse continue;

        if (!positionsReplaced(doc.accessors, doc.meshes[m])) return error.PartialMesh;

        try applyQuant(arena, n, q);

        for (items(n.*, "children")) |c| {
            const ci = index(c);

            if (ci >= doc.nodes.len) return error.BadNode;

            try compensate(arena, &doc.nodes[ci], q);
        }
    }
}

fn anyReplaced(accessors: []const Accessor) bool {
    for (accessors) |a| {
        if (a.replaced != null) return true;
    }

    return false;
}

fn claim(a: *Accessor, role: Role, mesh: usize) void {
    if (a.role == .none) {
        a.role = role;
        a.mesh = mesh;

        return;
    }

    if (a.role != role) a.role = .other;
    if (a.mesh != mesh) a.shared_mesh = true;
}

fn positionsReplaced(accessors: []const Accessor, m: Value) bool {
    for (items(m, "primitives")) |p| {
        const attrs = field(p, "attributes") orelse return false;
        const pos = field(attrs, "POSITION") orelse return false;

        if (accessors[index(pos)].replaced == null) return false;
    }

    return true;
}

fn meshQuant(accessors: []const Accessor, views: []const View, bin: []const u8, m: Value) !?Quant {
    var lo: [3]f64 = @splat(std.math.inf(f64));
    var hi: [3]f64 = @splat(-std.math.inf(f64));

    for (items(m, "primitives")) |p| {
        const attrs = field(p, "attributes") orelse return null;
        const pos = field(attrs, "POSITION") orelse return null;
        const a = accessors[index(pos)];

        if (a.role != .position or a.shared_mesh or a.sparse or a.ctype != float_type or a.comps != 3 or a.view == null) return null;

        const r = try reader(a, views, bin);

        for (0..a.count) |k| {
            for (0..3) |c| {
                const v: f64 = r.get(k, c);

                if (!std.math.isFinite(v)) return null;

                lo[c] = @min(lo[c], v);
                hi[c] = @max(hi[c], v);
            }
        }
    }

    if (!std.math.isFinite(lo[0])) return null;

    var half: f64 = 0;
    var center: [3]f64 = undefined;

    for (0..3) |c| {
        center[c] = (lo[c] + hi[c]) / 2;
        half = @max(half, (hi[c] - lo[c]) / 2);
    }

    return .{ .center = center, .scale = if (half > 0) half / 32767.0 else 1 };
}

fn quantPositions(arena: Allocator, a: *Accessor, r: Reader, q: Quant) !void {
    const out = try arena.alloc(u8, a.count * 8);

    @memset(out, 0);

    for (0..a.count) |k| {
        for (0..3) |c| {
            const v = (@as(f64, r.get(k, c)) - q.center[c]) / q.scale;
            const i: i16 = @intFromFloat(std.math.clamp(@round(v), -32767, 32767));

            std.mem.writeInt(i16, out[k * 8 + c * 2 ..][0..2], i, .little);
        }
    }

    a.replaced = out;
    a.stride = 8;
    a.ctype = i16_type;
}

fn quantNormals(arena: Allocator, a: *Accessor, r: Reader) !void {
    const out = try arena.alloc(u8, a.count * 8);

    @memset(out, 0);

    for (0..a.count) |k| {
        const x = r.get(k, 0);
        const y = r.get(k, 1);
        const z = r.get(k, 2);
        const len = @sqrt(x * x + y * y + z * z);
        const inv: f32 = if (len > 0) 1 / len else 0;

        for ([_]f32{ x, y, z }, 0..) |v, c| {
            const i: i16 = @intFromFloat(std.math.clamp(@round(v * inv * 32767), -32767, 32767));

            std.mem.writeInt(i16, out[k * 8 + c * 2 ..][0..2], i, .little);
        }
    }

    a.replaced = out;
    a.stride = 8;
    a.ctype = i16_type;
}

fn quantTexcoords(arena: Allocator, a: *Accessor, r: Reader) !void {
    for (0..a.count) |k| {
        for (0..2) |c| {
            const v = r.get(k, c);

            if (!(v >= 0 and v <= 1)) return;
        }
    }

    const out = try arena.alloc(u8, a.count * 4);

    for (0..a.count) |k| {
        for (0..2) |c| {
            const v: u16 = @intFromFloat(@round(r.get(k, c) * 65535));

            std.mem.writeInt(u16, out[k * 4 + c * 2 ..][0..2], v, .little);
        }
    }

    a.replaced = out;
    a.stride = 4;
    a.ctype = u16_type;
}

fn quantColors(arena: Allocator, a: *Accessor, r: Reader) !void {
    const out = try arena.alloc(u8, a.count * 4);

    for (0..a.count) |k| {
        for (0..4) |c| {
            if (c >= a.comps) {
                out[k * 4 + c] = 255;

                continue;
            }

            const raw = r.get(k, c);
            const f: f32 = if (a.ctype == u16_type) (raw / 65535.0) * 255.0 else raw * 255.0;

            out[k * 4 + c] = @intFromFloat(std.math.clamp(f, 0, 255));
        }
    }

    a.replaced = out;
    a.stride = 4;
    a.ctype = u8_type;
    a.comps = 4;
}

fn repack(arena: Allocator, a: *Accessor, r: Reader) !void {
    const elem = componentSize(a.ctype) * a.comps;
    const stride = std.mem.alignForward(usize, elem, 4);
    const out = try arena.alloc(u8, a.count * stride);

    @memset(out, 0);

    for (0..a.count) |k| @memcpy(out[k * stride ..][0..elem], r.bin[r.base + k * r.stride ..][0..elem]);

    a.replaced = out;
    a.repacked = true;
    a.stride = stride;
}

fn shrinkIndices(arena: Allocator, a: *Accessor, r: Reader) !void {
    for (0..a.count) |k| {
        if (r.getIndex(k) > 65535) return;
    }

    const out = try arena.alloc(u8, a.count * 2);

    for (0..a.count) |k| std.mem.writeInt(u16, out[k * 2 ..][0..2], @intCast(r.getIndex(k)), .little);

    a.replaced = out;
    a.stride = 0;
    a.ctype = u16_type;
    a.target = element_buffer;
}

fn floats(arena: Allocator, xs: []const f64) !Value {
    var arr: std.json.Array = .init(arena);

    for (xs) |x| try arr.append(.{ .float = x });

    return .{ .array = arr };
}

fn vec(v: Value, key: []const u8, comptime n: usize, default: [n]f64) [n]f64 {
    const list = items(v, key);

    if (list.len != n) return default;

    var out: [n]f64 = undefined;

    for (list, &out) |x, *o| o.* = num(x);

    return out;
}

fn mul(a: [16]f64, b: [16]f64) [16]f64 {
    var out: [16]f64 = undefined;

    for (0..4) |col| {
        for (0..4) |row| {
            var s: f64 = 0;

            for (0..4) |k| s += a[k * 4 + row] * b[col * 4 + k];

            out[col * 4 + row] = s;
        }
    }

    return out;
}

fn quantMatrix(q: Quant) [16]f64 {
    return .{ q.scale, 0, 0, 0, 0, q.scale, 0, 0, 0, 0, q.scale, 0, q.center[0], q.center[1], q.center[2], 1 };
}

fn inverseQuantMatrix(q: Quant) [16]f64 {
    const s = 1 / q.scale;

    return .{ s, 0, 0, 0, 0, s, 0, 0, 0, 0, s, 0, -q.center[0] * s, -q.center[1] * s, -q.center[2] * s, 1 };
}

fn rotate(qr: [4]f64, v: [3]f64) [3]f64 {
    const u = [3]f64{ qr[0], qr[1], qr[2] };
    const w = qr[3];
    const t = [3]f64{
        2 * (u[1] * v[2] - u[2] * v[1]),
        2 * (u[2] * v[0] - u[0] * v[2]),
        2 * (u[0] * v[1] - u[1] * v[0]),
    };

    return .{
        v[0] + w * t[0] + (u[1] * t[2] - u[2] * t[1]),
        v[1] + w * t[1] + (u[2] * t[0] - u[0] * t[2]),
        v[2] + w * t[2] + (u[0] * t[1] - u[1] * t[0]),
    };
}

fn applyQuant(arena: Allocator, n: *Value, q: Quant) !void {
    if (field(n.*, "matrix") != null) {
        const m = vec(n.*, "matrix", 16, quantMatrix(.{ .center = @splat(0), .scale = 1 }));

        try n.object.put(arena, "matrix", try floats(arena, &mul(m, quantMatrix(q))));

        return;
    }

    const t = vec(n.*, "translation", 3, .{ 0, 0, 0 });
    const r = vec(n.*, "rotation", 4, .{ 0, 0, 0, 1 });
    const s = vec(n.*, "scale", 3, .{ 1, 1, 1 });
    const off = rotate(r, .{ s[0] * q.center[0], s[1] * q.center[1], s[2] * q.center[2] });

    try n.object.put(arena, "translation", try floats(arena, &.{ t[0] + off[0], t[1] + off[1], t[2] + off[2] }));
    try n.object.put(arena, "scale", try floats(arena, &.{ s[0] * q.scale, s[1] * q.scale, s[2] * q.scale }));
}

fn compensate(arena: Allocator, n: *Value, q: Quant) !void {
    if (field(n.*, "matrix") != null) {
        const m = vec(n.*, "matrix", 16, quantMatrix(.{ .center = @splat(0), .scale = 1 }));

        try n.object.put(arena, "matrix", try floats(arena, &mul(inverseQuantMatrix(q), m)));

        return;
    }

    const t = vec(n.*, "translation", 3, .{ 0, 0, 0 });
    const s = vec(n.*, "scale", 3, .{ 1, 1, 1 });
    const inv = 1 / q.scale;

    try n.object.put(arena, "translation", try floats(arena, &.{ (t[0] - q.center[0]) * inv, (t[1] - q.center[1]) * inv, (t[2] - q.center[2]) * inv }));
    try n.object.put(arena, "scale", try floats(arena, &.{ s[0] * inv, s[1] * inv, s[2] * inv }));
}

fn addName(arena: Allocator, root: *Value, key: []const u8, name: []const u8) !void {
    const list = field(root.*, key);

    if (list) |l| {
        if (l == .array) {
            for (l.array.items) |x| {
                if (x == .string and std.mem.eql(u8, x.string, name)) return;
            }
        }
    }

    var arr: std.json.Array = if (list) |l| (if (l == .array) l.array else .init(arena)) else .init(arena);

    try arr.append(.{ .string = name });
    try root.object.put(arena, key, .{ .array = arr });
}

fn markQuantized(arena: Allocator, root: *Value) !void {
    try addName(arena, root, "extensionsUsed", "KHR_mesh_quantization");
    try addName(arena, root, "extensionsRequired", "KHR_mesh_quantization");
}

fn textureRefs(v: Value, counts: []usize) void {
    switch (v) {
        .object => |o| {
            var it = o.iterator();

            while (it.next()) |kv| {
                if (std.mem.endsWith(u8, kv.key_ptr.*, "Texture") and kv.value_ptr.* == .object) {
                    if (int(kv.value_ptr.*, "index")) |i| {
                        if (i >= 0 and i < counts.len) counts[@intCast(i)] += 1;
                    }
                }

                textureRefs(kv.value_ptr.*, counts);
            }
        },
        .array => |a| for (a.items) |x| textureRefs(x, counts),
        else => {},
    }
}

fn remapTextures(v: *Value, map: []const ?usize) void {
    switch (v.*) {
        .object => |*o| {
            var it = o.iterator();

            while (it.next()) |kv| {
                if (std.mem.endsWith(u8, kv.key_ptr.*, "Texture") and kv.value_ptr.* == .object) {
                    if (int(kv.value_ptr.*, "index")) |i| {
                        if (i >= 0 and i < map.len) {
                            if (map[@intCast(i)]) |to| kv.value_ptr.object.putAssumeCapacity("index", .{ .integer = @intCast(to) });
                        }
                    }
                }

                remapTextures(kv.value_ptr, map);
            }
        },
        .array => |*a| for (a.items) |*x| remapTextures(x, map),
        else => {},
    }
}

const EtcSlot = struct { pbr: bool, key: []const u8, suffix: []const u8, shares_mr: bool = false };

const etc_slots = [_]EtcSlot{
    .{ .pbr = true, .key = "baseColorTexture", .suffix = "" },
    .{ .pbr = false, .key = "normalTexture", .suffix = "n" },
    .{ .pbr = true, .key = "metallicRoughnessTexture", .suffix = "r" },
    .{ .pbr = false, .key = "occlusionTexture", .suffix = "r", .shares_mr = true },
    .{ .pbr = false, .key = "emissiveTexture", .suffix = "e" },
};

fn validEtc(options: Options, arena: Allocator, path: []const u8) bool {
    const bytes = options.src.readFileAlloc(options.io, path, arena, .limited(32 * 1024 * 1024)) catch return false;
    if (bytes.len < 14 or !std.mem.eql(u8, bytes[0..4], "DFE2") or bytes[8] == 0 or bytes[8] > 16) return false;

    var w: usize = std.mem.readInt(u16, bytes[4..6], .little);
    var h: usize = std.mem.readInt(u16, bytes[6..8], .little);
    if (w < 4 or h < 4) return false;

    const block: usize = if (bytes[9] == 0) 8 else 16;
    var offset: usize = 10;

    for (0..bytes[8]) |_| {
        if (bytes.len - offset < 4) return false;

        const n = std.mem.readInt(u32, bytes[offset..][0..4], .little);
        offset += 4;

        if (n != ((w + 3) / 4) * ((h + 3) / 4) * block or n > bytes.len - offset) return false;

        offset += n;
        w = @max(4, w / 2);
        h = @max(4, h / 2);
    }

    return offset == bytes.len;
}

fn dropEtcImages(options: Options, arena: Allocator, root: *Value, rel: []const u8) !bool {
    const materials = items(root.*, "materials");
    const textures = items(root.*, "textures");
    const images = items(root.*, "images");

    if (textures.len == 0 or images.len == 0) return false;

    const refs = try arena.alloc(usize, textures.len);
    const covered = try arena.alloc(usize, textures.len);

    @memset(refs, 0);
    @memset(covered, 0);

    for (materials) |m| textureRefs(m, refs);

    const stem = rel[0 .. rel.len - 4];
    const guns = std.mem.startsWith(u8, rel, "guns/");
    const sword = std.mem.startsWith(u8, rel, "sword/");
    const strike = std.mem.startsWith(u8, rel, "cars/strike_");
    const drone = std.mem.startsWith(u8, rel, "cars/drone_");
    const tank = for ([_][]const u8{ "cars/battle_tank/", "cars/abrams/", "cars/predator/", "cars/rover/", "cars/t12/" }) |folder| {
        if (std.mem.startsWith(u8, rel, folder)) break true;
    } else false;
    const frontier_study = std.mem.startsWith(u8, rel, "props/frontier_study/");
    const authored_vehicle = drone or strike or tank;
    const frontier_section = std.mem.startsWith(u8, rel, "props/frontier_sections/") and
        !std.mem.endsWith(u8, rel, ".distant.glb");
    const has_etc = try arena.alloc([etc_slots.len]?usize, materials.len);

    for (materials, 0..) |m, i| {
        has_etc[i] = @splat(null);

        const mr = if (field(m, "pbrMetallicRoughness")) |pbr| (if (field(pbr, "metallicRoughnessTexture")) |t| int(t, "index") else null) else null;

        for (etc_slots, 0..) |slot, k| {
            const normal = std.mem.eql(u8, slot.key, "normalTexture");
            const added_normal = normal and (authored_vehicle or frontier_section or sword);
            const packed_mr = (strike or sword or tank) and std.mem.eql(u8, slot.suffix, "r");
            if (k > 0 and !guns and !(normal and frontier_study) and !added_normal and !drone and !tank and !packed_mr) continue;

            const holder = if (slot.pbr) field(m, "pbrMetallicRoughness") orelse continue else m;
            const ref = field(holder, slot.key) orelse continue;
            const ti = int(ref, "index") orelse continue;

            if (slot.shares_mr and (mr == null or ti != mr.?)) continue;

            const path = try std.fmt.allocPrint(arena, "{s}.m{d}{s}.etc", .{ stem, i + 1, slot.suffix });

            options.src.access(options.io, path, .{}) catch continue;

            if (ti >= 0 and ti < textures.len) {
                // Authored vehicle materials can share one uploaded normal
                // using the GLB texture index after ETC replacement.
                if (added_normal and (authored_vehicle or sword) and refs[@intCast(ti)] > 1) continue;
                if ((added_normal or packed_mr) and !validEtc(options, arena, path)) continue;
                covered[@intCast(ti)] += 1;
                has_etc[i][k] = @intCast(ti);
            }
        }
    }

    const drop_tex = try arena.alloc(bool, textures.len);
    var any = false;

    for (drop_tex, refs, covered) |*d, r, c| {
        d.* = r > 0 and r == c;
        any = any or d.*;
    }

    if (!any) return false;

    for (materials, has_etc) |*m, h| {
        for (etc_slots, h) |slot, maybe| {
            const ti = maybe orelse continue;

            if (!drop_tex[ti]) continue;

            const holder = if (slot.pbr) m.object.getPtr("pbrMetallicRoughness") orelse continue else m;

            _ = holder.object.orderedRemove(slot.key);
        }
    }

    const image_refs = try arena.alloc(usize, images.len);
    const image_keep = try arena.alloc(usize, images.len);

    @memset(image_refs, 0);
    @memset(image_keep, 0);

    for (textures, drop_tex) |t, d| {
        const src = int(t, "source") orelse continue;

        if (src < 0 or src >= images.len) continue;

        image_refs[@intCast(src)] += 1;

        if (!d) image_keep[@intCast(src)] += 1;
    }

    const tex_map = try arena.alloc(?usize, textures.len);
    const img_map = try arena.alloc(?usize, images.len);
    var new_tex: std.json.Array = .init(arena);
    var new_img: std.json.Array = .init(arena);

    for (images, image_refs, image_keep, img_map) |im, r, k, *map| {
        map.* = null;

        if (r > 0 and k == 0) continue;

        map.* = new_img.items.len;
        try new_img.append(im);
    }

    for (textures, drop_tex, tex_map) |t, d, *map| {
        map.* = null;

        if (d) continue;

        var copy = t;

        if (int(t, "source")) |src| {
            if (src >= 0 and src < images.len) {
                if (img_map[@intCast(src)]) |to| try copy.object.put(arena, "source", .{ .integer = @intCast(to) });
            }
        }

        map.* = new_tex.items.len;
        try new_tex.append(copy);
    }

    if (root.object.getPtr("materials")) |mats| remapTextures(mats, tex_map);

    try root.object.put(arena, "textures", .{ .array = new_tex });
    try root.object.put(arena, "images", .{ .array = new_img });

    if (new_tex.items.len == 0) _ = root.object.orderedRemove("textures");
    if (new_img.items.len == 0) _ = root.object.orderedRemove("images");
    if (items(root.*, "samplers").len > 0 and new_tex.items.len == 0) _ = root.object.orderedRemove("samplers");

    return true;
}

const Bin = struct {
    data: std.ArrayList(u8) = .empty,
    views: std.json.Array,
    seen: std.StringHashMapUnmanaged(usize) = .empty,

    fn add(b: *Bin, arena: Allocator, bytes: []const u8, stride: usize, target: ?i64) !usize {
        const key = try std.fmt.allocPrint(arena, "{d}:{d}:{x}", .{ stride, target orelse 0, std.hash.Wyhash.hash(0, bytes) });

        if (b.seen.get(key)) |i| {
            const v = b.views.items[i];
            const off: usize = @intCast(int(v, "byteOffset") orelse 0);

            if (std.mem.eql(u8, b.data.items[off .. off + bytes.len], bytes)) return i;
        }

        while (b.data.items.len % 4 != 0) try b.data.append(arena, 0);

        var v: ObjectMap = .empty;

        try v.put(arena, "buffer", .{ .integer = 0 });
        try v.put(arena, "byteOffset", .{ .integer = @intCast(b.data.items.len) });
        try v.put(arena, "byteLength", .{ .integer = @intCast(bytes.len) });

        if (stride != 0) try v.put(arena, "byteStride", .{ .integer = @intCast(stride) });
        if (target) |t| try v.put(arena, "target", .{ .integer = t });

        try b.data.appendSlice(arena, bytes);
        try b.views.append(.{ .object = v });
        try b.seen.put(arena, key, b.views.items.len - 1);

        return b.views.items.len - 1;
    }
};

fn rebuild(arena: Allocator, root: *Value, accessors: []Accessor, views: []const View, bin: []const u8, crunch_images: bool) ![]const u8 {
    const json_views = items(root.*, "bufferViews");
    const view_map = try arena.alloc(?usize, views.len);
    var out: Bin = .{ .views = .init(arena) };

    @memset(view_map, null);

    const keepView = struct {
        fn f(b: *Bin, a: Allocator, m: []?usize, vs: []const View, jv: []const Value, data: []const u8, i: usize) !usize {
            if (m[i]) |to| return to;

            const v = vs[i];
            const target = int(jv[i], "target");

            m[i] = try b.add(a, data[v.offset .. v.offset + v.length], v.stride, target);

            return m[i].?;
        }
    }.f;

    for (accessors, items(root.*, "accessors")) |*a, *ja| {
        if (a.replaced) |bytes| {
            const vi = try out.add(arena, bytes, a.stride, a.target);

            try ja.object.put(arena, "bufferView", .{ .integer = @intCast(vi) });
            _ = ja.object.orderedRemove("byteOffset");
            if (a.repacked) continue;

            try ja.object.put(arena, "componentType", .{ .integer = a.ctype });

            if (a.role == .position) {
                try ja.object.put(arena, "min", try boundsOf(arena, bytes, true));
                try ja.object.put(arena, "max", try boundsOf(arena, bytes, false));
            } else {
                _ = ja.object.orderedRemove("min");
                _ = ja.object.orderedRemove("max");
            }

            if (a.role == .normal or a.role == .texcoord or a.role == .color) try ja.object.put(arena, "normalized", .{ .bool = true });
            if (a.role == .color) try ja.object.put(arena, "type", .{ .string = "VEC4" });

            continue;
        }

        if (a.view) |vi| try ja.object.put(arena, "bufferView", .{ .integer = @intCast(try keepView(&out, arena, view_map, views, json_views, bin, vi)) });

        if (ja.object.getPtr("sparse")) |sp| {
            for ([_][]const u8{ "indices", "values" }) |k| {
                const part = sp.object.getPtr(k) orelse continue;
                const vi: usize = @intCast(int(part.*, "bufferView") orelse continue);

                try part.object.put(arena, "bufferView", .{ .integer = @intCast(try keepView(&out, arena, view_map, views, json_views, bin, vi)) });
            }
        }
    }

    if (root.object.getPtr("images")) |imgs| {
        if (imgs.* == .array) {
            for (imgs.array.items) |*im| {
                const vi: usize = @intCast(int(im.*, "bufferView") orelse continue);

                if (vi >= views.len) {
                    _ = im.object.orderedRemove("bufferView");

                    continue;
                }

                const v = views[vi];
                const bytes = bin[v.offset .. v.offset + v.length];
                const smaller = if (crunch_images) png.crunch(arena, bytes) catch null else null;
                const to = if (smaller) |crunched| try out.add(arena, crunched, 0, null) else try keepView(&out, arena, view_map, views, json_views, bin, vi);

                try im.object.put(arena, "bufferView", .{ .integer = @intCast(to) });
            }
        }
    }

    while (out.data.items.len % 4 != 0) try out.data.append(arena, 0);

    try root.object.put(arena, "bufferViews", .{ .array = out.views });

    const buffers = root.object.getPtr("buffers").?;

    try buffers.array.items[0].object.put(arena, "byteLength", .{ .integer = @intCast(out.data.items.len) });

    if (out.data.items.len == 0) {
        _ = root.object.orderedRemove("buffers");
        _ = root.object.orderedRemove("bufferViews");
    }

    var json = try std.json.Stringify.valueAlloc(arena, root.*, .{});

    while (json.len % 4 != 0) {
        json = try std.mem.concat(arena, u8, &.{ json, " " });
    }

    const has_bin = out.data.items.len > 0;
    const total = 12 + 8 + json.len + if (has_bin) 8 + out.data.items.len else 0;
    var file: std.ArrayList(u8) = try .initCapacity(arena, total);

    file.appendSliceAssumeCapacity("glTF");
    try put32(&file, arena, 2);
    try put32(&file, arena, @intCast(total));
    try put32(&file, arena, @intCast(json.len));
    try put32(&file, arena, 0x4E4F534A);
    try file.appendSlice(arena, json);

    if (has_bin) {
        try put32(&file, arena, @intCast(out.data.items.len));
        try put32(&file, arena, 0x004E4942);
        try file.appendSlice(arena, out.data.items);
    }

    return file.items;
}

fn put32(list: *std.ArrayList(u8), gpa: Allocator, v: u32) !void {
    var b: [4]u8 = undefined;

    std.mem.writeInt(u32, &b, v, .little);
    try list.appendSlice(gpa, &b);
}

fn boundsOf(arena: Allocator, bytes: []const u8, low: bool) !Value {
    var m: [3]f64 = @splat(if (low) 32767 else -32767);
    var k: usize = 0;

    while (k + 8 <= bytes.len) : (k += 8) {
        for (0..3) |c| {
            const v: f64 = @floatFromInt(std.mem.readInt(i16, bytes[k + c * 2 ..][0..2], .little));

            m[c] = if (low) @min(m[c], v) else @max(m[c], v);
        }
    }

    var arr: std.json.Array = .init(arena);

    for (m) |x| try arr.append(.{ .integer = @intFromFloat(x) });

    return .{ .array = arr };
}
