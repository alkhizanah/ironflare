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

const binary_formats = 0x87fe;
const binary_length = 0x8741;
const link_status = 0x8b82;
const max_bytes = 128 * 1024;
const Header = extern struct { key: u64, checksum: u64, format: u32, len: u32 };

fn keyFor(v: []const u8, f: []const u8) ?u64 {
    var formats: c_int = 0;
    glGetIntegerv(binary_formats, &formats);
    if (formats <= 0) return null;

    // Increment the seed if raylib's link bindings change.
    var hash = std.hash.Wyhash.init(1);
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
    if (len <= 0 or len > max_bytes) return;
    const buf = std.heap.c_allocator.alloc(u8, @intCast(len)) catch return;
    defer std.heap.c_allocator.free(buf);
    var format: c_uint = 0;
    glGetProgramBinary(id, len, &len, &format, buf.ptr);
    if (glGetError() != 0 or len <= 0 or len > buf.len) return;
    const bytes = buf[0..@intCast(len)];
    const head = Header{ .key = key, .checksum = std.hash.Wyhash.hash(format, bytes), .format = format, .len = @intCast(len) };
    const file = std.c.fopen(path.ptr, "wb") orelse return;
    defer _ = std.c.fclose(file);
    if (std.c.fwrite(std.mem.asBytes(&head).ptr, 1, @sizeOf(Header), file) == @sizeOf(Header)) _ = std.c.fwrite(bytes.ptr, 1, bytes.len, file);
}

fn pathFor(buf: *[96]u8, slot: u8) [:0]const u8 {
    return std.fmt.bufPrintSentinel(buf, "/data/data/com.dronefire.game/cache/if-gl-{d}.bin", .{slot}, 0) catch unreachable;
}

pub fn load(v: [:0]const u8, f: [:0]const u8) rl.Shader {
    const key = keyFor(v, f) orelse return rl.LoadShaderFromMemory(v, f);
    // Four candidate slots per program, 256 files total, at most 32 MiB
    // of payload. Never enumerate the directory or retain binaries in RAM.
    var buf: [96]u8 = undefined;
    var slot: u8 = @truncate(key);
    for (0..4) |i| {
        const probe: u8 = @truncate(key >> @intCast(i * 8));
        const file = std.c.fopen(pathFor(&buf, probe).ptr, "rb") orelse {
            slot = probe;
            break;
        };
        defer _ = std.c.fclose(file);
        var head: Header = undefined;
        if (std.c.fread(std.mem.asBytes(&head).ptr, 1, @sizeOf(Header), file) != @sizeOf(Header)) {
            slot = probe;
            break;
        }
        if (head.key != key) continue;
        if (restore(file, head)) |sh| return sh;
        slot = probe;
        break;
    }
    const sh = rl.LoadShaderFromMemory(v, f);
    save(pathFor(&buf, slot), key, sh.id);
    return sh;
}
