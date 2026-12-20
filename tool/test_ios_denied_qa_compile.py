"""Portable compile-workflow guards. Does not invoke Flutter/Xcode/builds."""

import base64
import importlib.util
from pathlib import Path
import subprocess
import json
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("qa_compile", Path(__file__).with_name("ios_denied_qa_compile.py"))
qa = importlib.util.module_from_spec(spec)
spec.loader.exec_module(qa)


def settings(**changes):
    values = dict(CONFIGURATION="Debug", PLATFORM_NAME="iphoneos",
                  SWIFT_ACTIVE_COMPILATION_CONDITIONS="$(inherited) DEBUG",
                  CODE_SIGNING_ALLOWED="NO", PRODUCT_BUNDLE_IDENTIFIER="com.oynika.app")
    values.update(changes)
    return [{"target": "Runner", "buildSettings": values}]


def generated(defines=qa.DEFINES, mode=""):
    return mode + "DART_DEFINES=" + ",".join(base64.b64encode(v.encode()).decode() for v in defines)


class QaCompileTests(unittest.TestCase):
    def test_explicit_matching_commit(self):
        qa.validate_source("a" * 40, "a" * 40 + "\n")
        for value in ("", "main", "cb40aa7", "z" * 40):
            with self.subTest(value=value), self.assertRaises(ValueError):
                qa.validate_source(value, "a" * 40)
        with self.assertRaises(ValueError):
            qa.validate_source("a" * 40, "b" * 40)

    def test_sdk_baseline_and_compatible_minor(self):
        for gma in ("13.13.0", "13.14.1"):
            result = qa.validate_versions(f"PODS:\n  - Google-Mobile-Ads-SDK ({gma}):\n"
                                          "  - GoogleUserMessagingPlatform (3.1.0)\n")
            self.assertEqual(result["Google-Mobile-Ads-SDK"], gma)

    def test_sdk_missing_old_and_new_major_stop(self):
        for gma, ump in (("13.12.0", "3.1.0"), ("14.0.0", "3.1.0"),
                         ("13.13.0", "3.0.0"), ("13.13.0", "4.0.0")):
            with self.subTest(gma=gma, ump=ump), self.assertRaises(ValueError):
                qa.validate_versions(f"  - Google-Mobile-Ads-SDK ({gma}):\n"
                                     f"  - GoogleUserMessagingPlatform ({ump})\n")
        with self.assertRaises(ValueError):
            qa.validate_versions("")

    def test_runner_device_debug_settings(self):
        qa.validate_settings(settings())

    def test_release_simulator_signing_and_missing_swift_debug_stop(self):
        for change in (dict(CONFIGURATION="Release"), dict(PLATFORM_NAME="iphonesimulator"),
                       dict(CODE_SIGNING_ALLOWED="YES"), dict(PRODUCT_BUNDLE_IDENTIFIER="other"),
                       dict(SWIFT_ACTIVE_COMPILATION_CONDITIONS="NOT_DEBUG")):
            with self.subTest(change=change), self.assertRaises(ValueError):
                qa.validate_settings(settings(**change))

    def test_runner_tests_debug_is_not_runner_proof(self):
        records = settings(SWIFT_ACTIVE_COMPILATION_CONDITIONS="")
        records += [{"target": "RunnerTests", "buildSettings": settings()[0]["buildSettings"]}]
        with self.assertRaises(ValueError):
            qa.validate_settings(records)

    def test_exact_three_defines(self):
        qa.validate_generated(generated())
        qa.validate_generated(generated(mode="FLUTTER_BUILD_MODE=debug\n"))
        for values in (qa.DEFINES[:-1], qa.DEFINES + ("OYNIKA_UMP_DEBUG_EEA=true",),
                       qa.DEFINES + (qa.DEFINES[0],)):
            with self.subTest(values=values), self.assertRaises(ValueError):
                qa.validate_generated(generated(values))
        with self.assertRaises(ValueError):
            qa.validate_generated(generated(mode="FLUTTER_BUILD_MODE=release\n"))

    def test_flutter_injected_metadata_is_accepted_without_allowing_arbitrary_flags(self):
        metadata = tuple(key + "=sdk-metadata" for key in qa.FLUTTER_METADATA)
        qa.validate_generated(generated(qa.DEFINES + metadata))
        for extra in ("FLUTTER_UNKNOWN=true", "OYNIKA_ADS_QA=false", "not-a-key-value"):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                qa.validate_generated(generated(qa.DEFINES + metadata + (extra,)))

    def test_native_controls_still_debug_gated(self):
        source = (ROOT / "ios/Runner/AppDelegate.swift").read_text()
        qa.validate_bridge(source)
        for old, new in (("#if DEBUG", "#if RELEASE"),
                         ("coarseLocationCollectionEnabled = false", "coarseLocationCollectionEnabled = true"),
                         ("publisherPrivacyPersonalizationState = .disabled", "publisherPrivacyPersonalizationState = .enabled"),
                         ('code: "debugOnly"', 'code: "other"')):
            with self.subTest(old=old), self.assertRaises(ValueError):
                qa.validate_bridge(source.replace(old, new))

    def test_release_method_name_is_not_compile_proof(self):
        with self.assertRaises(ValueError):
            qa.validate_executable(b"configureDeniedQa debugOnly")
        qa.validate_executable(b"binary QA privacy state unavailable candidate")

    def test_inherited_ads_flags_cannot_override_qa(self):
        env = qa.clean_environment({"DART_DEFINES": "bad", "FLUTTER_BUILD_ARGS": "--release",
            "FLUTTER_BUILD_MODE": "release", "OYNIKA_ADS_TEST_MODE": "false",
            "OYNIKA_UMP_DEBUG_EEA": "true", "XCODE_XCCONFIG_FILE": "old", "PATH": "safe"}, Path("qa.xcconfig"))
        self.assertEqual(env["PATH"], "safe")
        self.assertEqual(env["XCODE_XCCONFIG_FILE"], "qa.xcconfig")
        for key in ("DART_DEFINES", "FLUTTER_BUILD_ARGS", "FLUTTER_BUILD_MODE", "OYNIKA_UMP_DEBUG_EEA"):
            self.assertNotIn(key, env)

    def test_ephemeral_config_has_only_debug_and_no_signing(self):
        self.assertIn("SWIFT_ACTIVE_COMPILATION_CONDITIONS = $(inherited) DEBUG", qa.XCCONFIG)
        self.assertIn("CODE_SIGNING_ALLOWED = NO", qa.XCCONFIG)
        self.assertNotIn("Release", qa.XCCONFIG)

    def test_screenshot_workflow_unchanged(self):
        original = subprocess.check_output(["git", "show", "HEAD:codemagic.yaml"], cwd=ROOT).decode()
        current = (ROOT / "codemagic.yaml").read_text()
        self.assertEqual(current.split("  ios-denied-qa-compile:")[0],
                         original.replace("\r\n", "\n").split("  ios-denied-qa-compile:")[0])

    def test_workflow_manual_unsigned_without_publishing(self):
        workflow = (ROOT / "codemagic.yaml").read_text().split("  ios-denied-qa-compile:")[1].split("  ios-denied-qa-testflight:")[0]
        for forbidden in ("publishing:", "triggering:", "ios_signing:", "app_store_connect:"):
            self.assertNotIn(forbidden, workflow)
        self.assertIn("flutter: 3.38.10", workflow)
        self.assertIn("max_build_duration: 25", workflow)
        self.assertIn('${CM_COMMIT:?Select the QA candidate commit}', workflow)
        self.assertNotIn("*.ipa", workflow)
        self.assertNotIn("Runner.app", workflow)

    def test_candidate_uses_official_test_unit(self):
        self.assertIn(qa.TEST_UNIT, (ROOT / "lib/core/ads/ios_denied_qa.dart").read_text())
        self.assertIn("unit != iosQaInterstitialUnit", (ROOT / "lib/core/ads/google_ads_backend.dart").read_text())
        source = (ROOT / "lib/core/ads/ad_units.dart").read_text()
        self.assertIn("release && !testMode && !qa", source)
        self.assertIn(qa.TEST_UNIT, source)

    def exercise_main(self, *, marker=True, gma="13.13.0"):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for relative in ("ios/Runner/AppDelegate.swift", "lib/core/ads/ios_denied_qa.dart"):
                path = root / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text((ROOT / relative).read_text())
            commands = []

            def run(command, **kwargs):
                commands.append(command)
                self.assertTrue(kwargs.get("env", {}).get("XCODE_XCCONFIG_FILE", "").endswith("qa-only.xcconfig")
                                or command[0] == "codesign")
                text = ""
                code = 0
                if command[:2] == ["git", "rev-parse"]:
                    text = "a" * 40
                elif command[:3] == ["flutter", "--version", "--machine"]:
                    text = json.dumps({"frameworkVersion": qa.FLUTTER})
                elif command[:2] == ["pod", "install"]:
                    (root / "ios/Podfile.lock").write_text(
                        f"  - Google-Mobile-Ads-SDK ({gma}):\n  - GoogleUserMessagingPlatform (3.1.0)\n")
                elif command[0] == "xcodebuild" and "-showBuildSettings" in command:
                    text = json.dumps(settings())
                elif command[:3] == ["flutter", "build", "ios"]:
                    self.assertIn("--debug", command)
                    self.assertIn("--no-codesign", command)
                    self.assertEqual([arg for arg in command if arg.startswith("--dart-define=")],
                                     ["--dart-define=" + value for value in qa.DEFINES])
                    config = root / "ios/Flutter/Generated.xcconfig"
                    config.parent.mkdir(parents=True, exist_ok=True)
                    config.write_text(generated())
                    if "--config-only" not in command:
                        bundle = root / "build/ios/iphoneos/Runner.app"
                        bundle.mkdir(parents=True)
                        (bundle / "Runner").write_bytes(b"launch stub")
                        (bundle / "Runner.debug.dylib").write_bytes(
                            b"QA privacy state unavailable" if marker else b"configureDeniedQa debugOnly")
                elif command[0] == "lipo":
                    text = "arm64\n"
                elif command[0] == "codesign":
                    text = "code object is not signed at all"
                    code = 1
                kwargs["stdout"].write(text)
                return subprocess.CompletedProcess(command, code)

            with patch.object(qa.platform, "system", return_value="Darwin"), \
                 patch.object(qa.subprocess, "run", side_effect=run), \
                 patch.object(sys, "argv", ["helper", "--root", str(root), "--source-commit", "a" * 40]):
                result = qa.main()
            report = json.loads((root / "build/ios_denied_qa_compile/report.json").read_text())
            return result, report, commands

    def test_mocked_orchestration_unsigned_device_compile_and_artifacts(self):
        result, report, commands = self.exercise_main()
        self.assertEqual(result, 0)
        self.assertEqual(report["status"], "PASS")
        self.assertFalse(report["runtime_verified"])
        self.assertFalse(report["published"])
        self.assertIn("Runner.debug.dylib", report["native_images_checked"])
        self.assertFalse(any(command[:3] == ["flutter", "build", "ipa"] for command in commands))

    def test_missing_compiled_debug_branch_produces_failure_artifact(self):
        result, report, _ = self.exercise_main(marker=False)
        self.assertEqual(result, 1)
        self.assertEqual(report["status"], "FAIL")
        self.assertIn("DEBUG-only bridge marker", report["error"])

    def test_unsupported_sdk_fails_before_actual_compilation(self):
        result, report, commands = self.exercise_main(gma="14.0.0")
        self.assertEqual(result, 1)
        self.assertEqual(report["status"], "FAIL")
        self.assertFalse(any(command[:3] == ["flutter", "build", "ios"]
                             and "--config-only" not in command for command in commands))


if __name__ == "__main__":
    unittest.main()
