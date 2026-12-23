"""Keychain access preservation and profile-only Apple permission regressions."""

import copy
import importlib.util
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("keychain_validation", ROOT / "tool/ios_keychain_validation.py")
policy = importlib.util.module_from_spec(spec)
spec.loader.exec_module(policy)


class KeychainValidationTests(unittest.TestCase):
    def setUp(self):
        self.baseline = policy.load_baseline(ROOT / "tool/fixtures/ios_build7_keychain_baseline.json")
        self.signed = copy.deepcopy(self.baseline["signed_entitlements"])
        self.profile = copy.deepcopy(self.baseline["profile"])
        self.team = self.signed["com.apple.developer.team-identifier"]
        self.app = self.signed["application-identifier"]

    def compare(self):
        return policy.compare_entitlements(self.signed, self.profile, self.team, self.baseline)

    def test_reviewed_build7_has_implicit_default_and_standard_profile_token(self):
        result = self.compare()
        self.assertNotIn("keychain-access-groups", self.signed)
        self.assertEqual(result["candidate_effective_groups"], [self.app])
        self.assertTrue(result["profile_standard_token_permission"])
        self.assertFalse(result["signed_app_claims_token"])
        self.assertTrue(result["access_preserved"])

    def test_explicit_default_group_preserves_existing_implicit_access(self):
        self.signed["keychain-access-groups"] = [self.app]
        self.assertTrue(self.compare()["access_preserved"])

    def test_profile_token_does_not_authorize_new_signed_token_claim(self):
        self.signed["keychain-access-groups"] = [self.app, policy.TOKEN]
        with self.assertRaises(policy.EntitlementError) as error:
            self.compare()
        self.assertEqual(error.exception.diagnostic["stage"], "signed-application")
        self.assertEqual(error.exception.diagnostic["value"], policy.TOKEN)

    def test_token_already_in_reviewed_baseline_can_be_preserved_not_added(self):
        self.baseline["signed_entitlements"]["keychain-access-groups"] = [self.app, policy.TOKEN]
        self.signed["keychain-access-groups"] = [self.app, policy.TOKEN]
        self.assertTrue(self.compare()["signed_app_claims_token"])

    def test_profile_same_prefix_permissions_are_not_claimed_app_access(self):
        self.profile["Entitlements"]["keychain-access-groups"].append(self.team + ".other.app")
        self.assertEqual(self.compare()["candidate_effective_groups"], [self.app])
        self.signed["keychain-access-groups"] = [self.app, self.team + ".other.app"]
        with self.assertRaises(policy.EntitlementError):
            self.compare()

    def test_foreign_prefix_and_malformed_profile_wildcards_fail(self):
        for permission in ("FOREIGN123.*", self.team + ".*suffix", "*", "com.apple.other"):
            with self.subTest(permission=permission):
                self.profile["Entitlements"]["keychain-access-groups"] = [permission]
                with self.assertRaises(policy.EntitlementError) as error:
                    self.compare()
                self.assertEqual(error.exception.diagnostic["stage"], "provisioning-profile")
                self.assertEqual(error.exception.diagnostic["value"], permission)

    def test_signed_wildcard_is_always_rejected(self):
        self.signed["keychain-access-groups"] = [self.team + ".*"]
        with self.assertRaisesRegex(policy.EntitlementError, "Wildcard"):
            self.compare()

    def test_default_group_order_and_existing_extra_access_cannot_change(self):
        self.baseline["signed_entitlements"]["keychain-access-groups"] = [self.app, self.team + ".shared"]
        for claimed in ([self.app], [self.team + ".shared", self.app]):
            self.signed["keychain-access-groups"] = claimed
            with self.subTest(claimed=claimed), self.assertRaisesRegex(policy.EntitlementError, "order changed"):
                self.compare()

    def test_legacy_prefix_can_differ_from_team_when_preserved_from_baseline(self):
        prefix = "B" * 10
        legacy_app = prefix + ".com.oynika.app"
        self.baseline["signed_entitlements"]["application-identifier"] = legacy_app
        self.signed["application-identifier"] = legacy_app
        self.profile["ApplicationIdentifierPrefix"] = [prefix]
        self.profile["Entitlements"]["application-identifier"] = legacy_app
        self.profile["Entitlements"]["keychain-access-groups"] = [prefix + ".*", policy.TOKEN]
        self.assertTrue(self.compare()["access_preserved"])

    def test_unapproved_prefix_team_and_app_id_changes_fail(self):
        self.profile["ApplicationIdentifierPrefix"] = ["C" * 10]
        with self.assertRaisesRegex(policy.EntitlementError, "Prefix changed"):
            self.compare()
        self.profile = copy.deepcopy(self.baseline["profile"])
        self.signed["com.apple.developer.team-identifier"] = "C" * 10
        with self.assertRaisesRegex(policy.EntitlementError, "team mismatch"):
            self.compare()
        self.signed = copy.deepcopy(self.baseline["signed_entitlements"])
        self.signed["application-identifier"] = self.team + ".other.app"
        with self.assertRaisesRegex(policy.EntitlementError, "App ID/Prefix changed"):
            self.compare()

    def test_malformed_groups_and_new_data_sharing_remain_blocked(self):
        for claimed in ([], self.app, [None], [self.app, self.app], [self.app + "\nsecret=value"]):
            self.signed["keychain-access-groups"] = claimed
            with self.subTest(claimed=claimed), self.assertRaises(policy.EntitlementError):
                self.compare()
        self.signed = copy.deepcopy(self.baseline["signed_entitlements"])
        self.signed["com.apple.security.application-groups"] = ["group.unreviewed"]
        with self.assertRaisesRegex(policy.EntitlementError, "container access differs"):
            self.compare()

    def test_profile_authorization_is_still_required_for_baseline_app_group(self):
        self.profile["Entitlements"]["keychain-access-groups"] = [policy.TOKEN]
        with self.assertRaisesRegex(policy.EntitlementError, "not authorized"):
            self.compare()

    def test_summary_excludes_certificates_devices_and_raw_consent_values(self):
        self.profile["DeveloperCertificates"] = [b"private-certificate-sentinel"]
        self.profile["ProvisionedDevices"] = ["device-identifier-sentinel"]
        self.profile["Entitlements"]["IABTCF_TCString"] = "consent-sentinel"
        summary = json.dumps(policy.profile_summary(self.profile))
        for value in ("private-certificate-sentinel", "device-identifier-sentinel", "consent-sentinel"):
            self.assertNotIn(value, summary)
        self.assertEqual(policy.safe_value("password=value\n"), "<invalid-redacted>")
        self.assertEqual(len(policy.safe_value([self.app] * 100)), 33)

    def test_comparison_never_mutates_or_reorders_input_data(self):
        original = copy.deepcopy((self.signed, self.profile, self.baseline))
        self.compare()
        self.assertEqual((self.signed, self.profile, self.baseline), original)


if __name__ == "__main__":
    unittest.main()
