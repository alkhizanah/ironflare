const std = @import("std");

pub const api = "https://api.github.com/repositories/1471620074/releases/latest";
pub const latest = "https://github.com/alkhizanah/ironflare/releases/latest";
pub const downloads = "https://github.com/alkhizanah/ironflare/releases/download/";
pub const max_asset = 1 << 30;
const headers: []const std.http.Header = &.{
    .{ .name = "user-agent", .value = "Ironflare-Updater" },
};

pub const Asset = struct {
    name: []const u8,
    size: u64,
    digest: ?[]const u8 = null,
};

const Release = struct {
    tag_name: []const u8,
    target_commitish: []const u8,
    assets: []const Asset,
    draft: bool,
    prerelease: bool,
};

pub const Update = struct {
    url: [:0]const u8,
    size: u64,
    digest: [32]u8,
};

pub const Offer = struct {
    full: Update,
    patch: ?Update,

    pub fn deinit(offer: Offer, allocator: std.mem.Allocator) void {
        allocator.free(offer.full.url);
        if (offer.patch) |patch| allocator.free(patch.url);
    }
};

fn releaseNumber(tag: []const u8) ?u32 {
    if (tag.len < 13 or !std.mem.startsWith(u8, tag, "v") or tag[5] != '.' or tag[8] != '.' or tag[11] != '-') return null;
    for (tag[1..11], 1..) |ch, i| if (i != 5 and i != 8 and !std.ascii.isDigit(ch)) return null;
    const build = tag[12..];
    for (build) |ch| if (!std.ascii.isDigit(ch)) return null;

    return std.fmt.parseInt(u32, build, 10) catch null;
}

fn assetUpdate(allocator: std.mem.Allocator, tag: []const u8, asset: Asset) !Update {
    const digest = asset.digest orelse return error.MissingDigest;
    if (asset.size == 0 or asset.size > max_asset or digest.len != 71 or !std.mem.startsWith(u8, digest, "sha256:")) return error.InvalidAsset;
    var sha: [32]u8 = undefined;
    _ = try std.fmt.hexToBytes(&sha, digest[7..]);
    return .{
        .url = try std.fmt.allocPrintSentinel(allocator, "{s}{s}/{s}", .{ downloads, tag, asset.name }, 0),
        .size = asset.size,
        .digest = sha,
    };
}

pub fn fromJson(allocator: std.mem.Allocator, json: []const u8, name: []const u8, installed: u32, commit: []const u8) !?Offer {
    const parsed = try std.json.parseFromSlice(Release, allocator, json, .{ .ignore_unknown_fields = true });
    defer parsed.deinit();
    const release = parsed.value;
    const number = releaseNumber(release.tag_name) orelse return error.InvalidRelease;

    if (release.draft or release.prerelease) return error.InvalidRelease;
    if (number <= installed or (commit.len >= 7 and std.mem.startsWith(u8, release.target_commitish, commit))) return null;

    const full = for (release.assets) |asset| {
        if (std.mem.eql(u8, asset.name, name)) break try assetUpdate(allocator, release.tag_name, asset);
    } else return error.AssetUnavailable;

    var buf: [128]u8 = undefined;
    const patch_name = std.fmt.bufPrint(&buf, "{s}.delta-v1-{d}", .{ name, installed }) catch return .{ .full = full, .patch = null };
    const patch = for (release.assets) |asset| {
        if (!std.mem.eql(u8, asset.name, patch_name) or asset.size >= full.size) continue;
        break assetUpdate(allocator, release.tag_name, asset) catch null;
    } else null;
    return .{ .full = full, .patch = patch };
}

pub fn check(client: *std.http.Client, name: []const u8, installed: u32, commit: []const u8) !?Offer {
    var req = try client.request(.GET, try std.Uri.parse(api), .{ .extra_headers = headers });
    defer req.deinit();
    try req.sendBodiless();
    var response = try req.receiveHead(&.{});
    if (response.head.status != .ok) return error.ReleaseCheckFailed;
    var transfer: [4096]u8 = undefined;
    var window: [std.compress.flate.max_window_len]u8 = undefined;
    var decompress: std.http.Decompress = undefined;
    const reader = response.readerDecompressing(&transfer, &decompress, &window);
    const json = try reader.allocRemaining(client.allocator, .limited(2 << 20));
    defer client.allocator.free(json);

    return fromJson(client.allocator, json, name, installed, commit);
}

pub fn verify(file: std.Io.File, io: std.Io, update: Update) !void {
    if (try file.length(io) != update.size) return error.WrongSize;
    var buf: [64 * 1024]u8 = undefined;
    var source = file.reader(io, &.{});
    var hasher = std.crypto.hash.sha2.Sha256.init(.{});
    while (true) {
        const n = try source.interface.readSliceShort(&buf);
        if (n == 0) break;
        hasher.update(buf[0..n]);
    }

    const digest = hasher.finalResult();
    if (!std.mem.eql(u8, &digest, &update.digest)) return error.IntegrityCheckFailed;
}

pub fn download(client: *std.http.Client, file: std.Io.File, update: Update, received: *std.atomic.Value(u64)) !void {
    var req = try client.request(.GET, try std.Uri.parse(update.url), .{
        .extra_headers = headers,
        .headers = .{ .accept_encoding = .{ .override = "identity" } },
        .redirect_behavior = .init(4),
    });
    defer req.deinit();
    try req.sendBodiless();
    var redirect: [8192]u8 = undefined;
    var response = try req.receiveHead(&redirect);
    if (response.head.status != .ok or response.head.content_encoding != .identity) return error.DownloadFailed;
    if (response.head.content_length) |length| if (length != update.size) return error.WrongSize;

    var transfer: [8192]u8 = undefined;
    var storage: [64 * 1024]u8 = undefined;
    const reader = response.reader(&transfer);
    var remaining = update.size;
    while (remaining != 0) {
        const chunk = storage[0..@min(storage.len, remaining)];
        const n = try reader.readSliceShort(chunk);
        if (n != chunk.len) return error.IncompleteDownload;
        try file.writeStreamingAll(client.io, chunk);
        remaining -= n;
        received.store(update.size - remaining, .monotonic);
    }

    if (response.head.content_length == null and try reader.readSliceShort(storage[0..1]) != 0) return error.WrongSize;
    try file.sync(client.io);
}

test "stable release metadata rejects older versions and missing digests" {
    const json =
        \\{"tag_name":"v2026.12.07-84","target_commitish":"abcdef12345678","draft":false,"prerelease":false,
        \\"assets":[{"name":"ironflare.apk","size":200,"digest":"sha256:0000000000000000000000000000000000000000000000000000000000000000"}]}
    ;
    const gpa = std.testing.allocator;
    const found = (try fromJson(gpa, json, "ironflare.apk", 83, "defabcd")).?;
    defer found.deinit(gpa);
    try std.testing.expectEqualStrings(downloads ++ "v2026.12.07-84/ironflare.apk", found.full.url);
    try std.testing.expect((try fromJson(gpa, json, "ironflare.apk", 84, "")) == null);
    try std.testing.expect((try fromJson(gpa, json, "ironflare.apk", 0, "abcdef1")) == null);
    try std.testing.expectError(error.AssetUnavailable, fromJson(gpa, json, "other.apk", 0, ""));
}

test "only a smaller verified patch for the installed build is offered" {
    const json =
        \\{"tag_name":"v2026.12.07-84","target_commitish":"abcdef12345678","draft":false,"prerelease":false,"assets":[
        \\{"name":"ironflare.apk","size":200,"digest":"sha256:0000000000000000000000000000000000000000000000000000000000000000"},
        \\{"name":"ironflare.apk.delta-v1-83","size":30,"digest":"sha256:0000000000000000000000000000000000000000000000000000000000000000"},
        \\{"name":"ironflare.apk.delta-v1-82","size":201,"digest":"sha256:0000000000000000000000000000000000000000000000000000000000000000"},
        \\{"name":"ironflare.apk.delta-v1-81","size":50}]}
    ;
    const allocator = std.testing.allocator;
    const offered = (try fromJson(allocator, json, "ironflare.apk", 83, "")).?;
    defer offered.deinit(allocator);
    try std.testing.expectEqual(@as(u64, 30), offered.patch.?.size);
    try std.testing.expect(std.mem.endsWith(u8, offered.patch.?.url, ".delta-v1-83"));
    for ([_]u32{ 82, 81, 80 }) |base| {
        const other = (try fromJson(allocator, json, "ironflare.apk", base, "")).?;
        defer other.deinit(allocator);
        try std.testing.expect(other.patch == null);
    }
}
