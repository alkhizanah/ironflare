const std = @import("std");
const builtin = @import("builtin");
const rl = @import("raylib");
const pack = @import("pack.zig");
const assets = @import("assets.zig");
const jobs = @import("jobs.zig");

extern fn stbi_load_from_memory(buffer: [*]const u8, len: c_int, w: *c_int, h: *c_int, channels: *c_int, want: c_int) ?[*]u8;

const gpa = std.heap.c_allocator;
const io = std.Io.Threaded.global_single_threaded.io();
const lists = if (assets.mobile) @embedFile("loads/phone.txt") else @embedFile("loads/desktop.txt");
const max_held: usize = if (assets.mobile) 64 << 20 else 512 << 20;
const max_hands = 8;
const kit_mark = '*';

const State = enum(u8) { waiting, busy, ready, gone };

const Item = struct {
    path: [:0]u8,
    full: [:0]u8,
    state: std.atomic.Value(State) = .init(.waiting),
    data: ?[]u8 = null,
    uses: u32 = 1,
};

var mutex: std.Io.Mutex = .init;
var items: std.ArrayList(*Item) = .empty;
var known: std.StringHashMapUnmanaged(*Item) = .empty;
var next: usize = 0;
var held: usize = 0;
var hands: usize = 0;
var closing = false;
var main_thread: ?std.Thread.Id = null;

var tally: struct { ready: u32 = 0, waited: u32 = 0, late: u32 = 0, unknown: u32 = 0, spare: u32 = 0, wait: f64 = 0 } = .{};

var label_buf: [64]u8 = undefined;
var label: []const u8 = "";
var recording: ?bool = null;
var record: std.ArrayList(u8) = .empty;
var record_label: [64]u8 = undefined;
var record_label_len: usize = 0;

pub fn install() void {
    main_thread = std.Thread.getCurrentId();
}

pub const Tag = struct {
    buf: [64]u8,
    len: usize,

    pub fn end(t: Tag) void {
        @memcpy(label_buf[0..t.len], t.buf[0..t.len]);
        label = label_buf[0..t.len];
    }
};

pub fn tag(comptime format: []const u8, args: anytype) Tag {
    var before: Tag = .{ .buf = undefined, .len = label.len };

    @memcpy(before.buf[0..label.len], label);
    label = std.fmt.bufPrint(&label_buf, format, args) catch "";

    return before;
}

fn section(comptime format: []const u8, args: anytype) ?[]const u8 {
    var name_buf: [66]u8 = undefined;
    const name = std.fmt.bufPrint(&name_buf, "\n@" ++ format ++ "\n", args) catch return null;
    const from = if (std.mem.startsWith(u8, lists, name[1..])) name.len - 1 else name.len + (std.mem.indexOf(u8, lists, name) orelse return null);
    const rest = lists[from..];

    return rest[0 .. std.mem.indexOfScalar(u8, rest, '@') orelse rest.len];
}

pub fn start(comptime format: []const u8, args: anytype) void {
    if (!enabled()) return;

    var it = std.mem.tokenizeScalar(u8, section(format, args) orelse return, '\n');

    mutex.lockUncancelable(io);

    while (it.next()) |line| queue(line) catch break;

    mutex.unlock(io);
    hire();
}

pub fn settled(comptime format: []const u8, args: anytype) bool {
    if (!enabled()) return true;

    var it = std.mem.tokenizeScalar(u8, section(format, args) orelse return true, '\n');

    mutex.lockUncancelable(io);

    defer mutex.unlock(io);

    while (it.next()) |line| {
        const item = known.get(line) orelse continue;

        switch (item.state.load(.acquire)) {
            .waiting, .busy => return false,
            .ready, .gone => {},
        }
    }

    return true;
}

fn enabled() bool {
    return jobs.enabled and !recorded();
}

fn queue(line: []const u8) !void {
    if (known.get(line)) |item| {
        if (item.state.load(.acquire) != .gone) {
            item.uses += 1;

            return;
        }
    }

    const item = try gpa.create(Item);

    var buf: [1024]u8 = undefined;
    const full = if (line[0] == kit_mark) assets.dir(&buf, line[1..]) else assets.file(&buf, line);

    item.* = .{ .path = try gpa.dupeSentinel(u8, line, 0), .full = try gpa.dupeSentinel(u8, full, 0) };
    try items.append(gpa, item);
    try known.put(gpa, item.path, item);
}

fn hire() void {
    const cpus = std.Thread.getCpuCount() catch 1;
    const wanted = @min(max_hands, if (assets.mobile) @max(cpus, 3) - 2 else @max(cpus, 2) - 1);

    mutex.lockUncancelable(io);

    defer mutex.unlock(io);

    closing = false;

    while (hands < wanted and next < items.items.len) {
        const hand = std.Thread.spawn(.{ .stack_size = 2 * 1024 * 1024 }, work, .{}) catch return;

        hand.detach();
        hands += 1;
    }
}

fn nap() void {
    rl.WaitTime(0.0004);
}

fn work() void {
    jobs.background();

    while (true) {
        mutex.lockUncancelable(io);

        if (closing or next >= items.items.len) {
            hands -= 1;
            mutex.unlock(io);

            return;
        }

        if (held > max_held) {
            mutex.unlock(io);
            nap();

            continue;
        }

        const item = items.items[next];

        next += 1;

        if (item.state.load(.acquire) != .waiting) {
            mutex.unlock(io);

            continue;
        }

        item.state.store(.busy, .release);
        mutex.unlock(io);

        const data = fetch(item.path, item.full);

        mutex.lockUncancelable(io);
        item.data = data;
        held += if (data) |d| d.len else 0;
        item.state.store(.ready, .release);
        mutex.unlock(io);
    }
}

fn fetch(path: []const u8, full: [:0]const u8) ?[]u8 {
    if (path[0] == kit_mark) return pack.unpackKit(full);

    const raw = pack.fetchLoose(full) orelse return null;
    const painted = if (std.mem.endsWith(u8, path, ".glb"))
        openPictures(raw)
    else if (std.mem.endsWith(u8, path, ".png") or std.mem.endsWith(u8, path, ".jpg"))
        openPicture(raw)
    else
        null;

    if (painted) |data| {
        rl.MemFree(raw.ptr);

        return data;
    }

    return raw;
}

pub fn take(path: []const u8) ?[]u8 {
    return claim(assets.relative(path));
}

pub fn takeKit(dir: []const u8) ?[]u8 {
    var buf: [512]u8 = undefined;
    const name = std.fmt.bufPrint(&buf, "{c}{s}", .{ kit_mark, assets.relative(dir) }) catch return null;

    return claim(name);
}

fn claim(name: []const u8) ?[]u8 {
    mutex.lockUncancelable(io);

    if (known.count() == 0) {
        mutex.unlock(io);

        return null;
    }

    const item = known.get(name) orelse {
        tally.unknown += 1;
        mutex.unlock(io);

        return null;
    };

    switch (item.state.load(.acquire)) {
        .gone => {
            mutex.unlock(io);

            return null;
        },
        .waiting => {
            item.state.store(.gone, .release);
            tally.late += 1;
            mutex.unlock(io);

            return null;
        },
        .busy => {
            tally.waited += 1;
            mutex.unlock(io);

            const from = rl.GetTime();
            const drawing = std.Thread.getCurrentId() == main_thread;

            while (item.state.load(.acquire) == .busy) {
                if (drawing) assets.pace();

                nap();
            }

            mutex.lockUncancelable(io);
            tally.wait += rl.GetTime() - from;
        },
        .ready => tally.ready += 1,
    }

    defer mutex.unlock(io);

    const data = item.data orelse return null;

    if (item.uses > 1) {
        item.uses -= 1;

        const len = modelLength(data);
        const copy: [*]u8 = @ptrCast(rl.MemAlloc(@intCast(@max(len, 1))) orelse return null);

        @memcpy(copy[0..len], data[0..len]);

        return copy[0..len];
    }

    held -= data.len;
    item.data = null;
    item.state.store(.gone, .release);

    return data;
}

pub fn finish() void {
    if (recorded()) return saveRecord();

    mutex.lockUncancelable(io);
    closing = true;
    mutex.unlock(io);

    while (true) {
        mutex.lockUncancelable(io);

        const left = hands;

        mutex.unlock(io);

        if (left == 0) break;

        assets.pace();
        nap();
    }

    for (items.items) |item| {
        if (item.data) |data| {
            tally.spare += 1;
            rl.MemFree(data.ptr);
        }

        gpa.free(item.path);
        gpa.free(item.full);
        gpa.destroy(item);
    }

    if (items.items.len > 0) {
        var line: [200]u8 = undefined;
        const text = std.fmt.bufPrintSentinel(&line, "AHEAD: {d} ready, {d} waited {d:.2} s, {d} late, {d} not listed, {d} not used", .{ tally.ready, tally.waited, tally.wait, tally.late, tally.unknown, tally.spare }, 0) catch "";

        rl.TraceLog(rl.LOG_INFO, "%s", text.ptr);
    }

    items.clearAndFree(gpa);
    known.clearAndFree(gpa);
    tally = .{};
    next = 0;
    held = 0;
}

pub fn recorded() bool {
    return recording orelse {
        const on = (@import("walkcam.zig").setting("DF_LOADRECORD", "debug.df.loadrecord") orelse 0) > 0;

        recording = on;

        return on;
    };
}

pub fn note(path: []const u8, kit: bool) void {
    if (label.len == 0 or !recorded()) return;

    mutex.lockUncancelable(io);

    defer mutex.unlock(io);

    if (!std.mem.eql(u8, label, record_label[0..record_label_len])) {
        @memcpy(record_label[0..label.len], label);
        record_label_len = label.len;
        record.print(gpa, "@{s}\n", .{label}) catch return;
    }

    record.print(gpa, "{s}{s}\n", .{ if (kit) "*" else "", assets.relative(path) }) catch return;
}

fn saveRecord() void {
    var it = std.mem.splitScalar(u8, record.items, '\n');

    while (it.next()) |line| {
        if (line.len > 0) rl.TraceLog(rl.LOG_INFO, "LOADLIST %.*s", @as(c_int, @intCast(line.len)), line.ptr);
    }

    record.clearRetainingCapacity();
    record_label_len = 0;
}

fn modelLength(data: []const u8) usize {
    if (data.len < 12 or !std.mem.eql(u8, data[0..4], "glTF")) return data.len;

    return @min(data.len, std.mem.readInt(u32, data[8..12], .little));
}

const Picture = struct { head: [64]u8, head_len: usize, pixels: []u8 };

const plain_mark = "PIXELS32";
const plain_head = 16;

pub fn plainPicture(bytes: []const u8) ?rl.Image {
    if (bytes.len < plain_head or !std.mem.eql(u8, bytes[0..plain_mark.len], plain_mark)) return null;

    return .{
        .data = @constCast(bytes.ptr + plain_head),
        .width = @intCast(std.mem.readInt(u32, bytes[8..12], .little)),
        .height = @intCast(std.mem.readInt(u32, bytes[12..16], .little)),
        .mipmaps = 1,
        .format = rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8,
    };
}

fn plainLength(p: Picture) ?usize {
    if (!std.mem.startsWith(u8, &p.head, "P6")) return null;

    return plain_head + p.pixels.len / 3 * 4;
}

fn writePlain(out: []u8, p: Picture) void {
    var words = std.mem.tokenizeAny(u8, p.head[0..p.head_len], " \n");

    _ = words.next();

    const w = std.fmt.parseInt(u32, words.next().?, 10) catch unreachable;
    const h = std.fmt.parseInt(u32, words.next().?, 10) catch unreachable;

    @memcpy(out[0..plain_mark.len], plain_mark);
    std.mem.writeInt(u32, out[8..12], w, .little);
    std.mem.writeInt(u32, out[12..16], h, .little);

    for (0..p.pixels.len / 3) |i| out[plain_head + i * 4 ..][0..4].* = p.pixels[i * 3 ..][0..3].* ++ [1]u8{255};
}

fn deferredPictures(root: std.json.Value) u32 {
    const materials = root.object.get("materials") orelse return 0;
    const textures = root.object.get("textures") orelse return 0;

    if (materials != .array or textures != .array) return 0;

    var late: u32 = 0;
    var early: u32 = 0;

    for (materials.array.items) |material| {
        if (material != .object) continue;

        for ([_][]const u8{ "normalTexture", "occlusionTexture", "emissiveTexture" }) |name| early |= pictureBit(textures, slotIndex(material, name));

        if (material.object.get("pbrMetallicRoughness")) |pbr| {
            for ([_][]const u8{ "baseColorTexture", "metallicRoughnessTexture" }) |name| early |= pictureBit(textures, slotIndex(pbr, name));
        }

        const extras = material.object.get("extras") orelse continue;

        if (extras != .object) continue;

        const refs = extras.object.get("ironflareMaps") orelse continue;

        if (refs != .array or refs.array.items.len != 4) continue;

        for (refs.array.items[0..3]) |ref| late |= pictureBit(textures, whole(ref));
    }

    return late & ~early;
}

fn slotIndex(owner: std.json.Value, name: []const u8) ?usize {
    if (owner != .object) return null;

    const slot = owner.object.get(name) orelse return null;

    return if (slot == .object) whole(slot.object.get("index")) else null;
}

fn pictureBit(textures: std.json.Value, index: ?usize) u32 {
    const i = index orelse return 0;

    if (i >= textures.array.items.len or textures.array.items[i] != .object) return 0;

    const source = whole(textures.array.items[i].object.get("source")) orelse return 0;

    return if (source < 32) @as(u32, 1) << @intCast(source) else 0;
}

fn unpackPicture(bytes: []const u8) ?Picture {
    var w: c_int = 0;
    var h: c_int = 0;
    var channels: c_int = 0;
    const raw: [*]u8 = if (std.mem.startsWith(u8, bytes, "IFV3") or std.mem.startsWith(u8, bytes, "IFV4")) blk: {
        const image = rl.LoadImageFromMemory(".png", bytes.ptr, @intCast(bytes.len));
        w = image.width;
        h = image.height;
        channels = if (image.format == rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8) 4 else 3;
        break :blk @ptrCast(image.data orelse return null);
    } else stbi_load_from_memory(bytes.ptr, @intCast(bytes.len), &w, &h, &channels, 0) orelse return null;
    const size = @as(usize, @intCast(w)) * @as(usize, @intCast(h)) * @as(usize, @intCast(channels));
    var out: Picture = .{ .head = undefined, .head_len = 0, .pixels = raw[0..size] };

    switch (channels) {
        1, 3 => out.head_len = (std.fmt.bufPrint(&out.head, "P{c}\n{d} {d}\n255\n", .{ @as(u8, if (channels == 1) '5' else '6'), w, h }) catch unreachable).len,
        4 => {
            var solid = false;

            for (0..size / 4) |i| {
                const p = out.pixels[i * 4 ..][0..4];

                std.mem.swap(u8, &p[0], &p[2]);
                solid = solid or p[3] != 0;
            }

            if (!solid) {
                rl.MemFree(raw);

                return null;
            }

            @memset(out.head[0..54], 0);
            @memcpy(out.head[0..2], "BM");
            std.mem.writeInt(u32, out.head[2..6], @intCast(54 + size), .little);
            std.mem.writeInt(u32, out.head[10..14], 54, .little);
            std.mem.writeInt(u32, out.head[14..18], 40, .little);
            std.mem.writeInt(i32, out.head[18..22], w, .little);
            std.mem.writeInt(i32, out.head[22..26], -h, .little);
            std.mem.writeInt(u16, out.head[26..28], 1, .little);
            std.mem.writeInt(u16, out.head[28..30], 32, .little);
            out.head_len = 54;
        },
        else => {
            rl.MemFree(raw);

            return null;
        },
    }

    return out;
}

fn openPicture(bytes: []const u8) ?[]u8 {
    const picture = unpackPicture(bytes) orelse return null;

    defer rl.MemFree(picture.pixels.ptr);

    const len = picture.head_len + picture.pixels.len;
    const out: [*]u8 = @ptrCast(rl.MemAlloc(@intCast(len)) orelse return null);

    @memcpy(out[0..picture.head_len], picture.head[0..picture.head_len]);
    @memcpy(out[picture.head_len..len], picture.pixels);

    return out[0..len];
}

fn whole(v: ?std.json.Value) ?usize {
    const n = v orelse return null;

    return if (n == .integer and n.integer >= 0) @intCast(n.integer) else null;
}

fn openPictures(glb: []const u8) ?[]u8 {
    if (glb.len < 28 or !std.mem.eql(u8, glb[0..4], "glTF") or !std.mem.eql(u8, glb[16..20], "JSON")) return null;

    const json_len = std.mem.readInt(u32, glb[12..16], .little);
    const bin_at = 20 + @as(usize, json_len) + 8;

    if (bin_at > glb.len) return null;

    const bin = glb[bin_at..];

    if (std.mem.indexOf(u8, glb[20..][0..json_len], "\"images\"") == null) return null;

    var arena = std.heap.ArenaAllocator.init(std.heap.page_allocator);

    defer arena.deinit();

    const a = arena.allocator();
    const root = std.json.parseFromSliceLeaky(std.json.Value, a, glb[20..][0..json_len], .{}) catch return null;

    if (root != .object) return null;

    const images = root.object.get("images") orelse return null;
    const views = root.object.get("bufferViews") orelse return null;
    const buffers = root.object.get("buffers") orelse return null;

    if (images != .array or views != .array or buffers != .array or buffers.array.items.len != 1) return null;

    var pictures: [32]Picture = undefined;
    var spots: [32]usize = undefined;
    var plain: [32]bool = undefined;
    var owners: [32]*std.json.Value = undefined;
    var n: usize = 0;
    var size = std.mem.alignForward(usize, bin.len, 4);
    const late = deferredPictures(root);

    defer for (pictures[0..n]) |p| rl.MemFree(p.pixels.ptr);

    for (images.array.items, 0..) |image, at| {
        if (n == pictures.len or image != .object) break;

        const view_index = whole(image.object.get("bufferView")) orelse continue;

        if (view_index >= views.array.items.len) continue;

        const view = &views.array.items[view_index];

        if (view.* != .object or view.object.get("byteStride") != null) continue;

        const from = whole(view.object.get("byteOffset")) orelse 0;
        const len = whole(view.object.get("byteLength")) orelse continue;

        if (from + len > bin.len) continue;

        const picture = unpackPicture(bin[from..][0..len]) orelse continue;

        pictures[n] = picture;
        plain[n] = at < 32 and late >> @intCast(at) & 1 != 0 and plainLength(picture) != null;
        owners[n] = view;
        n += 1;
    }

    var model_size = size;

    for ([_]bool{ false, true }) |last| {
        for (pictures[0..n], plain[0..n], owners[0..n], spots[0..n]) |p, late_one, view, *spot| {
            if (late_one != last) continue;

            const full = if (late_one) plainLength(p).? else p.head_len + p.pixels.len;

            spot.* = size;
            view.object.put(a, "byteOffset", .{ .integer = @intCast(size) }) catch return null;
            view.object.put(a, "byteLength", .{ .integer = @intCast(full) }) catch return null;
            size = std.mem.alignForward(usize, size + full, 4);
        }

        if (!last) model_size = size;
    }

    if (n == 0 or buffers.array.items[0] != .object) return null;

    buffers.array.items[0].object.put(a, "byteLength", .{ .integer = @intCast(model_size) }) catch return null;

    const text = std.json.Stringify.valueAlloc(a, root, .{}) catch return null;
    const text_len = std.mem.alignForward(usize, text.len, 4);
    const start_bin = 20 + text_len + 8;
    const total = start_bin + size;
    const out: [*]u8 = @ptrCast(rl.MemAlloc(@intCast(total)) orelse return null);

    @memcpy(out[0..8], glb[0..8]);
    std.mem.writeInt(u32, out[8..12], @intCast(start_bin + model_size), .little);
    std.mem.writeInt(u32, out[12..16], @intCast(text_len), .little);
    @memcpy(out[16..20], "JSON");
    @memcpy(out[20..][0..text.len], text);
    @memset(out[20 + text.len .. 20 + text_len], ' ');
    std.mem.writeInt(u32, out[20 + text_len ..][0..4], @intCast(model_size), .little);
    @memcpy(out[24 + text_len ..][0..4], "BIN\x00");
    @memcpy(out[start_bin..][0..bin.len], bin);

    for (pictures[0..n], spots[0..n], plain[0..n]) |p, at, late_one| {
        if (late_one) {
            writePlain(out[start_bin + at ..][0..plainLength(p).?], p);

            continue;
        }

        @memcpy(out[start_bin + at ..][0..p.head_len], p.head[0..p.head_len]);
        @memcpy(out[start_bin + at + p.head_len ..][0..p.pixels.len], p.pixels);
    }

    return out[0..total];
}
