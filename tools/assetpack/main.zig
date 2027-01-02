const std = @import("std");
const glb = @import("glb.zig");
const png = @import("png.zig");
const hdr = @import("hdr.zig");

const Io = std.Io;
const Allocator = std.mem.Allocator;

const Platform = enum { desktop, android };

const Ctx = struct {
    gpa: Allocator,
    io: Io,
    src: Io.Dir,
    out: Io.Dir,
    platform: Platform,
    level: []const u8,
    gaps: std.atomic.Value(u32) = .init(0),
};

pub fn main(init: std.process.Init) !void {
    const arena = init.arena.allocator();
    const args = try init.minimal.args.toSlice(arena);

    if (args.len == 3 and std.mem.eql(u8, args[1], "clean")) return clean(init.io, args[2]);

    if (args.len < 5) std.process.fatal("usage: assetpack <desktop|android> <assets dir> <out dir> <small|pack|loose>\n       assetpack clean <installed share/ironflare>", .{});

    const platform = std.meta.stringToEnum(Platform, args[1]) orelse std.process.fatal("unknown platform {s}", .{args[1]});
    const cwd = Io.Dir.cwd();
    var src = try cwd.openDir(init.io, args[2], .{ .iterate = true });

    defer src.close(init.io);

    try cwd.createDirPath(init.io, args[3]);

    var out = try cwd.openDir(init.io, args[3], .{ .iterate = true });

    defer out.close(init.io);

    var ctx: Ctx = .{ .gpa = init.gpa, .io = init.io, .src = src, .out = out, .platform = platform, .level = if (std.mem.eql(u8, args[4], "small")) "-22" else "-3" };
    var files: std.ArrayList([]const u8) = .empty;
    var walker = try src.walk(arena);

    defer walker.deinit();

    while (try walker.next(init.io)) |entry| {
        if (entry.kind != .file) continue;

        try files.append(arena, try arena.dupe(u8, entry.path));
    }

    try together([]const u8, &ctx, files.items, process);

    if (platform == .android) checkPhoneTextures(&ctx);

    if (args.len == 7) {
        const result = try std.process.run(arena, ctx.io, .{ .argv = &.{ args[5], "-B", args[6], args[3], args[1] } });
        if (!result.term.success()) std.process.fatal("compact: {s}", .{result.stderr});
    }

    if (platform == .android) try capCars(&ctx, arena);

    if (platform == .android) {
        try dedupeTextures(&ctx, arena, "cars");
        try dedupeTextures(&ctx, arena, "props");
        try shareCarImages(&ctx, arena);
    }

    if (!std.mem.eql(u8, args[4], "loose")) {
        try packFolders(&ctx, arena, "props", .whole_dir);
        if (platform == .android) try packFolders(&ctx, arena, "cars", .vehicle_models);
        try packFiles(&ctx, arena);
    }
}

fn together(comptime T: type, ctx: *Ctx, items: []const T, comptime run: fn (*Ctx, T) anyerror!void) !void {
    const Crew = struct {
        ctx: *Ctx,
        items: []const T,
        next: std.atomic.Value(usize) = .init(0),
        failed: [max_hands]?anyerror = @splat(null),

        fn work(crew: *@This(), hand: usize) void {
            while (true) {
                const i = crew.next.fetchAdd(1, .monotonic);

                if (i >= crew.items.len) return;

                run(crew.ctx, crew.items[i]) catch |err| {
                    crew.failed[hand] = err;

                    return;
                };
            }
        }
    };
    var crew: Crew = .{ .ctx = ctx, .items = items };
    var hands: [max_hands]?std.Thread = @splat(null);
    const count = @min(std.Thread.getCpuCount() catch 1, max_hands, items.len);

    for (hands[0..count], 0..) |*hand, i| hand.* = std.Thread.spawn(.{}, Crew.work, .{ &crew, i }) catch null;

    if (count > 0 and hands[0] == null) crew.work(0);

    for (hands) |hand| if (hand) |h| h.join();

    for (crew.failed) |failed| if (failed) |err| return err;
}

const max_hands = 16;
const car_texture_cap = 2048;
const car_mask_cap = 1024;

fn capped(rel: []const u8) bool {
    return std.mem.startsWith(u8, rel, "cars/") and std.mem.endsWith(u8, rel, ".etc");
}

fn capFor(rel: []const u8) u16 {
    const base = std.fs.path.basename(rel);

    if (std.mem.startsWith(u8, base, "body.k") or std.mem.startsWith(u8, base, "body.mat")) return car_mask_cap;

    return car_texture_cap;
}

fn capCars(ctx: *Ctx, arena: Allocator) !void {
    var walker = try ctx.out.walk(arena);

    defer walker.deinit();

    var files: std.ArrayList([]const u8) = .empty;

    while (try walker.next(ctx.io)) |entry| {
        if (entry.kind == .file and capped(entry.path)) try files.append(arena, try arena.dupe(u8, entry.path));
    }

    var saved: usize = 0;

    for (files.items) |rel| {
        const data = try ctx.out.readFileAlloc(ctx.io, rel, arena, .unlimited);

        if (data.len < 14 or !std.mem.eql(u8, data[0..4], "DFE2")) continue;

        var width = std.mem.readInt(u16, data[4..6], .little);
        var height = std.mem.readInt(u16, data[6..8], .little);
        var mips = data[8];
        var at: usize = 10;

        while (@max(width, height) > capFor(rel) and mips > 1) {
            const n = std.mem.readInt(u32, data[at..][0..4], .little);

            at += 4 + n;
            width /= 2;
            height /= 2;
            mips -= 1;
        }

        if (at == 10) continue;

        var out = try arena.alloc(u8, 10 + data.len - at);

        @memcpy(out[0..4], "DFE2");
        std.mem.writeInt(u16, out[4..6], width, .little);
        std.mem.writeInt(u16, out[6..8], height, .little);
        out[8] = mips;
        out[9] = data[9];
        @memcpy(out[10..], data[at..]);
        try ctx.out.writeFile(ctx.io, .{ .sub_path = rel, .data = out });
        saved += data.len - out.len;
    }

    say(ctx.io, "cars: {d} MB saved by the mobile texture caps", .{saved / 1000000});
}

fn dedupeTextures(ctx: *Ctx, arena: Allocator, root: []const u8) !void {
    const props = std.mem.eql(u8, root, "props");
    var kits = ctx.out.openDir(ctx.io, root, .{ .iterate = true }) catch return;

    defer kits.close(ctx.io);

    var names: std.ArrayList([]const u8) = .empty;
    var it = kits.iterate();

    while (try it.next(ctx.io)) |entry| {
        if (entry.kind == .directory) try names.append(arena, try arena.dupe(u8, entry.name));
    }

    var saved: usize = 0;
    var kept: std.ArrayList(struct { dir: []const u8, name: []const u8, hash: u64, size: usize }) = .empty;

    std.mem.sort([]const u8, names.items, {}, lessThan);

    for (names.items) |name| {
        if (props) kept.clearRetainingCapacity();
        var dir = try kits.openDir(ctx.io, name, .{ .iterate = true });

        defer dir.close(ctx.io);

        var files: std.ArrayList([]const u8) = .empty;
        var walk = dir.iterate();

        while (try walk.next(ctx.io)) |entry| {
            if (entry.kind == .file and std.mem.endsWith(u8, entry.name, ".etc")) try files.append(arena, try arena.dupe(u8, entry.name));
        }

        std.mem.sort([]const u8, files.items, {}, lessThan);

        for (files.items) |file| {
            if (props and (std.mem.indexOf(u8, file, ".m") == null or std.mem.indexOf(u8, file, ".impostor.") != null)) continue;
            const data = try dir.readFileAlloc(ctx.io, file, arena, .unlimited);

            if (data.len < 4096) continue;

            const hash = std.hash.Wyhash.hash(0, data);
            var twin: ?[]const u8 = null;

            for (kept.items) |k| {
                if (k.hash != hash or k.size != data.len) continue;

                const path = try std.fmt.allocPrint(arena, "{s}/{s}", .{ k.dir, k.name });
                const other = try kits.readFileAlloc(ctx.io, path, arena, .unlimited);

                if (!std.mem.eql(u8, other, data)) continue;

                twin = if (std.mem.eql(u8, k.dir, name)) k.name else try std.fmt.allocPrint(arena, "@{s}", .{path});

                break;
            }

            if (twin) |target| {
                const alias = try std.fmt.allocPrint(arena, "DFAL{s}", .{target});

                try dir.writeFile(ctx.io, .{ .sub_path = file, .data = alias });
                saved += data.len;
            } else {
                try kept.append(arena, .{ .dir = name, .name = file, .hash = hash, .size = data.len });
            }
        }
    }

    say(ctx.io, "{s}: {d} MB of identical textures aliased", .{ root, saved / 1000000 });
}

fn shareCarImages(ctx: *Ctx, arena: Allocator) !void {
    var cars = ctx.out.openDir(ctx.io, "cars", .{ .iterate = true }) catch return;
    defer cars.close(ctx.io);

    var folders = cars.iterate();
    while (try folders.next(ctx.io)) |folder| {
        if (folder.kind != .directory) continue;

        var dir = try cars.openDir(ctx.io, folder.name, .{ .iterate = true });
        defer dir.close(ctx.io);

        var models: std.ArrayList([]const u8) = .empty;
        var files = dir.iterate();
        while (try files.next(ctx.io)) |file| {
            if (file.kind == .file and std.mem.endsWith(u8, file.name, ".glb")) try models.append(arena, try arena.dupe(u8, file.name));
        }

        if (models.items.len > 1) try glb.shareImages(ctx.gpa, ctx.io, dir, models.items);
    }
}

fn clean(io: Io, installed: []const u8) !void {
    try Io.Dir.cwd().deleteTree(io, installed);
}

const FolderPack = enum { whole_dir, vehicle_models };
const vehicle_pack_staging = ".vehicle-pack";
const max_vehicle_tar_size = 3 * 1024 * 1024;

fn vehicleArchiveModel(name: []const u8) bool {
    if (std.mem.endsWith(u8, name, ".far.glb")) return true;
    if (!std.mem.startsWith(u8, name, "body.lod") or !std.mem.endsWith(u8, name, ".glb")) return false;

    const number = name["body.lod".len .. name.len - ".glb".len];
    if (number.len == 0) return false;
    for (number) |digit| {
        if (!std.ascii.isDigit(digit)) return false;
    }

    return true;
}

fn packFolders(ctx: *Ctx, arena: Allocator, root: []const u8, mode: FolderPack) !void {
    var parent = ctx.out.openDir(ctx.io, root, .{ .iterate = true }) catch return;
    defer parent.close(ctx.io);

    var folders: std.ArrayList([]const u8) = .empty;
    var it = parent.iterate();
    while (try it.next(ctx.io)) |entry| {
        if (entry.kind != .directory) continue;
        if (mode == .vehicle_models and std.mem.eql(u8, entry.name, "env")) continue;
        try folders.append(arena, try arena.dupe(u8, entry.name));
    }

    if (folders.items.len == 0) return;
    if (mode == .vehicle_models) {
        parent.createDir(ctx.io, vehicle_pack_staging, .default_dir) catch |err| switch (err) {
            error.PathAlreadyExists => return,
            else => return err,
        };
    }
    defer if (mode == .vehicle_models) parent.deleteTree(ctx.io, vehicle_pack_staging) catch {};

    const Job = struct { parent: Io.Dir, folder: []const u8, mode: FolderPack };
    const jobs = try arena.alloc(Job, folders.items.len);

    for (jobs, folders.items) |*job, folder| job.* = .{ .parent = parent, .folder = folder, .mode = mode };

    try together(Job, ctx, jobs, struct {
        fn run(shared: *Ctx, job: Job) anyerror!void {
            var scratch = std.heap.ArenaAllocator.init(shared.gpa);

            defer scratch.deinit();

            try packFolder(shared, scratch.allocator(), job.parent, job.folder, job.mode);
        }
    }.run);
}

fn packFolder(ctx: *Ctx, arena: Allocator, parent: Io.Dir, folder: []const u8, mode: FolderPack) !void {
    const vehicle = mode == .vehicle_models;
    const archive_name = try std.fmt.allocPrint(arena, "{s}.tar.zst", .{folder});

    // A supplied archive retains its lookup precedence.
    if (vehicle) {
        if (parent.access(ctx.io, archive_name, .{})) |_| return else |err| {
            if (err != error.FileNotFound) return err;
        }
    }

    var dir = parent.openDir(ctx.io, folder, .{ .iterate = true }) catch return;
    var dir_open = true;
    defer if (dir_open) dir.close(ctx.io);

    var files: std.ArrayList([]const u8) = .empty;
    if (vehicle) {
        var it = dir.iterate();
        while (try it.next(ctx.io)) |entry| {
            // The garage uses the full body and near parts. The gameplay
            // LOD and far meshes are loaded together separately.
            if (entry.kind != .file or !vehicleArchiveModel(entry.name)) continue;
            const packed_name = try std.fmt.allocPrint(arena, "{s}.zst", .{entry.name});

            // A loose GLB wins over a supplied .glb.zst. Grouping only the
            // loose copy would otherwise reverse the runtime's precedence.
            if (dir.access(ctx.io, packed_name, .{})) |_| return else |err| {
                if (err != error.FileNotFound) return err;
            }

            try files.append(arena, try arena.dupe(u8, entry.name));
        }
        if (files.items.len < 2) return;
    } else {
        var walker = try dir.walk(arena);
        defer walker.deinit();

        while (try walker.next(ctx.io)) |entry| {
            if (entry.kind == .file) try files.append(arena, try arena.dupe(u8, entry.path));
        }
    }

    if (!vehicle and std.mem.eql(u8, folder, "frontier")) {
        std.mem.sort([]const u8, files.items, {}, frontierLessThan);
    } else {
        std.mem.sort([]const u8, files.items, {}, lessThan);
    }

    var tar_bytes: Io.Writer.Allocating = .init(arena);
    var tar: std.tar.Writer = .{ .underlying_writer = &tar_bytes.writer };

    for (files.items) |file| {
        const data = try dir.readFileAlloc(ctx.io, file, arena, .unlimited);
        const filtered = if (geometryFilterEnabled(file)) try glb.filterGeometry(arena, data) else null;
        try tar.writeFileBytes(file, filtered orelse data, .{});
        if (vehicle and tar_bytes.written().len > max_vehicle_tar_size) return;
    }

    try tar.finishPedantically();
    if (vehicle and tar_bytes.written().len > max_vehicle_tar_size) return;

    const tar_name = try std.fmt.allocPrint(arena, "{s}{s}.tar", .{ if (vehicle) vehicle_pack_staging ++ "/" else "", folder });
    const zst_name = if (vehicle) try std.fmt.allocPrint(arena, "{s}/{s}", .{ vehicle_pack_staging, archive_name }) else archive_name;

    try parent.writeFile(ctx.io, .{ .sub_path = tar_name, .data = tar_bytes.written() });

    const result = std.process.run(arena, ctx.io, .{
        .argv = &.{ "zstd", "--ultra", ctx.level, "-q", "-f", "--rm", tar_name, "-o", zst_name },
        .cwd = .{ .dir = parent },
    }) catch |err| {
        say(ctx.io, "zstd not available ({s}), {s} stays loose", .{ @errorName(err), folder });
        parent.deleteFile(ctx.io, tar_name) catch {};

        return;
    };

    if (!result.term.success()) {
        say(ctx.io, "zstd failed on {s}, it stays loose: {s}", .{ folder, result.stderr });
        parent.deleteFile(ctx.io, tar_name) catch {};

        return;
    }

    if (vehicle) {
        parent.renamePreserve(zst_name, parent, archive_name, ctx.io) catch |err| switch (err) {
            error.PathAlreadyExists, error.OperationUnsupported => return,
            else => return err,
        };
        for (files.items) |file| try dir.deleteFile(ctx.io, file);
    } else {
        dir.close(ctx.io);
        dir_open = false;
        try parent.deleteTree(ctx.io, folder);
    }
}

fn frontierOrder(name: []const u8) u8 {
    // Consecutive meshes from the same building or cliff kit share position,
    // index and colour patterns that zstd can encode together.
    const kind: u8 = if (std.mem.startsWith(u8, name, "house_")) 0 else if (std.mem.startsWith(u8, name, "mesa_")) 1 else 2;
    return kind + @as(u8, if (std.mem.endsWith(u8, name, ".glb")) 0 else 3);
}

fn frontierLessThan(_: void, a: []const u8, b: []const u8) bool {
    const left = frontierOrder(a);
    const right = frontierOrder(b);
    return if (left == right) lessThan({}, a, b) else left < right;
}

const packed_types = [_][]const u8{ ".glb", ".gltf", ".etc", ".bin", ".ao", ".png", ".bc7" };
const min_packed_size = 4096;
const zstd_jobs = 8;

fn geometryFilterEnabled(rel: []const u8) bool {
    return std.mem.endsWith(u8, rel, ".glb");
}

fn packable(ctx: *Ctx, rel: []const u8) bool {
    if (std.mem.startsWith(u8, rel, "props/")) return false;
    if (ctx.platform != .android and std.mem.endsWith(u8, rel, ".png")) return false;

    const ext = std.fs.path.extension(rel);

    for (packed_types) |t| {
        if (!std.mem.eql(u8, ext, t)) continue;

        const stat = ctx.out.statFile(ctx.io, rel, .{}) catch return false;

        return stat.size >= min_packed_size;
    }

    return false;
}

fn packFiles(ctx: *Ctx, arena: Allocator) !void {
    var files: std.ArrayList([]const u8) = .empty;
    var walker = try ctx.out.walk(arena);

    while (try walker.next(ctx.io)) |entry| {
        if (entry.kind == .file and packable(ctx, entry.path)) try files.append(arena, try arena.dupe(u8, entry.path));
    }

    walker.deinit();

    if (files.items.len == 0) return;

    // Keep original files available if zstd is missing, fails, or produces
    // a larger file. Only the compression input uses the prefilter.
    var filtered: std.StringHashMapUnmanaged([]const u8) = .empty;
    defer if (filtered.count() != 0) ctx.out.deleteTree(ctx.io, ".index-pack") catch {};

    for (files.items) |rel| {
        const picture = std.mem.endsWith(u8, rel, ".png");

        if (!picture and !geometryFilterEnabled(rel)) continue;

        var scratch = std.heap.ArenaAllocator.init(ctx.gpa);
        defer scratch.deinit();
        const allocator = scratch.allocator();
        const data = try ctx.out.readFileAlloc(ctx.io, rel, allocator, .unlimited);
        const bytes = if (picture) png.loosen(allocator, data) catch continue else (try glb.filterGeometry(allocator, data)) orelse continue;
        const staging = try std.fmt.allocPrint(arena, ".index-pack/{s}", .{rel});
        if (std.fs.path.dirname(staging)) |dir| try ctx.out.createDirPath(ctx.io, dir);
        try filtered.put(arena, rel, staging);
        try ctx.out.writeFile(ctx.io, .{ .sub_path = staging, .data = bytes });
    }

    var children: [zstd_jobs]?std.process.Child = @splat(null);
    var ok = true;

    for (&children, 0..) |*child, job| {
        if (job >= files.items.len) break;

        var argv: std.ArrayList([]const u8) = .empty;
        var i = job;

        try argv.appendSlice(arena, &.{ "zstd", "--ultra", ctx.level, "-q", "-f", "-k" });

        while (i < files.items.len) : (i += zstd_jobs) {
            const rel = files.items[i];
            try argv.append(arena, filtered.get(rel) orelse rel);
        }

        child.* = std.process.spawn(ctx.io, .{ .argv = argv.items, .cwd = .{ .dir = ctx.out }, .stdin = .ignore }) catch |err| {
            say(ctx.io, "zstd not available ({s}), files stay loose", .{@errorName(err)});
            ok = false;
            break;
        };
    }

    for (&children) |*child| {
        const c = if (child.*) |*c| c else continue;
        const term = c.wait(ctx.io) catch {
            ok = false;

            continue;
        };

        if (!term.success()) ok = false;
    }

    for (files.items) |rel| {
        const input = filtered.get(rel) orelse rel;
        const packed_input = try std.fmt.allocPrint(arena, "{s}.zst", .{input});
        const plain = ctx.out.statFile(ctx.io, rel, .{}) catch continue;
        const small = ctx.out.statFile(ctx.io, packed_input, .{}) catch continue;

        if (ok and small.size < plain.size) {
            if (filtered.contains(rel)) {
                const zst = try std.fmt.allocPrint(arena, "{s}.zst", .{rel});
                try ctx.out.rename(packed_input, ctx.out, zst, ctx.io);
            }
            try ctx.out.deleteFile(ctx.io, rel);
        } else {
            ctx.out.deleteFile(ctx.io, packed_input) catch {};
        }
    }

    if (!ok) say(ctx.io, "zstd failed, files stay loose", .{});
}

fn lessThan(_: void, a: []const u8, b: []const u8) bool {
    return std.mem.lessThan(u8, a, b);
}

fn say(io: Io, comptime format: []const u8, args: anytype) void {
    var buf: [1024]u8 = undefined;
    const line = std.fmt.bufPrint(&buf, format ++ "\n", args) catch return;

    Io.File.stdout().writeStreamingAll(io, line) catch {};
}

// Only these basalt meshes have budgeted Medium/High replacements on mobile.
// Their ordinary distance levels are shared across all three settings.
fn basaltVariant(rel: []const u8) bool {
    inline for (.{ "columns_a", "columns_b", "stack_a", "stack_b", "steps" }) |name| {
        const prefix = "props/volcano/" ++ name ++ ".pc.";
        if (std.mem.startsWith(u8, rel, prefix)) {
            const suffix = rel[prefix.len..];
            inline for (.{ "glb", "ao", "lod1.glb", "lod1.ao" }) |kind|
                if (std.mem.eql(u8, suffix, kind)) return true;
        }
    }
    return false;
}

fn process(ctx: *Ctx, source: []const u8) !void {
    const gpa = ctx.gpa;
    var rel_buf: [512]u8 = undefined;
    const rel = phoneName(&rel_buf, source);

    if (std.mem.eql(u8, rel, "ui/ships/porcupine.png") or
        std.mem.eql(u8, rel, "ui/maps/battle_fjord.jpg") or std.mem.eql(u8, rel, "ui/maps/large/battle_fjord.jpg") or
        std.mem.startsWith(u8, rel, "textures/fjord_ground.")) return;
    if (std.mem.startsWith(u8, rel, "textures/") and std.mem.endsWith(u8, rel, ".r8")) return;
    for ([_][]const u8{ "textures/terrain/forest_rock_n", "textures/terrain/forest_meadow_", "textures/terrain/frontier_town_" }) |prefix| {
        if (std.mem.startsWith(u8, rel, prefix)) return;
    }
    if (ctx.platform == .android and std.mem.eql(u8, rel, "cars/studio.mip.png")) return;
    if (std.mem.startsWith(u8, rel, "cars/samtruck/") or std.mem.startsWith(u8, rel, "air/duskwing/")) return;
    if (ctx.platform == .android and (std.mem.eql(u8, rel, "textures/terrain/forest_race_wall_a.jpg") or
        std.mem.eql(u8, rel, "textures/terrain/forest_race_wall_n.jpg"))) return;
    if (rel.len != source.len and ctx.platform != .android) return;
    if (rel.len == source.len and ctx.platform == .android and hasPhone(ctx, source)) return;
    if (ctx.platform == .android and std.mem.startsWith(u8, rel, "guns/") and std.mem.endsWith(u8, rel, ".near.glb")) return;
    if (ctx.platform == .android and std.mem.eql(u8, rel, "characters/vmhands.normal.jpg")) return;
    if (ctx.platform == .android and std.mem.startsWith(u8, rel, "props/undergrowth/")) return;
    // Android always selects the .ph chain. Later HD levels and their AO
    // companions can outlive the explicit staging exclusions in build.zig.
    if (ctx.platform == .android and std.mem.startsWith(u8, rel, "props/") and
        std.mem.indexOf(u8, std.fs.path.basename(rel), ".hd.") != null) return;
    if (ctx.platform == .android and std.mem.indexOf(u8, std.fs.path.basename(rel), ".pc.") != null and !basaltVariant(rel)) return;

    if (ctx.platform == .desktop and std.mem.endsWith(u8, rel, ".short")) return;

    if (replacedProp(ctx, rel)) return;

    // Outfit relief is a bake input. The runtime uses the finished albedo
    // and tint mask, including for characters imported by the old pipeline.
    if (std.mem.startsWith(u8, rel, "characters/") and
        (std.mem.endsWith(u8, rel, ".relief.png") or std.mem.endsWith(u8, rel, ".normal.png"))) return;

    if (std.mem.endsWith(u8, rel, ".etc")) {
        if (ctx.platform == .desktop or orphanModelTexture(ctx, rel)) return;
    }

    if (ctx.platform == .android and (std.mem.endsWith(u8, rel, ".png") or std.mem.endsWith(u8, rel, ".jpg")) and hasEtc(ctx, rel) and !tinyPng(ctx, rel)) return;

    if (ctx.platform == .android and std.mem.startsWith(u8, rel, "ui/menu/") and std.mem.endsWith(u8, rel, ".jpg") and hasEtc(ctx, rel)) return;

    const data = try ctx.src.readFileAlloc(ctx.io, source, gpa, .unlimited);

    defer gpa.free(data);

    var arena_state: std.heap.ArenaAllocator = .init(gpa);

    defer arena_state.deinit();

    const arena = arena_state.allocator();
    const converted = convert(ctx, arena, rel, data) catch |err| blk: {
        say(ctx.io, "{s}: kept as is ({s})", .{ rel, @errorName(err) });

        break :blk null;
    };
    const bytes = converted orelse data;

    if (ctx.platform == .android) plainPicture(ctx, arena, rel, bytes);

    if (std.fs.path.dirname(rel)) |dir| try ctx.out.createDirPath(ctx.io, dir);

    try ctx.out.writeFile(ctx.io, .{ .sub_path = rel, .data = bytes });
}

const plain_limit = 16 * 1024;

const named_textures = [_][]const u8{
    "props/neon/layers.etc",
    "supply/missiles/air.c.etc",
    "supply/missiles/air.m.etc",
    "supply/missiles/air.n.etc",
    "supply/missiles/ground.c.etc",
    "supply/missiles/ground.m.etc",
    "supply/missiles/ground.n.etc",
    "supply/missiles/sea.c.etc",
    "supply/missiles/sea.m.etc",
    "supply/missiles/sea.n.etc",
    "textures/blast.etc",
};

const plain_models = [_][]const u8{
    "cars/chiron/lamps.glb",
    "cars/cslhommage/lamps.glb",
    "cars/gsxr/lamps.glb",
    "cars/gsxr750/lamps.glb",
    "cars/launcher/head.glb",
    "cars/trevita/lamps.glb",
    "cars/vayanne/lamps.glb",
    "cars/veneno/lamps.glb",
    "cars/venomf5/lamps.glb",
    "cars/xdiavel/lamps.glb",
    "cars/zonda/lamps.glb",
    "props/alpine/larch.glb",
    "props/alpine/pine.glb",
    "props/alpine/pines.glb",
    "props/alpine/spruce.glb",
    "props/forest/birch.glb",
    "props/forest/dead.glb",
    "props/forest/oak.glb",
    "props/forest/pine.glb",
    "props/forest/pines.glb",
    "props/frontier/shrub.glb",
    "props/islands/cypress.glb",
    "props/islands/olive.glb",
    "props/islands/pine.glb",
    "props/japan/cherry.ph.glb",
    "props/japan/maple.ph.glb",
    "props/japan/olive.ph.glb",
    "props/japan/potted.ph.glb",
    "props/japan/tree.ph.glb",
    "props/volcano/stack_a.pc.glb",
    "props/volcano/stack_b.pc.glb",
    "props/volcano/steps.pc.glb",
    "supply/ammo.glb",
    "supply/bandage.glb",
    "supply/heavy.glb",
    "supply/light.glb",
    "sword/longsword.glb",
    "sword/tempest.glb",
};

fn gap(ctx: *Ctx, comptime format: []const u8, args: anytype) void {
    _ = ctx.gaps.fetchAdd(1, .monotonic);
    std.debug.print("missing phone texture: " ++ format ++ "\n", args);
}

fn plainPicture(ctx: *Ctx, arena: Allocator, rel: []const u8, data: []const u8) void {
    if (std.mem.startsWith(u8, rel, "sky/") and (std.mem.endsWith(u8, rel, ".jpg") or std.mem.endsWith(u8, rel, ".png")))
        return gap(ctx, "{s} has no .etc", .{rel});

    if (!std.mem.endsWith(u8, rel, ".glb")) return;

    for (plain_models) |name| {
        if (std.mem.eql(u8, rel, name)) return;
    }

    const size = glb.largestPicture(arena, data);

    if (size >= plain_limit) gap(ctx, "{s} still carries a {d} KB picture", .{ rel, size / 1024 });
}

fn checkPhoneTextures(ctx: *Ctx) void {
    for (named_textures) |name| ctx.src.access(ctx.io, name, .{}) catch gap(ctx, "{s}", .{name});

    const gaps = ctx.gaps.load(.monotonic);

    if (gaps > 0) std.process.fatal("{d} phone textures are missing: add a recipe to tools/etcgen.json or track the .etc file", .{gaps});
}

fn phoneName(buf: []u8, source: []const u8) []const u8 {
    const gun_tag = ".vm12.phone.";
    const tag = if (std.mem.startsWith(u8, source, "guns/") and std.mem.indexOf(u8, source, gun_tag) != null) gun_tag else ".phone.";

    if (!std.mem.startsWith(u8, source, "characters/") and !std.mem.startsWith(u8, source, "guns/") and !std.mem.startsWith(u8, source, "cars/") and !std.mem.startsWith(u8, source, "air/")) return source;

    const at = std.mem.indexOf(u8, source, tag) orelse return source;

    return std.fmt.bufPrint(buf, "{s}.{s}", .{ source[0..at], source[at + tag.len ..] }) catch source;
}

const plain_props = [_][]const u8{
    "props/alpine/boulders",
    "props/alpine/cordwood",
    "props/alpine/logs",
    "props/alpine/outcrop",
    "props/alpine/pine",
    "props/alpine/slab",
    "props/alpine/spruce",
    "props/battle/palm",
    "props/construction/drums",
    "props/construction/genset",
    "props/construction/pallet",
    "props/construction/pipes",
    "props/construction/spool",
    "props/forest/boulder",
    "props/forest/dead",
    "props/forest/oak",
    "props/islands/barrel",
    "props/islands/crates",
    "props/islands/cypress",
    "props/islands/lemon",
    "props/islands/olive",
    "props/islands/pine",
    "props/frontier_bend/bend_cliff",
    "props/frontier_ph/escarpment",
    "props/frontier_ph/shelf",
};

fn lightSteps(ctx: *Ctx, stem: []const u8) bool {
    var path_buf: [512]u8 = undefined;
    const full = std.fmt.bufPrint(&path_buf, "{s}.hd.glb", .{stem}) catch return false;

    ctx.src.access(ctx.io, full, .{}) catch return false;

    const list = std.fmt.bufPrint(&path_buf, "{s}.hd.lods", .{stem}) catch return false;
    var text: [256]u8 = undefined;
    const words = ctx.src.readFile(ctx.io, list, &text) catch |err| return err == error.FileNotFound;

    return std.mem.indexOf(u8, words, "foliage") == null or std.mem.indexOf(u8, words, "lean") != null or std.mem.indexOf(u8, words, "exact") != null;
}

fn replacedProp(ctx: *Ctx, rel: []const u8) bool {
    if (!std.mem.startsWith(u8, rel, "props/")) return false;

    const at = std.mem.indexOfScalar(u8, rel, '.') orelse return false;
    const stem = rel[0..at];
    const rest = rel[at..];

    if (ctx.platform == .desktop and std.mem.startsWith(u8, rest, ".ph.") and lightSteps(ctx, stem)) return true;

    for ([_][]const u8{ ".hd.", ".ph.", ".distant." }) |tag| {
        if (std.mem.startsWith(u8, rest, tag)) return false;
    }

    if (std.mem.eql(u8, rest, ".occ")) return false;

    // Airspace reads these billboards directly, outside the prop LOD selector.
    // Missing even the first model disables the entire flight tree pass.
    if (ctx.platform == .desktop and std.mem.eql(u8, rest, ".impostor.glb") and
        (std.mem.eql(u8, stem, "props/forest/bush") or std.mem.eql(u8, stem, "props/forest/pines"))) return false;

    for (plain_props) |name| {
        if (std.mem.eql(u8, stem, name)) return false;
    }

    if (ctx.platform == .android) {
        if (std.mem.startsWith(u8, stem, "props/frontier_ph/") or std.mem.startsWith(u8, stem, "props/frontier_bend/")) return false;

        var buf: [512]u8 = undefined;
        const painted = std.fmt.bufPrint(&buf, "{s}.ph.glb", .{stem}) catch return false;
        ctx.src.access(ctx.io, painted, .{}) catch return false;

        const card = std.mem.startsWith(u8, rest, ".impostor.");
        if (card or std.mem.startsWith(u8, rest, ".lod.")) {
            for ([_][]const u8{ "props/forest/bush", "props/forest/pines", "props/islands/shrub", "props/islands/rbush" }) |name| {
                if (std.mem.eql(u8, stem, name)) return false;
            }
            const far = std.fmt.bufPrint(&buf, "{s}.ph.{s}.glb", .{ stem, if (card) "impostor" else "lod" }) catch return false;
            ctx.src.access(ctx.io, far, .{}) catch return false;
            return true;
        }

        if (std.mem.eql(u8, rest, ".glb")) {
            for ([_][]const u8{
                "props/alpine/larch",    "props/construction/gravel", "props/forest/birch",     "props/forest/pine",
                "props/forest/pines",    "props/forest/young",        "props/frontier/shrub",   "props/islands/basil",
                "props/islands/bougain", "props/islands/bush",        "props/islands/geranium", "props/islands/rbush",
                "props/islands/shrub",
            }) |name| if (std.mem.eql(u8, stem, name)) return false;
            return true;
        }
        return std.mem.eql(u8, rest, ".ao") or std.mem.eql(u8, rest, ".lods") or
            (std.mem.startsWith(u8, rest, ".m") and std.mem.endsWith(u8, rest, ".etc")) or
            (std.mem.startsWith(u8, rest, ".lod") and rest.len > 4 and std.ascii.isDigit(rest[4]));
    }

    for ([_][]const u8{ ".hd.glb", ".ph.glb" }) |tag| {
        var buf: [512]u8 = undefined;
        const path = std.fmt.bufPrint(&buf, "{s}{s}", .{ stem, tag }) catch return false;

        ctx.src.access(ctx.io, path, .{}) catch return false;
    }

    return true;
}

fn hasPhone(ctx: *Ctx, rel: []const u8) bool {
    const gun = std.mem.startsWith(u8, rel, "guns/");

    if (!gun and !std.mem.startsWith(u8, rel, "characters/") and !std.mem.startsWith(u8, rel, "cars/") and !std.mem.startsWith(u8, rel, "air/")) return false;

    const at = (if (gun) std.mem.lastIndexOfScalar(u8, rel, '.') else std.mem.indexOfScalar(u8, rel, '.')) orelse return false;
    const tags: []const []const u8 = if (gun) &.{ ".phone", ".vm12.phone" } else &.{".phone"};

    for (tags) |tag| {
        var buf: [512]u8 = undefined;
        const path = std.fmt.bufPrint(&buf, "{s}{s}{s}", .{ rel[0..at], tag, rel[at..] }) catch return false;

        ctx.src.access(ctx.io, path, .{}) catch continue;

        return true;
    }

    return false;
}

fn orphanModelTexture(ctx: *Ctx, rel: []const u8) bool {
    const vehicle = std.mem.startsWith(u8, rel, "cars/") and !std.mem.startsWith(u8, rel, "cars/env/");
    const gun = std.mem.startsWith(u8, rel, "guns/");
    const prop = std.mem.startsWith(u8, rel, "props/");
    if (!vehicle and !gun and !prop) return false;

    const name = std.fs.path.basename(rel);
    if (vehicle and rel.len == "cars/".len + name.len) return false;

    const tag_end = name.len - ".etc".len;
    const sidecar = std.mem.lastIndexOfScalar(u8, name[0..tag_end], '.') orelse return false;
    const tag = name[sidecar + 1 .. tag_end];
    // Filter only the sidecar names used by the model loaders. Standalone
    // materials and the gun sharpening textures can have dotted names too.
    if (!numberedMap(tag, 'm', "nre") and
        (!vehicle or (!numberedMap(tag, 'k', "") and !numberedMap(tag, 'n', "") and
            !std.mem.eql(u8, tag, "nrm") and !std.mem.eql(u8, tag, "mat")))) return false;

    const stem = rel[0 .. rel.len - name.len + sidecar];
    const image_stem = rel[0 .. rel.len - ".etc".len];
    if (hasSource(ctx, image_stem, ".png") or hasSource(ctx, image_stem, ".jpg")) return false;
    if (hasSource(ctx, stem, ".glb") or hasSource(ctx, stem, ".glb.zst")) return false;

    // The runtime can satisfy the matching GLB from an enclosing archive.
    var folder = std.fs.path.dirname(rel);
    while (folder) |dir| : (folder = std.fs.path.dirname(dir)) {
        if (hasSource(ctx, dir, ".tar.zst")) return false;
    }

    return true;
}

fn numberedMap(tag: []const u8, prefix: u8, suffixes: []const u8) bool {
    if (tag.len < 2 or tag[0] != prefix or !std.ascii.isDigit(tag[1])) return false;

    var end: usize = 2;
    while (end < tag.len and std.ascii.isDigit(tag[end])) : (end += 1) {}

    return end == tag.len or (end + 1 == tag.len and std.mem.indexOfScalar(u8, suffixes, tag[end]) != null);
}

fn hasSource(ctx: *Ctx, stem: []const u8, suffix: []const u8) bool {
    var buf: [std.fs.max_path_bytes]u8 = undefined;
    const path = std.fmt.bufPrint(&buf, "{s}{s}", .{ stem, suffix }) catch return true;
    ctx.src.access(ctx.io, path, .{}) catch |err| return err != error.FileNotFound;
    return true;
}

fn tinyPng(ctx: *Ctx, rel: []const u8) bool {
    if (!std.mem.startsWith(u8, rel, "cars/") or !std.mem.endsWith(u8, rel, ".png")) return false;

    const stat = ctx.src.statFile(ctx.io, rel, .{}) catch return false;

    return stat.size <= 256;
}

fn hasEtc(ctx: *Ctx, rel: []const u8) bool {
    var buf: [512]u8 = undefined;
    const etc = std.fmt.bufPrint(&buf, "{s}.etc", .{rel[0 .. rel.len - 4]}) catch return false;

    ctx.src.access(ctx.io, etc, .{}) catch return false;

    return true;
}

fn convert(ctx: *Ctx, arena: Allocator, rel: []const u8, data: []const u8) !?[]const u8 {
    const ext = std.fs.path.extension(rel);

    if (std.mem.eql(u8, ext, ".glb")) return glb.convert(.{ .io = ctx.io, .src = ctx.src, .drop_etc_images = ctx.platform == .android }, arena, rel, data);
    if (std.mem.eql(u8, ext, ".png")) return png.crunch(arena, data);
    if (std.mem.eql(u8, ext, ".hdr")) return try hdr.shrink(arena, data, 8);

    return null;
}
