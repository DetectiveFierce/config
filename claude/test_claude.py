"""Run with: python3 claude/test_claude.py"""
import contextlib
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HERE = Path(__file__).resolve().parent


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


sys.dont_write_bytecode = True
manage = module("claude_manage", HERE / "manage.py")
asar = module("patch_asar", HERE / "updater/patch-asar.py")


class Settings(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.home = Path(self.tmp.name)
        self.env = mock.patch.dict(os.environ, {"HOME": self.tmp.name, "XDG_CONFIG_HOME": str(self.home / ".config")})
        self.env.start()
        self.addCleanup(self.env.stop)
        self.code = self.home / ".claude/settings.json"
        self.desktop = self.home / ".config/Claude/claude_desktop_config.json"

    def run_manage(self, action, running=False):
        with mock.patch.object(sys, "argv", ["manage.py", action]), \
                mock.patch.object(manage, "app_running", return_value=running), \
                contextlib.redirect_stdout(io.StringIO()):
            return manage.main()

    def test_fresh_home(self):
        self.assertEqual(self.run_manage("apply"), 0)
        self.assertEqual(json.loads(self.code.read_text()), json.loads((HERE / "settings.json").read_text()))

    def test_local_values_survive(self):
        self.code.parent.mkdir(parents=True)
        self.code.write_text('{"permissions": {"defaultMode": "dontAsk"}, "theme": "light"}')
        self.desktop.parent.mkdir(parents=True)
        self.desktop.write_text('{"preferences": {"remoteToolsDeviceName": "x", "epitaxyPrefs": {"a": 1}}}')
        self.desktop.chmod(0o600)
        self.assertEqual(self.run_manage("apply"), 0)
        code = json.loads(self.code.read_text())
        self.assertEqual((code["permissions"], code["theme"]), ({"defaultMode": "dontAsk"}, "dark"))
        prefs = json.loads(self.desktop.read_text())["preferences"]
        self.assertEqual((prefs["remoteToolsDeviceName"], prefs["epitaxyPrefs"]["a"]), ("x", 1))
        self.assertEqual(self.desktop.stat().st_mode & 0o777, 0o600)
        self.assertEqual(len(list(self.code.parent.glob("*.bak-*"))), 1)
        self.assertEqual(self.run_manage("apply"), 0)
        self.assertEqual(len(list(self.code.parent.glob("*.bak-*"))), 1)

    def test_app_detection(self):
        app = manage.APP.encode()
        self.assertTrue(manage.is_app(app + b" --ozone-platform=wayland\0"))
        self.assertTrue(manage.is_app(app + b"\0--type=zygote\0"))
        self.assertFalse(manage.is_app(b"grep\0" + app + b"\0"))

    def test_running_app_is_not_edited(self):
        self.assertEqual(self.run_manage("apply", running=True), 3)
        self.assertFalse(self.desktop.exists())


class Updater(unittest.TestCase):
    def test_patch_is_idempotent_and_keeps_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp, "app.asar")
            package, launcher = b'{"main": ".vite/build/launcher.js"}', b"original"
            header = {"files": {"package.json": {"offset": "0", "size": len(package)}, ".vite": {"files": {"build": {
                "files": {"launcher.js": {"offset": str(len(package)), "size": len(launcher)}}}}}}}
            path.write_bytes(asar.encode_header(header) + package + launcher)
            command = [sys.executable, "-I", str(HERE / "updater/patch-asar.py"), str(path), str(HERE / "updater/shim.js")]
            subprocess.run(command, check=True, capture_output=True)
            first = path.read_bytes()
            self.assertIn(b"already patched", subprocess.run(command, check=True, capture_output=True).stdout)
            self.assertEqual(path.read_bytes(), first)
            head, start = asar.read_asar(path)
            build = head["files"][".vite"]["files"]["build"]["files"]
            self.assertEqual(asar.read_file(path, start, build["launcher.js"]), launcher)
            self.assertIn(b'require("./launcher.js")', asar.read_file(path, start, build[asar.SHIM_NAME]))
            self.assertEqual(json.loads(asar.read_file(path, start, head["files"]["package.json"]))["main"],
                             ".vite/build/" + asar.SHIM_NAME)


if __name__ == "__main__":
    unittest.main()
