// Android driver binaries are local, disposable and tied to the exact GLSL
// and driver. An update, partial write or rejected link falls back to raylib.
const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");

extern fn glGetString(name: c_uint) ?[*:0]const u8;
extern fn glGetIntegerv(name: c_uint, value: *c_int) void;
extern fn glGetProgramiv(id: c_uint, name: c_uint, value: *c_int) void;
extern fn glCreateProgram() c_uint;
extern fn glDeleteProgram(id: c_uint) void;
extern fn glGetProgramBinary(id: c_uint, capacity: c_int, len: *c_int, format: *c_uint, data: [*]u8) void;
extern fn glProgramBinary(id: c_uint, format: c_uint, data: [*]const u8, len: c_int) void;
extern fn glGetError() c_uint;

extern fn eglGetCurrentDisplay() ?*anyopaque;
extern fn eglGetCurrentContext() ?*anyopaque;
extern fn eglQueryContext(display: ?*anyopaque, context: ?*anyopaque, name: c_int, value: *c_int) c_uint;
extern fn eglChooseConfig(display: ?*anyopaque, attributes: [*]const c_int, configs: [*]?*anyopaque, size: c_int, count: *c_int) c_uint;
extern fn eglCreateContext(display: ?*anyopaque, config: ?*anyopaque, share: ?*anyopaque, attributes: [*]const c_int) ?*anyopaque;
extern fn eglCreatePbufferSurface(display: ?*anyopaque, config: ?*anyopaque, attributes: [*]const c_int) ?*anyopaque;
extern fn eglMakeCurrent(display: ?*anyopaque, draw: ?*anyopaque, read: ?*anyopaque, context: ?*anyopaque) c_uint;
extern fn eglBindAPI(api: c_uint) c_uint;
extern fn eglDestroyContext(display: ?*anyopaque, context: ?*anyopaque) c_uint;
extern fn eglDestroySurface(display: ?*anyopaque, surface: ?*anyopaque) c_uint;
extern fn eglReleaseThread() c_uint;

const binary_formats = 0x87fe;
const binary_length = 0x8741;
const link_status = 0x8b82;
const max_bytes = 256 * 1024;
const slots = 512;
const probes = 6;
const Header = extern struct { key: u64, checksum: u64, format: u32, len: u32, build: u64 };

fn buildStamp() u64 {
    const info = @import("build_info");

    return std.hash.Wyhash.hash(info.release_number, info.commit);
}

fn keyFor(v: []const u8, f: []const u8) ?u64 {
    var formats: c_int = 0;
    glGetIntegerv(binary_formats, &formats);
    if (formats <= 0) return null;

    // Increment the seed if raylib's link bindings change.
    var hash = std.hash.Wyhash.init(2);
    for ([_]c_uint{ 0x1f00, 0x1f01, 0x1f02, 0x8b8c }) |name| {
        hash.update(std.mem.span(glGetString(name) orelse return null));
        hash.update("\x00");
    }
    hash.update(v);
    hash.update("\x00");
    hash.update(f);
    return hash.final();
}

// Match the default raylib LoadShaderFromMemory bindings. Locations are
// process-local and must be looked up again on the freshly linked object.
fn wrap(id: c_uint) ?rl.Shader {
    const count = rlgl.RL_MAX_SHADER_LOCATIONS;
    const locs: [*]c_int = @ptrCast(@alignCast(rl.MemAlloc(count * @sizeOf(c_int)) orelse return null));
    @memset(locs[0..count], -1);
    inline for (.{
        .{ rl.SHADER_LOC_VERTEX_POSITION, "vertexPosition" },
        .{ rl.SHADER_LOC_VERTEX_TEXCOORD01, "vertexTexCoord" },
        .{ rl.SHADER_LOC_VERTEX_TEXCOORD02, "vertexTexCoord2" },
        .{ rl.SHADER_LOC_VERTEX_NORMAL, "vertexNormal" },
        .{ rl.SHADER_LOC_VERTEX_TANGENT, "vertexTangent" },
        .{ rl.SHADER_LOC_VERTEX_COLOR, "vertexColor" },
        .{ rl.SHADER_LOC_VERTEX_BONEIDS, "vertexBoneIndices" },
        .{ rl.SHADER_LOC_VERTEX_BONEWEIGHTS, "vertexBoneWeights" },
        .{ rl.SHADER_LOC_VERTEX_INSTANCETRANSFORM, "instanceTransform" },
    }) |a| locs[a[0]] = rlgl.rlGetLocationAttrib(id, a[1]);
    inline for (.{
        .{ rl.SHADER_LOC_MATRIX_MVP, "mvp" },
        .{ rl.SHADER_LOC_MATRIX_VIEW, "matView" },
        .{ rl.SHADER_LOC_MATRIX_PROJECTION, "matProjection" },
        .{ rl.SHADER_LOC_MATRIX_MODEL, "matModel" },
        .{ rl.SHADER_LOC_MATRIX_NORMAL, "matNormal" },
        .{ rl.SHADER_LOC_MATRIX_BONETRANSFORMS, "boneMatrices" },
        .{ rl.SHADER_LOC_COLOR_DIFFUSE, "colDiffuse" },
        .{ rl.SHADER_LOC_MAP_ALBEDO, "texture0" },
        .{ rl.SHADER_LOC_MAP_METALNESS, "texture1" },
        .{ rl.SHADER_LOC_MAP_NORMAL, "texture2" },
    }) |u| locs[u[0]] = rlgl.rlGetLocationUniform(id, u[1]);
    return .{ .id = id, .locs = locs };
}

fn restore(file: *std.c.FILE, head: Header) ?rl.Shader {
    if (head.len == 0 or head.len > max_bytes) return null;
    const buf = std.heap.c_allocator.alloc(u8, head.len) catch return null;
    defer std.heap.c_allocator.free(buf);
    if (std.c.fread(buf.ptr, 1, buf.len, file) != buf.len or std.hash.Wyhash.hash(head.format, buf) != head.checksum) return null;

    const id = glCreateProgram();
    if (id == 0) return null;
    glProgramBinary(id, head.format, buf.ptr, @intCast(buf.len));
    var linked: c_int = 0;
    glGetProgramiv(id, link_status, &linked);
    if (glGetError() == 0 and linked != 0) {
        if (wrap(id)) |program| {
            rl.TraceLog(rl.LOG_INFO, "SHADER: cache hit (%u bytes)", head.len);
            return program;
        }
    }
    glDeleteProgram(id);
    return null;
}

fn save(path: [:0]const u8, key: u64, id: c_uint) void {
    if (id == 0 or id == rlgl.rlGetShaderIdDefault()) return;
    var len: c_int = 0;
    glGetProgramiv(id, binary_length, &len);
    if (len <= 0 or len > max_bytes) {
        rl.TraceLog(rl.LOG_INFO, "SHADER: not cached (%i bytes)", len);
        return;
    }
    const buf = std.heap.c_allocator.alloc(u8, @intCast(len)) catch return;
    defer std.heap.c_allocator.free(buf);
    var format: c_uint = 0;
    glGetProgramBinary(id, len, &len, &format, buf.ptr);
    if (glGetError() != 0 or len <= 0 or len > buf.len) return;
    const bytes = buf[0..@intCast(len)];
    const head = Header{ .key = key, .checksum = std.hash.Wyhash.hash(format, bytes), .format = format, .len = @intCast(len), .build = buildStamp() };
    const file = std.c.fopen(path.ptr, "wb") orelse return;
    defer _ = std.c.fclose(file);
    if (std.c.fwrite(std.mem.asBytes(&head).ptr, 1, @sizeOf(Header), file) == @sizeOf(Header)) _ = std.c.fwrite(bytes.ptr, 1, bytes.len, file);
}

const default_package = "com.dronefire.game";
const max_package = 128;

var package_buf: [max_package + 1]u8 = undefined;
var package_name: ?[]const u8 = null;

fn validPackage(name: []const u8) bool {
    if (name.len == 0 or name.len > max_package or !std.ascii.isAlphabetic(name[0])) return false;
    if (std.mem.indexOfScalar(u8, name, '.') == null or std.mem.indexOf(u8, name, "..") != null) return false;

    for (name) |c| {
        if (!std.ascii.isAlphanumeric(c) and c != '.' and c != '_') return false;
    }

    return true;
}

fn readPackage() []const u8 {
    const file = std.c.fopen("/proc/self/cmdline", "rb") orelse return default_package;
    defer _ = std.c.fclose(file);

    const len = std.c.fread(&package_buf, 1, package_buf.len, file);
    const end = std.mem.indexOfScalar(u8, package_buf[0..len], 0) orelse return default_package;
    const name = package_buf[0..end];

    return if (validPackage(name)) name else default_package;
}

pub fn package() []const u8 {
    return package_name orelse {
        const name = readPackage();

        package_name = name;

        return name;
    };
}

fn pathFor(buf: *[192]u8, slot: usize) [:0]const u8 {
    return std.fmt.bufPrintSentinel(buf, "/data/data/{s}/cache/if-gl-{d}.bin", .{ package(), slot }, 0) catch unreachable;
}

test "package names" {
    try std.testing.expect(validPackage(default_package));
    try std.testing.expect(validPackage("com.dronefire.vbfi"));
    try std.testing.expect(!validPackage(""));
    try std.testing.expect(!validPackage("zygote64"));
    try std.testing.expect(!validPackage("com.a/../b"));
    try std.testing.expect(!validPackage("com..a"));
    try std.testing.expect(!validPackage("com.a:remote"));
}

const Place = struct { slot: usize, taken: u32, shader: ?rl.Shader = null, found: bool = false, broken: bool = false };

// Six candidate slots per program among 512 files. A slot left by another
// build goes first, then one picked by the key. Never enumerate the directory
// or retain binaries in RAM.
fn place(key: u64, link: bool) Place {
    var buf: [192]u8 = undefined;
    var old: ?usize = null;
    var taken: u32 = 0;
    const stamp = buildStamp();

    for (0..probes) |i| {
        const probe: usize = @intCast((key >> @intCast(i * 9)) % slots);
        const file = std.c.fopen(pathFor(&buf, probe).ptr, "rb") orelse {
            old = old orelse probe;
            break;
        };
        defer _ = std.c.fclose(file);
        var head: Header = undefined;

        if (std.c.fread(std.mem.asBytes(&head).ptr, 1, @sizeOf(Header), file) != @sizeOf(Header)) {
            old = old orelse probe;
            continue;
        }

        if (head.key == key) {
            if (!link) return .{ .slot = probe, .taken = taken, .found = true };
            if (restore(file, head)) |sh| return .{ .slot = probe, .taken = taken, .shader = sh, .found = true };

            return .{ .slot = probe, .taken = taken, .broken = true };
        }

        if (head.build != stamp) old = old orelse probe else taken += 1;
    }

    return .{
        .slot = old orelse @as(usize, @intCast((key >> @intCast((key >> 60) % probes * 9)) % slots)),
        .taken = taken,
    };
}

const Tally = struct { hits: u32 = 0, fresh: u32 = 0, full: u32 = 0, broken: u32 = 0, seconds: f64 = 0, threaded: u32 = 0, waited: f64 = 0 };

var tally: Tally = .{};
var frames: u32 = 0;

// One line per map load, a few frames after the last program was made.
pub fn frame() void {
    if (tally.hits + tally.fresh + tally.full + tally.broken == 0) {
        frames = 0;

        return;
    }

    frames += 1;

    if (frames < 90) return;

    var line: [256]u8 = undefined;
    const text = std.fmt.bufPrintSentinel(&line, "PROGRAMS: {d} cache hits, {d} made (no file {d}, all slots taken {d}, file rejected {d}) in {d:.1} s, {d} made on {d} threads in {d:.1} s", .{
        tally.hits,
        tally.fresh + tally.full + tally.broken,
        tally.fresh,
        tally.full,
        tally.broken,
        tally.seconds,
        tally.threaded,
        threads(),
        tally.waited,
    }, 0) catch return;

    rl.TraceLog(rl.LOG_INFO, "%s", text.ptr);
    tally = .{};
    frames = 0;
}

pub fn load(v: [:0]const u8, f: [:0]const u8) rl.Shader {
    const started = rl.GetTime();
    defer tally.seconds += rl.GetTime() - started;

    frames = 0;

    const key = keyFor(v, f) orelse {
        tally.fresh += 1;

        return rl.LoadShaderFromMemory(v, f);
    };
    const at = place(key, true);

    if (at.shader) |sh| {
        tally.hits += 1;

        return sh;
    }

    if (at.broken) tally.broken += 1 else if (at.taken == probes) tally.full += 1 else tally.fresh += 1;

    const sh = rl.LoadShaderFromMemory(v, f);
    var buf: [192]u8 = undefined;

    save(pathFor(&buf, at.slot), key, sh.id);

    return sh;
}

// Programs collected while `gathering` is on are compiled into the cache
// files by a few threads, each with its own small GL context. The main thread
// keeps the spinner going and then loads them as cache hits.
pub var gathering = false;

const Source = struct { v: [:0]const u8, f: [:0]u8 };
const max_queue = 64;

var queue: [max_queue]Source = undefined;
var queued: usize = 0;
var next = std.atomic.Value(usize).init(0);
var active = std.atomic.Value(usize).init(0);
var made = std.atomic.Value(u32).init(0);
var mutex: std.Io.Mutex = .init;
var wanted: ?usize = null;

const io = std.Io.Threaded.global_single_threaded.io();

pub fn threads() usize {
    return wanted orelse {
        const raw = @import("walkcam.zig").setting("DF_LINKTHREADS", "debug.df.linkthreads") orelse 0;
        const n: usize = @intFromFloat(std.math.clamp(raw, 0, 4));

        wanted = n;

        return n;
    };
}

pub fn add(v: [:0]const u8, f: [:0]const u8) void {
    if (queued == max_queue) return;

    queue[queued] = .{ .v = v, .f = std.heap.c_allocator.dupeSentinel(u8, f, 0) catch return };
    queued += 1;
}

const Context = struct { display: ?*anyopaque, config: ?*anyopaque };

pub fn build() void {
    if (queued == 0) return;

    const started = rl.GetTime();
    const display = eglGetCurrentDisplay();
    var id: c_int = 0;
    var configs = [1]?*anyopaque{null};
    var found: c_int = 0;

    next.store(0, .monotonic);
    made.store(0, .monotonic);

    if (display != null and eglQueryContext(display, eglGetCurrentContext(), 0x3028, &id) != 0 and
        eglChooseConfig(display, &[_]c_int{ 0x3028, id, 0x3038 }, &configs, 1, &found) != 0 and found == 1)
    {
        for (0..@min(threads(), queued)) |_| {
            _ = active.fetchAdd(1, .acq_rel);

            const worker = std.Thread.spawn(.{ .stack_size = 4 * 1024 * 1024 }, work, .{Context{ .display = display, .config = configs[0] }}) catch {
                _ = active.fetchSub(1, .acq_rel);
                break;
            };

            worker.detach();
        }
    }

    while (active.load(.acquire) > 0) {
        @import("assets.zig").pace();
        rl.WaitTime(0.004);
    }

    for (queue[0..queued]) |source| std.heap.c_allocator.free(source.f);

    queued = 0;
    tally.threaded += made.load(.monotonic);
    tally.waited += rl.GetTime() - started;
}

fn work(at: Context) void {
    defer _ = active.fetchSub(1, .acq_rel);

    @import("jobs.zig").pin(0xffff);
    _ = eglBindAPI(0x30a0);

    const context = eglCreateContext(at.display, at.config, null, &[_]c_int{ 0x3098, 3, 0x3038 }) orelse return;
    const surface = eglCreatePbufferSurface(at.display, at.config, &[_]c_int{ 0x3057, 1, 0x3056, 1, 0x3038 });

    defer {
        _ = eglMakeCurrent(at.display, null, null, null);
        if (surface) |s| _ = eglDestroySurface(at.display, s);
        _ = eglDestroyContext(at.display, context);
        _ = eglReleaseThread();
    }

    if (eglMakeCurrent(at.display, surface, surface, context) == 0) return;

    while (true) {
        const i = next.fetchAdd(1, .acq_rel);

        if (i >= queued) return;

        const source = queue[i];
        const key = keyFor(source.v, source.f) orelse return;

        if (place(key, false).found) continue;

        const id = rlgl.rlLoadShaderProgram(source.v, source.f);

        if (id == 0 or id == rlgl.rlGetShaderIdDefault()) continue;

        var buf: [192]u8 = undefined;

        mutex.lockUncancelable(io);
        save(pathFor(&buf, place(key, false).slot), key, id);
        mutex.unlock(io);
        glDeleteProgram(id);
        _ = made.fetchAdd(1, .monotonic);
    }
}
