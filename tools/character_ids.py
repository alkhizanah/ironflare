from pathlib import Path
import re


def roster(root):
    root = Path(root)
    ids = (root / "src/shared/characters.zig").read_text().split("pub const wire_ids =", 1)[1].split(";", 1)[0]
    ids = [int(n) for n in re.findall(r"\d+", ids.split("{", 1)[1])]
    looks = (root / "src/client/soldier.zig").read_text().split("pub const looks:", 1)[1].split("};", 1)[0]
    names = re.findall(r'"([a-z0-9_]+)"', looks)
    if len(ids) != len(names) or len(set(ids)) != len(ids):
        raise ValueError("Character IDs must match the operator list")
    return dict(zip(ids, names))


if __name__ == "__main__":
    print(*roster(Path(__file__).resolve().parents[1]))
