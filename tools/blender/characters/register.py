import re
import sys

root = sys.argv[1]
name, label, theatre = sys.argv[2:5]


def edit(path, fn):
    full = f"{root}/{path}"
    s = open(full).read()
    t = fn(s)
    assert t != s, path
    open(full, "w").write(t)


def soldier(s):
    if f'"{name}"' in s.split("pub const looks")[1].split(";")[0]:
        raise SystemExit(f"{name} is already registered")

    for start, value in (("pub const looks: [settings.character_count][]const u8 = .{", name), ("pub const look_names: [settings.character_count][:0]const u8 = .{", label)):
        i = s.index(start)
        j = s.index("};", i)
        s = s[:j].rstrip() + f', "{value}" ' + s[j:]

    return s


def settings(s):
    count = int(re.search(r"pub const character_count = (\d+);", s).group(1))
    s = s.replace(f"pub const character_count = {count};", f"pub const character_count = {count + 1};")
    last = re.findall(r'        \.\{ \.name = "colors_\w+", \.ptr = \.\{ \.w = &colors\[\d+\] \} \},\n', s)[-1]
    s = s.replace(last, last + f'        .{{ .name = "colors_{name}", .ptr = .{{ .w = &colors[{count}] }} }},\n')

    return s


def profile(s):
    start = "const theatres: [settings.character_count][:0]const u8 = .{"
    i = s.index(start)
    j = s.index("};", i)

    return s[:j].rstrip() + f', "{theatre}" ' + s[j:]


edit("src/client/soldier.zig", soldier)
edit("src/client/settings.zig", settings)
edit("src/client/profileview.zig", profile)
print("registered", name, label, theatre)
