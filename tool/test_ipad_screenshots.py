"""Portable checks for capture workflow helpers; no simulator/build is launched."""

import importlib.util
import json
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import zipfile

spec = importlib.util.spec_from_file_location("capture", Path(__file__).with_name("ipad_screenshots.py"))
capture = importlib.util.module_from_spec(spec)
spec.loader.exec_module(capture)


def png_header(path, size=capture.SIZE):
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR" + struct.pack(">II", *size))


def inventory(models=("m4",), available=True):
    names = {
        "m4": "iPad Pro 13-inch (M4)", "m5": "iPad Pro 13-inch (M5)",
        "12.9": "iPad Pro (12.9-inch) (6th generation)",
        "iphone": "iPhone 16 Pro", "11": "iPad Pro 11-inch (M4)",
    }
    runtime = {"identifier": "com.apple.CoreSimulator.SimRuntime.iOS-26-5",
               "version": "26.5", "isAvailable": available}
    types = [{"name": names[m], "identifier": "com.apple.CoreSimulator.SimDeviceType." +
              names[m].replace(" ", "-")} for m in models]
    return {"devicetypes": types, "runtimes": [runtime], "devices": {runtime["identifier"]: []}}


class CaptureTests(unittest.TestCase):
    def test_expected_source(self):
        # The former fixed-source check now guards against any historical pin.
        root = Path(__file__).resolve().parents[1]
        workflow = (root / "codemagic.yaml").read_text()
        helper = Path(capture.__file__).read_text()
        self.assertIn('--source-commit "${CM_COMMIT:', workflow)
        self.assertNotIn("8eba674", workflow + helper)
        self.assertNotIn("SOURCE_COMMIT =", helper)

    def test_source_requires_full_sha_without_fallback(self):
        for value in (None, "", "main", "8654269", "z" * 40, " " + "a" * 40):
            with self.subTest(value=value), patch.object(capture, "run") as commands:
                with self.assertRaisesRegex(ValueError, "40-character"):
                    capture.resolve_source_commit(Path("."), value)
                commands.assert_not_called()

    def test_source_mismatch_stops_without_fetch(self):
        with patch.object(capture, "run", return_value="b" * 40 + "\n") as commands:
            with self.assertRaisesRegex(ValueError, "mismatch"):
                capture.resolve_source_commit(Path("."), "a" * 40)
            self.assertEqual(commands.call_count, 1)
            self.assertEqual(commands.call_args.args[:3], ("git", "rev-parse", "--verify"))

    def test_source_checkout_error_does_not_fallback(self):
        with patch.object(capture, "run", side_effect=subprocess.CalledProcessError(128, "git")) as commands:
            with self.assertRaises(subprocess.CalledProcessError):
                capture.resolve_source_commit(Path("."), "a" * 40)
            self.assertEqual(commands.call_count, 1)

    def test_real_git_selected_commit_and_archive_ignore_dirty_tree(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            capture.run("git", "init", cwd=root)
            capture.run("git", "config", "user.name", "Screenshot Test", cwd=root)
            capture.run("git", "config", "user.email", "test@example.invalid", cwd=root)
            source = root / "screen.txt"
            source.write_text("first revision")
            capture.run("git", "add", "screen.txt", cwd=root)
            capture.run("git", "commit", "-m", "first", cwd=root)
            first = capture.run("git", "rev-parse", "HEAD", cwd=root).strip()
            source.write_text("selected revision")
            capture.run("git", "add", "screen.txt", cwd=root)
            capture.run("git", "commit", "-m", "selected", cwd=root)
            selected = capture.run("git", "rev-parse", "HEAD", cwd=root).strip()
            self.assertNotEqual(selected, first)
            self.assertEqual(capture.resolve_source_commit(root, selected), selected)
            with self.assertRaises(ValueError):
                capture.resolve_source_commit(root, first)
            source.write_text("uncommitted change")
            (root / "local-secret.txt").write_text("fixture only")
            archive = root / "source.zip"
            capture.run("git", "archive", "--format=zip", f"--output={archive}", selected, cwd=root)
            with zipfile.ZipFile(archive) as bundle:
                self.assertEqual(bundle.read("screen.txt"), b"selected revision")
                self.assertNotIn("local-secret.txt", bundle.namelist())

    def test_prepare_exports_and_records_selected_source(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            capture.run("git", "init", cwd=root)
            capture.run("git", "config", "user.name", "Screenshot Test", cwd=root)
            capture.run("git", "config", "user.email", "test@example.invalid", cwd=root)
            (root / "screen.txt").write_text("selected app")
            capture.run("git", "add", "screen.txt", cwd=root)
            capture.run("git", "commit", "-m", "selected", cwd=root)
            selected = capture.run("git", "rev-parse", "HEAD", cwd=root).strip()
            (root / "screen.txt").write_text("dirty app")
            real_run = capture.run

            def native_stub(*args, **kwargs):
                if args[0] == "git":
                    return real_run(*args, **kwargs)
                if args[:3] == ("xcrun", "simctl", "create"):
                    return "simulator-udid\n"
                if "screenshot" in args:
                    png_header(Path(args[-1]))
                return "stub native tool\n"

            with patch.object(capture, "inventory_snapshot", return_value=inventory()):
                with patch.object(capture, "run", side_effect=native_stub):
                    capture.prepare(root, selected)
            output, source = capture.paths(root)
            self.assertEqual((source / "screen.txt").read_text(), "selected app")
            self.assertEqual(json.loads((output / "session.json").read_text())["source_commit"], selected)

    def test_native_portrait_dimensions(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "test.png"
            png_header(path)
            self.assertEqual(capture.png_size(path), (2064, 2752))

    def test_non_png_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "test.png"
            path.write_text("not a screenshot")
            with self.assertRaises(ValueError):
                capture.png_size(path)

    def test_missing_shots_prevent_completion(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            output, _ = capture.paths(root)
            output.mkdir(parents=True)
            png_header(output / "01-home.png")
            with self.assertRaises(ValueError):
                capture.finish(root)
            self.assertFalse((output / "DONE").exists())

    def test_wrong_size_prevents_completion(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            output, _ = capture.paths(root)
            output.mkdir(parents=True)
            for name in capture.SHOTS:
                png_header(output / f"{name}.png", (2752, 2064))
            with self.assertRaises(ValueError):
                capture.finish(root)

    def test_complete_set_can_finish_and_zip(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            output, _ = capture.paths(root)
            output.mkdir(parents=True)
            for name in capture.SHOTS:
                png_header(output / f"{name}.png")
            capture.finish(root)
            capture.package(output)
            self.assertTrue((output / "DONE").exists())
            with zipfile.ZipFile(output.parent / "ipad_screenshots.zip") as z:
                self.assertEqual(set(z.namelist()), {f"{n}.png" for n in capture.SHOTS})

    def test_runtime_requires_available_ios(self):
        with self.assertRaises(ValueError):
            capture.select_runtime([{"identifier": "com.apple.CoreSimulator.SimRuntime.iOS-26-5",
                                     "version": "26.5", "isAvailable": False}])

    def test_runtime_uses_numeric_version(self):
        runtimes = [{"identifier": f"com.apple.CoreSimulator.SimRuntime.iOS-{v}",
                     "version": v, "isAvailable": True} for v in ("26.5", "26.10")]
        self.assertEqual(capture.select_runtime(runtimes)["version"], "26.10")

    def test_m4_name_and_identifier_with_parentheses(self):
        device, _, _, size = capture.select_device(inventory())
        self.assertEqual(device["name"], "iPad Pro 13-inch (M4)")
        self.assertEqual(size, (2064, 2752))

    def test_m5_fallback(self):
        device, _, _, size = capture.select_device(inventory(("m5",)))
        self.assertIn("M5", device["name"])
        self.assertEqual(size, (2064, 2752))

    def test_129_fallback(self):
        device, _, _, size = capture.select_device(inventory(("12.9",)))
        self.assertIn("12.9", device["name"])
        self.assertEqual(size, (2048, 2732))

    def test_prefer_m4_when_all_supported(self):
        device, _, _, _ = capture.select_device(inventory(("12.9", "m5", "m4")))
        self.assertIn("M4", device["name"])

    def test_small_ipad_and_iphone_rejected(self):
        with self.assertRaisesRegex(ValueError, "simulator-inventory.json"):
            capture.select_device(inventory(("iphone", "11")))

    def test_name_identifier_mismatch_rejected(self):
        data = inventory(("m4", "m5"))
        data["devicetypes"][0]["identifier"] = data["devicetypes"][1]["identifier"]
        data["devicetypes"].pop()
        with self.assertRaises(ValueError):
            capture.select_device(data)

    def test_device_runtime_compatibility(self):
        data = inventory()
        data["devicetypes"][0]["minRuntimeVersionString"] = "27.0"
        with self.assertRaises(ValueError):
            capture.select_device(data)
        data["devicetypes"][0]["minRuntimeVersionString"] = "18.0"
        data["devicetypes"][0]["maxRuntimeVersionString"] = "25.9"
        with self.assertRaises(ValueError):
            capture.select_device(data)

    def test_unavailable_runtime_prevents_selection(self):
        with self.assertRaises(ValueError):
            capture.select_device(inventory(available=False))

    def test_reuse_existing_device_via_type_identifier(self):
        data = inventory()
        device = {"name": "Custom iPad", "udid": "existing-ipad", "isAvailable": True,
                  "deviceTypeIdentifier": data["devicetypes"][0]["identifier"], "state": "Booted"}
        data["devices"][data["runtimes"][0]["identifier"]] = [device]
        self.assertEqual(capture.select_device(data)[2]["udid"], "existing-ipad")

    def test_existing_unavailable_device_not_reused(self):
        data = inventory()
        data["devices"][data["runtimes"][0]["identifier"]] = [
            {"udid": "old", "isAvailable": False,
             "deviceTypeIdentifier": data["devicetypes"][0]["identifier"]}]
        self.assertIsNone(capture.select_device(data)[2])

    def test_all_three_inventory_commands_logged_and_saved(self):
        data = inventory()
        with tempfile.TemporaryDirectory() as d:
            with patch.object(capture, "run", side_effect=[json.dumps({k: data[k]}) for k in
                              ("devicetypes", "devices", "runtimes")]) as commands:
                self.assertEqual(capture.inventory_snapshot(Path(d)), data)
                self.assertEqual(commands.call_count, 3)
                self.assertTrue((Path(d) / "simulator-inventory.json").exists())

    def test_129_complete_set_accepted(self):
        with tempfile.TemporaryDirectory() as d:
            output = Path(d)
            for name in capture.SHOTS:
                png_header(output / f"{name}.png", (2048, 2732))
            capture.validate_shots(output)

    def test_mixed_native_sizes_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            output = Path(d)
            for name in capture.SHOTS:
                png_header(output / f"{name}.png")
            png_header(output / "05-who-am-i.png", (2048, 2732))
            with self.assertRaises(ValueError):
                capture.validate_shots(output)

    def test_capture_129_native_png(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            output, _ = capture.paths(root)
            output.mkdir(parents=True)
            capture.write_json(output / "session.json", {
                "udid": "ipad", "deadline": 10**12, "expected_pixels": [2048, 2732]})
            def screenshot(*args, **kwargs):
                png_header(Path(args[-1]), (2048, 2732))
            with patch.object(capture, "run", side_effect=screenshot):
                capture.capture(root, "01-home")
            self.assertEqual(capture.png_size(output / "01-home.png"), (2048, 2732))

    def test_selection_failure_happens_before_build_or_source_export(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            with patch.object(capture, "inventory_snapshot", return_value=inventory(("11",))):
                with patch.object(capture, "run") as command:
                    with self.assertRaises(ValueError):
                        capture.prepare(root)
                    command.assert_not_called()
            self.assertFalse(capture.paths(root)[1].exists())

    def test_expired_session_does_not_capture(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            output, _ = capture.paths(root)
            output.mkdir(parents=True)
            (output / "session.json").write_text(json.dumps({"deadline": 0, "udid": "test"}))
            with patch.object(capture, "run") as command:
                with self.assertRaises(ValueError):
                    capture.capture(root, "01-home")
                command.assert_not_called()

    def test_no_automatic_trigger_or_publishing(self):
        import yaml
        root = Path(__file__).resolve().parents[1]
        workflow = yaml.safe_load((root / "codemagic.yaml").read_text())["workflows"]
        self.assertEqual(set(workflow), {"ipad-store-screenshots", "ios-denied-qa-compile", "ios-denied-qa-testflight", "ios-denied-qa-testflight-build-upload", "ios-denied-qa-upload", "ios-denied-qa-apple-diagnostic", "ios-denied-qa-simple-upload"})
        settings = workflow["ipad-store-screenshots"]
        self.assertNotIn("triggering", settings)
        self.assertNotIn("publishing", settings)
        self.assertEqual(settings["max_build_duration"], 35)


if __name__ == "__main__":
    unittest.main()
