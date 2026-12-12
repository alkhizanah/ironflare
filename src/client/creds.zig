const std = @import("std");
const builtin = @import("builtin");
const shared = @import("shared");
const assets = @import("assets.zig");
const settings = @import("settings.zig");

const wire = shared.net;
const login = shared.login;
const c = std.c;
const Aead = std.crypto.aead.chacha_poly.XChaCha20Poly1305;
const windows = builtin.os.tag == .windows;

const file_name = "login.dat";
const magic = "DFL1";
// Keep the saved-login key stable across product renames.
const key: [Aead.key_length]u8 = "dronefire-saved-login-scramble-1".*;
const plain_len = wire.name_len + 1 + login.pass_max;
const file_len = magic.len + Aead.nonce_length + plain_len + Aead.tag_length;

extern "c" fn remove(path: [*:0]const u8) c_int;
extern "c" fn rename(from: [*:0]const u8, to: [*:0]const u8) c_int;

pub const Login = struct {
    name: [wire.name_len]u8 = @splat(0),
    pass: [login.pass_max]u8 = @splat(0),
    pass_len: u8 = 0,

    pub fn of(name: [wire.name_len]u8, word: []const u8) Login {
        var out: Login = .{ .name = name, .pass_len = @intCast(@min(word.len, login.pass_max)) };

        @memcpy(out.pass[0..out.pass_len], word[0..out.pass_len]);

        return out;
    }

    pub fn password(l: *const Login) []const u8 {
        return l.pass[0..l.pass_len];
    }

    pub fn same(l: *const Login, other: *const Login) bool {
        return std.mem.eql(u8, &l.name, &other.name) and std.mem.eql(u8, l.password(), other.password());
    }

    pub fn wipe(l: *Login) void {
        std.crypto.secureZero(u8, &l.pass);
        l.pass_len = 0;
    }
};

fn hooked() bool {
    return c.getenv("DF_NAME") != null or c.getenv("DF_PASS") != null or c.getenv("DF_FAKESTATS") != null;
}

fn filePath(buf: []u8) ?[:0]const u8 {
    if (assets.mobile) return "/data/data/com.dronefire.game/files/" ++ file_name;

    return settings.configFile(buf, file_name);
}

pub fn load() ?Login {
    if (hooked()) return null;

    var path_buf: [600]u8 = undefined;
    const path = filePath(&path_buf) orelse return null;
    const f = c.fopen(path.ptr, "rb") orelse return null;
    var data: [file_len + 1]u8 = undefined;
    const got = c.fread(&data, 1, data.len, f);

    _ = c.fclose(f);

    if (got != file_len or !std.mem.eql(u8, data[0..magic.len], magic)) return null;

    const nonce = data[magic.len..][0..Aead.nonce_length].*;
    const body = data[magic.len + Aead.nonce_length ..][0..plain_len];
    const tag = data[file_len - Aead.tag_length ..][0..Aead.tag_length].*;
    var plain: [plain_len]u8 = undefined;

    defer std.crypto.secureZero(u8, &plain);

    Aead.decrypt(&plain, body, tag, magic, nonce, key) catch return null;

    const len = plain[wire.name_len];
    const name = plain[0..wire.name_len].*;

    if (len > login.pass_max) return null;

    var out = Login.of(name, plain[wire.name_len + 1 ..][0..len]);

    if (!login.validName(wire.nameSlice(&out.name)) or !login.validPassword(out.password())) {
        out.wipe();

        return null;
    }

    return out;
}

pub fn save(l: *const Login) void {
    if (hooked()) return;

    if (load()) |found| {
        var old = found;

        defer old.wipe();

        if (old.same(l)) return;
    }

    var plain: [plain_len]u8 = @splat(0);

    defer std.crypto.secureZero(u8, &plain);

    @memcpy(plain[0..wire.name_len], &l.name);

    plain[wire.name_len] = l.pass_len;

    @memcpy(plain[wire.name_len + 1 ..], &l.pass);

    var data: [file_len]u8 = undefined;
    var nonce: [Aead.nonce_length]u8 = undefined;
    var tag: [Aead.tag_length]u8 = undefined;

    login.randomBytes(&nonce);
    Aead.encrypt(data[magic.len + Aead.nonce_length ..][0..plain_len], &tag, &plain, magic, nonce, key);
    @memcpy(data[0..magic.len], magic);
    @memcpy(data[magic.len..][0..Aead.nonce_length], &nonce);
    @memcpy(data[file_len - Aead.tag_length ..], &tag);

    var path_buf: [600]u8 = undefined;
    var temp_buf: [608]u8 = undefined;
    const path = filePath(&path_buf) orelse return;
    const temp = std.fmt.bufPrintSentinel(&temp_buf, "{s}.tmp", .{path}, 0) catch return;

    if (!write(temp, &data)) {
        _ = remove(temp.ptr);

        return;
    }

    if (windows) _ = remove(path.ptr);

    if (rename(temp.ptr, path.ptr) != 0) _ = remove(temp.ptr);
}

fn write(path: [:0]const u8, data: []const u8) bool {
    _ = remove(path.ptr);

    if (windows) {
        const f = c.fopen(path.ptr, "wb") orelse return false;
        const put = c.fwrite(data.ptr, 1, data.len, f);

        return c.fclose(f) == 0 and put == data.len;
    }

    const f = c.open(path.ptr, .{ .ACCMODE = .WRONLY, .CREAT = true, .EXCL = true }, @as(c_uint, 0o600));

    if (f < 0) return false;

    const put = c.write(f, data.ptr, data.len);
    const synced = c.fsync(f) == 0;

    return c.close(f) == 0 and synced and put == data.len;
}

pub fn forget(l: *const Login) bool {
    var old = load() orelse return false;

    defer old.wipe();

    if (!old.same(l)) return false;

    drop();

    return true;
}

pub fn drop() void {
    if (hooked()) return;

    var path_buf: [600]u8 = undefined;
    const path = filePath(&path_buf) orelse return;

    _ = remove(path.ptr);
}
