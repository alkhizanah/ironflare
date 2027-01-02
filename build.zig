const std = @import("std");

fn buildInfo(b: *std.Build, release_number: u32) *std.Build.Module {
    const options = b.addOptions();
    const commit = switch (b.runFallible(&.{ "git", "describe", "--always", "--dirty" }, .{ .stderr_behavior = .ignore })) {
        .success => |out| std.mem.trim(u8, out, " \n"),
        else => "unknown",
    };

    options.addOption([]const u8, "commit", commit);
    options.addOption(u32, "release_number", release_number);
    options.addOption(bool, "fx_switches", b.option(bool, "fx-switches", "Compile the debug.df.fx shader switches into the lit shaders") orelse false);
    options.addOption(bool, "matte_cars", b.option(bool, "matte-cars", "Disable car paint reflections and the dedicated car shadow map for comparison") orelse false);
    options.addOption(bool, "threads", b.option(bool, "threads", "Run culling, soldier poses and bot movement on worker threads (false: everything on the main thread)") orelse true);

    return options.createModule();
}

pub fn build(b: *std.Build) void {
    const target = b.standardTargetOptions(.{});
    const optimize: std.builtin.OptimizeMode = if (b.option(bool, "release", "Optimised build (false: slow debug build)") orelse true) .ReleaseFast else .debug;

    const linux = target.result.os.tag == .linux and target.result.cpu.arch == .x86_64;
    const release_number = b.option(u32, "release-number", "Stable release build number") orelse 0;
    const quick = b.option(bool, "quick", "Fast local Linux build: parallel optimiser, and only changed asset folders are installed (false: the release pipeline)") orelse
        (release_number == 0 and linux and target.query.isNative());

    const relight = b.addSystemCommand(&.{ "python3", "tools/lighting.py", "--zig", b.graph.zig_exe });

    relight.setCwd(b.path("."));
    relight.has_side_effects = true;
    b.step("lighting", "Bake the lighting of every map that changed (slow, it runs the game)").dependOn(&relight.step);

    if (b.option(enum { desktop, android }, "audit-assets", "Prepare loose assets for tools/assetcheck.sh")) |platform| {
        const python = assetPython(b);
        const report = b.addSystemCommand(&.{ python, "-c", "import os, sys; print('audit-assets=' + os.path.abspath(sys.argv[1]))" });
        report.addDirectoryArg(packAssets(b, if (platform == .desktop and linux and packCompact(b)) "linux" else @tagName(platform), "loose", python, true));
        report.has_side_effects = true;
        b.getInstallStep().dependOn(&report.step);
        return;
    }

    addServer(b, if (optimize == .debug) .debug else .safe, release_number != 0);

    if (b.option(bool, "android", "Build a signed arm64 Android APK into zig-out/ironflare.apk") orelse false) {
        buildAndroid(b, optimize, release_number);

        return;
    }

    const shared = b.createModule(.{
        .root_source_file = b.path("src/shared/root.zig"),
        .target = target,
        .optimize = optimize,
    });

    const headless = b.option(bool, "headless", "Build the Linux offscreen capture client with system GLFW and EGL") orelse false;
    if (headless and target.result.os.tag != .linux) @panic("The headless capture client requires Linux");
    const image_formats = "-DSUPPORT_FILEFORMAT_HDR=1 -DSUPPORT_FILEFORMAT_JPG=1 -DSUPPORT_FILEFORMAT_PNM=1";
    const offscreen_flags = " -DglfwInit=ifOffscreenInit -DglfwDefaultWindowHints=ifOffscreenHints" ++
        " -DglfwGetMonitorWorkarea=ifOffscreenWorkarea -DglfwSetWindowSizeLimits=ifOffscreenLimits";
    const raylib_dep = b.dependency("raylib", .{
        .target = target,
        .optimize = optimize,
        .config = @as([]const u8, if (headless) image_formats ++ offscreen_flags else image_formats),
    });

    const client = b.createModule(.{
        .root_source_file = b.path("src/client/main.zig"),
        .target = target,
        .optimize = optimize,
        .strip = optimize != .debug,
        .link_libc = true,
        .imports = &.{
            .{ .name = "shared", .module = shared },
            .{ .name = "raylib", .module = raylib_dep.module("raylib") },
            .{ .name = "rlgl", .module = raylib_dep.module("rlgl") },
            .{ .name = "raymath", .module = raylib_dep.module("raymath") },
            .{ .name = "build_info", .module = buildInfo(b, release_number) },
        },
    });

    addZstd(b, client);

    if (linux) {
        const lib = raylib_dep.artifact("raylib").root_module;
        const sources = b.addWriteFiles();
        const textures = sources.addCopyFile(raylib_dep.path("src/rtextures.c"), "rtextures.c");
        _ = sources.addCopyFile(b.path("src/client/compact_image.h"), "external/stb_image.h");
        lib.addIncludePath(raylib_dep.path("src"));
        replace: for (lib.link_objects.items) |obj| {
            if (obj != .c_source_files) continue;
            const src = obj.c_source_files;
            for (src.files, 0..) |file, i| {
                if (!std.mem.eql(u8, file, "src/rtextures.c")) continue;
                src.files = std.mem.concat(b.allocator, []const u8, &.{ src.files[0..i], src.files[i + 1 ..] }) catch @panic("OOM");
                lib.addCSourceFile(.{ .file = textures, .flags = src.flags });
                break :replace;
            }
        } else @panic("Expected raylib's texture loader");
    }

    if (headless) {
        // Raylib's rglfw.c supplies a stub for the null platform. Use GLFW
        // with its actual EGL pbuffer backend for this executable only.
        const lib = raylib_dep.artifact("raylib").root_module;
        var removed = false;
        for (lib.link_objects.items) |obj| {
            if (obj != .c_source_files) continue;
            const src = obj.c_source_files;
            for (src.files, 0..) |file, i| {
                if (!std.mem.eql(u8, file, "src/rglfw.c")) continue;
                src.files = std.mem.concat(b.allocator, []const u8, &.{ src.files[0..i], src.files[i + 1 ..] }) catch @panic("OOM");
                removed = true;
                break;
            }
        }
        if (!removed) @panic("Expected raylib's bundled GLFW source");
        client.addCSourceFile(.{ .file = b.path("src/client/offscreen.c") });
        client.linkSystemLibrary("glfw", .{ .use_pkg_config = .no });
    }

    if (headless) {
        // Scenery inspection and light/visibility generation without a playable client.
        const art = b.createModule(.{
            .root_source_file = b.path("src/client/mapart.zig"),
            .target = target,
            .optimize = optimize,
            .link_libc = true,
        });
        for ([_][]const u8{ "shared", "raylib", "rlgl", "raymath", "build_info" }) |name| art.addImport(name, client.import_table.get(name).?);
        addZstd(b, art);
        art.addCSourceFile(.{ .file = b.path("src/client/offscreen.c") });
        art.linkSystemLibrary("glfw", .{ .use_pkg_config = .no });
        const tool = b.addExecutable(.{ .name = "mapart", .root_module = art });
        b.step("map-art", "Build the offscreen map inspection and baking tool").dependOn(&b.addInstallArtifact(tool, .{ .dest_dir = .{ .override = .{ .custom = "map-art/bin" } } }).step);
    }

    const exe = b.addExecutable(.{
        .name = if (headless) "ironflare-headless" else "ironflare",
        .root_module = client,
    });

    switch (target.result.os.tag) {
        .windows => client.addWin32ResourceFile(.{ .file = b.path("src/client/assets/icon/ironflare.rc") }),
        .linux => {
            b.installFile("src/client/assets/icon/ironflare.desktop", "share/applications/ironflare.desktop");
            b.installFile("src/client/assets/icon/icon-256.png", "share/icons/hicolor/256x256/apps/ironflare.png");
            b.installFile("src/client/assets/icon/icon-512.png", "share/icons/hicolor/512x512/apps/ironflare.png");
        },
        .macos => {
            if (b.option([]const u8, "macos-sdk", "Path to the macOS SDK")) |sdk| {
                client.addSystemFrameworkPath(.{ .cwd_relative = b.pathJoin(&.{ sdk, "System/Library/Frameworks" }) });
                client.addLibraryPath(.{ .cwd_relative = b.pathJoin(&.{ sdk, "usr/lib" }) });
            }
            for ([_][]const u8{ "Cocoa", "IOKit", "CoreVideo", "CoreAudio", "AudioToolbox", "OpenGL" }) |name| client.linkFramework(name, .{});
        },
        else => {},
    }

    const fast: ?std.Build.LazyPath = if (quick and optimize == .fast and canSplit(b)) quickClient(b, client, raylib_dep, headless) else null;
    const game = if (fast) |path| &b.addInstallBinFile(path, exe.name).step else &b.addInstallArtifact(exe, .{}).step;

    b.getInstallStep().dependOn(game);

    // A clean checkout needs a runnable native client before it has any lighting.
    // Keep this install separate from the target, including Android and cross builds.
    const host = b.step("bake-host", "Install the native lighting baker without generated lighting");
    host.dependOn(if (fast) |path| &b.addInstallFile(path, b.fmt("bake-host/bin/{s}", .{exe.name})).step else &b.addInstallArtifact(exe, .{
        .dest_dir = .{ .override = .{ .custom = "bake-host/bin" } },
    }).step);
    installAssets(b, host, packAssets(b, "desktop", "loose", null, true), "bake-host/share/ironflare");

    const with_assets = b.option(bool, "assets", "Pack and install game assets (false: only the executable, run it with the assets already in share/ironflare)") orelse true;
    const mode = packMode(b, linux or release_number != 0);
    const python = assetPython(b);
    const compact = packCompact(b);

    if (with_assets and quick) quickAssets(b) else if (with_assets) installAssets(b, b.getInstallStep(), packAssets(b, if (linux and !std.mem.eql(u8, mode, "loose") and compact) "linux" else "desktop", mode, python, release_number != 0), "share/ironflare");

    const match_mod = b.createModule(.{
        .root_source_file = b.path("src/client/botsim.zig"),
        .target = target,
        .optimize = optimize,
        .link_libc = true,
    });

    for ([_][]const u8{ "shared", "raylib", "rlgl", "raymath", "build_info" }) |name| match_mod.addImport(name, client.import_table.get(name).?);

    addZstd(b, match_mod);

    b.step("matchsim", "Play offline bot matches with no window and check how the bots move (DF_MATCHSIM=<matches> for full matches with coordinates)").dependOn(&b.addRunArtifact(b.addTest(.{ .root_module = match_mod, .filters = &.{ "offline bot matches", "survival", "tennis", "points", "courtstyle.", "courtaudio.", "silk.", "downwash.", "stringfx." } })).step);

    const battle_mod = b.createModule(.{
        .root_source_file = b.path("src/client/battlesim.zig"),
        .target = target,
        .optimize = optimize,
        .link_libc = true,
    });

    for ([_][]const u8{ "shared", "raylib", "rlgl", "raymath", "build_info" }) |name| battle_mod.addImport(name, client.import_table.get(name).?);

    addZstd(b, battle_mod);

    const battle_sim = b.addRunArtifact(b.addTest(.{ .root_module = battle_mod, .filters = &.{ "battle matches", "slanted island wall", "a fresh start", "vehicle optics", "sword controls", "sword wind-up", "sweep:", "sword contact:", "finale:", "Staggered rails:", "kit retarget" } }));

    battle_sim.has_side_effects = true;
    b.step("battlesim", "Play whole Battle matches with no window (DF_BATTLESIM=<matches per map>)").dependOn(&battle_sim.step);

    const run = std.Build.Step.Run.create(b, "run the game");

    run.addFileArg(b.graph.path(.install_prefix, b.fmt("bin/{s}", .{exe.name})));
    run.has_side_effects = true;

    run.step.dependOn(b.getInstallStep());
    b.step("run", "Run the game").dependOn(&run.step);
}

fn canSplit(b: *std.Build) bool {
    for ([_][]const u8{ "llvm-split", "clang", "ld.lld" }) |name| {
        if (b.findProgram(.{ .names = &.{name} }) == null) return false;
    }

    const said = switch (b.runFallible(&.{ "opt", "--version" }, .{ .stderr_behavior = .ignore })) {
        .success => |out| out,
        else => return false,
    };
    const tag = "LLVM version ";
    const at = (std.mem.indexOf(u8, said, tag) orelse return false) + tag.len;
    const dot = std.mem.indexOfScalarPos(u8, said, at, '.') orelse return false;

    return (std.fmt.parseInt(u32, said[at..dot], 10) catch return false) >= 22;
}

fn quickClient(b: *std.Build, client: *std.Build.Module, raylib_dep: *std.Build.Dependency, headless: bool) std.Build.LazyPath {
    const native = b.createModule(.{
        .target = client.resolved_target,
        .optimize = client.optimize,
        .link_libc = true,
    });

    addZstd(b, native);

    if (headless) native.addCSourceFile(.{ .file = b.path("src/client/offscreen.c") });

    const build_it = b.addSystemCommand(&.{"python3"});

    build_it.setCwd(b.path("."));
    build_it.addFileArg(b.path("tools/quickbuild.py"));
    build_it.addArg("--output");

    const game = build_it.addOutputFileArg("game");

    build_it.addArg("--depfile");
    _ = build_it.addDepFileOutputArg("game.d");
    build_it.addArgs(&.{ "--sources", "src/client", "--sources", "src/shared" });

    for ([_]*std.Build.Step.Compile{ b.addLibrary(.{ .name = "native", .root_module = native }), raylib_dep.artifact("raylib") }) |lib| {
        build_it.addPrefixedFileArg("--link=", lib.getEmittedBin());
    }

    for ([_][]const u8{ "GL", "X11", "Xrandr", "Xinerama", "Xi", "Xcursor" }) |name| build_it.addArg(b.fmt("--link=-l{s}", .{name}));

    if (headless) build_it.addArg("--link=-lglfw");

    build_it.addArgs(&.{ "--", b.graph.zig_exe, "build-exe", "-fstrip", "-Ofast" });

    const names = [_][]const u8{ "shared", "raylib", "rlgl", "raymath", "build_info" };

    for (names) |name| build_it.addArgs(&.{ "--dep", name });

    build_it.addPrefixedFileArg("-Mroot=", client.root_source_file.?);

    for (names) |name| {
        if (!std.mem.eql(u8, name, "build_info")) build_it.addArg("-Ofast");

        build_it.addPrefixedFileArg(b.fmt("-M{s}=", .{name}), client.import_table.get(name).?.root_source_file.?);
    }

    build_it.addArgs(&.{ "-lc", "--name", "ironflare" });

    return game;
}

fn quickAssets(b: *std.Build) void {
    const sync = b.addSystemCommand(&.{"python3"});

    sync.addFileArg(b.path("tools/quickassets.py"));
    sync.addArg("--tool");
    sync.addArtifactArg(assetTool(b).producer.?);
    sync.addArg("--output");
    sync.addDirectoryArg(b.graph.path(.install_prefix, "share/ironflare"));
    sync.has_side_effects = true;

    for (game_assets ++ [_][]const u8{ "flora", "peaks" }) |name| sync.addArgs(&.{ "--folder", name });
    for ([_][]const u8{ "rock_sandstone_a.jpg", "rock_sandstone_n.jpg", ".etc" }) |name| sync.addArgs(&.{ "--skip", name });

    b.getInstallStep().dependOn(&sync.step);
}

fn serverExe(b: *std.Build, target: std.Build.ResolvedTarget, optimize: std.builtin.OptimizeMode) *std.Build.Step.Compile {
    const shared = b.createModule(.{
        .root_source_file = b.path("src/shared/root.zig"),
        .target = target,
        .optimize = optimize,
    });

    const exe = b.addExecutable(.{
        .name = "battle-server",
        .root_module = b.createModule(.{
            .root_source_file = b.path("src/server/main.zig"),
            .target = target,
            .optimize = optimize,
            .strip = optimize != .debug,
            .link_libc = true,
            .imports = &.{.{ .name = "shared", .module = shared }},
        }),
        .linkage = .static,
    });

    addSqlite(b, exe.root_module);

    return exe;
}

fn addSqlite(b: *std.Build, m: *std.Build.Module) void {
    m.addIncludePath(b.path("third_party/sqlite"));
    m.addCSourceFile(.{
        .file = b.path("third_party/sqlite/sqlite3.c"),
        .flags = &.{ "-O2", "-fno-sanitize=undefined", "-DSQLITE_THREADSAFE=0", "-DSQLITE_OMIT_LOAD_EXTENSION", "-DSQLITE_DQS=0", "-DSQLITE_DEFAULT_MEMSTATUS=0", "-DSQLITE_OMIT_DEPRECATED", "-DSQLITE_OMIT_SHARED_CACHE", "-DSQLITE_DEFAULT_WAL_SYNCHRONOUS=1", "-DSQLITE_USE_URI=0" },
    });
}

fn addZstd(b: *std.Build, m: *std.Build.Module) void {
    m.addIncludePath(b.path("third_party/zstd"));
    m.addCSourceFiles(.{
        .root = b.path("third_party/zstd"),
        .files = &.{ "common/debug.c", "common/entropy_common.c", "common/error_private.c", "common/fse_decompress.c", "common/xxhash.c", "common/zstd_common.c", "decompress/huf_decompress.c", "decompress/zstd_ddict.c", "decompress/zstd_decompress.c", "decompress/zstd_decompress_block.c" },
        .flags = &.{ "-O3", "-fno-sanitize=undefined", "-DZSTD_DISABLE_ASM", "-DZSTD_LEGACY_SUPPORT=0", "-DZSTD_TRACE=0", "-DXXH_NAMESPACE=ZSTD_" },
    });
}

fn addServer(b: *std.Build, optimize: std.builtin.OptimizeMode, shipping: bool) void {
    const arm = serverExe(b, b.resolveTargetQuery(.{ .cpu_arch = .aarch64, .os_tag = .linux, .abi = .musl }), optimize);
    const local = serverExe(b, b.resolveTargetQuery(.{ .abi = .musl }), optimize);

    b.step("server", "Build the static aarch64 battle-server into zig-out/server/").dependOn(&b.addInstallArtifact(arm, .{ .dest_dir = .{ .override = .{ .custom = "server" } } }).step);
    b.step("server-local", "Build battle-server for this machine into zig-out/bin/").dependOn(&b.addInstallArtifact(local, .{}).step);

    const shared_tests = b.addTest(.{ .root_module = b.createModule(.{
        .root_source_file = b.path("src/shared/net.zig"),
        .target = b.graph.host,
        .optimize = .debug,
        .link_libc = true,
    }) });

    const login_tests = b.addTest(.{ .root_module = b.createModule(.{
        .root_source_file = b.path("src/shared/login.zig"),
        .target = b.graph.host,
        .optimize = .debug,
        .link_libc = true,
    }) });

    const profile_tests = b.addTest(.{ .root_module = b.createModule(.{
        .root_source_file = b.path("src/shared/profile.zig"),
        .target = b.graph.host,
        .optimize = .debug,
        .link_libc = true,
    }) });

    const race_tests = b.addTest(.{ .root_module = b.createModule(.{
        .root_source_file = b.path("src/shared/race.zig"),
        .target = b.graph.host,
        .optimize = .debug,
        .link_libc = true,
    }) });

    const brawl_tests = b.addTest(.{ .root_module = b.createModule(.{
        .root_source_file = b.path("src/shared/brawl.zig"),
        .target = b.graph.host,
        .optimize = .debug,
        .link_libc = true,
    }) });

    const botmind_tests = b.addTest(.{ .root_module = b.createModule(.{
        .root_source_file = b.path("src/shared/botmind.zig"),
        .target = b.graph.host,
        .optimize = .debug,
        .link_libc = true,
    }) });

    const parry_tests = b.addTest(.{ .root_module = b.createModule(.{
        .root_source_file = b.path("src/shared/parry.zig"),
        .target = b.graph.host,
        .optimize = .debug,
    }) });

    const flight_tests = b.addTest(.{ .root_module = b.createModule(.{
        .root_source_file = b.path("src/shared/flight.zig"),
        .target = b.graph.host,
        .optimize = .debug,
        .link_libc = true,
    }) });

    const boreal_tests = b.addTest(.{ .root_module = b.createModule(.{
        .root_source_file = b.path("src/client/boreal.zig"),
        .target = b.graph.host,
        .optimize = .debug,
        .link_libc = true,
    }) });

    b.step("test-sky", "Run the aurora sky tests").dependOn(&b.addRunArtifact(boreal_tests).step);

    const raceroom_tests = b.addTest(.{ .root_module = b.createModule(.{
        .root_source_file = b.path("src/shared/raceroom.zig"),
        .target = b.graph.host,
        .optimize = .debug,
        .link_libc = true,
    }), .filters = &.{ "rules round trip", "ranked rules", "rules keep every", "race state snapshot", "full race snapshot", "input round trips", "moves past the top speed", "moves held up", "the least ranked time", "local player always", "smoothing hides", "extrapolation follows", "a room opens only" } });

    const jetroom_tests = b.addTest(.{ .root_module = b.createModule(.{
        .root_source_file = b.path("src/shared/jetroom.zig"),
        .target = b.graph.host,
        .optimize = .debug,
    }), .filters = &.{"online jets"} });

    const shared_mod = b.createModule(.{
        .root_source_file = b.path("src/shared/root.zig"),
        .target = b.graph.host,
        .optimize = .debug,
    });

    const server_mod = b.createModule(.{
        .root_source_file = b.path("src/server/tests.zig"),
        .target = b.graph.host,
        .optimize = .debug,
        .link_libc = true,
        .imports = &.{.{ .name = "shared", .module = shared_mod }},
    });

    addSqlite(b, server_mod);

    const server_tests = b.addTest(.{ .root_module = server_mod });
    const room_mod = b.createModule(.{
        .root_source_file = b.path("src/server/raceroom.zig"),
        .target = b.graph.host,
        .optimize = .debug,
        .link_libc = true,
        .imports = &.{.{ .name = "shared", .module = shared_mod }},
    });

    addSqlite(b, room_mod);

    const room_tests = b.addTest(.{ .root_module = room_mod, .filters = &.{ "race room", "racer", "host can start", "laps count only", "room's class", "bots push off", "keepalive", "repeated create" } });

    const test_room = b.step("test-room", "Run the race room tests (shared and server)");

    test_room.dependOn(&b.addRunArtifact(room_tests).step);
    test_room.dependOn(&b.addRunArtifact(raceroom_tests).step);
    const sim_shared = b.createModule(.{
        .root_source_file = b.path("src/shared/root.zig"),
        .target = b.graph.host,
        .optimize = .ReleaseFast,
    });
    const sim_mod = b.createModule(.{
        .root_source_file = b.path("src/server/tests.zig"),
        .target = b.graph.host,
        .optimize = .ReleaseFast,
        .link_libc = true,
        .imports = &.{.{ .name = "shared", .module = sim_shared }},
    });

    addSqlite(b, sim_mod);

    const sim_tests = b.addTest(.{ .root_module = sim_mod, .filters = &.{"bot sim"} });

    b.step("botsim", "Run the headless bot match simulation (set DF_BOTSIM to seconds per map)").dependOn(&b.addRunArtifact(sim_tests).step);

    const vis_tests = b.addTest(.{ .root_module = b.createModule(.{
        .root_source_file = b.path("src/client/vishash.zig"),
        .target = b.graph.host,
        .optimize = .ReleaseSafe,
        .link_libc = true,
        .imports = &.{.{ .name = "shared", .module = sim_shared }},
    }) });

    const vis_run = b.addRunArtifact(vis_tests);

    b.step("test-visibility", "Check that every map's visibility files match the map").dependOn(&vis_run.step);

    if (shipping and b.graph.host.result.cpu.arch == .x86_64) b.getInstallStep().dependOn(&vis_run.step);

    const survival_shared = b.createModule(.{
        .root_source_file = b.path("src/shared/robots.zig"),
        .target = b.graph.host,
        .optimize = .ReleaseFast,
        .link_libc = true,
    });
    const test_survival = b.step("test-survival", "Run the Survival and robot tests (shared and server)");

    test_survival.dependOn(&b.addRunArtifact(b.addTest(.{ .root_module = survival_shared, .filters = &.{"robot"} })).step);
    test_survival.dependOn(&b.addRunArtifact(b.addTest(.{ .root_module = sim_mod, .filters = &.{ "survival room", "robots spawn" } })).step);
    const test_net = b.step("test-net", "Run netcode tests");

    test_net.dependOn(&b.addRunArtifact(shared_tests).step);
    test_net.dependOn(&b.addRunArtifact(login_tests).step);
    test_net.dependOn(&b.addRunArtifact(profile_tests).step);
    test_net.dependOn(&b.addRunArtifact(race_tests).step);
    test_net.dependOn(&b.addRunArtifact(brawl_tests).step);
    test_net.dependOn(&b.addRunArtifact(botmind_tests).step);
    test_net.dependOn(&b.addRunArtifact(parry_tests).step);
    test_net.dependOn(&b.addRunArtifact(flight_tests).step);
    test_net.dependOn(&b.addRunArtifact(raceroom_tests).step);
    test_net.dependOn(&b.addRunArtifact(jetroom_tests).step);
    test_net.dependOn(&b.addRunArtifact(server_tests).step);

    const test_input = b.step("test-input", "Run input and haptics tests");

    for ([_][]const u8{ "src/client/haptics.zig", "src/client/padshape.zig", "src/client/bindset.zig", "src/client/motors.zig", "src/client/gyro.zig", "src/client/sniper.zig", "src/client/aimhold.zig", "src/client/mouselook.zig", "src/client/keyrepeat.zig", "src/client/slotzones.zig", "src/client/kick.zig", "src/client/freeze.zig", "src/client/leanlatch.zig", "src/client/enginemodel.zig", "src/client/thirdcam.zig", "src/client/feel.zig", "src/client/hitfeedback.zig", "src/client/aimreplay.zig", "src/client/energy.zig", "src/client/reload.zig" }) |path| {
        const tests = b.addTest(.{ .root_module = b.createModule(.{
            .root_source_file = b.path(path),
            .target = b.graph.host,
            .optimize = .debug,
            .imports = &.{.{ .name = "shared", .module = shared_mod }},
        }) });

        test_input.dependOn(&b.addRunArtifact(tests).step);
    }
}

const hangar_assets = blk: {
    const folders = @import("src/shared/hangar.zig").folders;
    var out: [folders.len][]const u8 = undefined;

    for (&out, folders) |*slot, folder| slot.* = "air/" ++ folder;

    break :blk out;
};
const game_assets = [_][]const u8{ "guns", "sky", "props", "characters", "sounds", "ui", "textures", "pvs", "tracks", "cars", "supply", "sword" } ++ hangar_assets;

fn packCompact(b: *std.Build) bool {
    return b.option(bool, "compact", "Use full-resolution AVIF in Linux x86-64 packages") orelse true;
}

fn packMode(b: *std.Build, release: bool) []const u8 {
    const pack = b.option(bool, "pack", "Pack props kits into .tar.zst archives and other large files into .zst (needs zstd on PATH)") orelse true;
    const small = b.option(bool, "small", "Compress assets as far as possible, which takes minutes (default for Linux x86-64, Android and numbered releases)") orelse release;

    if (!pack) return "loose";

    return if (small) "small" else "pack";
}

fn assetTool(b: *std.Build) *std.Build.Step.Run {
    const tool = b.addExecutable(.{
        .name = "assetpack",
        .root_module = b.createModule(.{
            .root_source_file = b.path("tools/assetpack/main.zig"),
            .target = b.graph.host,
            .optimize = .ReleaseFast,
        }),
    });

    return b.addRunArtifact(tool);
}

fn assetPython(b: *std.Build) []const u8 {
    return b.option([]const u8, "python", "Python 3 for map lighting and Android textures") orelse "python3";
}

fn installAssets(b: *std.Build, step: *std.Build.Step, source: std.Build.LazyPath, subdir: []const u8) void {
    const clean = assetTool(b);
    clean.addArg("clean");
    clean.addDirectoryArg(b.graph.path(.install_prefix, subdir));
    clean.has_side_effects = true;
    // Preserve the previous installation if generating or packing assets fails.
    source.addStepDependencies(&clean.step);

    const install = b.addInstallDirectory(.{
        .source_dir = source,
        .install_dir = .prefix,
        .install_subdir = subdir,
    });
    install.step.dependOn(&clean.step);
    step.dependOn(&install.step);
}

fn packAssets(b: *std.Build, platform: []const u8, mode: []const u8, python: ?[]const u8, strict: bool) std.Build.LazyPath {
    const staged = b.addWriteFiles();

    for (game_assets) |name| {
        // The sandstone scans are inputs to the offline Frontier terrain generators.
        _ = staged.addCopyDirectory(b.path(b.fmt("src/client/assets/{s}", .{name})), name, .{
            .exclude_extensions = if (std.mem.eql(u8, name, "textures"))
                &.{ "rock_sandstone_a.jpg", "rock_sandstone_n.jpg", if (std.mem.eql(u8, platform, "android")) "blast.bc7" else "blast.etc" }
            else if (std.mem.eql(u8, name, "supply"))
                (if (std.mem.eql(u8, platform, "android")) &.{ ".pc.glb", ".pc.jpg" } else &.{".etc"})
            else if (std.mem.eql(u8, platform, "android") and std.mem.eql(u8, name, "cars"))
                &.{".pc.glb"}
            else if (std.mem.eql(u8, platform, "android") and std.mem.eql(u8, name, "props"))
                &.{ ".hd.glb", ".hd.lod.glb", ".hd.lod1.glb", ".hd.lod2.glb", ".hd.lod3.glb", ".hd.lod4.glb", ".hd.lod5.glb", ".hd.lod6.glb", ".hd.impostor.glb", ".hd.lods", "neon/layers.hd.jpg", "neon/store.hd.jpg", "neon/layers.relief.hd.jpg", "neon/layers.glow.png", "neon/fine.bin" }
            else if (std.mem.eql(u8, name, "props"))
                &.{"neon/layers.etc"}
            else
                &.{},
        });
    }

    if (!std.mem.eql(u8, platform, "android")) {
        _ = staged.addCopyDirectory(b.path("src/client/assets/flora"), "flora", .{});
        _ = staged.addCopyDirectory(b.path("src/client/assets/peaks"), "peaks", .{});
    }

    _ = staged.addCopyDirectory(b.path("src/client/assets/air/duskwing"), "air/duskwing", .{ .exclude_extensions = &.{ "gear.glb", "gear.m1.etc" } });

    _ = staged.addCopyFile(b.path("src/client/assets/air/CREDITS.txt"), "air/CREDITS.txt");

    if (python) |interpreter| {
        const bake = b.addSystemCommand(&.{interpreter});
        bake.addFileArg(b.path("tools/lighting.py"));
        if (!strict) bake.addArg("--keep");

        bake.addArgs(&.{ "--zig", b.graph.zig_exe, "--output" });
        bake.has_side_effects = true;
        _ = staged.addCopyDirectory(bake.addOutputDirectoryArg("lighting"), ".", .{});
    }

    const run = assetTool(b);
    var source = staged.getDirectory();

    if (std.mem.eql(u8, platform, "android")) {
        const generate = b.addSystemCommand(&.{python.?});

        generate.addFileArg(b.path("tools/etcgen.py"));
        generate.addFileInput(b.path("tools/etcgen.json"));
        generate.addFileInput(b.path("tools/blender/suburb/ground.py"));

        for ([_][]const u8{
            "props/neon/layers.hd.jpg",        "props/neon/layers.glow.png",
            "supply/missiles/air.c.pc.jpg",    "supply/missiles/air.m.pc.jpg",
            "supply/missiles/air.n.pc.jpg",    "supply/missiles/ground.c.pc.jpg",
            "supply/missiles/ground.m.pc.jpg", "supply/missiles/ground.n.pc.jpg",
            "supply/missiles/sea.c.pc.jpg",    "supply/missiles/sea.m.pc.jpg",
            "supply/missiles/sea.n.pc.jpg",
        }) |source_file| generate.addFileInput(b.path(b.fmt("src/client/assets/{s}", .{source_file})));

        generate.addDirectoryArg(staged.getDirectory());

        const generated = generate.addOutputDirectoryArg("etc");
        const merged = b.addWriteFiles();

        _ = merged.addCopyDirectory(staged.getDirectory(), ".", .{});
        _ = merged.addCopyDirectory(generated, ".", .{});
        source = merged.getDirectory();
    }

    if (!std.mem.eql(u8, platform, "android") and python != null) {
        const lighten = b.addSystemCommand(&.{python.?});

        lighten.addFileArg(b.path("tools/leanmodels.py"));
        lighten.addDirectoryArg(staged.getDirectory());

        const lean = lighten.addOutputDirectoryArg("lean");
        const merged = b.addWriteFiles();

        _ = merged.addCopyDirectory(staged.getDirectory(), ".", .{});
        _ = merged.addCopyDirectory(lean, ".", .{});
        source = merged.getDirectory();
    }

    const compact = std.mem.eql(u8, platform, "linux");
    run.addArg(if (compact) "desktop" else platform);
    run.addDirectoryArg(source);

    const out = run.addOutputDirectoryArg("assets");

    run.addArg(mode);
    if (compact or std.mem.eql(u8, platform, "android")) {
        run.addArg(python.?);
        run.addFileArg(b.path("tools/compact.py"));
        run.addFileInput(b.path("tools/assetdeps.py"));
        run.addFileInput(b.path("tools/etcgen-requirements.txt"));
    }

    return out;
}

const manifest_xml =
    \\<?xml version="1.0" encoding="utf-8"?>
    \\<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="com.dronefire.game" android:versionCode="@VERSION_CODE@" android:versionName="0.1">
    \\    <uses-sdk android:minSdkVersion="24" android:targetSdkVersion="35"/>
    \\    <uses-permission android:name="android.permission.INTERNET"/>
    \\    <uses-permission android:name="android.permission.VIBRATE"/>
    \\    <uses-permission android:name="android.permission.REQUEST_INSTALL_PACKAGES"/>
    \\    <uses-feature android:glEsVersion="0x00030000" android:required="true"/>
    \\    <uses-feature android:name="android.hardware.touchscreen" android:required="false"/>
    \\    <uses-feature android:name="android.hardware.gamepad" android:required="false"/>
    \\    <application android:label="Ironflare" android:allowBackup="false" android:fullBackupContent="false" android:icon="@mipmap/ic_launcher" android:extractNativeLibs="true" android:isGame="true" android:appCategory="game">
    \\        <profileable android:shell="true" />
    \\        <provider android:name=".UpdateProvider" android:authorities="com.dronefire.game.update" android:exported="false">
    \\            <grant-uri-permission android:path="/ironflare-update.apk"/>
    \\        </provider>
    \\        <activity android:name="android.app.NativeActivity" android:exported="true" android:launchMode="singleTask" android:screenOrientation="sensorLandscape" android:resizeableActivity="false" android:theme="@android:style/Theme.NoTitleBar.Fullscreen" android:configChanges="orientation|keyboardHidden|keyboard|screenSize|screenLayout|smallestScreenSize|navigation|uiMode|density">
    \\            <meta-data android:name="android.app.lib_name" android:value="main"/>
    \\            <intent-filter>
    \\                <action android:name="android.intent.action.MAIN"/>
    \\                <category android:name="android.intent.category.LAUNCHER"/>
    \\            </intent-filter>
    \\        </activity>
    \\    </application>
    \\</manifest>
    \\
;

fn buildAndroid(b: *std.Build, optimize: std.builtin.OptimizeMode, release_number: u32) void {
    const home = b.graph.environ_map.get("HOME") orelse "";
    const sdk = b.option([]const u8, "android_sdk", "Folder with ndk/, build-tools/ and platform/") orelse b.fmt("{s}/.local/opt/android", .{home});
    const ndk = b.fmt("{s}/ndk", .{sdk});
    const sysroot = b.fmt("{s}/toolchains/llvm/prebuilt/linux-x86_64/sysroot", .{ndk});
    const libs = b.fmt("{s}/usr/lib/aarch64-linux-android/24", .{sysroot});
    const glue = b.fmt("{s}/sources/android/native_app_glue", .{ndk});
    const target = b.resolveTargetQuery(.{ .cpu_arch = .aarch64, .os_tag = .linux, .abi = .android, .android_api_level = 24 });

    const shared = b.createModule(.{
        .root_source_file = b.path("src/shared/root.zig"),
        .target = target,
        .optimize = optimize,
    });

    const raylib_dep = b.dependency("raylib", .{
        .target = target,
        .optimize = optimize,
        .platform = .android,
        .android_ndk = ndk,
        .android_api_version = @as([]const u8, "24"),
        .config = @as([]const u8, "-DSUPPORT_FILEFORMAT_HDR=1 -DSUPPORT_FILEFORMAT_JPG=1 -DSUPPORT_FILEFORMAT_PNM=1 -DGRAPHICS_API_OPENGL_ES3"),
    });

    const headers = [_][]const u8{ "raylib", "rlgl", "raymath" };
    var bindings: [headers.len]*std.Build.Module = undefined;

    for (headers, 0..) |name, i| {
        const translate = b.addTranslateC(.{
            .root_source_file = raylib_dep.path(b.fmt("src/{s}.h", .{name})),
            .target = target,
            .optimize = optimize,
            .link_libc = false,
        });

        translate.addSystemIncludePath(.{ .cwd_relative = b.fmt("{s}/usr/include", .{sysroot}) });
        translate.addSystemIncludePath(.{ .cwd_relative = b.fmt("{s}/usr/include/aarch64-linux-android", .{sysroot}) });
        bindings[i] = translate.createModule();
        bindings[i].linkLibrary(raylib_dep.artifact("raylib"));
    }

    const client = b.createModule(.{
        .root_source_file = b.path("src/client/android_main.zig"),
        .target = target,
        .optimize = optimize,
        .link_libc = true,
        .strip = b.option(bool, "keep-symbols", "Keep symbols in the Android library") == null,
        .imports = &.{
            .{ .name = "shared", .module = shared },
            .{ .name = "raylib", .module = bindings[0] },
            .{ .name = "rlgl", .module = bindings[1] },
            .{ .name = "raymath", .module = bindings[2] },
            .{ .name = "build_info", .module = buildInfo(b, release_number) },
        },
    });

    client.addSystemIncludePath(.{ .cwd_relative = b.fmt("{s}/usr/include", .{sysroot}) });
    client.addSystemIncludePath(.{ .cwd_relative = b.fmt("{s}/usr/include/aarch64-linux-android", .{sysroot}) });
    client.addSystemIncludePath(.{ .cwd_relative = glue });
    addZstd(b, client);
    client.addCSourceFile(.{ .file = .{ .cwd_relative = b.fmt("{s}/android_native_app_glue.c", .{glue}) }, .flags = &.{"-Dpthread_attr_setdetachstate=df_glue_attr"} });
    client.addLibraryPath(.{ .cwd_relative = libs });

    for ([_][]const u8{ "android", "log", "EGL", "GLESv3", "m", "dl" }) |name| client.linkSystemLibrary(name, .{});

    const lib = b.addLibrary(.{
        .name = "main",
        .linkage = .dynamic,
        .root_module = client,
    });

    const libc_txt = b.addWriteFiles().add("android-libc.txt", b.fmt(
        \\include_dir={0s}/usr/include
        \\sys_include_dir={0s}/usr/include/aarch64-linux-android
        \\cc_dir={1s}
        \\crt_dir={1s}
        \\msvc_lib_dir=
        \\kernel32_lib_dir=
        \\darwin_sdk_dir=
        \\
    , .{ sysroot, libs }));

    lib.setLibCFile(libc_txt);
    raylib_dep.artifact("raylib").setLibCFile(libc_txt);

    const xml = std.mem.replaceOwned(u8, b.allocator, manifest_xml, "@VERSION_CODE@", b.fmt("{d}", .{@max(1, release_number)})) catch @panic("out of memory");
    const manifest = b.addWriteFiles().add("AndroidManifest.xml", xml);
    const tool = b.addExecutable(.{
        .name = "apk",
        .root_module = b.createModule(.{
            .root_source_file = b.path("tools/apk.zig"),
            .target = b.graph.host,
            .optimize = .ReleaseSafe,
        }),
    });
    const pack = b.addRunArtifact(tool);

    pack.addArg(sdk);
    pack.addFileArg(manifest);
    pack.addArtifactArg(lib);
    pack.addDirectoryArg(packAssets(b, "android", packMode(b, release_number != 0), assetPython(b), release_number != 0));
    pack.addDirectoryArg(b.path("src/client/android/res"));
    pack.addFileArg(b.path("src/client/android/UpdateProvider.java"));

    const apk = pack.addOutputFileArg("ironflare.apk");

    b.getInstallStep().dependOn(&b.addInstallFile(apk, "ironflare.apk").step);
}
