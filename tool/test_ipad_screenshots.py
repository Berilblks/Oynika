"""Portable checks for capture workflow helpers; no simulator/build is launched."""

import importlib.util
import json
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch
import zipfile

spec = importlib.util.spec_from_file_location("capture", Path(__file__).with_name("ipad_screenshots.py"))
capture = importlib.util.module_from_spec(spec)
spec.loader.exec_module(capture)


def png_header(path, size=capture.SIZE):
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR" + struct.pack(">II", *size))


class CaptureTests(unittest.TestCase):
    def test_expected_source(self):
        self.assertEqual(capture.SOURCE_COMMIT, "8eba67423fe6d95bd666917f7f71f76bfe0a5c9b")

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
        self.assertEqual(set(workflow), {"ipad-store-screenshots"})
        settings = workflow["ipad-store-screenshots"]
        self.assertNotIn("triggering", settings)
        self.assertNotIn("publishing", settings)
        self.assertEqual(settings["max_build_duration"], 35)


if __name__ == "__main__":
    unittest.main()
