"""Security/resource contracts portable on Windows; not a native iOS build."""

from pathlib import Path
import plistlib
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]


class ReleaseBlockerTests(unittest.TestCase):
    def test_runner_manifest_declares_app_only_user_defaults_reason(self):
        manifest = plistlib.loads((ROOT / "ios/Runner/PrivacyInfo.xcprivacy").read_bytes())
        self.assertEqual(manifest["NSPrivacyAccessedAPITypes"], [{
            "NSPrivacyAccessedAPIType": "NSPrivacyAccessedAPICategoryUserDefaults",
            "NSPrivacyAccessedAPITypeReasons": ["CA92.1"],
        }])

    def test_runner_manifest_does_not_claim_sdk_tracking_or_collection_is_absent(self):
        manifest = plistlib.loads((ROOT / "ios/Runner/PrivacyInfo.xcprivacy").read_bytes())
        for key in ("NSPrivacyTracking", "NSPrivacyTrackingDomains", "NSPrivacyCollectedDataTypes"):
            self.assertNotIn(key, manifest)

    def test_manifest_is_in_runner_group_and_runner_resources(self):
        project = (ROOT / "ios/Runner.xcodeproj/project.pbxproj").read_text()
        file_ref = re.search(r'(\w{24}) /\* PrivacyInfo.xcprivacy \*/ = \{isa = PBXFileReference;', project)[1]
        build_ref = re.search(r'(\w{24}) /\* PrivacyInfo.xcprivacy in Resources \*/ = '
                              r'\{isa = PBXBuildFile; fileRef = ' + file_ref, project)[1]
        runner_group = re.search(r'97C146F01CF9000F007C117D /\* Runner \*/ = \{(.*?)\n\s*\};',
                                 project, re.S)[1]
        resources = re.search(r'97C146EC1CF9000F007C117D /\* Resources \*/ = \{(.*?)\n\s*\};',
                              project, re.S)[1]
        runner_target = re.search(r'97C146ED1CF9000F007C117D /\* Runner \*/ = \{(.*?)\n\s*\};',
                                  project, re.S)[1]
        self.assertIn(file_ref + " /* PrivacyInfo.xcprivacy */", runner_group)
        self.assertEqual(resources.count(build_ref + " /* PrivacyInfo.xcprivacy in Resources */"), 1)
        self.assertIn("97C146EC1CF9000F007C117D /* Resources */", runner_target)

    def test_consent_access_has_no_global_dictionary_or_foreign_domain(self):
        source = (ROOT / "ios/Runner/AppDelegate.swift").read_text()
        self.assertNotIn(".dictionaryRepresentation()", source)
        self.assertIn("defaults.persistentDomain(forName: applicationID)", source)
        self.assertIn("Bundle.main.bundleIdentifier", source)
        for key in ("IABTCF_", "IABGPP_", "IABUSPrivacy_"):
            self.assertIn('hasPrefix("' + key + '")', source)
        self.assertNotIn("globalDomain", source)
        self.assertNotIn("addSuite", source)

    def test_release_does_not_fall_back_to_debug_signing(self):
        gradle = (ROOT / "android/app/build.gradle.kts").read_text()
        self.assertNotRegex(gradle, r'signingConfig\s*=\s*signingConfigs.getByName\("debug"\)')
        self.assertRegex(gradle, r'signingConfig\s*=\s*signingConfigs.getByName\("release"\)')
        self.assertIn('dependsOn(validateReleaseSigning)', gradle)

    def test_example_has_no_passwords_or_private_key(self):
        example = (ROOT / "android/key.properties.example").read_text()
        fields = dict(line.split("=", 1) for line in example.splitlines()
                      if line and not line.startswith("#"))
        self.assertEqual(fields["storePassword"], "")
        self.assertEqual(fields["keyPassword"], "")
        self.assertEqual(fields["storeFile"], "app/upload-keystore.jks")
        self.assertNotIn("PRIVATE KEY", example)


if __name__ == "__main__":
    unittest.main()
