#!/usr/bin/env python3
"""Inspect by default. Mutations are additive or explicitly scoped to named groups."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import tomllib

ROOT = Path(__file__).resolve().parents[1]
USER = Path.home() / ".config/systemd/user"
GROUPS = tomllib.loads((ROOT / "services/registry.toml").read_text())
KNOWN = {u for group in GROUPS.values() for u in group["units"]}


def ctl(*args):
    return subprocess.run(["systemctl", "--user", *args], check=True)


def audit():
    for path in sorted((ROOT/"systemd-user").glob("*")):
        if path.suffix in (".service", ".timer", ".socket") and path.name not in KNOWN:
            if path.suffix != ".service" or path.with_suffix(".timer").name not in KNOWN:
                print("unregistered source", path.name)
    for path in sorted((ROOT/"systemd-user").rglob("*")):
        if path.is_file() and (USER/path.relative_to(ROOT/"systemd-user")).resolve() != path:
            print("unit link drift", path.name)
    inventory = tomllib.loads((ROOT/"services/reference/system.toml").read_text())
    for group, units in inventory.items():
        for unit in units:
            result = subprocess.run(["systemctl", "is-active", unit], capture_output=True, text=True)
            print("system", group, unit, result.stdout.strip() or "unknown")
    for source in sorted((ROOT/"system/reference").rglob("*")):
        if source.is_file():
            live = Path("/")/source.relative_to(ROOT/"system/reference")
            try:
                if live.read_bytes() != source.read_bytes():
                    print("system file differs", live)
            except OSError:
                print("missing or unreadable", live)
    for path in sorted(USER.glob("*.wants/*")):
        if path.name not in KNOWN:
            print("unregistered login link", path)
    for path in sorted(USER.glob("*.d/*.conf")):
        if not path.resolve().is_relative_to(ROOT):
            print("external override", path)
    for path in sorted(USER.glob("*.service")):
        if not path.resolve().is_relative_to(ROOT):
            print("external service", path)
    for path in sorted((Path.home()/".config/autostart").glob("*.desktop")):
        print("XDG", path.name, "linked" if path.resolve().is_relative_to(ROOT) else "external")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["plan", "status", "enable", "disable"], nargs="?", default="status")
    parser.add_argument("groups", nargs="*", help=", ".join(GROUPS))
    parser.add_argument("--now", action="store_true", help="also start or stop the selected units")
    args = parser.parse_args()
    mutate = args.action in ("enable", "disable")
    if mutate and not args.groups:
        parser.error("name the groups to change")
    if args.now and not mutate:
        parser.error("--now requires enable or disable")
    for name in args.groups:
        if name not in GROUPS:
            parser.error("unknown group " + name)
    if mutate:
        ctl("daemon-reload")
    pending = []
    blocked = False
    for name in dict.fromkeys(args.groups or GROUPS):
        group = GROUPS[name]
        missing = [c for c in group["commands"] if not shutil.which(os.path.expanduser(c))]
        missing += [f for f in group.get("files", []) if not Path(f).expanduser().exists()]
        for unit in group["units"]:
            source = ROOT / "systemd-user" / unit
            if source.exists() and (USER/unit).resolve() != source:
                missing.append("deploy " + unit)
            target = group.get("target")
            if target:
                enabled = (USER/(target+".wants")/unit).exists()
            else:
                enabled = subprocess.run(["systemctl","--user","is-enabled","--quiet",unit]).returncode == 0
            info = subprocess.run(["systemctl","--user","show",unit,"-p","LoadState,ActiveState,SubState,NRestarts"],
                                  capture_output=True, text=True, check=True)
            state = dict(x.split("=",1) for x in info.stdout.splitlines())
            if state.get("LoadState") != "loaded":
                missing.append(unit)
            print(name, unit, "enabled" if enabled else "disabled", state.get("ActiveState"),
                  state.get("SubState"), "restarts="+state.get("NRestarts","-"), target or "via [Install]")
            if args.action == "plan":
                print("  ", "keep" if enabled else "would enable", unit, "at login")
            pending.append((unit, target))
        if missing:
            print("  needs", ", ".join(missing))
            blocked = True
    if args.action == "status" and not args.groups:
        audit()
    if not mutate:
        return
    if args.action == "enable" and blocked:
        parser.error("resolve missing prerequisites before enabling")
    for unit, target in pending:
        if target and args.action == "enable":
            ctl("add-wants", target, unit)
        elif target:
            link = USER/(target+".wants")/unit
            if link.is_symlink():
                link.unlink()
                ctl("daemon-reload")
        else:
            ctl(args.action, unit)
        if args.now:
            ctl("start" if args.action == "enable" else "stop", unit)


if __name__ == "__main__":
    main()
