"""Production isolation negatives for the shared-bundle QA architecture."""

import base64
import importlib.util
import json
from pathlib import Path
import plistlib
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile
import contextlib
import io

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tool"))
spec = importlib.util.spec_from_file_location("production_guard", ROOT / "tool/ios_ads_production_guard.py")
guard = importlib.util.module_from_spec(spec)
spec.loader.exec_module(guard)
sys.path.pop(0)


def settings():
    return [{"target": "Runner", "buildSettings": {"CONFIGURATION": "Release", "PLATFORM_NAME": "iphoneos",
        "PRODUCT_BUNDLE_IDENTIFIER": guard.BUNDLE, "INFOPLIST_FILE": "Runner/Info.plist"}}]


def config(*definitions):
    return "DART_DEFINES=" + ",".join(base64.b64encode(v.encode()).decode() for v in definitions)


class ProductionGuardTests(unittest.TestCase):
    def test_main_bundle_alone_does_not_grant_qa_capability(self):
        source = (ROOT / "ios/Runner/AppDelegate.swift").read_text()
        start = source.index("private var isTestflightQaArtifact")
        end = source.index("#if OYNIKA_INTERNAL_ADS_QA", start)
        marker = source[start:end]
        self.assertNotIn("bundleIdentifier", marker)
        self.assertIn("OynikaInternalAdsQA", marker)
        self.assertIn("OynikaAdsBuildVariant", marker)
        self.assertIn('appID == "' + guard.APP_ID + '"', source)

    def test_clean_release_and_all_qa_defines_rejected(self):
        guard.validate_settings(settings())
        guard.validate_defines(config("FLUTTER_VERSION=3.38.10"))
        for name in guard.QA_FLAGS:
            guard.validate_defines(config(name + "=false"))
            with self.subTest(name=name), self.assertRaises(ValueError):
                guard.validate_defines(config(name + "=true"))
        with self.assertRaises(ValueError):
            guard.validate_defines(config(*(name + "=true" for name in guard.QA_FLAGS)))
        for definition in ("FLUTTER_APP_FLAVOR=iosAdsQa", "OYNIKA_ADMOB_TEST_DEVICE_IDS=device",
                           "OYNIKA_ADS_QA=true", "OYNIKA_ADS_QA=1"):
            with self.subTest(definition=definition), self.assertRaises(ValueError):
                guard.validate_defines(config(definition))

    def test_same_bundle_with_qa_config_or_swift_flag_not_clean_production(self):
        for key, value in (("CONFIGURATION", "Release-iosAdsQa"),
                           ("SWIFT_ACTIVE_COMPILATION_CONDITIONS", "OYNIKA_INTERNAL_ADS_QA"),
                           ("SWIFT_ACTIVE_COMPILATION_CONDITIONS", "DEBUG"),
                           ("INFOPLIST_FILE", "Runner/Info-AdsQA.plist")):
            records = settings(); records[0]["buildSettings"][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                guard.validate_settings(records)

    def test_qa_plist_and_internal_only_export_cannot_pass_production(self):
        production = plistlib.loads((ROOT / "ios/Runner/Info.plist").read_bytes())
        production["CFBundleIdentifier"] = guard.BUNDLE
        guard.validate_info(production)
        for key in guard.QA_KEYS:
            with self.subTest(key=key), self.assertRaises(ValueError):
                guard.validate_info({**production, key: False})
        guard.validate_export({"method": "app-store-connect"})
        with self.assertRaises(ValueError):
            guard.validate_export({"method": "app-store-connect", "testFlightInternalTestingOnly": True})

    def test_compiled_qa_branch_rejected_but_production_stub_is_allowed(self):
        guard.validate_binary(b"Release QA not compiled")
        for marker in (b"TestFlight QA privacy state unavailable", b"QA privacy state unavailable"):
            with self.assertRaises(ValueError):
                guard.validate_binary(marker)

    def test_read_only_cli_audit_synthetic_archive_no_build_upload_or_signing(self):
        with tempfile.TemporaryDirectory() as path:
            root = Path(path)
            info = plistlib.loads((ROOT / "ios/Runner/Info.plist").read_bytes())
            info["CFBundleIdentifier"] = guard.BUNDLE
            with zipfile.ZipFile(root / "fixture.ipa", "w") as archive:
                archive.writestr("Payload/Runner.app/Info.plist", plistlib.dumps(info))
                archive.writestr("Payload/Runner.app/Runner", b"production-stub")
            (root / "settings.json").write_text(json.dumps(settings()))
            (root / "generated.xcconfig").write_text(config())
            (root / "export.plist").write_bytes(plistlib.dumps({"method": "app-store-connect"}))
            argv = ["guard", "--ipa", str(root / "fixture.ipa"), "--settings-json", str(root / "settings.json"),
                    "--generated-xcconfig", str(root / "generated.xcconfig"), "--export-options", str(root / "export.plist")]
            before = {file.name: file.read_bytes() for file in root.iterdir()}
            output = io.StringIO()
            with patch.object(sys, "argv", argv), contextlib.redirect_stdout(output):
                self.assertEqual(guard.main(), 0)
            report = json.loads(output.getvalue())
            self.assertFalse(report["signature_verified"])
            self.assertFalse(report["runtime_verified"])
            self.assertFalse(report["uploaded"])
            self.assertEqual({file.name: file.read_bytes() for file in root.iterdir()}, before)


if __name__ == "__main__":
    unittest.main()
