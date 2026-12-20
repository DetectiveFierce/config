#!/usr/bin/env python3
"""Inject the update-button shim into Claude Desktop's app.asar.

Leaves the archive's existing data untouched: the shim and a modified
package.json (whose "main" points at the shim) are appended to the end of
the data region, and only the header entries for those two files change.
The shim then loads the app's original entry point.

Usage: patch-asar.py <app.asar> <shim.js>   (idempotent)
"""
import hashlib
import json
import os
import struct
import sys
import tempfile

SHIM_NAME = "arch-update-shim.js"
BLOCK = 4 * 1024 * 1024


def integrity(data: bytes) -> dict:
    return {
        "algorithm": "SHA256",
        "hash": hashlib.sha256(data).hexdigest(),
        "blockSize": BLOCK,
        "blocks": [hashlib.sha256(data[i:i + BLOCK]).hexdigest()
                   for i in range(0, max(len(data), 1), BLOCK)],
    }


def read_asar(path):
    with open(path, "rb") as f:
        size_pickle = f.read(8)
        _, header_size = struct.unpack("<II", size_pickle)
        header_pickle = f.read(header_size)
        _, str_len = struct.unpack("<II", header_pickle[:8])
        header = json.loads(header_pickle[8:8 + str_len].decode("utf-8"))
        data_start = 8 + header_size
    return header, data_start


def encode_header(header) -> bytes:
    s = json.dumps(header, separators=(",", ":")).encode("utf-8")
    pad = (4 - len(s) % 4) % 4
    payload = struct.pack("<I", len(s)) + s + b"\0" * pad
    pickle = struct.pack("<I", len(payload)) + payload
    return struct.pack("<II", 4, len(pickle)) + pickle


def read_file(path, data_start, entry):
    with open(path, "rb") as f:
        f.seek(data_start + int(entry["offset"]))
        return f.read(entry["size"])


def main():
    asar, shim_path = sys.argv[1], sys.argv[2]
    header, data_start = read_asar(asar)
    files = header["files"]
    build = files[".vite"]["files"]["build"]["files"]

    pkg_entry = files["package.json"]
    pkg = json.loads(read_file(asar, data_start, pkg_entry))
    shim_rel = ".vite/build/" + SHIM_NAME
    shim = open(shim_path, "rb").read()

    if pkg["main"] == shim_rel:
        orig_main = pkg.get("archUpdateShimOriginalMain", ".vite/build/launcher.js")
    else:
        orig_main = pkg["main"]
    if not orig_main.startswith(".vite/build/"):
        sys.exit(f"unexpected main entry {orig_main!r}; refusing to patch")
    shim = shim.replace(b"__ORIGINAL_MAIN__", ("./" + orig_main.rsplit("/", 1)[1]).encode())

    if pkg["main"] == shim_rel:
        cur = build.get(SHIM_NAME)
        if cur and read_file(asar, data_start, cur) == shim:
            print("app.asar already patched")
            return

    pkg["archUpdateShimOriginalMain"] = orig_main
    pkg["main"] = shim_rel
    new_pkg = json.dumps(pkg, indent=2).encode("utf-8")

    # data region length = file size - data_start; append after it
    data_len = os.path.getsize(asar) - data_start
    pkg_entry.update(offset=str(data_len), size=len(new_pkg), integrity=integrity(new_pkg))
    build[SHIM_NAME] = {"offset": str(data_len + len(new_pkg)), "size": len(shim),
                        "integrity": integrity(shim)}

    tmp = tempfile.NamedTemporaryFile(dir=os.path.dirname(asar), delete=False,
                                      prefix=".app.asar.")
    try:
        with open(asar, "rb") as src:
            src.seek(data_start)
            tmp.write(encode_header(header))
            while chunk := src.read(1 << 20):
                tmp.write(chunk)
        tmp.write(new_pkg)
        tmp.write(shim)
        tmp.close()
        st = os.stat(asar)
        os.chmod(tmp.name, st.st_mode & 0o7777)
        try:
            os.chown(tmp.name, st.st_uid, st.st_gid)
        except PermissionError:
            pass
        os.replace(tmp.name, asar)
    except BaseException:
        os.unlink(tmp.name)
        raise
    print(f"patched {asar} (main: {orig_main} -> {shim_rel})")


if __name__ == "__main__":
    main()
