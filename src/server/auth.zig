const std = @import("std");
const shared = @import("shared");

const argon2 = std.crypto.pwhash.argon2;
const login = shared.login;
const net = shared.net;
const profile = shared.profile;
const economy = shared.economy;

const Db = opaque {};
const Stmt = opaque {};

extern "c" fn sqlite3_open_v2(path: [*:0]const u8, db: *?*Db, flags: c_int, vfs: ?[*:0]const u8) c_int;
extern "c" fn sqlite3_close(db: *Db) c_int;
extern "c" fn sqlite3_exec(db: *Db, sql: [*:0]const u8, cb: ?*const anyopaque, arg: ?*anyopaque, err: ?*?[*:0]u8) c_int;
extern "c" fn sqlite3_busy_timeout(db: *Db, ms: c_int) c_int;
extern "c" fn sqlite3_prepare_v2(db: *Db, sql: [*:0]const u8, n: c_int, stmt: *?*Stmt, tail: ?*?[*:0]const u8) c_int;
extern "c" fn sqlite3_finalize(stmt: *Stmt) c_int;
extern "c" fn sqlite3_reset(stmt: *Stmt) c_int;
extern "c" fn sqlite3_step(stmt: *Stmt) c_int;
extern "c" fn sqlite3_bind_text(stmt: *Stmt, i: c_int, text: [*]const u8, n: c_int, destructor: ?*const anyopaque) c_int;
extern "c" fn sqlite3_bind_int64(stmt: *Stmt, i: c_int, v: i64) c_int;
extern "c" fn sqlite3_column_int64(stmt: *Stmt, i: c_int) i64;
extern "c" fn sqlite3_column_text(stmt: *Stmt, i: c_int) ?[*]const u8;
extern "c" fn sqlite3_column_bytes(stmt: *Stmt, i: c_int) c_int;
extern "c" fn sqlite3_last_insert_rowid(db: *Db) i64;
extern "c" fn sqlite3_free(p: ?*anyopaque) void;
extern "c" fn sqlite3_changes(db: *Db) c_int;

const ok = 0;
const busy = 5;
const locked_db = 6;
const row = 100;
const done = 101;
const open_rw_create = 0x2 | 0x4;
const transient: ?*const anyopaque = @ptrFromInt(@as(usize, @bitCast(@as(isize, -1))));

pub const hash_params: argon2.Params = .{ .t = 2, .m = 19 * 1024, .p = 1 };

pub const window_s: f64 = 600;
pub const lock_s: f64 = 300;
pub const name_fails = 5;
pub const ip_fails = 10;
pub const ip_creates = 5;
pub const create_window_s: f64 = 3600;

const schema =
    \\PRAGMA journal_mode=WAL;
    \\PRAGMA synchronous=NORMAL;
    \\PRAGMA foreign_keys=ON;
    \\CREATE TABLE IF NOT EXISTS accounts(
    \\ id INTEGER PRIMARY KEY,
    \\ name TEXT NOT NULL UNIQUE COLLATE NOCASE,
    \\ pass_hash TEXT NOT NULL,
    \\ created INTEGER NOT NULL,
    \\ last_seen INTEGER NOT NULL);
    \\CREATE TABLE IF NOT EXISTS stats(
    \\ account INTEGER PRIMARY KEY REFERENCES accounts(id) ON DELETE CASCADE,
    \\ kills INTEGER NOT NULL DEFAULT 0,
    \\ deaths INTEGER NOT NULL DEFAULT 0,
    \\ matches INTEGER NOT NULL DEFAULT 0);
    \\CREATE TABLE IF NOT EXISTS wallet(
    \\ account INTEGER PRIMARY KEY REFERENCES accounts(id) ON DELETE CASCADE,
    \\ level_points INTEGER NOT NULL,
    \\ coins INTEGER NOT NULL DEFAULT 0,
    \\ skins INTEGER NOT NULL DEFAULT 0);
    \\CREATE TABLE IF NOT EXISTS rooms(
    \\ code INTEGER PRIMARY KEY,
    \\ account INTEGER NOT NULL,
    \\ lost INTEGER NOT NULL DEFAULT 0);
    \\CREATE TABLE IF NOT EXISTS race_times(
    \\ account INTEGER NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
    \\ map TEXT NOT NULL,
    \\ ms INTEGER NOT NULL,
    \\ set_at INTEGER NOT NULL,
    \\ PRIMARY KEY(account, map));
;

const schema_version = 2;

const indexes = std.fmt.comptimePrint(
    \\CREATE INDEX IF NOT EXISTS stats_xp ON stats({s});
    \\CREATE INDEX IF NOT EXISTS stats_kills ON stats(kills);
    \\CREATE INDEX IF NOT EXISTS stats_kd ON stats({s});
    \\CREATE INDEX IF NOT EXISTS stats_headshots ON stats(headshots);
    \\CREATE INDEX IF NOT EXISTS stats_seconds ON stats(seconds);
    \\CREATE INDEX IF NOT EXISTS stats_streak ON stats(best_streak);
    \\CREATE INDEX IF NOT EXISTS race_times_ms ON race_times(map, ms, account);
, .{ profile.Sort.xp.sql(), profile.Sort.kd.sql() });

const migrate_v2 =
    \\BEGIN IMMEDIATE;
    \\ALTER TABLE accounts ADD COLUMN logins INTEGER NOT NULL DEFAULT 0;
    \\ALTER TABLE stats ADD COLUMN headshots INTEGER NOT NULL DEFAULT 0;
    \\ALTER TABLE stats ADD COLUMN seconds INTEGER NOT NULL DEFAULT 0;
    \\ALTER TABLE stats ADD COLUMN best_streak INTEGER NOT NULL DEFAULT 0;
    \\UPDATE accounts SET logins = MAX(1, COALESCE((SELECT matches FROM stats WHERE account = accounts.id), 0));
    \\PRAGMA user_version=2;
    \\COMMIT;
;

const migrate_names = "UPDATE accounts SET name = lower(name) WHERE name <> lower(name) COLLATE BINARY";

pub const Account = struct {
    id: u32,
    name: [net.name_len]u8,
};

pub const LostRoom = struct {
    code: u16,
    account: u32,
    left: i64,
};

pub const Outcome = union(enum) {
    ok: Account,
    refused: net.Reason,
};

pub const Session = struct {
    kills: u32 = 0,
    deaths: u32 = 0,
    headshots: u32 = 0,
    best_streak: u32 = 0,
    seconds: u32 = 0,
    place: u32 = 0,

    pub const wire_len = 1 + 4 + 6 * 4;

    pub fn encode(s: Session, account: u32) [wire_len]u8 {
        var out: [wire_len]u8 = undefined;

        out[0] = 's';
        std.mem.writeInt(u32, out[1..5], account, .little);

        inline for (@typeInfo(Session).@"struct".field_names, 0..) |f, i| std.mem.writeInt(u32, out[5 + i * 4 ..][0..4], @field(s, f), .little);

        return out;
    }

    pub fn decode(buf: []const u8) ?struct { account: u32, session: Session } {
        if (buf.len < wire_len or buf[0] != 's') return null;

        var s: Session = .{};

        inline for (@typeInfo(Session).@"struct".field_names, 0..) |f, i| @field(s, f) = std.mem.readInt(u32, buf[5 + i * 4 ..][0..4], .little);

        return .{ .account = std.mem.readInt(u32, buf[1..5], .little), .session = s };
    }
};

pub const RaceAward = struct {
    account: u32,
    place: u8,

    pub fn encode(award: RaceAward) [6]u8 {
        var msg: [6]u8 = .{ 'r', 0, 0, 0, 0, award.place };
        std.mem.writeInt(u32, msg[1..5], award.account, .little);
        return msg;
    }

    pub fn decode(msg: []const u8) ?RaceAward {
        if (msg.len != 6 or msg[0] != 'r' or msg[5] == 0 or msg[5] > 3) return null;
        return .{ .account = std.mem.readInt(u32, msg[1..5], .little), .place = msg[5] };
    }
};

pub const RaceTime = struct {
    account: u32,
    ms: u32,

    pub fn encode(t: RaceTime) [9]u8 {
        var msg: [9]u8 = undefined;

        msg[0] = 't';
        std.mem.writeInt(u32, msg[1..5], t.account, .little);
        std.mem.writeInt(u32, msg[5..9], t.ms, .little);

        return msg;
    }

    pub fn decode(msg: []const u8) ?RaceTime {
        if (msg.len != 9 or msg[0] != 't') return null;

        return .{ .account = std.mem.readInt(u32, msg[1..5], .little), .ms = std.mem.readInt(u32, msg[5..9], .little) };
    }
};

const Slot = struct {
    key: u64 = 0,
    count: u16 = 0,
    since: f64 = -1e9,
    locked_until: f64 = -1e9,
};

const Limiter = struct {
    slots: [256]Slot = @splat(.{}),

    fn find(l: *Limiter, key: u64, now: f64) *Slot {
        var oldest: *Slot = &l.slots[0];

        for (&l.slots) |*s| {
            if (s.key == key and s.since > -1e8) return s;

            if (s.since < oldest.since) oldest = s;
        }

        oldest.* = .{ .key = key, .since = now };

        return oldest;
    }

    fn locked(l: *Limiter, key: u64, now: f64) bool {
        return l.find(key, now).locked_until > now;
    }

    fn fail(l: *Limiter, key: u64, now: f64, window: f64, limit: u16, lock: f64) void {
        const s = l.find(key, now);

        if (now - s.since > window) {
            s.since = now;
            s.count = 0;
        }

        s.count +|= 1;

        if (s.count >= limit) s.locked_until = now + lock;
    }

    fn clear(l: *Limiter, key: u64, now: f64) void {
        const s = l.find(key, now);

        s.count = 0;
        s.locked_until = -1e9;
    }
};

fn nameKey(name: []const u8) u64 {
    var lower: [net.name_len]u8 = undefined;
    const n = @min(name.len, lower.len);

    for (name[0..n], 0..) |ch, i| lower[i] = std.ascii.toLower(ch);

    return std.hash.Wyhash.hash(0x6e616d65, lower[0..n]);
}

fn ipKey(ip: u32) u64 {
    return std.hash.Wyhash.hash(0x6970, std.mem.asBytes(&ip));
}

fn createKey(ip: u32) u64 {
    return std.hash.Wyhash.hash(0x63726561, std.mem.asBytes(&ip));
}

pub const Auth = struct {
    db: *Db,
    name_limit: Limiter = .{},
    ip_limit: Limiter = .{},
    create_limit: Limiter = .{},
    insert: *Stmt,
    find_name: *Stmt,
    touch: *Stmt,
    add_stats: *Stmt,
    get_card: *Stmt,
    wallet_get: *Stmt,
    wallet_init: *Stmt,
    wallet_credit: *Stmt,
    wallet_buy: *Stmt,
    room_open: *Stmt,
    room_close: *Stmt,
    room_lose: *Stmt,
    room_prune: *Stmt,
    room_list: *Stmt,
    race_time: *Stmt,
    ranks: [sort_count]Ranking,
    cache: [sort_count]Cached = @splat(.{}),

    pub fn open(path: [:0]const u8) !*Auth {
        var db: ?*Db = null;

        if (sqlite3_open_v2(path.ptr, &db, open_rw_create, null) != ok or db == null) return error.OpenFailed;

        const h = db.?;

        errdefer _ = sqlite3_close(h);

        _ = sqlite3_busy_timeout(h, 1000);

        if (sqlite3_exec(h, schema, null, null, null) != ok) return error.SchemaFailed;

        try migrate(h);

        if (sqlite3_exec(h, migrate_names, null, null, null) != ok) return error.SchemaFailed;

        if (sqlite3_exec(h, indexes, null, null, null) != ok) return error.SchemaFailed;

        const a = try std.heap.c_allocator.create(Auth);

        errdefer std.heap.c_allocator.destroy(a);

        a.* = .{
            .db = h,
            .insert = try prepare(h, "INSERT INTO accounts(name, pass_hash, created, last_seen) VALUES(?1, ?2, ?3, ?3)"),
            .find_name = try prepare(h, "SELECT id, name, pass_hash FROM accounts WHERE name = ?1"),
            .touch = try prepare(h, "UPDATE accounts SET last_seen = ?2, logins = logins + 1 WHERE id = ?1"),
            .add_stats = try prepare(h, "INSERT INTO stats(account, kills, deaths, headshots, best_streak, seconds, matches) VALUES(?1, ?2, ?3, ?4, ?5, ?6, 1) ON CONFLICT(account) DO UPDATE SET kills = kills + ?2, deaths = deaths + ?3, headshots = headshots + ?4, best_streak = MAX(best_streak, ?5), seconds = seconds + ?6, matches = matches + 1"),
            .get_card = try prepare(h, "SELECT a.name, a.created, a.last_seen, a.logins, COALESCE(s.kills, 0), COALESCE(s.deaths, 0), COALESCE(s.headshots, 0), COALESCE(s.matches, 0), COALESCE(s.seconds, 0), COALESCE(s.best_streak, 0) FROM accounts a LEFT JOIN stats s ON s.account = a.id WHERE a.id = ?1"),
            .wallet_get = try prepare(h, "SELECT level_points, coins, skins FROM wallet WHERE account = ?1"),
            .wallet_init = try prepare(h, "INSERT OR IGNORE INTO wallet(account, level_points) VALUES(?1, ?2)"),
            .wallet_credit = try prepare(h, "UPDATE wallet SET coins = MIN(4294967295, coins + ?2), level_points = MIN(?4, level_points + ?3) WHERE account = ?1"),
            .wallet_buy = try prepare(h, "UPDATE wallet SET coins = coins - ?2, skins = skins | ?3 WHERE account = ?1 AND coins >= ?2 AND (skins & ?3) = 0"),
            .room_open = try prepare(h, "INSERT INTO rooms(code, account) VALUES(?1, ?2) ON CONFLICT(code) DO UPDATE SET account = ?2, lost = 0"),
            .room_close = try prepare(h, "DELETE FROM rooms WHERE code = ?1"),
            .room_lose = try prepare(h, "UPDATE rooms SET lost = ?1 WHERE lost = 0 OR lost > ?1"),
            .room_prune = try prepare(h, "DELETE FROM rooms WHERE lost <= ?1"),
            .room_list = try prepare(h, "SELECT code, account, lost FROM rooms"),
            .race_time = try prepare(h, "INSERT INTO race_times(account, map, ms, set_at) VALUES(?1, ?2, ?3, ?4) ON CONFLICT(account, map) DO UPDATE SET ms = excluded.ms, set_at = excluded.set_at WHERE excluded.ms < race_times.ms"),
            .ranks = undefined,
        };

        inline for (0..sort_count) |i| a.ranks[i] = try Ranking.prepareFor(h, @fromBackingInt(i));

        return a;
    }

    pub fn close(a: *Auth) void {
        _ = sqlite3_finalize(a.insert);
        _ = sqlite3_finalize(a.find_name);
        _ = sqlite3_finalize(a.touch);
        _ = sqlite3_finalize(a.add_stats);
        _ = sqlite3_finalize(a.get_card);
        _ = sqlite3_finalize(a.wallet_get);
        _ = sqlite3_finalize(a.wallet_init);
        _ = sqlite3_finalize(a.wallet_credit);
        _ = sqlite3_finalize(a.wallet_buy);
        _ = sqlite3_finalize(a.room_open);
        _ = sqlite3_finalize(a.room_close);
        _ = sqlite3_finalize(a.room_lose);
        _ = sqlite3_finalize(a.room_prune);
        _ = sqlite3_finalize(a.room_list);
        _ = sqlite3_finalize(a.race_time);
        for (&a.ranks) |*r| r.finalize();
        _ = sqlite3_close(a.db);
        std.heap.c_allocator.destroy(a);
    }

    pub fn locked(a: *Auth, ip: u32, name: []const u8, now: f64) bool {
        return a.ip_limit.locked(ipKey(ip), now) or a.name_limit.locked(nameKey(name), now);
    }

    fn failed(a: *Auth, ip: u32, name: []const u8, now: f64) Outcome {
        a.ip_limit.fail(ipKey(ip), now, window_s, ip_fails, lock_s);
        a.name_limit.fail(nameKey(name), now, window_s, name_fails, lock_s);

        return .{ .refused = .bad_login };
    }

    pub fn attempt(a: *Auth, ip: u32, name: []const u8, password: []const u8, now: f64, wall: i64) Outcome {
        if (!login.validName(name)) return .{ .refused = .bad_name };

        if (a.locked(ip, name, now)) return .{ .refused = .locked };

        const io = std.Io.Threaded.global_single_threaded.io();

        _ = sqlite3_reset(a.find_name);
        _ = sqlite3_bind_text(a.find_name, 1, name.ptr, @intCast(name.len), transient);

        defer _ = sqlite3_reset(a.find_name);

        if (sqlite3_step(a.find_name) == row) {
            const id: u32 = @intCast(sqlite3_column_int64(a.find_name, 0));
            const account: Account = .{ .id = id, .name = login.lowerName(net.nameOf(columnText(a.find_name, 1))) };
            var stored: [160]u8 = undefined;
            const hash = columnText(a.find_name, 2);

            if (hash.len > stored.len) return .{ .refused = .bad_login };

            @memcpy(stored[0..hash.len], hash);

            argon2.strVerify(stored[0..hash.len], password, .{ .allocator = std.heap.c_allocator }, io) catch return a.failed(ip, name, now);

            a.name_limit.clear(nameKey(name), now);

            return .{ .ok = account };
        }

        if (!login.validPassword(password)) return .{ .refused = .bad_pass };

        if (a.create_limit.locked(createKey(ip), now)) return .{ .refused = .locked };

        a.create_limit.fail(createKey(ip), now, create_window_s, ip_creates, create_window_s);

        var buf: [160]u8 = undefined;
        const hash = argon2.strHash(password, .{ .allocator = std.heap.c_allocator, .params = hash_params }, &buf, io) catch return .{ .refused = .busy };

        const lowered = login.lowerName(net.nameOf(name));
        const stored_name = net.nameSlice(&lowered);

        _ = sqlite3_reset(a.insert);
        _ = sqlite3_bind_text(a.insert, 1, stored_name.ptr, @intCast(stored_name.len), transient);
        _ = sqlite3_bind_text(a.insert, 2, hash.ptr, @intCast(hash.len), transient);
        _ = sqlite3_bind_int64(a.insert, 3, wall);

        const rc = sqlite3_step(a.insert);

        _ = sqlite3_reset(a.insert);

        if (rc != done) return a.failed(ip, name, now);

        return .{ .ok = .{ .id = @intCast(sqlite3_last_insert_rowid(a.db)), .name = lowered } };
    }

    fn runRoom(stmt: *Stmt, values: []const i64) void {
        _ = sqlite3_reset(stmt);

        for (values, 1..) |v, i| _ = sqlite3_bind_int64(stmt, @intCast(i), v);

        _ = stepRetry(stmt);
        _ = sqlite3_reset(stmt);
    }

    pub fn openRoom(a: *Auth, code: u16, account: u32) void {
        runRoom(a.room_open, &.{ code, account });
    }

    pub fn closeRoom(a: *Auth, code: u16) void {
        runRoom(a.room_close, &.{code});
    }

    pub fn lostRooms(a: *Auth, wall: i64, keep: i64, out: []LostRoom) []LostRoom {
        runRoom(a.room_lose, &.{wall});
        runRoom(a.room_prune, &.{wall - keep});

        var n: usize = 0;

        _ = sqlite3_reset(a.room_list);

        defer _ = sqlite3_reset(a.room_list);

        while (n < out.len and stepRetry(a.room_list) == row) : (n += 1) {
            out[n] = .{
                .code = @intCast(std.math.clamp(sqlite3_column_int64(a.room_list, 0), 0, 65535)),
                .account = profile.clamp32(sqlite3_column_int64(a.room_list, 1)),
                .left = keep - (wall - sqlite3_column_int64(a.room_list, 2)),
            };
        }

        return out[0..n];
    }

    pub fn noteLogin(a: *Auth, id: u32, wall: i64) void {
        _ = sqlite3_reset(a.touch);
        _ = sqlite3_bind_int64(a.touch, 1, id);
        _ = sqlite3_bind_int64(a.touch, 2, wall);
        _ = stepRetry(a.touch);
        _ = sqlite3_reset(a.touch);
    }

    pub fn addStats(a: *Auth, id: u32, s: Session) bool {
        if (sqlite3_exec(a.db, "BEGIN IMMEDIATE", null, null, null) != ok) return false;
        var committed = false;
        defer if (!committed) {
            _ = sqlite3_exec(a.db, "ROLLBACK", null, null, null);
        };
        const place: u8 = @intCast(@min(s.place, 255));
        const level: u32 = if (place > 0 and place <= 3) economy.online_top_three else 0;
        if (!a.credit(id, economy.combatCoins(s.kills, place), level)) return false;

        _ = sqlite3_reset(a.add_stats);
        _ = sqlite3_bind_int64(a.add_stats, 1, id);
        _ = sqlite3_bind_int64(a.add_stats, 2, s.kills);
        _ = sqlite3_bind_int64(a.add_stats, 3, s.deaths);
        _ = sqlite3_bind_int64(a.add_stats, 4, s.headshots);
        _ = sqlite3_bind_int64(a.add_stats, 5, s.best_streak);
        _ = sqlite3_bind_int64(a.add_stats, 6, s.seconds);

        const rc = stepRetry(a.add_stats);

        _ = sqlite3_reset(a.add_stats);

        if (rc == done) committed = sqlite3_exec(a.db, "COMMIT", null, null, null) == ok;
        return committed;
    }

    const Wallet = struct { level_points: u32, coins: u32, skins: u32 };

    fn readWallet(a: *Auth, id: u32) ?Wallet {
        const stmt = a.wallet_get;
        defer _ = sqlite3_reset(stmt);
        _ = sqlite3_bind_int64(stmt, 1, id);
        if (stepRetry(stmt) != row) return null;
        return .{
            .level_points = profile.clamp32(sqlite3_column_int64(stmt, 0)),
            .coins = profile.clamp32(sqlite3_column_int64(stmt, 1)),
            .skins = profile.clamp32(sqlite3_column_int64(stmt, 2)),
        };
    }

    fn ensureWallet(a: *Auth, id: u32) bool {
        if (a.readWallet(id) != null) return true;
        const c = a.card(id) orelse return false;
        const stmt = a.wallet_init;
        defer _ = sqlite3_reset(stmt);
        _ = sqlite3_bind_int64(stmt, 1, id);
        _ = sqlite3_bind_int64(stmt, 2, c.level_points);
        return stepRetry(stmt) == done;
    }

    pub fn credit(a: *Auth, id: u32, coins: u32, level_points: u32) bool {
        if (!a.ensureWallet(id)) return false;
        const stmt = a.wallet_credit;
        defer _ = sqlite3_reset(stmt);
        _ = sqlite3_bind_int64(stmt, 1, id);
        _ = sqlite3_bind_int64(stmt, 2, coins);
        _ = sqlite3_bind_int64(stmt, 3, level_points);
        _ = sqlite3_bind_int64(stmt, 4, profile.max_level * economy.level_unit);
        return stepRetry(stmt) == done;
    }

    pub fn buySkin(a: *Auth, account: u32, id: u16) economy.Purchase {
        if (id >= economy.skins.len or !a.ensureWallet(account)) return .unavailable;
        const stmt = a.wallet_buy;
        defer _ = sqlite3_reset(stmt);
        const price = economy.skins[id].price;
        _ = sqlite3_bind_int64(stmt, 1, account);
        _ = sqlite3_bind_int64(stmt, 2, price);
        _ = sqlite3_bind_int64(stmt, 3, economy.bit(id));
        if (stepRetry(stmt) != done) return .unavailable;
        if (sqlite3_changes(a.db) != 0) return .bought;

        const wallet = a.readWallet(account) orelse return .unavailable;
        return if (economy.owns(wallet.skins, id)) .owned else .insufficient;
    }

    pub fn card(a: *Auth, id: u32) ?profile.Card {
        var c: profile.Card = .{};

        _ = sqlite3_reset(a.get_card);
        _ = sqlite3_bind_int64(a.get_card, 1, id);

        defer _ = sqlite3_reset(a.get_card);

        if (stepRetry(a.get_card) != row) return null;

        const g = a.get_card;

        c.name = net.nameOf(columnText(g, 0));
        c.totals = .{
            .joined = profile.clamp32(sqlite3_column_int64(g, 1)),
            .last_login = profile.clamp32(sqlite3_column_int64(g, 2)),
            .logins = profile.clamp32(sqlite3_column_int64(g, 3)),
            .kills = profile.clamp32(sqlite3_column_int64(g, 4)),
            .deaths = profile.clamp32(sqlite3_column_int64(g, 5)),
            .headshots = profile.clamp32(sqlite3_column_int64(g, 6)),
            .matches = profile.clamp32(sqlite3_column_int64(g, 7)),
            .seconds = profile.clamp32(sqlite3_column_int64(g, 8)),
            .best_streak = profile.clamp32(sqlite3_column_int64(g, 9)),
        };

        const wallet = a.readWallet(id) orelse Wallet{ .level_points = profile.legacyLevelPoints(c.totals.xp()), .coins = 0, .skins = 0 };
        c.level_points = wallet.level_points;
        c.coins = wallet.coins;
        c.skins = wallet.skins;

        const xp = &a.ranks[@backingInt(profile.Sort.xp)];

        c.ranked = xp.total();

        if (xp.find(c.name)) |me| c.rank = xp.rankOf(me.id, me.value);

        return c;
    }

    pub fn addRaceTime(a: *Auth, sort: profile.Sort, t: RaceTime, wall: i64) bool {
        const map = sort.raceMap() orelse return false;

        if (t.account == 0 or t.ms == 0) return false;

        const stmt = a.race_time;

        defer _ = sqlite3_reset(stmt);

        _ = sqlite3_bind_int64(stmt, 1, t.account);
        _ = sqlite3_bind_text(stmt, 2, map.ptr, @intCast(map.len), transient);
        _ = sqlite3_bind_int64(stmt, 3, t.ms);
        _ = sqlite3_bind_int64(stmt, 4, wall);

        if (stepRetry(stmt) != done) return false;

        if (sqlite3_changes(a.db) > 0) a.cache[@backingInt(sort)].at = -1e9;

        return true;
    }

    pub fn board(a: *Auth, sort: profile.Sort, name: [net.name_len]u8, now: f64) profile.Board {
        const i = @backingInt(sort);
        const r = &a.ranks[i];
        const cached = &a.cache[i];

        if (now - cached.at > cache_s) {
            cached.* = .{ .at = now, .total = r.total() };
            cached.len = r.top(&cached.rows);
        }

        var b: profile.Board = .{ .sort = sort, .total = cached.total, .len = cached.len };

        @memcpy(b.rows[0..cached.len], cached.rows[0..cached.len]);

        if (r.find(name)) |me| {
            b.you = me.entry;
            b.you_rank = r.rankOf(me.id, me.value);
        } else {
            b.you.name = name;
        }

        return b;
    }
};

pub const cache_s: f64 = 60;
const sort_count = @typeInfo(profile.Sort).@"enum".field_names.len;

const Cached = struct {
    at: f64 = -1e9,
    total: u32 = 0,
    len: u8 = 0,
    rows: [profile.board_rows]profile.Entry = @splat(.{}),
};

const Found = struct {
    id: i64,
    value: i64,
    entry: profile.Entry,
};

const Ranking = struct {
    top_stmt: *Stmt,
    find_stmt: *Stmt,
    rank_stmt: *Stmt,
    total_stmt: *Stmt,

    fn prepareFor(db: *Db, comptime sort: profile.Sort) !Ranking {
        const expr = comptime sort.sql();
        const where = comptime sort.filter();
        const xp = profile.xp_sql;

        if (comptime sort.raceMap() != null) return .{
            .top_stmt = try prepare(db, std.fmt.comptimePrint("SELECT a.name, {s}, COALESCE({s}, 0), COALESCE(w.level_points, 0) FROM race_times JOIN accounts a ON a.id = race_times.account LEFT JOIN stats ON stats.account = a.id LEFT JOIN wallet w ON w.account = a.id WHERE {s} ORDER BY {s}, race_times.account LIMIT {d}", .{ expr, xp, where, expr, profile.board_rows })),
            .find_stmt = try prepare(db, std.fmt.comptimePrint("SELECT a.id, a.name, {s}, COALESCE({s}, 0), COALESCE(w.level_points, 0) FROM accounts a JOIN race_times ON race_times.account = a.id LEFT JOIN stats ON stats.account = a.id LEFT JOIN wallet w ON w.account = a.id WHERE a.name = ?1 AND {s}", .{ expr, xp, where })),
            .rank_stmt = try prepare(db, std.fmt.comptimePrint("SELECT COUNT(*) FROM race_times WHERE {s} AND ({s} < ?1 OR ({s} = ?1 AND account < ?2))", .{ where, expr, expr })),
            .total_stmt = try prepare(db, std.fmt.comptimePrint("SELECT COUNT(*) FROM race_times WHERE {s}", .{where})),
        };

        return .{
            .top_stmt = try prepare(db, std.fmt.comptimePrint("SELECT a.name, {s}, {s}, COALESCE(w.level_points, 0) FROM stats JOIN accounts a ON a.id = stats.account LEFT JOIN wallet w ON w.account = a.id WHERE {s} ORDER BY {s} DESC, stats.account LIMIT {d}", .{ expr, xp, where, expr, profile.board_rows })),
            .find_stmt = try prepare(db, std.fmt.comptimePrint("SELECT a.id, a.name, {s}, {s}, COALESCE(w.level_points, 0) FROM accounts a JOIN stats ON stats.account = a.id LEFT JOIN wallet w ON w.account = a.id WHERE a.name = ?1 AND {s}", .{ expr, xp, where })),
            .rank_stmt = try prepare(db, std.fmt.comptimePrint("SELECT COUNT(*) FROM stats WHERE {s} AND ({s} > ?1 OR ({s} = ?1 AND account < ?2))", .{ where, expr, expr })),
            .total_stmt = try prepare(db, std.fmt.comptimePrint("SELECT COUNT(*) FROM stats WHERE {s}", .{where})),
        };
    }

    fn finalize(r: *Ranking) void {
        _ = sqlite3_finalize(r.top_stmt);
        _ = sqlite3_finalize(r.find_stmt);
        _ = sqlite3_finalize(r.rank_stmt);
        _ = sqlite3_finalize(r.total_stmt);
    }

    fn top(r: *Ranking, out: *[profile.board_rows]profile.Entry) u8 {
        var n: u8 = 0;

        _ = sqlite3_reset(r.top_stmt);

        defer _ = sqlite3_reset(r.top_stmt);

        while (n < out.len and stepRetry(r.top_stmt) == row) : (n += 1) {
            out[n] = .{
                .name = net.nameOf(columnText(r.top_stmt, 0)),
                .value = profile.clamp32(sqlite3_column_int64(r.top_stmt, 1)),
                .xp = profile.clamp32(sqlite3_column_int64(r.top_stmt, 2)),
                .level = @intCast(profile.clamp32(sqlite3_column_int64(r.top_stmt, 3)) / economy.level_unit),
            };
        }

        return n;
    }

    fn find(r: *Ranking, name: [net.name_len]u8) ?Found {
        const text = net.nameSlice(&name);

        if (text.len == 0) return null;

        _ = sqlite3_reset(r.find_stmt);
        _ = sqlite3_bind_text(r.find_stmt, 1, text.ptr, @intCast(text.len), transient);

        defer _ = sqlite3_reset(r.find_stmt);

        if (stepRetry(r.find_stmt) != row) return null;

        const value = sqlite3_column_int64(r.find_stmt, 2);

        return .{
            .id = sqlite3_column_int64(r.find_stmt, 0),
            .value = value,
            .entry = .{
                .name = net.nameOf(columnText(r.find_stmt, 1)),
                .value = profile.clamp32(value),
                .xp = profile.clamp32(sqlite3_column_int64(r.find_stmt, 3)),
                .level = @intCast(profile.clamp32(sqlite3_column_int64(r.find_stmt, 4)) / economy.level_unit),
            },
        };
    }

    fn rankOf(r: *Ranking, id: i64, value: i64) u32 {
        _ = sqlite3_reset(r.rank_stmt);
        _ = sqlite3_bind_int64(r.rank_stmt, 1, value);
        _ = sqlite3_bind_int64(r.rank_stmt, 2, id);

        defer _ = sqlite3_reset(r.rank_stmt);

        if (stepRetry(r.rank_stmt) != row) return 0;

        return profile.clamp32(sqlite3_column_int64(r.rank_stmt, 0) + 1);
    }

    fn total(r: *Ranking) u32 {
        _ = sqlite3_reset(r.total_stmt);

        defer _ = sqlite3_reset(r.total_stmt);

        if (stepRetry(r.total_stmt) != row) return 0;

        return profile.clamp32(sqlite3_column_int64(r.total_stmt, 0));
    }
};

fn stepRetry(stmt: *Stmt) c_int {
    var tries: u8 = 0;

    while (true) : (tries += 1) {
        const rc = sqlite3_step(stmt);

        if ((rc != busy and rc != locked_db) or tries >= 3) return rc;

        _ = sqlite3_reset(stmt);
    }
}

fn userVersion(db: *Db) !i64 {
    const stmt = try prepare(db, "PRAGMA user_version");

    defer _ = sqlite3_finalize(stmt);

    if (sqlite3_step(stmt) != row) return error.SchemaFailed;

    return sqlite3_column_int64(stmt, 0);
}

fn migrate(db: *Db) !void {
    const have = try userVersion(db);

    if (have > schema_version) return error.SchemaTooNew;

    if (have < 2 and sqlite3_exec(db, migrate_v2, null, null, null) != ok) {
        _ = sqlite3_exec(db, "ROLLBACK", null, null, null);

        return error.MigrateFailed;
    }
}

fn prepare(db: *Db, sql: [*:0]const u8) !*Stmt {
    var stmt: ?*Stmt = null;

    if (sqlite3_prepare_v2(db, sql, -1, &stmt, null) != ok or stmt == null) return error.PrepareFailed;

    return stmt.?;
}

fn columnText(stmt: *Stmt, i: c_int) []const u8 {
    const p = sqlite3_column_text(stmt, i) orelse return "";

    return p[0..@intCast(sqlite3_column_bytes(stmt, i))];
}

pub fn backup(path: [:0]const u8, target: []const u8) bool {
    var db: ?*Db = null;

    if (sqlite3_open_v2(path.ptr, &db, 0x1, null) != ok or db == null) return false;

    defer _ = sqlite3_close(db.?);

    var sql: [1100:0]u8 = undefined;
    const text = std.fmt.bufPrintSentinel(&sql, "VACUUM INTO '{s}'", .{target}, 0) catch return false;

    if (std.mem.indexOfScalar(u8, target, '\'') != null) return false;

    return sqlite3_exec(db.?, text.ptr, null, null, null) == ok;
}

pub fn benchHash() void {
    const io = std.Io.Threaded.global_single_threaded.io();
    var buf: [160]u8 = undefined;
    var ts: std.c.timespec = undefined;

    _ = std.c.clock_gettime(std.c.CLOCK.MONOTONIC, &ts);

    const start = @as(f64, @floatFromInt(ts.sec)) + @as(f64, @floatFromInt(ts.nsec)) / 1e9;
    const hash = argon2.strHash("benchmark-password", .{ .allocator = std.heap.c_allocator, .params = hash_params }, &buf, io) catch return;

    _ = std.c.clock_gettime(std.c.CLOCK.MONOTONIC, &ts);

    const took = (@as(f64, @floatFromInt(ts.sec)) + @as(f64, @floatFromInt(ts.nsec)) / 1e9 - start) * 1000;
    var out: [200]u8 = undefined;
    const line = std.fmt.bufPrint(&out, "argon2id t={d} m={d}KiB p={d}: {d:.1} ms ({d} chars)\n", .{ hash_params.t, hash_params.m, hash_params.p, took, hash.len }) catch return;

    _ = std.c.write(1, line.ptr, line.len);
}

pub fn testFile(buf: *[64]u8, tag: []const u8) [:0]const u8 {
    return std.fmt.bufPrintSentinel(buf, "/tmp/df-{s}-{d}.db", .{ tag, std.c.getpid() }, 0) catch unreachable;
}

pub fn wipeFile(path: [:0]const u8) void {
    for ([_][]const u8{ "", "-wal", "-shm" }) |suffix| {
        var buf: [72]u8 = undefined;
        const file = std.fmt.bufPrintSentinel(&buf, "{s}{s}", .{ path, suffix }, 0) catch unreachable;

        _ = std.c.unlink(file);
    }
}

var test_name: [64]u8 = undefined;

fn testPath() [:0]const u8 {
    return testFile(&test_name, "auth");
}

fn wipeTest() void {
    wipeFile(testPath());
}

test "create, login, wrong password, case insensitive, persistence, rate limit" {
    wipeTest();

    defer wipeTest();

    var a = try Auth.open(testPath());
    const ip: u32 = 0x0100007f;

    const created = a.attempt(ip, "Rex", "hunter22", 1, 1000);

    try std.testing.expect(created == .ok);

    const id = created.ok.id;

    try std.testing.expectEqualStrings("rex", net.nameSlice(&created.ok.name));

    const again = a.attempt(ip, "rEX", "hunter22", 2, 1001);

    try std.testing.expect(again == .ok);
    try std.testing.expectEqual(id, again.ok.id);
    try std.testing.expectEqualStrings("rex", net.nameSlice(&again.ok.name));

    const wrong = a.attempt(ip, "Rex", "hunter23", 3, 1002);

    try std.testing.expectEqual(net.Reason.bad_login, wrong.refused);
    try std.testing.expectEqual(net.Reason.bad_pass, a.attempt(ip, "Neo", "abc", 4, 1003).refused);
    try std.testing.expectEqual(net.Reason.bad_name, a.attempt(ip, "x!", "hunter22", 4, 1003).refused);

    a.noteLogin(id, 1001);

    try std.testing.expect(a.addStats(id, .{ .kills = 5, .deaths = 2, .headshots = 2, .best_streak = 4, .seconds = 130 }));
    try std.testing.expect(a.addStats(id, .{ .kills = 300, .headshots = 1, .best_streak = 3, .seconds = 50 }));

    const s = a.card(id).?.totals;

    try std.testing.expectEqual(@as(u32, 305), s.kills);
    try std.testing.expectEqual(@as(u32, 2), s.deaths);
    try std.testing.expectEqual(@as(u32, 3), s.headshots);
    try std.testing.expectEqual(@as(u32, 4), s.best_streak);
    try std.testing.expectEqual(@as(u32, 180), s.seconds);
    try std.testing.expectEqual(@as(u32, 2), s.matches);
    try std.testing.expectEqual(@as(u32, 1), s.logins);
    try std.testing.expectEqual(@as(u32, 1000), s.joined);
    try std.testing.expectEqual(@as(u32, 1001), s.last_login);
    try std.testing.expectEqual(@as(u64, 305 * 100 + 3 * 50 + 3 * 10), s.xp());

    a.close();

    var b = try Auth.open(testPath());

    defer b.close();

    const back = b.attempt(ip, "REX", "hunter22", 10, 2000);

    try std.testing.expect(back == .ok);
    try std.testing.expectEqual(id, back.ok.id);
    try std.testing.expectEqual(@as(u32, 305), b.card(id).?.totals.kills);
    try std.testing.expectEqual(net.Reason.bad_login, b.attempt(ip, "Rex", "nope-nope", 11, 2001).refused);

    var t: f64 = 12;

    while (t < 16) : (t += 1) _ = b.attempt(ip, "Rex", "nope-nope", t, 2002);

    try std.testing.expectEqual(net.Reason.locked, b.attempt(ip, "Rex", "hunter22", 17, 2003).refused);
    try std.testing.expectEqual(net.Reason.locked, b.attempt(ip, "Rex", "hunter22", 100, 2003).refused);

    const later = b.attempt(0x0200007f, "Rex", "hunter22", 400, 2004);

    try std.testing.expect(later == .ok);
}

test "a room code survives a restart for its creator and is forgotten after a minute" {
    wipeTest();

    defer wipeTest();

    var out: [8]LostRoom = undefined;
    var a = try Auth.open(testPath());

    a.openRoom(321, 7);
    a.openRoom(500, 8);
    a.closeRoom(500);
    a.close();

    a = try Auth.open(testPath());

    const back = a.lostRooms(1000, 60, &out);

    try std.testing.expectEqual(@as(usize, 1), back.len);
    try std.testing.expectEqual(LostRoom{ .code = 321, .account = 7, .left = 60 }, back[0]);

    a.close();

    a = try Auth.open(testPath());

    defer a.close();

    try std.testing.expectEqual(@as(i64, 40), a.lostRooms(1020, 60, &out)[0].left);

    a.openRoom(321, 9);

    try std.testing.expectEqual(LostRoom{ .code = 321, .account = 9, .left = 60 }, a.lostRooms(5000, 60, &out)[0]);
    try std.testing.expectEqual(@as(usize, 0), a.lostRooms(5060, 60, &out).len);
}

test "backup copy opens" {
    wipeTest();

    defer wipeTest();

    var copy_name: [64]u8 = undefined;
    const copy = testFile(&copy_name, "copy");

    wipeFile(copy);

    defer wipeFile(copy);

    var a = try Auth.open(testPath());

    try std.testing.expect(a.attempt(1, "Zed", "hunter22", 0, 1) == .ok);

    try std.testing.expect(backup(testPath(), copy));

    a.close();

    var b = try Auth.open(copy);

    defer b.close();

    try std.testing.expect(b.attempt(1, "zed", "hunter22", 0, 2) == .ok);
}

test "ip lock covers other names" {
    wipeTest();

    defer wipeTest();

    var a = try Auth.open(testPath());

    defer a.close();

    const ip: u32 = 0x0300007f;
    const names = [_][]const u8{ "Amy", "Bob", "Cyd" };
    const rounds = [_]u32{ 4, 4, 2 };

    for (names) |n| try std.testing.expect(a.attempt(ip, n, "hunter22", 0, 1) == .ok);

    for (names, rounds) |n, count| {
        var i: u32 = 0;

        while (i < count) : (i += 1) _ = a.attempt(ip, n, "wrongpass", 1, 1);
    }

    try std.testing.expectEqual(net.Reason.locked, a.attempt(ip, "Amy", "hunter22", 30, 2).refused);
    try std.testing.expect(a.attempt(0x0400007f, "Amy", "hunter22", 30, 2) == .ok);
}

test "session message round trip" {
    const s: Session = .{ .kills = 70000, .deaths = 300, .headshots = 9, .best_streak = 21, .seconds = 4000, .place = 3 };
    const msg = s.encode(42);
    const back = Session.decode(&msg).?;

    try std.testing.expectEqual(@as(u32, 42), back.account);
    try std.testing.expectEqual(s, back.session);
    try std.testing.expect(Session.decode(msg[0..10]) == null);
}

test "podium rewards add coins and levels and a retried purchase is free" {
    const a = try Auth.open(":memory:");
    defer a.close();
    const id = a.attempt(1, "pilot", "example123", 0, 0).ok.id;

    try std.testing.expect(a.addStats(id, .{ .kills = 3, .place = 1 }));
    const first = a.card(id).?;
    try std.testing.expectEqual(@as(u32, 800), first.coins);
    try std.testing.expectEqual(@as(u32, 150), first.level_points);
    try std.testing.expectEqual(economy.Purchase.insufficient, a.buySkin(id, 0));

    try std.testing.expect(a.addStats(id, .{ .kills = 2, .place = 2 }));
    try std.testing.expectEqual(@as(u32, 2), a.card(id).?.level(0).level);
    try std.testing.expectEqual(economy.Purchase.bought, a.buySkin(id, 0));
    try std.testing.expectEqual(economy.Purchase.owned, a.buySkin(id, 0));
    const bought = a.card(id).?;
    try std.testing.expectEqual(@as(u32, 200), bought.coins);
    try std.testing.expect(economy.owns(bought.skins, 0));
    try std.testing.expectEqual(@as(u64, 30), bought.level(economy.offline_top_three).into);
}

test "migrates a version 1 database" {
    wipeTest();

    defer wipeTest();

    var raw: ?*Db = null;

    try std.testing.expect(sqlite3_open_v2(testPath().ptr, &raw, open_rw_create, null) == ok);
    const v1 = schema ++
        \\PRAGMA user_version=1;
        \\INSERT INTO accounts(name, pass_hash, created, last_seen) VALUES('Old', 'x', 500, 600), ('New', 'y', 700, 700);
        \\INSERT INTO stats(account, kills, deaths, matches) VALUES(1, 40, 12, 3);
    ;

    try std.testing.expect(sqlite3_exec(raw.?, v1, null, null, null) == ok);

    _ = sqlite3_close(raw.?);

    var a = try Auth.open(testPath());

    try std.testing.expectEqual(@as(i64, schema_version), try userVersion(a.db));

    const old = a.card(1).?;

    try std.testing.expectEqualStrings("old", net.nameSlice(&old.name));
    try std.testing.expectEqual(@as(u32, 40), old.totals.kills);
    try std.testing.expectEqual(@as(u32, 12), old.totals.deaths);
    try std.testing.expectEqual(@as(u32, 0), old.totals.headshots);
    try std.testing.expectEqual(@as(u32, 3), old.totals.logins);
    try std.testing.expectEqual(@as(u32, 500), old.totals.joined);
    try std.testing.expectEqual(@as(u32, 1), a.card(2).?.totals.logins);
    try std.testing.expectEqual(@as(u32, 0), a.card(2).?.totals.kills);
    try std.testing.expect(a.card(3) == null);

    try std.testing.expect(a.addStats(2, .{ .kills = 50, .headshots = 2 }));

    const top = a.board(.xp, net.nameOf("old"), 0);

    try std.testing.expectEqual(@as(u8, 2), top.len);
    try std.testing.expectEqualStrings("new", net.nameSlice(&top.rows[0].name));
    try std.testing.expectEqual(@as(u32, 5100), top.rows[0].xp);
    try std.testing.expectEqual(@as(u32, 2), top.you_rank);
    try std.testing.expectEqualStrings("old", net.nameSlice(&top.you.name));
    try std.testing.expectEqual(@as(u32, 2), a.card(1).?.rank);

    a.close();

    var b = try Auth.open(testPath());

    defer b.close();

    try std.testing.expectEqual(@as(u32, 50), b.card(2).?.totals.kills);
    try std.testing.expectEqual(@as(u32, 3), b.card(1).?.totals.logins);
}

test "a ranked racer keeps the best time per map and an older database gains the table" {
    wipeTest();

    defer wipeTest();

    var a = try Auth.open(testPath());

    try std.testing.expect(sqlite3_exec(a.db, "INSERT INTO accounts(id, name, pass_hash, created, last_seen) VALUES(1, 'ann', 'x', 1, 1), (2, 'bob', 'x', 1, 1), (3, 'cat', 'x', 1, 1); INSERT INTO stats(account, kills, deaths, matches) VALUES(2, 9, 1, 1); DROP TABLE race_times;", null, null, null) == ok);
    a.close();
    a = try Auth.open(testPath());

    defer a.close();

    try std.testing.expectEqual(@as(u32, 9), a.card(2).?.totals.kills);
    try std.testing.expectEqual(@as(u8, 0), a.board(.forest_race, net.nameOf("ann"), 0).len);

    const slow = RaceTime.decode(&(RaceTime{ .account = 1, .ms = 190_000 }).encode()).?;

    try std.testing.expect(a.addRaceTime(.forest_race, slow, 10));
    try std.testing.expect(a.addRaceTime(.forest_race, .{ .account = 2, .ms = 180_000 }, 11));
    try std.testing.expect(a.addRaceTime(.forest_race, .{ .account = 1, .ms = 195_000 }, 12));
    try std.testing.expect(a.addRaceTime(.desert_race, .{ .account = 3, .ms = 150_000 }, 13));

    try std.testing.expect(a.addRaceTime(.neon_race, .{ .account = 1, .ms = 123_456 }, 13));
    const skyline = a.board(.neon_race, net.nameOf("ann"), 1);
    try std.testing.expectEqual(@as(u32, 1), skyline.total);
    try std.testing.expectEqual(@as(u32, 123_456), skyline.you.value);

    const first = a.board(.forest_race, net.nameOf("ann"), 1);

    try std.testing.expectEqual(@as(u8, 2), first.len);
    try std.testing.expectEqualStrings("bob", net.nameSlice(&first.rows[0].name));
    try std.testing.expectEqual(@as(u32, 2), first.you_rank);
    try std.testing.expectEqual(@as(u32, 190_000), first.you.value);

    try std.testing.expect(a.addRaceTime(.forest_race, .{ .account = 1, .ms = 170_000 }, 14));

    const next = a.board(.forest_race, net.nameOf("ann"), 2);

    try std.testing.expectEqualStrings("ann", net.nameSlice(&next.rows[0].name));
    try std.testing.expectEqual(@as(u32, 170_000), next.rows[0].value);
    try std.testing.expectEqual(@as(u32, 1), next.you_rank);
    try std.testing.expectEqual(@as(u32, 2), next.total);
    try std.testing.expectEqual(@as(u32, 0), a.board(.desert_race, net.nameOf("ann"), 2).you_rank);
    try std.testing.expectEqual(@as(u32, 1), a.board(.desert_race, net.nameOf("cat"), 2).you_rank);

    try std.testing.expect(!a.addRaceTime(.forest_race, .{ .account = 99, .ms = 1000 }, 15));
    try std.testing.expect(!a.addRaceTime(.kills, .{ .account = 1, .ms = 1000 }, 15));
    try std.testing.expect(!a.addRaceTime(.forest_race, .{ .account = 1, .ms = 0 }, 15));

    try std.testing.expect(sqlite3_exec(a.db, "DELETE FROM accounts WHERE id = 1", null, null, null) == ok);
    try std.testing.expectEqual(@as(u32, 1), a.board(.forest_race, net.nameOf("bob"), 100).total);
}

test "leaderboard ranks per sort, ties, kd floor and players outside the top" {
    wipeTest();

    defer wipeTest();

    var a = try Auth.open(testPath());

    defer a.close();

    var sql: [160]u8 = undefined;
    var i: u32 = 1;

    while (i <= 60) : (i += 1) {
        const text = try std.fmt.bufPrintSentinel(&sql, "INSERT INTO accounts(id, name, pass_hash, created, last_seen) VALUES({d}, 'P{d}', 'x', 1, 1);", .{ i, i }, 0);

        try std.testing.expect(sqlite3_exec(a.db, text.ptr, null, null, null) == ok);
    }

    i = 1;

    while (i <= 60) : (i += 1) {
        const text = try std.fmt.bufPrintSentinel(&sql, "INSERT INTO stats(account, kills, deaths, headshots, seconds, best_streak, matches) VALUES({d}, {d}, {d}, {d}, {d}, {d}, 1);", .{
            i,
            1000 - i * 10,
            i,
            i % 7,
            i * 60,
            i % 5,
        }, 0);

        try std.testing.expect(sqlite3_exec(a.db, text.ptr, null, null, null) == ok);
    }

    try std.testing.expect(sqlite3_exec(a.db, "INSERT INTO accounts(id, name, pass_hash, created, last_seen) VALUES(61, 'Rookie', 'x', 1, 1); INSERT INTO stats(account, kills, deaths, headshots, seconds, best_streak, matches) VALUES(61, 5, 0, 5, 30, 9, 1);", null, null, null) == ok);

    const kills = a.board(.kills, net.nameOf("p55"), 0);

    try std.testing.expectEqual(@as(u8, profile.board_rows), kills.len);
    try std.testing.expectEqual(@as(u32, 61), kills.total);
    try std.testing.expectEqualStrings("P1", net.nameSlice(&kills.rows[0].name));
    try std.testing.expectEqual(@as(u32, 990), kills.rows[0].value);
    try std.testing.expectEqual(@as(u32, 55), kills.you_rank);
    try std.testing.expectEqual(@as(u32, 450), kills.you.value);

    const kd = a.board(.kd, net.nameOf("Rookie"), 0);

    try std.testing.expectEqual(@as(u32, 60), kd.total);
    try std.testing.expectEqual(@as(u32, 0), kd.you_rank);
    try std.testing.expectEqualStrings("P1", net.nameSlice(&kd.rows[0].name));
    try std.testing.expectEqual(@as(u32, 99000), kd.rows[0].value);

    const streak = a.board(.streak, net.nameOf("Rookie"), 0);

    try std.testing.expectEqual(@as(u32, 1), streak.you_rank);
    try std.testing.expectEqual(@as(u32, 9), streak.rows[0].value);
    try std.testing.expectEqualStrings("P4", net.nameSlice(&streak.rows[1].name));
    try std.testing.expectEqualStrings("P9", net.nameSlice(&streak.rows[2].name));

    const play = a.board(.playtime, net.nameOf("P60"), 0);

    try std.testing.expectEqual(@as(u32, 1), play.you_rank);
    try std.testing.expectEqual(@as(u32, 3600), play.rows[0].value);

    const heads = a.board(.headshots, net.nameOf("P14"), 0);

    try std.testing.expectEqual(@as(u32, 0), heads.you_rank);
    try std.testing.expectEqualStrings("P14", net.nameSlice(&heads.you.name));

    const xp = a.board(.xp, net.nameOf("P2"), 0);

    try std.testing.expectEqual(@as(u32, 2), xp.you_rank);
    try std.testing.expectEqual(xp.rows[1].value, xp.you.value);
    try std.testing.expect(xp.rows[0].value > xp.rows[1].value);

    try std.testing.expect(sqlite3_exec(a.db, "UPDATE stats SET kills = 5000 WHERE account = 60;", null, null, null) == ok);
    try std.testing.expectEqualStrings("P1", net.nameSlice(&a.board(.kills, net.nameOf("P60"), 10).rows[0].name));
    try std.testing.expectEqual(@as(u32, 1), a.board(.kills, net.nameOf("P60"), 10).you_rank);
    try std.testing.expectEqualStrings("P60", net.nameSlice(&a.board(.kills, net.nameOf("P60"), 100).rows[0].name));
}
