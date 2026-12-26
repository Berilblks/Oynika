"""Portable Release QA security checks; never builds, signs, or uploads."""

import base64
import importlib.util
import json
from pathlib import Path
import plistlib
import re
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET
import zipfile
from datetime import datetime, timedelta

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tool"))
spec = importlib.util.spec_from_file_location("tfqa", ROOT / "tool/ios_testflight_qa.py")
qa = importlib.util.module_from_spec(spec)
spec.loader.exec_module(qa)
sys.path.pop(0)


# Existing public AdMob identity; signing team below is synthetic only.
APP = plistlib.loads((ROOT / "ios/Runner/Info.plist").read_bytes())["GADApplicationIdentifier"]
TEAM = "A" * 10


def env():
    return {"OYNIKA_QA_BUILD_NUMBER": "1", "OYNIKA_QA_VERSION": "1.0.0", "OYNIKA_QA_APPLE_TEAM_ID": TEAM}


def export():
    return {**qa.EXPORT, "method": "app-store-connect", "teamID": TEAM,
            "provisioningProfiles": {qa.BUNDLE: "synthetic-qa-profile"}}


def settings():
    return [{"target": "Runner", "buildSettings": {
        "CONFIGURATION": qa.CONFIGURATION, "PLATFORM_NAME": "iphoneos",
        "PRODUCT_BUNDLE_IDENTIFIER": qa.BUNDLE, "DEVELOPMENT_TEAM": TEAM,
        "FLUTTER_BUILD_MODE": "release",
        "SWIFT_ACTIVE_COMPILATION_CONDITIONS": "OYNIKA_INTERNAL_ADS_QA",
        "INFOPLIST_FILE": "Runner/Info-AdsQA.plist", "CODE_SIGN_IDENTITY": "Apple Distribution"}}]


def baseline():
    reviewed = json.loads((ROOT / "tool/fixtures/ios_build7_keychain_baseline.json").read_text())
    original_team = reviewed["signed_entitlements"]["com.apple.developer.team-identifier"]
    return json.loads(json.dumps(reviewed).replace(original_team, TEAM))


def write_source(root):
    (root / "ios/Runner").mkdir(parents=True, exist_ok=True)
    fixture = root / "tool/fixtures/ios_build7_keychain_baseline.json"
    fixture.parent.mkdir(parents=True, exist_ok=True)
    fixture.write_text(json.dumps(baseline()))
    for name in ("Info.plist", "Info-AdsQA.plist"):
        (root / "ios/Runner" / name).write_bytes((ROOT / "ios/Runner" / name).read_bytes())


class TestflightQaTests(unittest.TestCase):
    def test_existing_identity_reused_and_obsolete_override_rejected(self):
        self.assertEqual(qa.existing_app_id(ROOT), APP)
        self.assertEqual(qa.validate_inputs(env(), APP), (APP, "1", TEAM))
        for bad in ("", "missing", "ca-app-pub-3940256099942544~1458002511"):
            with self.subTest(value=bad), self.assertRaises(ValueError):
                qa.validate_inputs(env(), bad)
        with self.assertRaisesRegex(ValueError, "obsolete"):
            qa.validate_inputs({**env(), "OYNIKA_QA_ADMOB_APP_ID": APP}, APP)

    def test_qa_build_number_and_team_are_explicit(self):
        for key in ("OYNIKA_QA_BUILD_NUMBER", "OYNIKA_QA_APPLE_TEAM_ID"):
            for value in ("", "0", "../file", "value\nSETTING=bad"):
                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    qa.validate_inputs({**env(), key: value}, APP)

    def test_marketing_version_requires_explicit_approval_input_without_source_bump(self):
        for value in ("", "latest", "1.0.0+8", "01.0.0", "1.0.0\nSETTING=bad"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                qa.validate_inputs({**env(), "OYNIKA_QA_VERSION": value}, APP)
        qa.validate_inputs({**env(), "OYNIKA_QA_VERSION": "1.0.1"}, APP)

    def test_missing_build_number_stops_before_any_process_or_certificate_operation(self):
        with tempfile.TemporaryDirectory() as path, patch.object(qa.os, "environ", {}), \
             patch.object(sys, "argv", ["helper", "--root", path, "--source-commit", "a" * 40]), \
             patch.object(qa.subprocess, "run") as commands:
            write_source(Path(path))
            self.assertEqual(qa.main(), 1)
            commands.assert_not_called()
            report = json.loads((Path(path) / "build/ios_testflight_qa/report.json").read_text())
            self.assertEqual(report["status"], "FAIL")
            self.assertFalse(report["uploaded"])
            diagnostic = json.loads((Path(path) / "build/ios_testflight_qa/entitlements-summary.json").read_text())
            self.assertEqual(diagnostic["status"], "NOT_RUN")
            self.assertEqual(diagnostic["failed_stage"], "preflight")
            self.assertIsNone(diagnostic["signed_application"])
            self.assertIsNone(diagnostic["rejected"])
            self.assertFalse((Path(path) / "build/ios_testflight_qa/verified-qa.ipa").exists())

    def test_export_internal_only_local_destination_and_qa_profile(self):
        qa.validate_export(export(), TEAM)
        for change in ({"testFlightInternalTestingOnly": False}, {"destination": "upload"},
                       {"manageAppVersionAndBuildNumber": True}, {"method": "ad-hoc"},
                       {"teamID": "B" * 10}, {"provisioningProfiles": {"com.oynika.other": "profile"}}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                qa.validate_export({**export(), **change}, TEAM)

    def test_runner_release_qa_native_flag_isolated(self):
        qa.validate_settings(settings(), APP, TEAM)
        for key, value in (("CONFIGURATION", "Release"), ("PRODUCT_BUNDLE_IDENTIFIER", "com.oynika.other"),
                           ("PLATFORM_NAME", "iphonesimulator"), ("FLUTTER_BUILD_MODE", "debug"),
                           ("SWIFT_ACTIVE_COMPILATION_CONDITIONS", "DEBUG OYNIKA_INTERNAL_ADS_QA"),
                           ("SWIFT_ACTIVE_COMPILATION_CONDITIONS", ""),
                           ("INFOPLIST_FILE", "Runner/Info.plist"), ("CODE_SIGN_IDENTITY", "iPhone Developer"),
                           ("CODE_SIGN_IDENTITY", "Apple Development"), ("CODE_SIGN_IDENTITY", "")):
            records = settings(); records[0]["buildSettings"][key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                qa.validate_settings(records, APP, TEAM)

    def test_flavor_and_exact_qa_defines_with_framework_metadata(self):
        def generated(values):
            return "DART_DEFINES=" + ",".join(base64.b64encode(v.encode()).decode() for v in values)
        values = qa.DEFINES + ("FLUTTER_APP_FLAVOR=iosAdsQa", "FLUTTER_VERSION=3.38.10")
        qa.validate_defines(generated(values))
        for bad in (qa.DEFINES, values[:-2], values + ("OYNIKA_UMP_DEBUG_EEA=true",),
                    values + ("OYNIKA_ADS_QA=false",), tuple(v for v in values if v != "OYNIKA_ADS_TEST_MODE=true")):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                qa.validate_defines(generated(bad))

    def test_archive_identity_and_admob_configuration(self):
        info = {"CFBundleIdentifier": qa.BUNDLE, "CFBundleDisplayName": "Oynika",
            "CFBundleShortVersionString": "1.0.0", "CFBundleVersion": "1", "GADApplicationIdentifier": APP,
            "OynikaInternalAdsQA": True, "OynikaQaConfiguration": qa.CONFIGURATION, "OynikaAdsBuildVariant": "internalTestflightQa",
            "GADDelayAppMeasurementInit": True, "NSUserTrackingUsageDescription": "usage"}
        qa.validate_info(info, APP, "1", "1.0.0")
        for key in ("CFBundleIdentifier", "GADApplicationIdentifier", "OynikaInternalAdsQA", "OynikaQaConfiguration"):
            bad = dict(info); bad.pop(key)
            with self.subTest(key=key), self.assertRaises(ValueError):
                qa.validate_info(bad, APP, "1", "1.0.0")

    def test_new_shared_containers_debug_and_unexpected_identity_forbidden(self):
        reference = baseline()
        valid = dict(reference["signed_entitlements"])
        profile = reference["profile"]
        qa.compare_entitlements(valid, profile, TEAM, reference)
        for change in ({"get-task-allow": True}, {"application-identifier": TEAM + ".com.oynika.other"},
                       {"com.apple.security.application-groups": ["group.production"]},
                       {"com.apple.developer.icloud-container-identifiers": ["iCloud.production"]},
                       {"keychain-access-groups": [TEAM + ".com.oynika.other"]},
                       {"keychain-access-groups": [TEAM + ".*"]},
                       {"keychain-access-groups": [TEAM + ".com.oynika.app", "com.apple.token"]}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                qa.compare_entitlements({**valid, **change}, profile, TEAM, reference)
        # Profile token/wildcard permission does not add either to the signed app.
        result = qa.compare_entitlements(valid, profile, TEAM, reference)
        self.assertTrue(result["profile_standard_token_permission"])
        self.assertFalse(result["signed_app_claims_token"])

    def test_existing_xcode_configurations_scheme_and_production_plist_unchanged(self):
        current = (ROOT / "ios/Runner.xcodeproj/project.pbxproj").read_text()
        old = subprocess.check_output(["git", "show", "HEAD:ios/Runner.xcodeproj/project.pbxproj"], cwd=ROOT).decode()
        configs = re.findall(r'\t\t([0-9A-F]{24}) /\* (Debug|Release|Profile) \*/ = \{\s*isa = XCBuildConfiguration;.*?\n\t\t\};', old, re.S)
        for identifier, label in configs:
            pattern = r'\t\t' + identifier + r' /\* ' + label + r' \*/ = \{.*?\n\t\t\};'
            self.assertEqual(re.search(pattern, old, re.S)[0], re.search(pattern, current, re.S)[0])
        for path in ("ios/Runner/Info.plist", "ios/Runner.xcodeproj/xcshareddata/xcschemes/Runner.xcscheme",
                     "lib/core/ads/ad_units.dart", "pubspec.yaml"):
            old = subprocess.check_output(["git", "show", "HEAD:" + path], cwd=ROOT)
            self.assertEqual(old.replace(b"\r\n", b"\n"), (ROOT / path).read_bytes().replace(b"\r\n", b"\n"))

    def test_qa_plist_reuses_existing_app_and_ump_adding_only_variant_markers(self):
        info = plistlib.loads((ROOT / "ios/Runner/Info-AdsQA.plist").read_bytes())
        production = plistlib.loads((ROOT / "ios/Runner/Info.plist").read_bytes())
        expected = {**production, "OynikaInternalAdsQA": True,
                    "OynikaQaConfiguration": "$(CONFIGURATION)", "OynikaAdsBuildVariant": "internalTestflightQa"}
        self.assertEqual(info, expected)
        self.assertEqual(info["GADApplicationIdentifier"], APP)
        self.assertEqual(info["CFBundleDisplayName"], "Oynika")
        scheme = ET.parse(ROOT / "ios/Runner.xcodeproj/xcshareddata/xcschemes/iosAdsQa.xcscheme").getroot()
        self.assertEqual(scheme.find("ArchiveAction").get("buildConfiguration"), qa.CONFIGURATION)
        config = (ROOT / "ios/Flutter/Release-iosAdsQa.xcconfig").read_text()
        self.assertNotIn("QaAds.generated.xcconfig", config)
        self.assertIn("OYNIKA_INTERNAL_ADS_QA", config)
        self.assertNotIn(" DEBUG", config)
        self.assertNotIn("/ios/Flutter/QaAds.generated.xcconfig", (ROOT / ".gitignore").read_text())

    def test_qa_configurations_are_bound_to_the_correct_project_and_targets(self):
        project = (ROOT / "ios/Runner.xcodeproj/project.pbxproj").read_text()
        for list_id, expected in (("97C146E91CF9000F007C117D", "AC3300000000000000000001"),
                                  ("97C147051CF9000F007C117D", "AC3300000000000000000002"),
                                  ("331C8087294A63A400263BE5", "AC3300000000000000000003")):
            block = re.search(r'\t\t' + list_id + r' /\* Build configuration list[^\n]+\*/ = \{.*?\n\t\t\};', project, re.S)[0]
            self.assertEqual(re.findall(r'(AC330000000000000000000[123]) /\* Release-iosAdsQa \*/', block), [expected])
        runner = re.search(r'AC3300000000000000000002 /\* Release-iosAdsQa \*/ = \{.*?\n\t\t\};', project, re.S)[0]
        self.assertIn("baseConfigurationReference = AC3300000000000000000004", runner)
        self.assertIn("PRODUCT_BUNDLE_IDENTIFIER = com.oynika.app;", runner)

    def test_existing_workflows_unchanged_and_qa_cannot_publish(self):
        import yaml
        old = yaml.safe_load(subprocess.check_output(["git", "show", "HEAD:codemagic.yaml"], cwd=ROOT))
        current = yaml.safe_load((ROOT / "codemagic.yaml").read_text())
        from tool.test_ios_qa_runtime import expected_workflow
        for name, config in old["workflows"].items():
            if name != "ios-denied-qa-testflight":
                self.assertEqual(expected_workflow(name, config), current["workflows"][name])
            else:
                self.assertEqual({k:v for k,v in config.items() if k != "artifacts"},
                                 {k:v for k,v in current["workflows"][name].items() if k != "artifacts"})
                self.assertEqual(set(current["workflows"][name]["artifacts"]),
                                 set(config["artifacts"]) | {"build/ios_testflight_qa/entitlements-summary.json"})
        config = current["workflows"]["ios-denied-qa-testflight"]
        self.assertNotIn("triggering", config)
        self.assertNotIn("publishing", config)
        self.assertEqual(config["environment"]["ios_signing"], {"distribution_type": "app_store", "bundle_identifier": qa.BUNDLE})
        self.assertEqual(config["artifacts"][0], "build/ios_testflight_qa/verified-qa.ipa")

    def test_native_release_gate_and_missing_dart_capability_fail_closed(self):
        source = (ROOT / "ios/Runner/AppDelegate.swift").read_text()
        self.assertIn('isTestflightQaArtifact && !testflightQaCapabilityGranted { return "unknown:0" }', source)
        for method in ("testflightQaCapability", "configureTestflightQa"):
            branch = re.search(r'if call.method == "' + method + r'" \{\s*#if OYNIKA_INTERNAL_ADS_QA(.*?)#else(.*?)#endif', source, re.S)
            self.assertIsNotNone(branch)
            self.assertIn('code: "qaUnavailable"', branch[2])
        self.assertIn('"Release-iosAdsQa"', source)
        self.assertIn('"GADApplicationIdentifier"', source)
        self.assertIn('"configureDeniedQa" {\n            #if DEBUG', source)
        backend = (ROOT / "lib/core/ads/google_ads_backend.dart").read_text()
        self.assertIn("!testflightQaIntent && deniedQaEnabled", backend)
        self.assertIn("unit != iosQaInterstitialUnit", backend)

    def exercise_build(self, *, unsafe_export=False, marker=True, signed_groups=None, profile_groups=None, extraction_error=False):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            write_source(root)
            (root / "ios/Flutter").mkdir(parents=True)
            commands = []
            entitlements = dict(baseline()["signed_entitlements"])
            if signed_groups is not None:
                entitlements["keychain-access-groups"] = signed_groups

            def run(command, **kwargs):
                commands.append(command)
                text = ""
                if command[:2] == ["git", "rev-parse"]:
                    text = "a" * 40
                elif command[:3] == ["flutter", "--version", "--machine"]:
                    text = json.dumps({"frameworkVersion": qa.FLUTTER})
                elif command[:3] == ["flutter", "build", "ios"]:
                    self.assertIn("--config-only", command)
                    values = qa.DEFINES + ("FLUTTER_APP_FLAVOR=iosAdsQa",)
                    (root / "ios/Flutter/Generated.xcconfig").write_text("DART_DEFINES=" + ",".join(
                        base64.b64encode(v.encode()).decode() for v in values))
                elif command[:2] == ["pod", "install"]:
                    (root / "ios/Podfile.lock").write_text(
                        "  - Google-Mobile-Ads-SDK (13.13.0):\n  - GoogleUserMessagingPlatform (3.1.0)\n")
                elif command[:2] == ["xcode-project", "use-profiles"]:
                    path = Path(command[command.index("--export-options-plist") + 1])
                    options = export()
                    if unsafe_export:
                        options["destination"] = "upload"
                    path.write_bytes(plistlib.dumps(options))
                elif command[0] == "xcodebuild":
                    text = json.dumps(settings())
                elif command[:3] == ["flutter", "build", "ipa"]:
                    self.assertIn("--release", command)
                    self.assertEqual(command[command.index("--flavor") + 1], "iosAdsQa")
                    self.assertNotIn("--debug", command)
                    path = root / "build/ios/ipa/test.ipa"
                    path.parent.mkdir(parents=True)
                    info = {"CFBundleIdentifier": qa.BUNDLE, "CFBundleDisplayName": "Oynika",
                        "CFBundleShortVersionString": "1.0.0", "CFBundleVersion": "1",
                        "GADApplicationIdentifier": APP, "OynikaInternalAdsQA": True,
                        "OynikaQaConfiguration": qa.CONFIGURATION, "OynikaAdsBuildVariant": "internalTestflightQa", "GADDelayAppMeasurementInit": True,
                        "NSUserTrackingUsageDescription": "usage"}
                    with zipfile.ZipFile(path, "w") as archive:
                        prefix = "Payload/Runner.app/"
                        archive.writestr(prefix + "Info.plist", plistlib.dumps(info))
                        archive.writestr(prefix + "Runner", b"TestFlight QA privacy state unavailable" if marker else b"wrong branch")
                        archive.writestr(prefix + "PrivacyInfo.xcprivacy", plistlib.dumps({}))
                        for bundle, version in (("GoogleMobileAdsResources.bundle", "13.13.0"),
                                                ("UserMessagingPlatformResources.bundle", "3.1.0")):
                            archive.writestr(prefix + bundle + "/Info.plist", plistlib.dumps({"CFBundleShortVersionString": version}))
                            archive.writestr(prefix + bundle + "/PrivacyInfo.xcprivacy", plistlib.dumps({}))
                elif command[0] == "ditto":
                    with zipfile.ZipFile(command[3]) as archive:
                        archive.extractall(command[4])  # synthetic, local fixture only
                elif command[:2] == ["codesign", "-d"]:
                    return subprocess.CompletedProcess(command, 0, stdout=plistlib.dumps(entitlements))
                elif command[0] == "security":
                    if extraction_error:
                        raise subprocess.CalledProcessError(1, command)
                    profile = baseline()["profile"]
                    profile["ExpirationDate"] = datetime.now() + timedelta(days=30)
                    if profile_groups is not None:
                        profile["Entitlements"]["keychain-access-groups"] = profile_groups
                    return subprocess.CompletedProcess(command, 0, stdout=plistlib.dumps(profile))
                if "stdout" in kwargs:
                    kwargs["stdout"].write(text)
                return subprocess.CompletedProcess(command, 0, stdout=b"")

            with patch.object(qa.os, "environ", env()), patch.object(qa.platform, "system", return_value="Darwin"), \
                 patch.object(sys, "argv", ["helper", "--root", directory, "--source-commit", "a" * 40]), \
                 patch.object(qa.subprocess, "run", side_effect=run):
                result = qa.main()
            output = root / "build/ios_testflight_qa"
            report = json.loads((output / "report.json").read_text())
            diagnostics = json.loads((output / "entitlements-summary.json").read_text())
            return result, report, commands, (output / "verified-qa.ipa").exists(), diagnostics

    def test_mocked_signed_internal_only_artifact_is_not_uploaded(self):
        result, report, commands, exists, diagnostics = self.exercise_build()
        self.assertEqual(result, 0)
        self.assertTrue(exists)
        self.assertTrue(report["signed"])
        self.assertTrue(report["internal_only_export"])
        self.assertEqual(diagnostics["status"], "PASS")
        self.assertTrue(diagnostics["comparison"]["access_preserved"])
        self.assertFalse(report["uploaded"])
        self.assertFalse(report["runtime_verified"])
        self.assertFalse(any(command[0] in ("app-store-connect", "xcrun", "altool") for command in commands))

    def test_unsafe_export_stops_before_archive(self):
        result, report, commands, exists, _ = self.exercise_build(unsafe_export=True)
        self.assertEqual(result, 1)
        self.assertFalse(exists)
        self.assertFalse(any(command[:3] == ["flutter", "build", "ipa"] for command in commands))
        self.assertIn("destination", report["error"])

    def test_wrong_native_branch_does_not_become_a_verified_artifact(self):
        result, report, _, exists, _ = self.exercise_build(marker=False)
        self.assertEqual(result, 1)
        self.assertFalse(exists)
        self.assertIn("native branch missing", report["error"])

    def test_signed_rejection_preserves_both_summaries_and_completed_stage_results(self):
        result, report, _, exists, diagnostics = self.exercise_build(
            signed_groups=[TEAM + ".com.oynika.app", "com.apple.token"])
        self.assertEqual(result, 1)
        self.assertFalse(exists)
        self.assertTrue(report["signed"])
        self.assertTrue(report["signature_verified"])
        self.assertTrue(report["internal_only_export"])
        self.assertFalse(report["entitlements_verified"])
        self.assertEqual(report["failed_stage"], "signed-application")
        self.assertEqual(report["rejected_entitlement"]["value"], "com.apple.token")
        self.assertEqual(diagnostics["status"], "FAIL")
        self.assertIsNotNone(diagnostics["signed_application"])
        self.assertIsNotNone(diagnostics["provisioning_profile"])
        self.assertEqual(diagnostics["rejected"]["value"], "com.apple.token")

    def test_profile_rejection_has_distinct_stage_and_exact_bounded_value(self):
        result, report, _, exists, diagnostics = self.exercise_build(profile_groups=["FOREIGN123.*"])
        self.assertEqual(result, 1)
        self.assertFalse(exists)
        self.assertEqual(report["failed_stage"], "provisioning-profile")
        self.assertEqual(diagnostics["rejected"]["value"], "FOREIGN123.*")
        self.assertTrue(report["signed"])

    def test_profile_extraction_error_still_writes_partial_diagnostic_artifact(self):
        result, report, _, exists, diagnostics = self.exercise_build(extraction_error=True)
        self.assertEqual(result, 1)
        self.assertFalse(exists)
        self.assertEqual(report["failed_stage"], "profile-entitlements-extraction")
        self.assertEqual(diagnostics["status"], "FAIL")
        self.assertIsNotNone(diagnostics["signed_application"])
        self.assertIsNone(diagnostics["provisioning_profile"])
        self.assertIsNone(diagnostics["rejected"])


class StandardQaPublishingTests(unittest.TestCase):
    def config(self):
        import yaml
        return yaml.safe_load((ROOT / "codemagic.yaml").read_text())["workflows"]["ios-denied-qa-testflight-build-upload"]

    def test_existing_workflows_are_preserved_and_only_one_is_added(self):
        import yaml
        old = yaml.safe_load(subprocess.check_output(["git", "show", "HEAD:codemagic.yaml"], cwd=ROOT))["workflows"]
        current = yaml.safe_load((ROOT / "codemagic.yaml").read_text())["workflows"]
        added = "ios-denied-qa-testflight-build-upload"
        self.assertEqual(set(current), set(old) | {added})
        for name, value in old.items():
            if name != added: self.assertEqual(current[name], value)

    def test_standard_workflow_reuses_successful_signing_and_verified_export(self):
        import yaml
        workflows = yaml.safe_load((ROOT / "codemagic.yaml").read_text())["workflows"]
        config = self.config()
        self.assertEqual(config["environment"], workflows["ios-denied-qa-testflight"]["environment"])
        self.assertEqual(config["artifacts"], workflows["ios-denied-qa-testflight"]["artifacts"])
        self.assertEqual(config["integrations"], {"app_store_connect": "Oynika Codemagic API"})
        self.assertEqual(config["publishing"], {"app_store_connect": {
            "auth": "integration", "submit_to_testflight": False, "submit_to_app_store": False}})
        self.assertNotIn("triggering", config)
        script = config["scripts"][0]["script"]
        self.assertIn('python3 tool/ios_testflight_qa.py --root "$CM_BUILD_DIR" --source-commit "${CM_COMMIT:?Select the QA candidate commit}"', script)
        for forbidden in ("curl", "ios_qa_upload", "ios_qa_runtime", "ios_qa_apple_diagnostic", "pip install", "--beta-group"):
            self.assertNotIn(forbidden, script)
        self.assertEqual(qa.EXPORT, {"testFlightInternalTestingOnly": True, "destination": "export", "manageAppVersionAndBuildNumber": False})
        self.assertEqual(set(qa.DEFINES), {"OYNIKA_ADS_QA=true", "OYNIKA_ADS_TEST_MODE=true", "OYNIKA_IOS_TESTFLIGHT_QA=true"})
        self.assertEqual(qa.UNIT, "ca-app-pub-3940256099942544/4411468910")

    def exercise_preflight(self, *, approved=True, branch="qa/ios-denied-ads", trigger="api", workflow="ios-denied-qa-testflight-build-upload", helper_ok=True):
        import os
        import shutil
        bash = Path("C:/Program Files/Git/bin/bash.exe") if os.name == "nt" else Path(shutil.which("bash"))
        self.assertTrue(bash.is_file())
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            artifact = root / "build/ios_testflight_qa/verified-qa.ipa"
            artifact.parent.mkdir(parents=True); artifact.write_bytes(b"stale")
            env = {**os.environ, "CM_BUILD_DIR": root.as_posix(), "CM_BRANCH": branch,
                   "CM_WORKFLOW_NAME": workflow, "CM_TRIGGER_SOURCE": trigger, "CM_COMMIT": "a" * 40,
                   "OYNIKA_QA_VERSION": "1.0.1", "OYNIKA_QA_BUILD_NUMBER": "8",
                   "OYNIKA_QA_OWNER_TESTFLIGHT_APPROVED": "1.0.1(8)" if approved else "1.0.1(7)"}
            body = '''python3() {
  printf called > "$CM_BUILD_DIR/build-called"
  ''' + ('printf fresh > "$CM_BUILD_DIR/build/ios_testflight_qa/verified-qa.ipa"' if helper_ok else 'printf partial > "$CM_BUILD_DIR/build/ios_testflight_qa/verified-qa.ipa"; return 1') + '''
}
'''
            script = root / "preflight.sh"
            script.write_text(body + self.config()["scripts"][0]["script"] + '\nprintf publish > "$CM_BUILD_DIR/publisher-called"\n', encoding="utf-8")
            result = subprocess.run([str(bash), "--noprofile", "--norc", script.as_posix()], env=env, capture_output=True, timeout=30)
            return result.returncode, (root / "build-called").exists(), (root / "publisher-called").exists(), artifact.read_bytes() if artifact.exists() else None

    def test_owner_approval_allows_fresh_build_then_publishing(self):
        code, called, publisher, artifact = self.exercise_preflight()
        self.assertEqual(code, 0); self.assertTrue(called); self.assertTrue(publisher); self.assertEqual(artifact, b"fresh")

    def test_unapproved_or_wrong_scope_stops_before_build_and_discards_stale_ipa(self):
        for options in ({"approved": False}, {"branch": "main"}, {"trigger": "webhook"}, {"workflow": "ios-denied-qa-upload"}):
            code, called, publisher, artifact = self.exercise_preflight(**options)
            self.assertNotEqual(code, 0); self.assertFalse(called); self.assertFalse(publisher); self.assertIsNone(artifact)

    def test_failed_build_never_reaches_publishing_or_leaves_stale_ipa(self):
        code, called, publisher, artifact = self.exercise_preflight(helper_ok=False)
        self.assertNotEqual(code, 0); self.assertTrue(called); self.assertFalse(publisher); self.assertIsNone(artifact)


if __name__ == "__main__":
    unittest.main()
