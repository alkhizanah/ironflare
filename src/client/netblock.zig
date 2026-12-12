const std = @import("std");
const rl = @import("raylib");
const assets = @import("assets.zig");
const pads = @import("pads.zig");
const theme = @import("theme.zig");

pub const title = "Internet is blocked";
pub const note = "Allow Wi-Fi and mobile data for this game";
pub const action = "Open settings";

const settings_screen = "android.settings.APPLICATION_DETAILS_SETTINGS";
const this_app = "package:com.dronefire.game";
const new_task: i32 = 0x10000000;

pub var blocked = false;

var seen_returns: u32 = 0;

const PushFrame = *const fn (pads.Env, i32) callconv(.c) i32;
const PopFrame = *const fn (pads.Env, ?*anyopaque) callconv(.c) ?*anyopaque;
const Find = *const fn (pads.Env, [*:0]const u8) callconv(.c) ?*anyopaque;
const GetId = *const fn (pads.Env, ?*anyopaque, [*:0]const u8, [*:0]const u8) callconv(.c) ?*anyopaque;
const Call = *const fn (pads.Env, ?*anyopaque, ?*anyopaque, ?[*]const pads.Arg) callconv(.c) ?*anyopaque;

pub fn sent(rc: isize) void {
    if (!assets.mobile) return;

    const refused = rc < 0 and switch (std.c.errno(rc)) {
        .PERM, .ACCES => true,
        else => false,
    };

    if (refused and !blocked) rl.TraceLog(rl.LOG_WARNING, "network: this app is blocked from sending");

    blocked = refused;
}

pub fn cameBack() bool {
    const now = theme.returns.load(.acquire);

    defer seen_returns = now;

    return blocked and now != seen_returns;
}

pub fn openSettings() void {
    if (!assets.mobile) return;

    const env = pads.threadEnv() orelse return;

    if (pads.jni(env, 19, PushFrame)(env, 16) != 0) return;

    defer _ = pads.jni(env, 20, PopFrame)(env, null);

    const activity = pads.activityObject() orelse return;
    const uri_class = pads.jni(env, 6, Find)(env, "android/net/Uri") orelse return;
    const parse = pads.jni(env, 113, GetId)(env, uri_class, "parse", "(Ljava/lang/String;)Landroid/net/Uri;") orelse return;
    const address = [_]pads.Arg{.{ .l = pads.jni(env, 167, Find)(env, this_app) }};
    const uri = pads.jni(env, 116, Call)(env, uri_class, parse, &address) orelse return;

    if (pads.failed(env)) return;

    const intent_class = pads.jni(env, 6, Find)(env, "android/content/Intent") orelse return;
    const init = pads.jni(env, 33, GetId)(env, intent_class, "<init>", "(Ljava/lang/String;Landroid/net/Uri;)V") orelse return;
    const parts = [_]pads.Arg{ .{ .l = pads.jni(env, 167, Find)(env, settings_screen) }, .{ .l = uri } };
    const intent = pads.jni(env, 30, Call)(env, intent_class, init, &parts) orelse return;

    if (pads.failed(env)) return;

    const flags = [_]pads.Arg{.{ .i = new_task }};
    _ = pads.ask(env, intent, "addFlags", "(I)Landroid/content/Intent;", &flags);

    const start = [_]pads.Arg{.{ .l = intent }};
    pads.tell(env, activity, "startActivity", "(Landroid/content/Intent;)V", &start);
}
