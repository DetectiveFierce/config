#!/usr/bin/env python3
"""Keep laptop values for single keys in shared JSON files.

overrides.py install | capture | clean PATH | smudge PATH

Git runs clean and smudge as the "laptop" filter named in .gitattributes. The
working file holds the laptop values. Git sees the shared values. Machines
without the filter installed use the shared file unchanged.

install  Register the filter in this clone and write the laptop values.
capture  Save the current values of the overridden keys to overrides.json.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STORE = Path(__file__).with_name("overrides.json")
MISSING = object()


def load(text):
    indent = re.search(r'\n([ \t]+)"', text)
    return json.loads(text), indent.group(1) if indent else "  ", text.endswith("\n")


def dump(data, indent, newline):
    return json.dumps(data, indent=indent, ensure_ascii=False) + ("\n" if newline else "")


def get(data, dotted):
    for key in dotted.split("."):
        if not isinstance(data, dict) or key not in data:
            return MISSING
        data = data[key]
    return data


def put(data, dotted, value):
    *parents, last = dotted.split(".")
    for key in parents:
        data = data.setdefault(key, {})
    if value is MISSING:
        data.pop(last, None)
    else:
        data[last] = value


def replace(text, values):
    data, indent, newline = load(text)
    for key, value in values.items():
        put(data, key, value)
    return dump(data, indent, newline)


def shared(path):
    # The index has no single entry during a merge conflict.
    for revision in (f":{path}", f"HEAD:{path}"):
        result = subprocess.run(["git", "show", revision], cwd=ROOT, capture_output=True, text=True)
        if result.returncode == 0:
            return result.stdout
    raise SystemExit(f"{path}: no shared version in Git")


def clean(path, text, keys):
    base = json.loads(shared(path))
    return replace(text, {key: get(base, key) for key in keys})


def main():
    command, *rest = sys.argv[1:] or ["help"]
    store = json.loads(STORE.read_text())
    if command in ("clean", "smudge") and rest:
        path, text = rest[0], sys.stdin.buffer.read().decode()
        if path in store:
            text = clean(path, text, store[path]) if command == "clean" else replace(text, store[path])
        sys.stdout.buffer.write(text.encode())
    elif command == "install":
        if not (ROOT / ".git").exists():
            return
        for name in ("clean", "smudge"):
            subprocess.run(["git", "config", f"filter.laptop.{name}",
                            f"python3 laptop/overrides.py {name} %f"], cwd=ROOT, check=True)
        for path, values in store.items():
            file = ROOT / path
            text = file.read_text()
            # A captured or hand-edited store is the authority here.
            new = replace(text, values)
            if new != text:
                file.write_text(new)
                print(f"laptop values written to {path}")
            # Refresh Git's size and time record when the shared content is unchanged.
            if subprocess.run(["git", "diff", "--quiet", "HEAD", "--", path], cwd=ROOT).returncode == 0:
                subprocess.run(["git", "add", "--", path], cwd=ROOT, check=True)
    elif command == "capture":
        for path, values in store.items():
            data = json.loads((ROOT / path).read_text())
            for key in values:
                value = get(data, key)
                if value is not MISSING and value != values[key]:
                    values[key] = value
                    print(f"{path}: {key} updated")
        STORE.write_text(dump(store, "  ", True))
    else:
        raise SystemExit(__doc__)


main()
