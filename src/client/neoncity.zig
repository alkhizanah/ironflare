const std = @import("std");
const shared = @import("shared");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const assets = @import("assets.zig");
const pack = @import("pack.zig");
const etc = @import("etc.zig");
const gfx = @import("gfx.zig");
const gl = @import("skygl.zig");
const occlude = @import("occlude.zig");
const pvs = @import("pvs.zig");
const strain = @import("strain.zig");
const kit = @import("neoncity/kit.zig");
const dress = @import("neoncity/dress.zig");
const weld = @import("neoncity/weld.zig");
const glows = @import("neoncity/glow.zig");
const streak = @import("neoncity/streak.zig");

const Vec3 = shared.math.Vec3;
const vec = shared.math.vec;
const gpa = std.heap.c_allocator;
const Mood = shared.environment.Id;
const phone = assets.mobile;

const Part = struct { list: gl.Id = 0, vertices: gl.Id = 0, indices: gl.Id = 0, count: u32 = 0 };
const Shape = struct { parts: []Part = &.{}, lo: Vec3 = .{}, hi: Vec3 = .{}, tris: u32 = 0 };
const Block = struct { near: Shape = .{}, mid: Shape = .{}, far: Shape = .{}, at: Vec3 = .{}, outer: bool = false };

const nx = 128;
const ny = 32;
const nz = 128;
const low = vec(-64, -3, -64);
const top_light: f32 = 6;

const Slot = struct {
    const skin = 0;
    const relief = 1;
    const lamps = 2;
    const mirror = 3;
    const pools = 4;
    const fine = 5;
    const lean = 6;
    const store = 7;
};

const fields = .{ "mvp", "shift", "eye", "moon", "skyHigh", "skyLow", "zenith", "horizon", "moonColor", "cloud", "fog", "gain", "heaven", "wet", "clock", "rayAt", "rayOut", "rayHue" };

const Program = struct {
    id: gl.Id = 0,
    at: [fields.len]c_int = @splat(-1),

    fn spot(p: *const Program, comptime name: []const u8) c_int {
        inline for (fields, 0..) |f, i| {
            if (comptime std.mem.eql(u8, f, name)) return p.at[i];
        }

        @compileError("unknown uniform " ++ name);
    }
};

const HaloNames = struct { mvp: c_int = -1, eye: c_int = -1, gain: c_int = -1, lamps: c_int = -1, clock: c_int = -1 };

pub const Look = struct {
    high: [3]f32 = .{ 0.020, 0.023, 0.064 },
    low: [3]f32 = .{ 0.021, 0.014, 0.036 },
    moon: [3]f32 = .{ 0.034, 0.050, 0.125 },
    zenith: [3]f32 = .{ 0.004, 0.013, 0.040 },
    horizon: [3]f32 = .{ 0.008, 0.085, 0.100 },
    cloud: [3]f32 = .{ 0.030, 0.075, 0.095 },
    fog: [4]f32 = .{ 0.010, 0.027, 0.050, 0.0115 },
    lamps: f32 = 1.85,
    glow: f32 = 5.9,
    wet: f32 = 0.35,
    halo: f32 = 1,
    stars: f32 = 0.6,
    cover: f32 = 0.55,
    disc: f32 = 0,
    show: f32 = 0,
};

pub var mood: Mood = .midday;

var blocks: []Block = &.{};
var tram: Shape = .{};
var volume: []u8 = &.{};
var volume_tex: gl.Id = 0;
var skin_tex: gl.Id = 0;
var relief_tex: gl.Id = 0;
var specks_tex: gl.Id = 0;
var store_tex: gl.Id = 0;
var mirror_tex: gl.Id = 0;
var pools_tex: gl.Id = 0;
var fine_tex: [2]gl.Id = .{ 0, 0 };
var city: Program = .{};
var pond: Program = .{};
var outline: Program = .{};
var heavens: Program = .{};
var water: Part = .{};
var dome: Part = .{};
var halo_program: gl.Id = 0;
var halo_names: HaloNames = .{};
var halo: Part = .{};
var walls: std.ArrayList(occlude.Box) = .empty;
pub var drawn: u32 = 0;
pub var triangles: u64 = 0;

extern fn glColorMask(r: u8, g: u8, b: u8, a: u8) callconv(.c) void;

pub fn active() bool {
    return shared.terrain.current == .neon;
}

pub fn look() Look {
    return switch (mood) {
        .midday => .{},
        .moonlight => .{ .high = .{ 0.014, 0.023, 0.060 }, .low = .{ 0.011, 0.012, 0.026 }, .wet = 0.18, .zenith = .{ 0.003, 0.010, 0.060 }, .horizon = .{ 0.004, 0.060, 0.105 }, .cloud = .{ 0.030, 0.045, 0.105 }, .moon = .{ 0.10, 0.15, 0.34 }, .fog = .{ 0.006, 0.018, 0.044, 0.005 }, .stars = 1, .cover = 0.35, .disc = 1 },
        .golden_hour => .{ .high = .{ 0.150, 0.069, 0.115 }, .low = .{ 0.084, 0.034, 0.044 }, .moon = .{ 0.34, 0.10, 0.10 }, .zenith = .{ 0.030, 0.022, 0.150 }, .horizon = .{ 0.44, 0.090, 0.150 }, .cloud = .{ 0.62, 0.110, 0.260 }, .fog = .{ 0.110, 0.037, 0.052, 0.010 }, .wet = 0.13, .stars = 0.15, .cover = 0.6 },
        .dawn => .{ .high = .{ 0.155, 0.190, 0.290 }, .low = .{ 0.074, 0.055, 0.098 }, .moon = .{ 0.22, 0.13, 0.20 }, .zenith = .{ 0.022, 0.060, 0.215 }, .horizon = .{ 0.30, 0.190, 0.290 }, .cloud = .{ 0.42, 0.150, 0.340 }, .fog = .{ 0.093, 0.090, 0.145, 0.012 }, .lamps = 1.7, .glow = 5.5, .wet = 0.27, .stars = 0.1, .cover = 0.5 },
        .overcast => .{ .low = .{ 0.025, 0.033, 0.047 }, .high = .{ 0.055, 0.072, 0.092 }, .moon = .{ 0.012, 0.018, 0.050 }, .zenith = .{ 0.010, 0.018, 0.062 }, .horizon = .{ 0.020, 0.075, 0.110 }, .cloud = .{ 0.075, 0.100, 0.135 }, .fog = .{ 0.042, 0.059, 0.077, 0.018 }, .wet = 0.29, .stars = 0, .cover = 0.95 },
        .rainy => .{ .high = .{ 0.017, 0.049, 0.078 }, .low = .{ 0.010, 0.018, 0.028 }, .moon = .{ 0.014, 0.024, 0.066 }, .zenith = .{ 0.006, 0.014, 0.056 }, .horizon = .{ 0.008, 0.078, 0.112 }, .cloud = .{ 0.026, 0.074, 0.118 }, .fog = .{ 0.010, 0.044, 0.071, 0.018 }, .lamps = 1.95, .wet = 1, .halo = 1.5, .stars = 0, .cover = 1 },
        .aurora => .{ .high = .{ 0.017, 0.105, 0.112 }, .low = .{ 0.012, 0.016, 0.052 }, .moon = .{ 0.030, 0.120, 0.20 }, .zenith = .{ 0.002, 0.024, 0.085 }, .horizon = .{ 0.004, 0.130, 0.130 }, .cloud = .{ 0.05, 0.040, 0.20 }, .fog = .{ 0.003, 0.070, 0.064, 0.009 }, .wet = 0.28, .stars = 1, .cover = 0.25, .show = 1 },
        .galaxy => .{ .high = .{ 0.061, 0.033, 0.145 }, .low = .{ 0.024, 0.010, 0.056 }, .moon = .{ 0.070, 0.060, 0.24 }, .zenith = .{ 0.012, 0.010, 0.095 }, .horizon = .{ 0.050, 0.060, 0.160 }, .cloud = .{ 0.26, 0.040, 0.36 }, .fog = .{ 0.052, 0.015, 0.105, 0.008 }, .wet = 0.23, .stars = 1.6, .cover = 0.3, .show = -1 },
    };
}

fn read(sub: [:0]const u8) ?[]u8 {
    var buf: [512]u8 = undefined;

    var size: c_int = 0;
    const bytes = rl.LoadFileData(assets.file(&buf, sub).ptr, &size) orelse return null;
    return bytes[0..@intCast(size)];
}

fn free(data: []u8) void {
    rl.MemFree(data.ptr);
}

fn upload(verts: []const weld.Vertex, index: []const u32, out: *std.ArrayList(Part)) !void {
    var from: usize = 0;
    const map = try gpa.alloc(u32, verts.len);

    defer gpa.free(map);

    @memset(map, std.math.maxInt(u32));

    while (from < index.len) {
        var used: std.ArrayList(weld.Vertex) = .empty;
        var list: std.ArrayList(u16) = .empty;
        var touched: std.ArrayList(u32) = .empty;

        defer used.deinit(gpa);
        defer list.deinit(gpa);
        defer touched.deinit(gpa);

        while (from < index.len and used.items.len < 65500) : (from += 3) {
            for (index[from..][0..3]) |i| {
                if (map[i] == std.math.maxInt(u32)) {
                    map[i] = @intCast(used.items.len);
                    try used.append(gpa, verts[i]);
                    try touched.append(gpa, i);
                }

                try list.append(gpa, @intCast(map[i]));
            }
        }

        for (touched.items) |i| map[i] = std.math.maxInt(u32);

        try out.append(gpa, send(std.mem.sliceAsBytes(used.items), list.items));
        gl.rest();
    }
}

fn send(bytes: []const u8, list: []const u16) Part {
    var p: Part = .{ .list = gl.genArray(), .count = @intCast(list.len) };

    gl.array(p.list);
    p.vertices = gl.buffer(gl.vertices, bytes);
    p.indices = gl.buffer(gl.indices, std.mem.sliceAsBytes(list));
    gl.attribute(0, 3, 0x1406, false, 28, 0);
    gl.attribute(1, 2, 0x1406, false, 28, 12);
    gl.attribute(2, 4, 0x1400, true, 28, 20);
    gl.attribute(3, 4, 0x1401, true, 28, 24);
    gl.array(0);
    gl.bindBuffer(gl.vertices, 0);

    return p;
}

fn shape(b: *weld.Block) Shape {
    var parts: std.ArrayList(Part) = .empty;

    upload(b.verts.items, b.index.items, &parts) catch return .{};

    const out: Shape = .{ .parts = parts.toOwnedSlice(gpa) catch return .{}, .lo = b.lo, .hi = b.hi, .tris = @intCast(b.index.items.len / 3) };

    b.verts.deinit(gpa);
    b.index.deinit(gpa);

    return out;
}

fn drop(s: *Shape) void {
    for (s.parts) |*p| {
        gl.dropArray(&p.list);
        gl.dropBuffer(&p.vertices);
        gl.dropBuffer(&p.indices);
    }

    gpa.free(s.parts);
    s.* = .{};
}

const Reading = struct {
    colour: []const u8,
    glow: ?[]const u8,
    half: bool,
    out: []u8 = &.{},
    size: c_int = 0,
    count: c_int = 0,

    fn image(sub: []const u8, format: c_int) ?rl.Image {
        var name: [128]u8 = undefined;
        const path = std.fmt.bufPrintSentinel(&name, "props/neon/{s}", .{sub}, 0) catch return null;
        const data = read(path) orelse return null;

        defer free(data);

        var picture = rl.LoadImageFromMemory(if (std.mem.endsWith(u8, sub, ".png")) ".png" else ".jpg", data.ptr, @intCast(data.len));

        if (picture.data == null) return null;
        if (picture.format != format) rl.ImageFormat(&picture, format);

        return picture;
    }

    fn run(job: *Reading) void {
        const base = image(job.colour, rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8) orelse return;

        defer rl.UnloadImage(base);

        const shine: ?rl.Image = if (job.glow) |g| image(g, rl.PIXELFORMAT_UNCOMPRESSED_GRAYSCALE) else null;

        defer if (shine) |g| rl.UnloadImage(g);

        const step: usize = if (job.half) 2 else 1;
        const w: usize = @as(usize, @intCast(base.width)) / step;
        const h: usize = @as(usize, @intCast(base.height)) / step;
        const wide: usize = @intCast(base.width);
        const from: [*]const u8 = @ptrCast(base.data.?);
        const lit: ?[*]const u8 = if (shine) |g| (if (g.width == base.width and g.height == base.height) @ptrCast(g.data.?) else null) else null;
        const out = gpa.alloc(u8, w * h * 4) catch return;

        for (0..h) |y| {
            for (0..w) |x| {
                var sum: [4]u32 = @splat(0);

                for (0..step) |j| {
                    for (0..step) |i| {
                        const at = (y * step + j) * wide + x * step + i;

                        for (sum[0..3], from[at * 3 ..][0..3]) |*o, v| o.* += v;

                        sum[3] += if (lit) |g| g[at] else 255;
                    }
                }

                for (out[(y * w + x) * 4 ..][0..4], sum) |*o, v| o.* = @intCast(v / (step * step));
            }
        }

        job.out = out;
        job.size = @intCast(w);
        job.count = @intCast(h / w);
    }
};

fn stackOf(colour: []const u8, glowing: ?[]const u8) gl.Id {
    var job: Reading = .{ .colour = colour, .glow = glowing, .half = strain.weak };

    gl.aside(&job, Reading.run);

    if (job.out.len == 0) return 0;

    defer gpa.free(job.out);

    const id = gl.genTexture();

    gl.bind(0, gl.stack, id);
    gl.imageStack(gl.rgba8, job.size, job.size, job.count, gl.rgba, job.out.ptr);
    gl.rest();
    gl.mipmaps(gl.stack);
    gl.filter(gl.stack, true, true);
    @import("glproc.zig").surfaceAnisotropy(gl.stack);
    gl.bind(0, gl.stack, 0);
    gl.rest();

    return id;
}

const squeezed = struct {
    extern fn glCompressedTexImage3D(target: c_uint, level: c_int, format: c_uint, w: c_int, h: c_int, d: c_int, border: c_int, size: c_int, data: ?*const anyopaque) callconv(.c) void;
};

fn packedStack() gl.Id {
    const data = read("props/neon/layers.etc") orelse return 0;

    defer free(data);

    const h = etc.header(data) orelse return 0;
    const id = gl.genTexture();
    var side: c_int = h.width;

    gl.bind(0, gl.stack, id);

    for (0..h.mips) |k| {
        const bytes = etc.level(data, k) orelse break;

        squeezed.glCompressedTexImage3D(gl.stack, @intCast(k), 0x9278, side, side, @divTrunc(h.height, h.width), 0, @intCast(bytes.len), bytes.ptr);
        side = @max(1, @divTrunc(side, 2));
    }

    gl.param(gl.stack, 0x813d, h.mips - 1);
    gl.filter(gl.stack, true, true);
    gl.param(gl.stack, 0x84fe, 2);
    gl.bind(0, gl.stack, 0);

    return id;
}

const mirror_mips = 6;

fn loadMirror() void {
    const data = read("props/neon/mirror.bin") orelse return;

    defer free(data);

    var at: usize = 0;
    const skip = @intFromBool(phone);

    mirror_tex = gl.genTexture();
    gl.bind(0, gl.volume, mirror_tex);

    for (0..mirror_mips) |k| {
        const w = @as(usize, 256) >> @intCast(k);
        const h = @as(usize, 32) >> @intCast(k);
        const n = w * h * w * 4;

        if (at + n > data.len) break;
        if (k >= skip) gl.volumeLevel(@intCast(k - skip), gl.rgba8, @intCast(w), @intCast(h), @intCast(w), gl.rgba, data.ptr + at);

        at += n;
    }

    gl.param(gl.volume, 0x813d, mirror_mips - 1 - @as(c_int, skip));
    gl.filter(gl.volume, true, false);
    gl.bind(0, gl.volume, 0);
}

fn loadStore() void {
    const image = Reading.image("store.hd.jpg", rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8) orelse return;
    defer rl.UnloadImage(image);

    if (image.width != 2048 or image.height != 1280 or image.format != rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8) return;
    store_tex = gl.genTexture();
    gl.bind(0, gl.flat, store_tex);
    gl.image2(gl.flat, gl.rgba8, image.width, image.height, gl.rgba, gl.byte, image.data);
    gl.mipmaps(gl.flat);
    gl.filter(gl.flat, true, false);
    @import("glproc.zig").surfaceAnisotropy(gl.flat);
    gl.bind(0, gl.flat, 0);
}

fn loadPools() void {
    const data = read("props/neon/pools.bin") orelse return;

    defer free(data);

    if (data.len != 512 * 512 * 2) return;

    pools_tex = gl.genTexture();
    gl.bind(0, gl.flat, pools_tex);
    gl.image2(gl.flat, gl.rg8, 512, 512, gl.rg, gl.byte, data.ptr);
    gl.mipmaps(gl.flat);
    gl.filter(gl.flat, true, false);
    gl.bind(0, gl.flat, 0);
}

fn loadSpecks() void {
    const side = 128;
    var data: [side * side * 2]u8 = undefined;
    var random: std.Random.DefaultPrng = .init(41);

    random.random().bytes(&data);
    specks_tex = gl.genTexture();
    gl.bind(0, gl.flat, specks_tex);
    gl.image2(gl.flat, gl.rg8, side, side, gl.rg, gl.byte, &data);
    gl.filter(gl.flat, false, true);
    gl.bind(0, gl.flat, 0);
}

const channels = [_][4]f32{ .{ -52, 4, 6, 14 }, .{ -4, -14, 6, 4 }, .{ 6, -14, 52, -4 } };

fn surfaces() void {
    var spots: [channels.len * 4][3]f32 = undefined;
    var list: [channels.len * 6]u16 = undefined;

    for (channels, 0..) |c, i| {
        const base: u16 = @intCast(i * 4);

        spots[base..][0..4].* = .{ .{ c[0], -1.5, c[1] }, .{ c[2], -1.5, c[1] }, .{ c[2], -1.5, c[3] }, .{ c[0], -1.5, c[3] } };

        for (list[i * 6 ..][0..6], [_]u16{ 0, 2, 1, 0, 3, 2 }) |*o, k| o.* = base + k;
    }

    water = plain(std.mem.sliceAsBytes(&spots), &list);

    var corners: [8][3]f32 = undefined;

    for (&corners, 0..) |*c, i| c.* = .{ if (i & 4 != 0) 1 else -1, if (i & 2 != 0) 1 else -1, if (i & 1 != 0) 1 else -1 };

    dome = plain(std.mem.sliceAsBytes(&corners), &.{ 0, 1, 3, 0, 3, 2, 4, 6, 7, 4, 7, 5, 0, 4, 5, 0, 5, 1, 2, 3, 7, 2, 7, 6, 0, 2, 6, 0, 6, 4, 1, 5, 7, 1, 7, 3 });
}

fn plain(bytes: []const u8, list: []const u16) Part {
    var p: Part = .{ .list = gl.genArray(), .count = @intCast(list.len) };

    gl.array(p.list);
    p.vertices = gl.buffer(gl.vertices, bytes);
    p.indices = gl.buffer(gl.indices, std.mem.sliceAsBytes(list));
    gl.attribute(0, 3, 0x1406, false, 12, 0);
    gl.array(0);
    gl.bindBuffer(gl.vertices, 0);

    return p;
}

fn dropPart(p: *Part) void {
    gl.dropArray(&p.list);
    gl.dropBuffer(&p.vertices);
    gl.dropBuffer(&p.indices);
    p.* = .{};
}

fn loadLight() void {
    const data = read("props/neon/light.bin") orelse return;

    defer free(data);

    if (data.len != nx * ny * nz * 4) return;

    volume = gpa.dupe(u8, data) catch return;
    volume_tex = gl.genTexture();
    gl.bind(0, gl.volume, volume_tex);
    gl.image3(gl.rgba8, nx, ny, nz, gl.rgba, volume.ptr);
    gl.filter(gl.volume, false, false);
    gl.bind(0, gl.volume, 0);
}

const fine_size = [3]c_int{ 224, 48, 224 };

fn loadFine() void {
    if (phone) return;

    const data = read("props/neon/fine.bin") orelse return;

    defer free(data);

    const half: usize = fine_size[0] * fine_size[1] * fine_size[2] * 4;

    if (data.len != half * 2) return;

    for (&fine_tex, 0..) |*t, i| {
        t.* = gl.genTexture();
        gl.bind(0, gl.volume, t.*);
        gl.image3(gl.rgba8, fine_size[0], fine_size[1], fine_size[2], gl.rgba, data.ptr + i * half);
        gl.filter(gl.volume, false, false);
    }

    gl.bind(0, gl.volume, 0);
}

fn build(vs: []const u8, fs: []const u8) Program {
    const flag: []const u8 = if (phone) "" else if (strain.weak) "#define WEAK_CARD\n" else "";
    var p: Program = .{ .id = gl.program(&.{ flag, vs }, &.{ flag, @embedFile("neoncity/common.fs"), fs }) };

    if (p.id == 0) return p;

    inline for (fields, 0..) |f, i| p.at[i] = gl.locate(p.id, f);

    gl.use(p.id);
    gl.set1i(gl.locate(p.id, "skin"), Slot.skin);
    gl.set1i(gl.locate(p.id, "relief"), Slot.relief);
    gl.set1i(gl.locate(p.id, "lamps"), Slot.lamps);
    gl.set1i(gl.locate(p.id, "mirror"), Slot.mirror);
    gl.set1i(gl.locate(p.id, "pools"), Slot.pools);
    gl.set1i(gl.locate(p.id, "fine"), Slot.fine);
    gl.set1i(gl.locate(p.id, "lean"), Slot.lean);
    if (!phone) gl.set1i(gl.locate(p.id, "storeImage"), Slot.store);
    gl.use(0);
    gl.rest();

    return p;
}

fn compile() void {
    if (!phone) {
        outline = .{ .id = gl.program(&.{@embedFile("neoncity/city.vs")}, &.{"void main() {}\n"}) };
        inline for (fields, 0..) |f, i| outline.at[i] = gl.locate(outline.id, f);
    }

    city = build(@embedFile("neoncity/city.vs"), @embedFile("neoncity/city.fs"));
    pond = build(@embedFile("neoncity/water.vs"), @embedFile("neoncity/water.fs"));
    heavens = build(@embedFile("neoncity/sky.vs"), @embedFile("neoncity/sky.fs"));
    halo_program = gl.program(&.{@embedFile("neoncity/halo.vs")}, &.{@embedFile("neoncity/halo.fs")});
    halo_names = .{ .mvp = gl.locate(halo_program, "mvp"), .eye = gl.locate(halo_program, "eye"), .gain = gl.locate(halo_program, "gain"), .lamps = gl.locate(halo_program, "lamps"), .clock = gl.locate(halo_program, "clock") };
}

fn halos() void {
    var verts: std.ArrayList(glows.Vertex) = .empty;
    var list: std.ArrayList(u16) = .empty;

    defer verts.deinit(gpa);
    defer list.deinit(gpa);

    glows.build(&verts, &list) catch return;
    halo = send(std.mem.sliceAsBytes(verts.items), list.items);
}

fn prepare(_: void) void {
    dress.all();
}

const Weld = struct {
    level: weld.Level,
    out: ?[]weld.Block = null,

    fn run(job: *Weld) void {
        job.out = weld.build(job.level) catch null;
    }
};

pub fn load() void {
    unload();
    defer pack.release();
    kit.reader = read;
    kit.free = free;
    kit.phone = phone;
    kit.detail = @import("settings.zig").map_detail;
    gl.aside({}, prepare);

    var sets: [3][]weld.Block = @splat(&.{});

    for (&sets, [_]weld.Level{ .near, .mid, .far }) |*s, level| {
        if (phone and level == .near) continue;

        var job: Weld = .{ .level = level };

        gl.aside(&job, Weld.run);
        s.* = job.out orelse return;
    }

    var kept: std.ArrayList(Block) = .empty;

    for (sets[1], sets[2], 0..) |*b, *c, i| {
        const a = if (phone) b else &sets[0][i];

        if (a.index.items.len == 0) continue;

        const mid = shape(b);
        const far = shape(c);
        const near = if (phone) mid else shape(a);
        const at = near.lo.add(near.hi).scale(0.5);

        kept.append(gpa, .{ .near = near, .mid = mid, .far = far, .at = at, .outer = @max(@abs(at.x), @abs(at.z)) > 62 }) catch return;
    }

    for (sets) |s| gpa.free(s);

    blocks = kept.toOwnedSlice(gpa) catch &.{};

    var car: weld.Block = .{};

    weld.single(&car, "tram", if (phone) .mid else .near);
    tram = shape(&car);
    halos();
    if (!phone) streak.keep();
    occluders();
    dress.clear();
    kit.release();

    if (phone) {
        skin_tex = packedStack();
    } else {
        skin_tex = stackOf("layers.hd.jpg", "layers.glow.png");
        relief_tex = stackOf("layers.relief.hd.jpg", null);
        loadStore();
    }

    surfaces();
    loadLight();
    loadFine();
    loadMirror();
    loadPools();
    if (phone) loadSpecks();
    gl.rest();
    compile();
}

fn occluders() void {
    walls.clearRetainingCapacity();

    for (shared.maps.neon.parts()) |p| {
        switch (p.skin) {
            .block, .slab, .container => {},
            else => continue,
        }

        const size = p.max.sub(p.min);

        if (size.x * size.y < 9 and size.z * size.y < 9 and size.x * size.z < 60) continue;

        const in: f32 = if (p.skin == .block) 0.3 else 0.02;

        walls.append(gpa, .{ .lo = p.min.add(vec(in, 0, in)), .hi = p.max.sub(vec(in, 0.05, in)) }) catch return;
    }
}

pub fn unload() void {
    for (blocks) |*b| {
        if (!phone) drop(&b.near);

        drop(&b.mid);
        drop(&b.far);
    }

    gpa.free(blocks);
    blocks = &.{};
    drop(&tram);
    dropPart(&halo);
    streak.drop();
    dropPart(&water);
    dropPart(&dome);
    walls.clearAndFree(gpa);
    gl.dropTexture(&skin_tex);
    gl.dropTexture(&relief_tex);
    gl.dropTexture(&specks_tex);
    gl.dropTexture(&store_tex);
    gl.dropTexture(&volume_tex);
    gl.dropTexture(&mirror_tex);
    gl.dropTexture(&pools_tex);
    gl.dropTexture(&fine_tex[0]);
    gl.dropTexture(&fine_tex[1]);
    gpa.free(volume);
    volume = &.{};

    for ([_]*Program{ &city, &pond, &heavens, &outline }) |p| {
        gl.dropProgram(&p.id);
        p.* = .{};
    }

    gl.dropProgram(&halo_program);
}

fn sampleCell(x: f32, y: f32, z: f32) [4]f32 {
    const ix: usize = @intFromFloat(std.math.clamp(x, 0, nx - 1));
    const iy: usize = @intFromFloat(std.math.clamp(y, 0, ny - 1));
    const iz: usize = @intFromFloat(std.math.clamp(z, 0, nz - 1));
    const p = volume[((iz * ny + iy) * nx + ix) * 4 ..][0..4];
    var out: [4]f32 = undefined;

    for (out[0..3], p[0..3]) |*o, v| {
        const f = @as(f32, @floatFromInt(v)) / 255;

        o.* = f * f * top_light;
    }

    out[3] = @as(f32, @floatFromInt(p[3])) / 255;

    return out;
}

pub fn lightAt(p: Vec3) [4]f32 {
    if (volume.len == 0) return .{ 0, 0, 0, 1 };

    const q = p.sub(low).sub(vec(0.5, 0.5, 0.5));
    const x = @floor(q.x);
    const y = @floor(q.y);
    const z = @floor(q.z);
    var out: [4]f32 = @splat(0);

    for (0..8) |k| {
        const a: f32 = @floatFromInt(k & 1);
        const b: f32 = @floatFromInt((k >> 1) & 1);
        const c: f32 = @floatFromInt(k >> 2);
        const w = (1 - @abs(q.x - x - a)) * (1 - @abs(q.y - y - b)) * (1 - @abs(q.z - z - c));

        for (&out, sampleCell(x + a, y + b, z + c)) |*o, v| o.* += v * w;
    }

    return out;
}

pub fn stand(p: Vec3) [9][3]f32 {
    const l = look();
    const axes = [_]Vec3{ vec(1, 0, 0), vec(0, 0.8, 0), vec(0, 0, 1) };
    const near = 0.85;
    const wide = 2.6;
    var mean: [3]f32 = @splat(0);
    var turn: [3][3]f32 = @splat(@splat(0));
    var open: f32 = 0;

    for (axes, &turn) |a, *t| {
        const samples = [_][4]f32{ lightAt(p.add(a.scale(near))), lightAt(p.sub(a.scale(near))), lightAt(p.add(a.scale(wide))), lightAt(p.sub(a.scale(wide))) };

        open += (samples[0][3] + samples[1][3]) / 6;

        for (0..3) |c| {
            mean[c] += (samples[0][c] + samples[1][c]) * l.lamps / 6;
            t[c] = (samples[0][c] - samples[1][c] + 0.6 * (samples[2][c] - samples[3][c])) * l.lamps;
        }
    }

    const weight = [3]f32{ 0.3, 0.45, 0.25 };
    var grey: f32 = 0;
    var lean: [3]f32 = @splat(0);

    for (weight, mean) |w, m| grey += w * m;

    for (&lean, turn) |*o, t| {
        for (weight, t) |w, v| o.* += w * v;
    }

    const length = @sqrt(lean[0] * lean[0] + lean[1] * lean[1] + lean[2] * lean[2]);
    const share = length / @max(grey, 0.0001);
    const wanted = 0.50 + 0.14 * @min(1, share);
    const level = 1 / ((grey + 0.45) * (1 + 0.12 * grey));
    const gain = level * std.math.clamp(wanted / @max(share, 0.0001), 0.2, 3.5);
    const sky = 0.22 + 0.78 * open;
    var sh: [9][3]f32 = @splat(@splat(0));

    for (0..3) |c| {
        const high = l.high[c] * sky;
        const under = l.low[c] * sky;

        sh[0][c] = (high + under) * 0.5 + mean[c] * level;
        sh[1][c] = turn[0][c] * gain;
        sh[2][c] = (high - under) * 0.5 + turn[1][c] * gain;
        sh[3][c] = turn[2][c] * gain;
    }

    return sh;
}

fn boxGap(eye: Vec3, lo: Vec3, hi: Vec3) f32 {
    const x = @max(0, @max(lo.x - eye.x, eye.x - hi.x));
    const z = @max(0, @max(lo.z - eye.z, eye.z - hi.z));

    return @sqrt(x * x + z * z);
}

fn set3(loc: c_int, v: [3]f32) void {
    if (loc >= 0) rlgl.rlSetUniform(loc, &v, rl.SHADER_UNIFORM_VEC3, 1);
}

fn matrix() [16]f32 {
    const m = gfx.viewProjectionGl();

    return .{ m.m0, m.m1, m.m2, m.m3, m.m4, m.m5, m.m6, m.m7, m.m8, m.m9, m.m10, m.m11, m.m12, m.m13, m.m14, m.m15 };
}

fn lay(p: *const Program, r: *gfx.Renderer, eye: Vec3, shift: [3]f32) void {
    const l = look();
    const clock: f32 = gfx.clock orelse @floatCast(rl.GetTime());

    gl.use(p.id);
    gl.setMatrix(p.spot("mvp"), &matrix());
    set3(p.spot("shift"), shift);
    set3(p.spot("eye"), .{ eye.x, eye.y, eye.z });
    set3(p.spot("moon"), .{ r.sun_dir.x, r.sun_dir.y, r.sun_dir.z });
    set3(p.spot("skyHigh"), l.high);
    set3(p.spot("skyLow"), l.low);
    set3(p.spot("zenith"), l.zenith);
    set3(p.spot("horizon"), l.horizon);
    set3(p.spot("moonColor"), l.moon);
    gl.set4(p.spot("cloud"), &.{.{ l.cloud[0], l.cloud[1], l.cloud[2], 0 }});
    gl.set4(p.spot("fog"), &.{l.fog});
    gl.set4(p.spot("gain"), &.{.{ l.lamps, l.glow, 0.77 + 0.66 * l.wet, if (store_tex != 0) 1 else 0 }});
    gl.set4(p.spot("heaven"), &.{.{ l.stars, l.cover, l.disc, l.show }});

    for ([_]c_int{ p.spot("wet"), p.spot("clock") }, [_]f32{ l.wet, @mod(clock, 3600) }) |loc, v| {
        if (loc >= 0) rlgl.rlSetUniform(loc, &v, rl.SHADER_UNIFORM_FLOAT, 1);
    }
}

fn textures(on: bool) void {
    if (!phone) {
        gl.bind(Slot.lean, gl.volume, if (on) fine_tex[1] else 0);
        gl.bind(Slot.fine, gl.volume, if (on) fine_tex[0] else 0);
    }

    gl.bind(Slot.pools, gl.flat, if (on) pools_tex else 0);
    gl.bind(Slot.mirror, gl.volume, if (on) mirror_tex else 0);
    gl.bind(Slot.lamps, gl.volume, if (on) volume_tex else 0);

    if (phone) {
        gl.bind(Slot.relief, gl.flat, if (on) specks_tex else 0);
    } else {
        gl.bind(Slot.relief, gl.stack, if (on) relief_tex else 0);
    }

    gl.bind(Slot.skin, gl.stack, if (on) skin_tex else 0);
}

pub fn backdrop(r: *gfx.Renderer, eye: Vec3) void {
    if (heavens.id == 0 or pond.id == 0 or r.phase == .shadow) return;

    rlgl.rlDrawRenderBatchActive();
    textures(true);
    gl.enable(gl.culling, false);
    gl.depthWrites(false);
    gl.depthTest(gl.less_equal);
    lay(&heavens, r, eye, .{ 0, 0, 0 });
    gl.array(dome.list);
    gl.drawElements(0, @intCast(dome.count), false);
    melts(r, eye);
    lay(&pond, r, eye, .{ 0, 0, 0 });
    gl.enable(gl.blending, true);
    gl.blendNormal();
    gl.array(water.list);
    gl.drawElements(0, @intCast(water.count), false);
    gl.array(0);
    gl.enable(gl.blending, false);
    gl.depthWrites(true);
    gl.enable(gl.culling, true);
    textures(false);
    gl.use(0);
    gfx.draw_calls += 2;
}

fn emit(s: Shape) void {
    for (s.parts) |p| {
        gl.array(p.list);
        gl.drawElements(0, @intCast(p.count), false);
        gfx.draw_calls += 1;
    }

    gfx.draw_tris += s.tris;
    triangles += s.tris;
}

pub fn tramAt(t: f32) f32 {
    const lap = 44.0;
    const k = @mod(t, lap) / lap;

    return -190 + 380 * k;
}

const identity = [16]f32{ 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1 };

pub fn cull(r: *gfx.Renderer, eye: Vec3) void {
    if (!active() or r.phase != .main) return;

    const w: f32 = @floatFromInt(@max(1, rlgl.rlGetFramebufferWidth()));
    const h: f32 = @floatFromInt(@max(1, rlgl.rlGetFramebufferHeight()));

    occlude.begin(r.viewProjection(), eye, w / h);
    occlude.push(walls.items, &identity);
    occlude.flush();
}

const near_reach: f32 = if (phone) 0 else 17;
const none: u8 = 0xff;
const melt_time: f32 = 0.5;
const Tier = struct { now: u8 = none, past: u8 = none, began: f32 = 0, drawn: u32 = 0 };
var tiers: [256]Tier = @splat(.{});
var tier_frame: u32 = 0;
var tier_eye: Vec3 = .{};

const Ghost = struct { index: u16 = 0, level: u8 = 0, share: f32 = 0, rising: bool = false };
var ghosts: [256]Ghost = undefined;
var ghost_n: usize = 0;

fn melts(r: *gfx.Renderer, eye: Vec3) void {
    if (ghost_n == 0 or city.id == 0) return;

    const glproc = @import("glproc.zig");

    lay(&city, r, eye, .{ 0, 0, 0 });

    if (!phone) gl.bind(Slot.store, gl.flat, store_tex);

    gl.depthWrites(true);
    gl.enable(gl.culling, true);
    gl.enable(gl.blending, true);

    for (ghosts[0..ghost_n]) |g| {
        glproc.blendShare(g.share);
        glproc.depthLean(if (g.rising) -1 else 1);
        emit(shapeOf(blocks[g.index], g.level));
    }

    glproc.blendShare(null);
    glproc.depthLean(0);
    gl.enable(gl.blending, false);
    gl.enable(gl.culling, false);
    gl.depthWrites(false);

    if (!phone) gl.bind(Slot.store, gl.flat, 0);

    ghost_n = 0;
}

fn shapeOf(b: Block, level: u8) Shape {
    return switch (level) {
        0 => b.near,
        1 => b.mid,
        else => b.far,
    };
}

fn levelAt(gap: f32, close: f32, middle: f32) u8 {
    return if (gap < close) 0 else if (gap < middle) 1 else 2;
}

fn held(t: *Tier, gap: f32, close: f32, middle: f32, now: f32) void {
    const fresh = t.now == none or tier_frame -% t.drawn > 8;
    const closer = levelAt(gap * 1.06, close, middle);
    const farther = levelAt(gap * 0.94, close, middle);

    t.drawn = tier_frame;

    if (fresh) {
        t.now = levelAt(gap, close, middle);
        t.past = none;
    } else if (t.past != none and (now - t.began >= melt_time or now < t.began)) {
        t.past = none;
    } else if (t.past == none and (closer < t.now or farther > t.now)) {
        t.past = t.now;
        t.now = if (closer < t.now) closer else farther;
        t.began = now;
    }
}

pub fn draw(r: *gfx.Renderer, eye: Vec3) void {
    if (city.id == 0 or r.phase == .shadow) return;

    rlgl.rlDrawRenderBatchActive();
    cull(r, eye);

    const Entry = struct {
        gap: f32,
        index: u16,
        solid: u8 = 0,
        ghost: u8 = none,
        share: f32 = 0,
        rising: bool = false,

        fn less(_: void, a: @This(), b: @This()) bool {
            return a.gap < b.gap;
        }
    };
    var order: [256]Entry = undefined;
    var n: usize = 0;
    const seen = pvs.fromEye(eye);

    drawn = 0;
    triangles = 0;

    for (blocks, 0..) |b, i| {
        const s = b.near;

        if (!gfx.boxVisible(.{ .min = .{ .x = s.lo.x, .y = s.lo.y, .z = s.lo.z }, .max = .{ .x = s.hi.x, .y = s.hi.y, .z = s.hi.z } })) continue;

        const gap = boxGap(eye, s.lo, s.hi);

        if (gap > 6 and occlude.hidden(s.lo, s.hi, null)) continue;
        if (!b.outer and gap > 12 and !seen.visible(b.at, 12)) continue;

        order[n] = .{ .gap = gap, .index = @intCast(i) };
        n += 1;
    }

    std.mem.sort(Entry, order[0..n], {}, Entry.less);
    const close: f32 = if (!phone and strain.weak) 12 else near_reach;
    const middle: f32 = if (phone) 21 else 47;
    const clock_now: f32 = gfx.clock orelse @floatCast(rl.GetTime());

    if (r.phase == .main) {
        const leap = eye.sub(tier_eye);

        tier_eye = eye;
        tier_frame +%= if (leap.dot(leap) > 144) 16 else 1;
    }

    for (order[0..n]) |*o| {
        const t = &tiers[o.index % tiers.len];

        if (r.phase == .main) held(t, o.gap, close, middle, clock_now);

        o.solid = if (t.now == none) levelAt(o.gap, close, middle) else t.now;

        if (phone or t.past == none) continue;

        const along = std.math.clamp((clock_now - t.began) / melt_time * 2, 0, 2);

        o.rising = along < 1;
        o.solid = if (o.rising) t.past else t.now;
        o.ghost = if (o.rising) t.now else t.past;
        o.share = shared.terrain.smooth(0, 1, if (o.rising) along else 2 - along);
    }

    if (!phone and outline.id != 0) {
        gl.use(outline.id);
        gl.setMatrix(outline.spot("mvp"), &matrix());
        set3(outline.spot("shift"), .{ 0, 0, 0 });
        glColorMask(0, 0, 0, 0);

        for (order[0..n]) |o| {
            const b = blocks[o.index];

            emit(shapeOf(b, o.solid));
        }

        glColorMask(1, 1, 1, 1);
    }

    lay(&city, r, eye, .{ 0, 0, 0 });

    if (!phone) {
        const thrift: f32 = if (strain.modest) 1 else 0;
        const at_thrift = gl.locate(city.id, "thrift");

        if (at_thrift >= 0) rlgl.rlSetUniform(at_thrift, &thrift, rl.SHADER_UNIFORM_FLOAT, 1);

        const m = matrix();
        const room: usize = if (strain.weak) 8 else streak.most;
        const rows = streak.gather(eye, .{ m[3], m[7], m[11], m[15] }, @min(rl.GetFrameTime(), 0.1), 3.3, room);

        gl.set4(city.spot("rayAt"), rows.at[0..room]);
        gl.set4(city.spot("rayOut"), rows.out[0..room]);
        gl.set4(city.spot("rayHue"), rows.hue[0..room]);
    }

    if (!phone) gl.bind(Slot.store, gl.flat, store_tex);
    textures(true);

    for (order[0..n]) |o| {
        const b = blocks[o.index];

        emit(shapeOf(b, o.solid));
        drawn += 1;
    }

    ghost_n = 0;

    if (r.phase == .main) {
        for (order[0..n]) |o| {
            if (o.ghost == none) continue;

            ghosts[ghost_n] = .{ .index = o.index, .level = o.ghost, .share = o.share, .rising = o.rising };
            ghost_n += 1;
        }
    }

    const at = tramAt(clock_now);

    if (@abs(at) < 130) {
        set3(city.spot("shift"), .{ at, dress.tram_y - 3.1, dress.tram_z });
        emit(tram);
    }

    gl.array(0);
    if (!phone) gl.bind(Slot.store, gl.flat, 0);
    textures(false);
    gl.use(0);
}

pub fn glow(r: *gfx.Renderer, eye: Vec3) void {
    if (!active() or halo_program == 0 or halo.count == 0 or r.phase == .shadow) return;

    rlgl.rlDrawRenderBatchActive();

    const l = look();

    gl.use(halo_program);
    gl.setMatrix(halo_names.mvp, &matrix());
    set3(halo_names.eye, .{ eye.x, eye.y, eye.z });
    gl.set4(halo_names.gain, &.{.{ l.halo * 0.63, l.fog[3], 0, 0 }});
    gl.set1i(halo_names.lamps, Slot.lamps);
    gl.bind(Slot.lamps, gl.volume, volume_tex);

    const now: f32 = gfx.clock orelse @floatCast(rl.GetTime());
    const clock = @mod(now, 3600);

    if (halo_names.clock >= 0) rlgl.rlSetUniform(halo_names.clock, &clock, rl.SHADER_UNIFORM_FLOAT, 1);

    gl.enable(gl.blending, true);
    gl.blendAdd();
    gl.depthWrites(false);
    gl.enable(gl.culling, false);
    gl.array(halo.list);
    gl.drawElements(0, @intCast(halo.count), false);
    gl.array(0);
    gl.enable(gl.culling, true);
    gl.depthWrites(true);
    gl.blendNormal();
    gl.enable(gl.blending, false);
    gl.bind(Slot.lamps, gl.volume, 0);
    gl.bind(0, gl.flat, 0);
    gl.use(0);
}
