const std = @import("std");
const memlog = @import("memlog.zig");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const gfx = @import("gfx.zig");
const pvs = @import("pvs.zig");
const etc = @import("etc.zig");
const mips = @import("mips.zig");
const assets = @import("assets.zig");
const trackside = @import("trackside.zig");

const Vec3 = shared.math.Vec3;

const lod_count = 4;
const tolerance_px: f32 = 1.5;
const backdrop_px: f32 = 3.6;
const slack: f32 = 0.15;
const default_error = [lod_count]f32{ 0, 0.12, 0.45, 1.5 };
const reach: f32 = 2000;

const Part = struct {
    mesh: rl.Mesh,
    texture: u32,
};

const Chunk = struct {
    center: Vec3,
    radius: f32,
    parts: [lod_count][]Part,
    err: [lod_count]f32 = default_error,
    lod: u8 = lod_count - 1,
};

var chunks: []Chunk = &.{};
var textures: []rl.Texture2D = &.{};
var material: rl.Material = undefined;
var loaded = false;
var sentinel: [1]u16 = .{0};
var roads = false;
var detail: rl.Texture2D = std.mem.zeroes(rl.Texture2D);
const detail_slot = gfx.layer_slot;
var order: []u16 = &.{};
var keys: []f32 = &.{};

pub var visible_tris: u64 = 0;
pub var visible_chunks: u32 = 0;
pub var lod_hist: [lod_count]u32 = @splat(0);

pub fn active() bool {
    return loaded;
}

fn read(comptime T: type, data: []const u8, at: *usize) !T {
    if (at.* + @sizeOf(T) > data.len) return error.Truncated;

    const v = std.mem.readInt(T, data[at.*..][0..@sizeOf(T)], .little);

    at.* += @sizeOf(T);

    return v;
}

fn readF(data: []const u8, at: *usize) !f32 {
    return @bitCast(try read(u32, data, at));
}

fn slice(comptime T: type, data: []const u8, at: *usize, n: usize) ![]align(1) const T {
    const bytes = n * @sizeOf(T);

    if (at.* + bytes > data.len) return error.Truncated;

    const s = std.mem.bytesAsSlice(T, data[at.* .. at.* + bytes]);

    at.* += bytes;

    return s;
}

fn upload(pos: []align(1) const f32, nrm: []align(1) const f32, uv: []align(1) const f32, mask: []align(1) const u8, idx: []align(1) const u16) !rl.Mesh {
    const gpa = std.heap.c_allocator;
    var m = std.mem.zeroes(rl.Mesh);
    const v = try gpa.alloc(f32, pos.len);
    const n = try gpa.alloc(f32, nrm.len);
    const t = try gpa.alloc(f32, uv.len);
    const i = try gpa.alloc(u16, idx.len);

    defer {
        gpa.free(v);
        gpa.free(n);
        gpa.free(t);
        gpa.free(i);
    }

    @memcpy(v, pos);
    @memcpy(n, nrm);
    @memcpy(t, uv);
    @memcpy(i, idx);

    var road = false;

    for (mask) |k| {
        if (k != 0) road = true;
    }

    const col = try gpa.alloc(u8, if (road) mask.len * 4 else 0);

    defer gpa.free(col);

    if (road) {
        roads = true;

        for (mask, 0..) |k, j| col[j * 4 ..][0..4].* = .{ 255, 255, 255, 255 - k };

        m.colors = col.ptr;
    }

    m.vertexCount = @intCast(pos.len / 3);
    m.triangleCount = @intCast(idx.len / 3);
    m.vertices = v.ptr;
    m.normals = n.ptr;
    m.texcoords = t.ptr;
    m.indices = i.ptr;
    rl.UploadMesh(&m, false);
    m.vertices = null;
    m.normals = null;
    m.texcoords = null;
    m.indices = &sentinel;
    m.colors = null;

    return m;
}

fn loadTexture(tag: []const u8, k: usize) rl.Texture2D {
    var name: [96]u8 = undefined;
    var buf: [512]u8 = undefined;

    if (assets.mobile) {
        const sub = std.fmt.bufPrint(&name, "tracks/{s}/t{d}.etc", .{ tag, k }) catch return std.mem.zeroes(rl.Texture2D);

        if (etc.load(assets.file(&buf, sub))) |tex| return tex;
    }

    const sub = std.fmt.bufPrint(&name, "tracks/{s}/t{d}.jpg", .{ tag, k }) catch return std.mem.zeroes(rl.Texture2D);
    const tex = mips.load(assets.file(&buf, sub).ptr);

    rl.SetTextureFilter(tex, rl.TEXTURE_FILTER_TRILINEAR);

    return tex;
}

pub fn load(tag: []const u8) void {
    unload();
    parse(tag) catch |e| {
        std.log.err("track {s}: {s}", .{ tag, @errorName(e) });
        unload();

        return;
    };
    loaded = true;
    memlog.at("track parsed");
    assets.pace();
    trackside.load(tag);
    memlog.at("track loaded");
}

fn parse(tag: []const u8) !void {
    const gpa = std.heap.page_allocator;
    var name: [96]u8 = undefined;
    var buf: [512]u8 = undefined;
    const sub = try std.fmt.bufPrint(&name, "tracks/{s}/track.bin", .{tag});
    var size: c_int = 0;
    const raw = rl.LoadFileData(assets.file(&buf, sub).ptr, &size) orelse return error.Missing;

    defer rl.UnloadFileData(raw);

    const data = raw[0..@intCast(size)];

    if (data.len < 16 or !std.mem.eql(u8, data[0..4], "DFTK")) return error.Format;

    var at: usize = 4;

    const version = try read(u32, data, &at);

    if (version < 1 or version > 4) return error.Version;

    const texture_count = try read(u32, data, &at);
    const chunk_count = try read(u32, data, &at);

    textures = try gpa.alloc(rl.Texture2D, texture_count);

    for (textures, 0..) |*t, k| {
        assets.pace();
        t.* = loadTexture(tag, k);
    }

    chunks = try gpa.alloc(Chunk, chunk_count);

    for (chunks) |*c| c.* = .{ .center = .{}, .radius = 0, .parts = @splat(&.{}) };

    order = try gpa.alloc(u16, chunk_count);
    keys = try gpa.alloc(f32, chunk_count);

    if (version == 4) {
        for (chunks) |*c| {
            assets.pace();
            try packedChunk(c, data, &at, texture_count);
        }
    } else for (chunks) |*c| {
        assets.pace();
        c.center = .{ .x = try readF(data, &at), .y = try readF(data, &at), .z = try readF(data, &at) };
        c.radius = try readF(data, &at);

        const lods = try read(u32, data, &at);

        for (0..lods) |l| {
            const parts = try gpa.alloc(Part, try read(u32, data, &at));

            if (version >= 3) {
                const e = try readF(data, &at);

                if (l < lod_count) c.err[l] = e;
            }
            var filled: usize = 0;

            errdefer gpa.free(parts);

            for (parts) |*p| {
                const tex = try read(u32, data, &at);
                const vc = try read(u32, data, &at);
                const ic = try read(u32, data, &at);
                const pos = try slice(f32, data, &at, vc * 3);
                const nrm = try slice(f32, data, &at, vc * 3);
                const uv = try slice(f32, data, &at, vc * 2);
                const mask = if (version >= 2) try slice(u8, data, &at, vc) else &[_]u8{};
                const idx = try slice(u16, data, &at, ic);

                p.* = .{ .mesh = std.mem.zeroes(rl.Mesh), .texture = 0 };

                if (!sane(pos, idx, vc, tex, texture_count)) {
                    std.log.err("track {s}: bad part skipped", .{tag});

                    continue;
                }

                p.* = .{ .mesh = try upload(pos, nrm, uv, mask, idx), .texture = tex };
                filled += 1;
            }

            if (l < lod_count) c.parts[l] = parts else {
                for (parts) |p| drop(p.mesh);
                gpa.free(parts);
            }
        }

        for (1..lod_count) |l| {
            if (c.parts[l].len == 0) {
                c.parts[l] = c.parts[l - 1];
                c.err[l] = c.err[l - 1];
            }
        }
    }

    material = rl.LoadMaterialDefault();

    if (roads) {
        var dbuf: [512]u8 = undefined;

        detail = mips.load(assets.file(&dbuf, "tracks/detail.png").ptr);

        if (detail.id != 0) {
            rl.SetTextureFilter(detail, rl.TEXTURE_FILTER_TRILINEAR);
            rl.SetTextureWrap(detail, rl.TEXTURE_WRAP_REPEAT);
        }
    }
}

const Pool = struct {
    pos: []f32,
    nrm: []f32,
    uv: []f32,
    mask: []u8,
    local: []u32,
};

fn plane(data: []const u8, at: *usize, n: usize, width: usize) ![]const u8 {
    if (at.* + n * width > data.len) return error.Truncated;

    const s = data[at.* .. at.* + n * width];

    at.* += n * width;

    return s;
}

fn planar(comptime T: type, bytes: []const u8, n: usize, i: usize, k: usize) T {
    var v: T = 0;

    inline for (0..@sizeOf(T)) |b| v |= @as(T, bytes[(k * @sizeOf(T) + b) * n + i]) << (8 * b);

    return v;
}

fn unzig(comptime T: type, z: T) i64 {
    return @as(i64, @intCast(z >> 1)) ^ -@as(i64, @intCast(z & 1));
}

fn readPool(gpa: std.mem.Allocator, data: []const u8, at: *usize, vc: usize) !Pool {
    var f: [10]f32 = undefined;

    for (&f) |*x| x.* = try readF(data, at);

    const pos = try gpa.alloc(f32, vc * 3);
    const nrm = try gpa.alloc(f32, vc * 3);
    const uv = try gpa.alloc(f32, vc * 2);
    const mask = try gpa.alloc(u8, vc);
    const local = try gpa.alloc(u32, vc);
    const pq = try plane(data, at, vc, 6);
    const nq = try plane(data, at, vc, 2);
    const uq = try plane(data, at, vc, 4);

    @memcpy(mask, try plane(data, at, vc, 1));
    @memset(local, std.math.maxInt(u32));

    var acc: [3]i64 = @splat(0);
    var uacc: [2]i64 = @splat(0);

    for (0..vc) |i| {
        for (0..3) |k| {
            acc[k] += unzig(u16, planar(u16, pq, vc, i, k));
            pos[i * 3 + k] = f[k] + @as(f32, @floatFromInt(acc[k] & 0xffff)) * f[3 + k];
        }

        for (0..2) |k| {
            uacc[k] += unzig(u16, planar(u16, uq, vc, i, k));
            uv[i * 2 + k] = f[6 + k] + @as(f32, @floatFromInt(uacc[k] & 0xffff)) * f[8 + k];
        }

        var x = @as(f32, @floatFromInt(@as(i8, @bitCast(nq[i])))) / 127.0;
        var y = @as(f32, @floatFromInt(@as(i8, @bitCast(nq[vc + i])))) / 127.0;
        const z = 1 - @abs(x) - @abs(y);

        if (z < 0) {
            const ox = x;

            x = (1 - @abs(y)) * (if (ox >= 0) @as(f32, 1) else -1);
            y = (1 - @abs(ox)) * (if (y >= 0) @as(f32, 1) else -1);
        }

        const len = @sqrt(x * x + y * y + z * z);

        nrm[i * 3 + 0] = x / len;
        nrm[i * 3 + 1] = y / len;
        nrm[i * 3 + 2] = z / len;
    }

    return .{ .pos = pos, .nrm = nrm, .uv = uv, .mask = mask, .local = local };
}

fn freePool(gpa: std.mem.Allocator, p: Pool) void {
    gpa.free(p.pos);
    gpa.free(p.nrm);
    gpa.free(p.uv);
    gpa.free(p.mask);
    gpa.free(p.local);
}

fn packedPart(gpa: std.mem.Allocator, pool: Pool, data: []const u8, at: *usize, tex: u32) !Part {
    const ic = try read(u32, data, at);
    const iq = try plane(data, at, ic, 4);
    const idx = try gpa.alloc(u16, ic);
    const used = try gpa.alloc(u32, ic);

    defer gpa.free(idx);
    defer gpa.free(used);

    var acc: i64 = 0;
    var count: usize = 0;

    for (0..ic) |i| {
        acc += unzig(u32, planar(u32, iq, ic, i, 0));

        const g: usize = @intCast(acc & 0xffffffff);

        if (g >= pool.mask.len) return error.Format;

        if (pool.local[g] == std.math.maxInt(u32)) {
            if (count >= 65535) return error.Format;

            pool.local[g] = @intCast(count);
            used[count] = @intCast(g);
            count += 1;
        }

        idx[i] = @intCast(pool.local[g]);
    }

    const pos = try gpa.alloc(f32, count * 3);
    const nrm = try gpa.alloc(f32, count * 3);
    const uv = try gpa.alloc(f32, count * 2);
    const mask = try gpa.alloc(u8, count);

    defer gpa.free(pos);
    defer gpa.free(nrm);
    defer gpa.free(uv);
    defer gpa.free(mask);

    for (used[0..count], 0..) |g, j| {
        @memcpy(pos[j * 3 ..][0..3], pool.pos[g * 3 ..][0..3]);
        @memcpy(nrm[j * 3 ..][0..3], pool.nrm[g * 3 ..][0..3]);
        @memcpy(uv[j * 2 ..][0..2], pool.uv[g * 2 ..][0..2]);
        mask[j] = pool.mask[g];
        pool.local[g] = std.math.maxInt(u32);
    }

    if (count == 0 or ic % 3 != 0) return .{ .mesh = std.mem.zeroes(rl.Mesh), .texture = 0 };

    return .{ .mesh = try upload(pos, nrm, uv, mask, idx), .texture = tex };
}

fn packedChunk(c: *Chunk, data: []const u8, at: *usize, texture_count: u32) !void {
    const gpa = std.heap.page_allocator;
    const scratch = std.heap.c_allocator;

    c.center = .{ .x = try readF(data, at), .y = try readF(data, at), .z = try readF(data, at) };
    c.radius = try readF(data, at);

    const levels = try read(u32, data, at);
    const groups = try read(u32, data, at);

    if (levels > lod_count) return error.Format;

    for (0..levels) |l| c.err[l] = try readF(data, at);

    var lists: [lod_count]std.ArrayList(Part) = @splat(.empty);

    defer for (&lists) |*list| list.deinit(scratch);

    for (0..groups) |_| {
        const vc = try read(u32, data, at);
        const tex = try read(u32, data, at);

        if (tex >= texture_count) return error.Format;

        const pool = try readPool(scratch, data, at, vc);

        defer freePool(scratch, pool);

        for (0..levels) |l| {
            const parts = try read(u32, data, at);

            for (0..parts) |_| {
                const p = try packedPart(scratch, pool, data, at, tex);

                if (p.mesh.triangleCount > 0) try lists[l].append(scratch, p);
            }
        }
    }

    for (0..levels) |l| {
        if (lists[l].items.len > 0) c.parts[l] = try gpa.dupe(Part, lists[l].items);
    }

    var l: usize = lod_count;

    while (l > 1) {
        l -= 1;

        if (c.parts[l - 1].len == 0) {
            c.parts[l - 1] = c.parts[l];
            c.err[l - 1] = c.err[l];
        }
    }

    for (1..lod_count) |k| {
        if (c.parts[k].len == 0) {
            c.parts[k] = c.parts[k - 1];
            c.err[k] = c.err[k - 1];
        }
    }
}

fn sane(pos: []align(1) const f32, idx: []align(1) const u16, vc: u32, tex: u32, texture_count: u32) bool {
    if (vc == 0 or idx.len % 3 != 0 or tex >= texture_count) return false;

    for (idx) |i| {
        if (i >= vc) return false;
    }

    for (pos) |v| {
        if (!std.math.isFinite(v) or @abs(v) > 20000) return false;
    }

    return true;
}

fn drop(mesh: rl.Mesh) void {
    var m = mesh;

    if (m.vaoId == 0 and m.vboId == null) return;

    m.indices = null;
    rl.UnloadMesh(m);
}

pub fn unload() void {
    const gpa = std.heap.page_allocator;

    trackside.unload();

    for (chunks) |c| {
        for (0..lod_count) |l| {
            if (l > 0 and c.parts[l].ptr == c.parts[l - 1].ptr) continue;

            for (c.parts[l]) |p| drop(p.mesh);

            if (c.parts[l].len > 0) gpa.free(c.parts[l]);
        }
    }

    for (textures) |t| {
        if (t.id != 0) rl.UnloadTexture(t);
    }

    if (detail.id != 0) rl.UnloadTexture(detail);

    detail = std.mem.zeroes(rl.Texture2D);
    roads = false;

    if (chunks.len > 0) gpa.free(chunks);
    if (textures.len > 0) gpa.free(textures);
    if (order.len > 0) gpa.free(order);
    if (keys.len > 0) gpa.free(keys);

    chunks = &.{};
    textures = &.{};
    order = &.{};
    keys = &.{};
    loaded = false;
}

fn pick(c: *Chunk, distance: f32, pixel_angle: f32, tolerance: f32) usize {
    const k = 1 / (@max(distance, 1) * pixel_angle);
    var lod: usize = c.lod;

    while (lod > 0 and c.err[lod] * k > tolerance * (1 + slack)) lod -= 1;
    while (lod < lod_count - 1 and c.err[lod + 1] * k < tolerance * (1 - slack)) lod += 1;

    c.lod = @intCast(lod);

    return lod;
}

pub fn draw(r: *gfx.Renderer, eye: Vec3) void {
    if (!loaded or r.skip or r.phase == .shadow) return;

    trackside.drawOpaque(r, eye);

    defer trackside.drawCutout(r, eye);

    var n: usize = 0;
    const visibility = pvs.fromEye(eye);

    for (chunks, 0..) |c, i| {
        const d = c.center.sub(eye).length() - c.radius;

        if (d > reach) continue;
        if (!gfx.sphereVisible(c.center, c.radius)) continue;
        if (!visibility.visible(c.center, c.radius)) continue;

        order[n] = @intCast(i);
        keys[i] = d;
        n += 1;
    }

    std.mem.sort(u16, order[0..n], keys, struct {
        fn less(k: []f32, a: u16, b: u16) bool {
            return k[a] < k[b];
        }
    }.less);

    var mat = material;

    mat.shader = r.lit_open;
    r.setSurface(.{ .roughness = 1, .metallic = 0 });
    r.setDetailMode(if (detail.id != 0) 7 else 0);

    if (detail.id != 0) {
        rlgl.rlActiveTextureSlot(detail_slot);
        rlgl.rlEnableTexture(detail.id);
        rlgl.rlActiveTextureSlot(0);
    }

    defer r.setDetailMode(0);

    visible_tris = 0;
    visible_chunks = @intCast(n);
    lod_hist = @splat(0);

    const pixel_angle = gfx.pixelAngle();
    const tolerance = if (trackside.active()) backdrop_px else tolerance_px;
    for (order[0..n]) |ci| {
        const c = &chunks[ci];
        const lod = pick(c, keys[ci], pixel_angle, tolerance);
        const bis = @import("render.zig").bis;
        const bisd = @import("render.zig").bisd;

        if (bis & 4096 != 0 and keys[ci] < bisd) continue;
        if (bis & 8192 != 0 and keys[ci] >= bisd) continue;

        lod_hist[lod] += 1;

        for (c.parts[lod]) |p| {
            if (p.mesh.triangleCount == 0) continue;

            mat.maps[0].texture = textures[p.texture];
            visible_tris += @intCast(p.mesh.triangleCount);
            gfx.tally(p.mesh, 1);
            rl.DrawMesh(p.mesh, mat, identity);
        }
    }
}

const identity: rl.Matrix = .{ .m0 = 1, .m5 = 1, .m10 = 1, .m15 = 1 };
