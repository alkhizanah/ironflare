const std = @import("std");
const net = @import("net.zig");
const economy = @import("economy.zig");

pub const kill_xp = 100;
pub const headshot_xp = 50;
pub const minute_xp = 10;
pub const level_step = 500;
pub const max_level = 999;

pub const xp_sql = std.fmt.comptimePrint("kills * {d} + headshots * {d} + seconds / 60 * {d}", .{ kill_xp, headshot_xp, minute_xp });

pub const Totals = struct {
    kills: u32 = 0,
    deaths: u32 = 0,
    headshots: u32 = 0,
    matches: u32 = 0,
    seconds: u32 = 0,
    best_streak: u32 = 0,
    logins: u32 = 0,
    joined: u32 = 0,
    last_login: u32 = 0,

    pub fn score(t: Totals) u64 {
        return @as(u64, t.kills) * kill_xp + @as(u64, t.headshots) * headshot_xp;
    }

    pub fn xp(t: Totals) u64 {
        return t.score() + @as(u64, t.seconds / 60) * minute_xp;
    }

    pub fn kdr(t: Totals) f32 {
        const k: f32 = @floatFromInt(t.kills);

        return if (t.deaths == 0) k else k / @as(f32, @floatFromInt(t.deaths));
    }

    pub fn write(t: Totals, w: *net.Writer) void {
        inline for (@typeInfo(Totals).@"struct".field_names) |f| w.u32v(@field(t, f));
    }

    pub fn read(r: *net.Reader) Totals {
        var t: Totals = .{};

        inline for (@typeInfo(Totals).@"struct".field_names) |f| @field(t, f) = r.u32v();

        return t;
    }
};

pub const Progress = struct {
    level: u32,
    into: u64,
    span: u64,

    pub fn fraction(p: Progress) f32 {
        return @floatCast(@as(f64, @floatFromInt(p.into)) / @as(f64, @floatFromInt(@max(p.span, 1))));
    }
};

pub fn levelStart(level: u32) u64 {
    const l: u64 = @max(level, 1);

    return level_step * l * (l - 1) / 2;
}

pub fn progress(xp: u64) Progress {
    var level: u32 = 1;

    while (level < max_level and levelStart(level + 1) <= xp) level += 1;

    const start = levelStart(level);

    return .{ .level = level, .into = xp - start, .span = levelStart(level + 1) - start };
}

pub const Card = struct {
    name: [net.name_len]u8 = @splat(0),
    now: u32 = 0,
    totals: Totals = .{},
    rank: u32 = 0,
    ranked: u32 = 0,
    level_points: u32 = 0,
    coins: u32 = 0,
    skins: u32 = 0,
    purchase: economy.Purchase = .none,

    pub fn level(c: Card, offline_points: u32) Progress {
        const base = if (c.level_points != 0) c.level_points else legacyLevelPoints(c.totals.xp());
        return levelProgress(base +| offline_points);
    }

    pub fn write(c: *const Card, w: *net.Writer, nonce: u32) void {
        w.u32v(nonce);
        w.name(c.name);
        w.u32v(c.now);
        c.totals.write(w);
        w.u32v(c.rank);
        w.u32v(c.ranked);
        w.u32v(c.level_points);
        w.u32v(c.coins);
        w.u32v(c.skins);
        w.u8v(@backingInt(c.purchase));
    }

    pub fn read(r: *net.Reader, c: *Card) void {
        c.name = r.name();
        c.now = r.u32v();
        c.totals = Totals.read(r);
        c.rank = r.u32v();
        c.ranked = r.u32v();

        // New fields are trailing, so pre-store releases can still read a card.
        if (r.data.len - r.at < 13) return;
        c.level_points = r.u32v();
        c.coins = r.u32v();
        c.skins = r.u32v();
        c.purchase = @fromBackingInt(@min(r.u8v(), @backingInt(economy.Purchase.unavailable)));
    }
};

pub fn legacyLevelPoints(xp: u64) u32 {
    const p = progress(xp);
    return p.level * economy.level_unit + @as(u32, @intCast(@min(p.into, p.span) * economy.level_unit / p.span));
}

pub fn levelProgress(points: u32) Progress {
    const limited = std.math.clamp(points, economy.level_unit, max_level * economy.level_unit);
    return .{ .level = limited / economy.level_unit, .into = limited % economy.level_unit, .span = economy.level_unit };
}

pub const Sort = enum(u8) {
    xp,
    kills,
    kd,
    headshots,
    playtime,
    streak,
    forest_race,
    desert_race,
    neon_race,

    pub const combat = [_]Sort{ .xp, .kills, .kd, .headshots, .playtime, .streak };

    pub fn raceMap(s: Sort) ?[:0]const u8 {
        return switch (s) {
            .forest_race, .desert_race, .neon_race => @tagName(s),
            else => null,
        };
    }

    pub fn ofRace(map: []const u8) ?Sort {
        for (std.enums.values(Sort)) |s| {
            const name = s.raceMap() orelse continue;

            if (std.mem.eql(u8, name, map)) return s;
        }

        return null;
    }

    pub fn known(byte: u8) ?Sort {
        return if (byte < std.enums.values(Sort).len) @fromBackingInt(@intCast(byte)) else null;
    }

    pub fn label(s: Sort) [:0]const u8 {
        return switch (s) {
            .xp => "XP",
            .kills => "Kills",
            .kd => "K/D",
            .headshots => "Headshots",
            .playtime => "Playtime",
            .streak => "Best streak",
            .forest_race => "Forest race",
            .desert_race => "Desert race",
            .neon_race => "Skyline Circuit",
        };
    }

    pub fn sql(s: Sort) []const u8 {
        return switch (s) {
            .xp => xp_sql,
            .kills => "kills",
            .kd => "(kills * 200 + MAX(deaths, 1)) / (MAX(deaths, 1) * 2)",
            .headshots => "headshots",
            .playtime => "seconds",
            .streak => "best_streak",
            .forest_race, .desert_race, .neon_race => "race_times.ms",
        };
    }

    pub fn filter(s: Sort) []const u8 {
        return switch (s) {
            .xp => xp_sql ++ " > 0",
            .kills => "kills > 0",
            .kd => std.fmt.comptimePrint("kills >= {d}", .{kd_min_kills}),
            .headshots => "headshots > 0",
            .playtime => "seconds > 0",
            .streak => "best_streak > 0",
            inline .forest_race, .desert_race, .neon_race => |m| "race_times.map = '" ++ @tagName(m) ++ "'",
        };
    }

    pub fn format(s: Sort, buf: []u8, value: u32) []const u8 {
        return switch (s) {
            .kd => std.fmt.bufPrint(buf, "{d}.{d:0>2}", .{ value / 100, value % 100 }) catch "",
            .playtime => playtime(buf, value),
            .forest_race, .desert_race, .neon_race => raceTime(buf, value),
            else => grouped(buf, value),
        };
    }
};

pub const kd_min_kills = 10;
pub const board_rows = 50;
pub const board_request_len = 400;
pub const board_level_request_len = 432;

pub const Entry = struct {
    name: [net.name_len]u8 = @splat(0),
    value: u32 = 0,
    xp: u32 = 0,
    level: u16 = 0,
};

pub const Board = struct {
    sort: Sort = .xp,
    total: u32 = 0,
    you_rank: u32 = 0,
    you: Entry = .{},
    rows: [board_rows]Entry = @splat(.{}),
    len: u8 = 0,

    pub fn write(b: *const Board, w: *net.Writer, nonce: u32) void {
        w.u32v(nonce);
        w.u8v(@backingInt(b.sort));
        w.u32v(b.total);
        w.u32v(b.you_rank);
        writeEntry(w, b.you);
        w.u8v(b.len);

        for (b.rows[0..b.len]) |e| writeEntry(w, e);
    }

    pub fn writeLevels(b: *const Board, w: *net.Writer) void {
        w.u16v(b.you.level);
        for (b.rows[0..b.len]) |e| w.u16v(e.level);
    }

    pub fn read(r: *net.Reader, b: *Board) void {
        const sort = r.u8v();

        b.sort = Sort.known(sort) orelse .xp;
        b.total = r.u32v();
        b.you_rank = r.u32v();
        b.you = readEntry(r);
        b.len = @min(r.u8v(), board_rows);

        for (b.rows[0..b.len]) |*e| e.* = readEntry(r);
        if (r.data.len - r.at < 2 * (@as(usize, b.len) + 1)) return;
        b.you.level = r.u16v();
        for (b.rows[0..b.len]) |*e| e.level = r.u16v();
    }

    fn writeEntry(w: *net.Writer, e: Entry) void {
        w.name(e.name);
        w.u32v(e.value);
        w.u32v(e.xp);
    }

    fn readEntry(r: *net.Reader) Entry {
        return .{ .name = r.name(), .value = r.u32v(), .xp = r.u32v() };
    }
};

pub fn boardRequest(w: *net.Writer, nonce: u32, sort: Sort, name: [net.name_len]u8) void {
    w.start(.{ .kind = .board });
    w.u32v(nonce);
    w.u8v(@backingInt(sort));
    w.name(name);

    while (w.len < board_level_request_len) w.u8v(0);
}

const months = [_][]const u8{ "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec" };

pub fn date(buf: []u8, secs: u32) []const u8 {
    const day = (std.time.epoch.EpochSeconds{ .secs = secs }).getEpochDay();
    const yd = day.calculateYearDay();
    const md = yd.calculateMonthDay();

    return std.fmt.bufPrint(buf, "{s} {d}, {d}", .{ months[@backingInt(md.month) - 1], md.day_index + 1, yd.year }) catch "";
}

pub fn ago(buf: []u8, now: u32, then: u32) []const u8 {
    if (then == 0) return "Never";

    const days = (now / 86400) -| (then / 86400);

    return switch (days) {
        0 => "Today",
        1 => "Yesterday",
        2...30 => std.fmt.bufPrint(buf, "{d} days ago", .{days}) catch "",
        else => date(buf, then),
    };
}

pub fn playtime(buf: []u8, seconds: u32) []const u8 {
    const minutes = seconds / 60;

    if (minutes < 60) return std.fmt.bufPrint(buf, "{d}m", .{minutes}) catch "";

    return std.fmt.bufPrint(buf, "{d}h {d}m", .{ minutes / 60, minutes % 60 }) catch "";
}

pub fn raceTime(buf: []u8, millis: u32) []const u8 {
    return std.fmt.bufPrint(buf, "{d:0>2}:{d:0>2}.{d:0>3}", .{ millis / 60000, millis / 1000 % 60, millis % 1000 }) catch "";
}

pub fn grouped(buf: []u8, n: u64) []const u8 {
    var digits: [24]u8 = undefined;
    const raw = std.fmt.bufPrint(&digits, "{d}", .{n}) catch return "";
    var at: usize = 0;

    for (raw, 0..) |ch, i| {
        if (i > 0 and (raw.len - i) % 3 == 0) {
            if (at >= buf.len) return "";

            buf[at] = ',';
            at += 1;
        }

        if (at >= buf.len) return "";

        buf[at] = ch;
        at += 1;
    }

    return buf[0..at];
}

pub fn clamp32(v: i64) u32 {
    return @intCast(std.math.clamp(v, 0, std.math.maxInt(u32)));
}

test "xp and score" {
    const t: Totals = .{ .kills = 10, .headshots = 4, .seconds = 9 * 60 + 59 };

    try std.testing.expectEqual(@as(u64, 1200), t.score());
    try std.testing.expectEqual(@as(u64, 1290), t.xp());
    try std.testing.expectEqual(@as(f32, 10), t.kdr());
    try std.testing.expectEqual(@as(f32, 2.5), (Totals{ .kills = 5, .deaths = 2 }).kdr());
}

test "level curve" {
    try std.testing.expectEqual(@as(u32, 1), progress(0).level);
    try std.testing.expectEqual(@as(u32, 1), progress(499).level);
    try std.testing.expectEqual(@as(u32, 2), progress(500).level);
    try std.testing.expectEqual(@as(u32, 3), progress(1500).level);
    try std.testing.expectEqual(@as(u32, 4), progress(3000).level);

    const p = progress(2000);

    try std.testing.expectEqual(@as(u64, 500), p.into);
    try std.testing.expectEqual(@as(u64, 1500), p.span);
    try std.testing.expect(@abs(p.fraction() - 1.0 / 3.0) < 1e-4);

    var last: u64 = 0;

    for (2..60) |l| {
        const gap = levelStart(@intCast(l)) - levelStart(@intCast(l - 1));

        try std.testing.expect(gap > last);

        last = gap;
    }

    try std.testing.expectEqual(@as(u32, max_level), progress(std.math.maxInt(u32) * 1000).level);
}

test "text helpers" {
    var buf: [32]u8 = undefined;

    try std.testing.expectEqualStrings("Nov 29, 2026", date(&buf, 1_795_910_400));
    try std.testing.expectEqualStrings("Jan 1, 1970", date(&buf, 0));
    try std.testing.expectEqualStrings("Today", ago(&buf, 1_795_950_000, 1_795_910_400));
    try std.testing.expectEqualStrings("Yesterday", ago(&buf, 1_795_910_400, 1_795_910_399));
    try std.testing.expectEqualStrings("5 days ago", ago(&buf, 1_795_910_400 + 5 * 86400, 1_795_910_400));
    try std.testing.expectEqualStrings("Nov 29, 2026", ago(&buf, 1_795_910_400 + 90 * 86400, 1_795_910_400));
    try std.testing.expectEqualStrings("Never", ago(&buf, 5, 0));
    try std.testing.expectEqualStrings("0m", playtime(&buf, 59));
    try std.testing.expectEqualStrings("59m", playtime(&buf, 3599));
    try std.testing.expectEqualStrings("3h 25m", playtime(&buf, 3 * 3600 + 25 * 60 + 9));
    try std.testing.expectEqualStrings("0", grouped(&buf, 0));
    try std.testing.expectEqualStrings("999", grouped(&buf, 999));
    try std.testing.expectEqualStrings("1,000", grouped(&buf, 1000));
    try std.testing.expectEqualStrings("12,345,678", grouped(&buf, 12_345_678));
}

test "card round trip" {
    const c: Card = .{ .name = net.nameOf("Rex"), .now = 1_800_000_100, .totals = .{ .kills = 300, .deaths = 7, .headshots = 41, .matches = 3, .seconds = 3600, .best_streak = 12, .logins = 4, .joined = 1_700_000_000, .last_login = 1_800_000_000 }, .rank = 2, .ranked = 9 };
    var w: net.Writer = .{};

    w.start(.{ .kind = .profile });
    c.write(&w, 77);

    var r: net.Reader = .{ .data = w.bytes() };

    _ = r.header().?;

    try std.testing.expectEqual(@as(u32, 77), r.u32v());

    var out: Card = .{};

    Card.read(&r, &out);

    try std.testing.expect(r.ok);
    try std.testing.expectEqualStrings("Rex", net.nameSlice(&out.name));
    try std.testing.expectEqual(c.totals, out.totals);
    try std.testing.expectEqual(@as(u32, 2), out.rank);
    try std.testing.expectEqual(@as(u32, 9), out.ranked);
    try std.testing.expectEqual(@as(u32, 1_800_000_100), out.now);
}

test "board fits one packet and round trips" {
    var b: Board = .{ .sort = .kd, .total = 7485, .you_rank = 7485, .you = .{ .name = net.nameOf("Rex"), .value = 251, .xp = 900, .level = 13 }, .len = board_rows };

    for (&b.rows, 0..) |*e, i| e.* = .{ .name = net.nameOf("Player12345"), .value = @intCast(1000 - i), .xp = 5 };

    var w: net.Writer = .{};

    w.start(.{ .kind = .board });
    b.write(&w, 5);
    b.writeLevels(&w);

    try std.testing.expect(w.len < net.max_packet);

    var req: net.Writer = .{};

    boardRequest(&req, 5, .kd, net.nameOf("Rex"));

    try std.testing.expect(w.len * 3 <= req.len * 8);

    var r: net.Reader = .{ .data = w.bytes() };

    _ = r.header().?;

    try std.testing.expectEqual(@as(u32, 5), r.u32v());

    var out: Board = .{};

    Board.read(&r, &out);
    try std.testing.expectEqual(@as(u16, 13), out.you.level);

    try std.testing.expect(r.ok);
    try std.testing.expectEqual(Sort.kd, out.sort);
    try std.testing.expectEqual(@as(u32, 7485), out.you_rank);
    try std.testing.expectEqual(@as(u8, board_rows), out.len);
    try std.testing.expectEqual(@as(u32, 951), out.rows[49].value);
}

test "sort values format" {
    var buf: [24]u8 = undefined;

    try std.testing.expectEqualStrings("2.51", Sort.kd.format(&buf, 251));
    try std.testing.expectEqualStrings("0.07", Sort.kd.format(&buf, 7));
    try std.testing.expectEqualStrings("11h 32m", Sort.playtime.format(&buf, 41520));
    try std.testing.expectEqualStrings("12,500", Sort.xp.format(&buf, 12500));
    try std.testing.expectEqualStrings("03:07.045", Sort.forest_race.format(&buf, 187045));
    try std.testing.expectEqual(Sort.desert_race, Sort.ofRace("desert_race").?);
    try std.testing.expectEqual(Sort.neon_race, Sort.ofRace("neon_race").?);
    try std.testing.expectEqual(Sort.desert_race, Sort.known(7).?);
    try std.testing.expectEqual(Sort.neon_race, Sort.known(8).?);
    try std.testing.expect(Sort.ofRace("xp") == null);
    try std.testing.expect(Sort.known(200) == null);
    try std.testing.expectEqual(Sort.streak, Sort.known(5).?);
}
