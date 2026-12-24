const std = @import("std");
const Environment = @import("environment.zig").Id;
const net = @import("net.zig");

const X25519 = std.crypto.dh.X25519;
const Aead = std.crypto.aead.chacha_poly.ChaCha20Poly1305;
const Hkdf = std.crypto.kdf.hkdf.HkdfSha256;

pub const pass_min = 6;
pub const pass_max = 64;
pub const plain_len = 7 + pass_max;
pub const sealed_len = plain_len + Aead.tag_length;
pub const challenge_len = 16;
pub const key_len = X25519.public_length;

pub const Intent = enum(u8) { create, join, profile, buy_skin };

pub const Request = struct {
    intent: Intent,
    code: u16 = 0,
    map: u8 = 0,
    environment: Environment = .midday,
    minutes: u8 = 0,
    pass_len: u8 = 0,
    pass: [pass_max]u8 = @splat(0),

    pub fn password(r: *const Request) []const u8 {
        return r.pass[0..r.pass_len];
    }

    pub fn wipe(r: *Request) void {
        std.crypto.secureZero(u8, &r.pass);
        r.pass_len = 0;
    }
};

pub const Session = struct {
    key: [32]u8,

    pub fn wipe(s: *Session) void {
        std.crypto.secureZero(u8, &s.key);
    }
};

fn io() std.Io {
    return std.Io.Threaded.global_single_threaded.io();
}

pub fn randomBytes(buf: []u8) void {
    io().randomSecure(buf) catch io().random(buf);
}

pub fn seatToken() u32 {
    var bytes: [4]u8 = undefined;

    while (true) {
        randomBytes(&bytes);

        const token = std.mem.readInt(u32, &bytes, .little);

        if (token != 0) return token;
    }
}

pub fn newKeyPair() X25519.KeyPair {
    var seed: [X25519.seed_length]u8 = undefined;

    randomBytes(&seed);

    defer std.crypto.secureZero(u8, &seed);

    return X25519.KeyPair.generateDeterministic(seed);
}

pub fn validName(text: []const u8) bool {
    if (text.len < 2 or text.len > net.name_len) return false;

    if (text[0] == ' ' or text[text.len - 1] == ' ') return false;

    for (text) |ch| {
        if (!std.ascii.isAlphanumeric(ch) and ch != ' ' and ch != '_' and ch != '-' and ch != '.') return false;
    }

    return true;
}

pub fn lowerName(name: [net.name_len]u8) [net.name_len]u8 {
    var out = name;

    for (&out) |*ch| ch.* = std.ascii.toLower(ch.*);

    return out;
}

pub fn validPassword(text: []const u8) bool {
    if (text.len < pass_min or text.len > pass_max) return false;

    for (text) |ch| {
        if (ch < 32 or ch >= 127) return false;
    }

    return true;
}

pub fn deriveKey(secret: [X25519.shared_length]u8, client_pub: [key_len]u8, server_pub: [key_len]u8, challenge: [challenge_len]u8, nonce: u32, name: [net.name_len]u8) Session {
    var info: [key_len * 2 + challenge_len + 4 + net.name_len]u8 = undefined;
    var at: usize = 0;

    @memcpy(info[at..][0..key_len], &client_pub);
    at += key_len;
    @memcpy(info[at..][0..key_len], &server_pub);
    at += key_len;
    @memcpy(info[at..][0..challenge_len], &challenge);
    at += challenge_len;
    std.mem.writeInt(u32, info[at..][0..4], nonce, .little);
    at += 4;
    @memcpy(info[at..][0..net.name_len], &name);

    // This label belongs to the network protocol.
    const prk = Hkdf.extract("dronefire-login-v1", &secret);
    var s: Session = .{ .key = undefined };

    Hkdf.expand(&s.key, &info, prk);

    return s;
}

pub fn clientKey(kp: X25519.KeyPair, server_pub: [key_len]u8, challenge: [challenge_len]u8, nonce: u32, name: [net.name_len]u8) ?Session {
    var secret = X25519.scalarmult(kp.secret_key, server_pub) catch return null;

    defer std.crypto.secureZero(u8, &secret);

    return deriveKey(secret, kp.public_key, server_pub, challenge, nonce, name);
}

pub fn serverKey(server_secret: [X25519.secret_length]u8, client_pub: [key_len]u8, server_pub: [key_len]u8, challenge: [challenge_len]u8, nonce: u32, name: [net.name_len]u8) ?Session {
    var secret = X25519.scalarmult(server_secret, client_pub) catch return null;

    defer std.crypto.secureZero(u8, &secret);

    return deriveKey(secret, client_pub, server_pub, challenge, nonce, name);
}

fn aad(nonce: u32, name: [net.name_len]u8) [4 + net.name_len]u8 {
    var out: [4 + net.name_len]u8 = undefined;

    std.mem.writeInt(u32, out[0..4], nonce, .little);
    @memcpy(out[4..], &name);

    return out;
}

pub fn seal(s: Session, nonce: u32, name: [net.name_len]u8, req: Request) [sealed_len]u8 {
    var plain: [plain_len]u8 = @splat(0);
    var out: [sealed_len]u8 = undefined;
    const ad = aad(nonce, name);

    plain[0] = @backingInt(req.intent);
    std.mem.writeInt(u16, plain[1..3], req.code, .little);
    plain[3] = req.map;
    plain[4] = req.pass_len;
    plain[5] = req.minutes;
    plain[6] = @backingInt(req.environment);
    @memcpy(plain[7..], &req.pass);

    Aead.encrypt(out[0..plain_len], out[plain_len..][0..Aead.tag_length], &plain, &ad, @splat(0), s.key);
    std.crypto.secureZero(u8, &plain);

    return out;
}

pub fn open(s: Session, nonce: u32, name: [net.name_len]u8, sealed: *const [sealed_len]u8) ?Request {
    var plain: [plain_len]u8 = undefined;
    const ad = aad(nonce, name);

    Aead.decrypt(&plain, sealed[0..plain_len], sealed[plain_len..][0..Aead.tag_length].*, &ad, @splat(0), s.key) catch return null;

    defer std.crypto.secureZero(u8, &plain);

    if (plain[0] > @backingInt(Intent.buy_skin) or plain[4] > pass_max) return null;

    var req: Request = .{
        .intent = @fromBackingInt(@intCast(plain[0])),
        .code = std.mem.readInt(u16, plain[1..3], .little),
        .map = plain[3],
        .pass_len = plain[4],
        .minutes = plain[5],
        .environment = Environment.fromByte(plain[6]),
    };

    @memcpy(&req.pass, plain[7..]);

    return req;
}

test "handshake round trip" {
    const name = net.nameOf("Rex");
    const nonce: u32 = 0xA1B2C3D5;
    const client = newKeyPair();
    const server = newKeyPair();
    var challenge: [challenge_len]u8 = undefined;

    randomBytes(&challenge);

    const ck = clientKey(client, server.public_key, challenge, nonce, name).?;
    const sk = serverKey(server.secret_key, client.public_key, server.public_key, challenge, nonce, name).?;

    try std.testing.expectEqualSlices(u8, &ck.key, &sk.key);

    var req: Request = .{ .intent = .join, .code = 123, .map = 2, .environment = .galaxy, .minutes = 15, .pass_len = 8 };

    @memcpy(req.pass[0..8], "hunter22");

    const sealed = seal(ck, nonce, name, req);

    try std.testing.expect(std.mem.indexOf(u8, &sealed, "hunter22") == null);

    const got = open(sk, nonce, name, &sealed).?;

    try std.testing.expectEqualSlices(u8, "hunter22", got.password());
    try std.testing.expectEqual(@as(u16, 123), got.code);
    try std.testing.expectEqual(@as(u8, 15), got.minutes);
    try std.testing.expectEqual(Intent.join, got.intent);
    try std.testing.expectEqual(Environment.galaxy, got.environment);
}

test "seat tokens are never zero and do not repeat" {
    var seen: [256]u32 = undefined;

    for (&seen, 0..) |*token, i| {
        token.* = seatToken();

        try std.testing.expect(token.* != 0);
        try std.testing.expect(std.mem.indexOfScalar(u32, seen[0..i], token.*) == null);
    }
}

test "tamper and wrong binding fail" {
    const name = net.nameOf("Rex");
    const client = newKeyPair();
    const server = newKeyPair();
    const challenge: [challenge_len]u8 = @splat(7);
    const ck = clientKey(client, server.public_key, challenge, 5, name).?;
    var req: Request = .{ .intent = .create, .pass_len = 6 };

    @memcpy(req.pass[0..6], "secret");

    var sealed = seal(ck, 5, name, req);

    try std.testing.expect(open(ck, 6, name, &sealed) == null);
    try std.testing.expect(open(ck, 5, net.nameOf("Rey"), &sealed) == null);

    sealed[3] ^= 1;

    try std.testing.expect(open(ck, 5, name, &sealed) == null);

    const other = newKeyPair();
    const wrong = clientKey(other, server.public_key, challenge, 5, name).?;

    sealed[3] ^= 1;

    try std.testing.expect(open(wrong, 5, name, &sealed) == null);
}

test "name and password rules" {
    try std.testing.expect(validName("Rex"));
    try std.testing.expect(validName("a_b-c.9 x"));
    try std.testing.expect(!validName("R"));
    try std.testing.expect(!validName(" Rex"));
    try std.testing.expect(!validName("Rex!"));
    try std.testing.expect(!validName("ThirteenChars"));
    try std.testing.expect(validPassword("abcdef"));
    try std.testing.expect(!validPassword("abc"));
}
