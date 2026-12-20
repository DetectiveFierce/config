#!/usr/bin/env python3
"""Merge the portable Claude settings in this directory into the live files.

The live files also hold account IDs, folder grants and tokens, so they are
merged key by key and never linked. Only keys present in the repository files
are read or written.
"""
import argparse
import json
import os
from pathlib import Path
import shutil
import tempfile
import time

HERE = Path(__file__).resolve().parent
APP = "/usr/lib/claude-desktop/claude-desktop"
# Never carried between machines, even if someone adds them to the files here.
LOCAL_ONLY = ("permission", "remotecontrol", "grant", "trusted", "account", "token", "consent")


def targets():
    config = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    return {
        "code": (HERE / "settings.json", Path.home() / ".claude/settings.json"),
        "desktop": (HERE / "desktop-preferences.json", config / "Claude/claude_desktop_config.json"),
    }


def leaves(value, path=()):
    if isinstance(value, dict) and value:
        for key, child in value.items():
            yield from leaves(child, path + (key,))
    else:
        yield path, value


def lookup(data, path):
    for key in path:
        if not isinstance(data, dict) or key not in data:
            return None
        data = data[key]
    return data


def assign(data, path, value):
    for key in path[:-1]:
        data = data.setdefault(key, {})
    data[path[-1]] = value


def load(path):
    return json.loads(path.read_text()) if path.exists() else {}


def write(path, data):
    path = path.resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    mode = path.stat().st_mode & 0o777 if path.exists() else 0o600
    fd, temp = tempfile.mkstemp(dir=path.parent, prefix="." + path.name)
    with os.fdopen(fd, "w") as handle:
        handle.write(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    os.chmod(temp, mode)
    os.replace(temp, path)


def is_app(cmdline):
    # Electron rewrites its command line into one space-separated string.
    return cmdline.split(b"\0")[0].split(b" ")[0] == APP.encode()


def app_running():
    for proc in Path("/proc").glob("[0-9]*"):
        try:
            if proc.stat().st_uid == os.getuid() and is_app((proc / "cmdline").read_bytes()):
                return True
        except OSError:
            pass
    return False


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["status", "apply", "capture"], nargs="?", default="status",
                        help="show differences, write repository values to this machine, or the reverse")
    args = parser.parse_args()
    result = 0
    for name, (source, live) in targets().items():
        wanted, current = load(source), load(live)
        for path, _ in leaves(wanted):
            if any(word in ".".join(path).lower() for word in LOCAL_ONLY):
                parser.error(f"{source.name}: {'.'.join(path)} is machine-local and cannot be shared")
        changes = [(p, v, lookup(current, p)) for p, v in leaves(wanted) if lookup(current, p) != v]
        for path, value, old in changes:
            print(f"{name}: {'.'.join(path)}: here {json.dumps(old)}, repository {json.dumps(value)}")
        if not changes:
            print(f"{name}: matches the repository")
        elif args.action == "capture":
            for path, _, old in changes:
                if old is not None:
                    assign(wanted, path, old)
            write(source, wanted)
            print(f"{name}: updated {source.name}")
        elif args.action == "apply":
            # The app keeps this file in memory and would overwrite an edit.
            if name == "desktop" and app_running():
                print("desktop: skipped, quit Claude Desktop completely and run apply again")
                result = 3
                continue
            if live.exists():
                shutil.copy2(live, live.with_name(live.name + time.strftime(".bak-%Y%m%d%H%M%S")))
            for path, value, _ in changes:
                assign(current, path, value)
            write(live, current)
            print(f"{name}: applied")
    return result


if __name__ == "__main__":
    raise SystemExit(main())
