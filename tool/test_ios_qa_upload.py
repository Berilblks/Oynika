"""Local-only upload security tests. Network, Apple SDK and native commands mocked."""

import copy
from contextlib import nullcontext
from datetime import datetime, timedelta
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import plistlib
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import urllib.error
import zipfile

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tool"))
spec = importlib.util.spec_from_file_location("upload", ROOT / "tool/ios_qa_upload.py")
qa = importlib.util.module_from_spec(spec)
spec.loader.exec_module(qa)
sys.path.pop(0)


def env():
    return {"CM_BRANCH": qa.BRANCH, "CM_WORKFLOW_NAME": "ios-denied-qa-upload", "CM_TRIGGER_SOURCE": "api",
            "CM_PROJECT_ID": "a" * 24, "OYNIKA_QA_VERSION": qa.VERSION, "OYNIKA_QA_BUILD_NUMBER": qa.NUMBER,
            "OYNIKA_QA_IPA_SHA256": qa.SHA256, "OYNIKA_CODEMAGIC_API_TOKEN": "synthetic-secret-sentinel",
            "OYNIKA_QA_APPLE_TEAM_ID": "MD4K9HY4UP", "OYNIKA_QA_APP_STORE_APPLE_ID": "1234567890",
            "APP_STORE_CONNECT_KEY_IDENTIFIER": "synthetic-key-id", "APP_STORE_CONNECT_ISSUER_ID": "synthetic-issuer",
            "APP_STORE_CONNECT_PRIVATE_KEY": "synthetic-private-key-sentinel", "PATH": "safe-path"}


def metadata():
    return {"data": {"id": qa.BUILD_ID, "app_id": "a" * 24, "status": "finished", "commit": {"hash": qa.SOURCE},
                     "branch": qa.BRANCH, "workflow": {"id": "ios-denied-qa-testflight"}, "artifacts": [
                         {"name": name, "size_in_bytes": qa.SIZE if name.endswith(".ipa") else 10,
                          "type": "ipa" if name.endswith(".ipa") else "glob_matched",
                          "short_lived_download_url": "https://api.codemagic.io/artifacts/" + name}
                         for name in ("verified-qa.ipa", "report.json", "entitlements-summary.json")]}}


def proofs():
    baseline = qa.load_baseline(ROOT / "tool/fixtures/ios_build7_keychain_baseline.json")
    ent, profile = baseline["signed_entitlements"], baseline["profile"]
    report = {k: True for k in ("signed", "signature_verified", "entitlements_verified", "internal_only_export",
                               "ipa_exported", "export_options_verified")}
    report.update(status="PASS", stage="verified-artifact", source_commit=qa.SOURCE, uploaded=False,
                  bundle=qa.BUNDLE, version=qa.VERSION, build=qa.NUMBER, test_unit=qa.UNIT, inspector=False,
                  dart_defines=list(qa.DEFINES), native_sdks=qa.SDKS,
                  runner_settings={"CONFIGURATION": qa.CONFIGURATION, "FLUTTER_BUILD_MODE": "release",
                                   "PLATFORM_NAME": "iphoneos", "PRODUCT_BUNDLE_IDENTIFIER": qa.BUNDLE,
                                   "INFOPLIST_FILE": "Runner/Info-AdsQA.plist",
                                   "SWIFT_ACTIVE_COMPILATION_CONDITIONS": "OYNIKA_INTERNAL_ADS_QA"})
    diag = {"status": "PASS", "stage": "entitlements-verified", "source_commit": qa.SOURCE,
            "rejected": None, "failed_stage": None,
            "signed_application": qa.selected_summary(ent), "provisioning_profile": qa.profile_summary(profile),
            "comparison": qa.compare_entitlements(ent, profile, "MD4K9HY4UP", baseline)}
    return report, diag


def synthetic_ipa():
    output = io.BytesIO()
    info = {"CFBundleIdentifier": qa.BUNDLE, "CFBundleDisplayName": "Oynika", "CFBundleShortVersionString": qa.VERSION,
            "CFBundleVersion": qa.NUMBER, "GADApplicationIdentifier": qa.APP, "OynikaInternalAdsQA": True,
            "OynikaQaConfiguration": qa.CONFIGURATION, "OynikaAdsBuildVariant": "internalTestflightQa",
            "GADDelayAppMeasurementInit": True, "NSUserTrackingUsageDescription": "usage", "TFInternalTestingOnly": True}
    with zipfile.ZipFile(output, "w") as z:
        z.writestr("Payload/Runner.app/Info.plist", plistlib.dumps(info))
        z.writestr("Payload/Runner.app/Runner", b"TestFlight QA privacy state unavailable")
        z.writestr("Payload/Runner.app/PrivacyInfo.xcprivacy", b"fixture")
        for bundle, version in (("GoogleMobileAdsResources.bundle", "13.13.0"),
                                ("UserMessagingPlatformResources.bundle", "3.1.0")):
            z.writestr("Payload/Runner.app/" + bundle + "/Info.plist",
                       plistlib.dumps({"CFBundleShortVersionString": version}))
            z.writestr("Payload/Runner.app/" + bundle + "/PrivacyInfo.xcprivacy", b"fixture")
    return output.getvalue()


class UploadTests(unittest.TestCase):
    def test_reviewed_windows_hash_and_identity_are_pinned(self):
        self.assertEqual(qa.manifest(ROOT)["ipa_sha256"],
                         "65a58550806a15191046f38cf83c9f509032bac2bd1dec7efa19d75302062f4a")

    def test_missing_wrong_hash_identity_trigger_or_credentials_stop(self):
        for key in env():
            if key == "PATH":
                continue
            if key == "CM_PROJECT_ID":  # checked separately in main
                continue
            with self.subTest(key=key), self.assertRaises(ValueError):
                qa.inputs({k: v for k, v in env().items() if k != key})
        for key, value in (("CM_BRANCH", "main"), ("CM_TRIGGER_SOURCE", "webhook"),
                           ("CM_TRIGGER_SOURCE", "schedule"), ("OYNIKA_QA_VERSION", "1.0.2"),
                           ("OYNIKA_QA_BUILD_NUMBER", "9"), ("OYNIKA_QA_IPA_SHA256", "f" * 64)):
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                qa.inputs({**env(), key: value})

    def test_environment_cannot_inject_review_distribution_or_upload_options(self):
        dangerous = {"APP_STORE_CONNECT_SUBMIT_TO_TESTFLIGHT": "true", "APP_STORE_CONNECT_SUBMIT_TO_APP_STORE": "true",
                     "APP_STORE_CONNECT_BETA_GROUP_NAMES": "External", "APP_STORE_CONNECT_ALTOOL_ADDITIONAL_ARGUMENTS": "unsafe",
                     "APP_STORE_CONNECT_APP_STORE_VERSION_INFO": "unsafe", "DART_DEFINES": "unsafe",
                     "PYTHONPATH": "unsafe", "OYNIKA_CODEMAGIC_API_TOKEN": env()["OYNIKA_CODEMAGIC_API_TOKEN"]}
        clean = qa.inputs({**env(), **dangerous})[3]
        self.assertFalse(set(clean) & set(dangerous))
        self.assertIn("APP_STORE_CONNECT_PRIVATE_KEY", clean)

    def test_metadata_requires_exact_source_and_project(self):
        qa.source_artifacts(metadata(), "a" * 24)
        changes = (("id", "b" * 24), ("app_id", "b" * 24), ("status", "failed"), ("branch", "main"),
                   ("commit", {"hash": "f" * 40}), ("workflow", {"id": "production"}))
        for key, value in changes:
            m = metadata(); m["data"][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                qa.source_artifacts(m, "a" * 24)

    def test_missing_duplicate_wrong_size_or_type_artifact_stops(self):
        variants = []
        m = metadata(); m["data"]["artifacts"].pop(); variants.append(m)
        m = metadata(); m["data"]["artifacts"].append(m["data"]["artifacts"][0]); variants.append(m)
        for key, value in (("size_in_bytes", 1), ("type", "log"), ("short_lived_download_url", "http://evil.test/a")):
            m = metadata(); m["data"]["artifacts"][0][key] = value; variants.append(m)
        for m in variants:
            with self.assertRaises(ValueError):
                qa.source_artifacts(m, "a" * 24)

    def test_download_urls_forbid_secret_exfiltration(self):
        for value in ("http://api.codemagic.io/a", "https://api.codemagic.io.evil.test/a",
                      "https://user:secret@api.codemagic.io/a", "https://api.codemagic.io:8443/a",
                      "file:///tmp/a", "https://127.0.0.1/a"):
            with self.subTest(url=value), self.assertRaises(ValueError):
                qa.checked_url(value)
        with self.assertRaises(ValueError):
            qa.checked_url("https://api.codemagic.io/artifacts/a", api=True)

    def test_authenticated_metadata_does_not_follow_redirect(self):
        error = urllib.error.HTTPError("https://codemagic.io/secret", 302, "private", {"Location": "https://evil.test"}, None)
        opener = SimpleNamespace(open=lambda *a, **k: (_ for _ in ()).throw(error))
        with patch.object(qa.urllib.request, "build_opener", return_value=opener), self.assertRaisesRegex(ValueError, "302"):
            qa.fetch("https://codemagic.io/api/v3/builds/" + qa.BUILD_ID, token="secret")

    def test_download_redirect_has_no_token_header(self):
        requests = []
        class Response(io.BytesIO):
            status = 200
        def open_request(request, **kwargs):
            requests.append(request)
            if len(requests) == 1:
                raise urllib.error.HTTPError(request.full_url, 302, "private", {"Location": "https://storage.googleapis.com/a"}, None)
            return Response(b"ok")
        with patch.object(qa.urllib.request, "build_opener", return_value=SimpleNamespace(open=open_request)):
            self.assertEqual(qa.fetch("https://api.codemagic.io/artifacts/a"), b"ok")
        self.assertTrue(all(not r.headers for r in requests))

    def test_oversized_download_stops(self):
        class Response(io.BytesIO):
            status = 200
        with patch.object(qa.urllib.request, "build_opener", return_value=SimpleNamespace(open=lambda *a, **k: Response(b"abcd"))):
            with self.assertRaises(ValueError):
                qa.fetch("https://api.codemagic.io/artifacts/a", limit=3)

    def test_both_pass_reports_and_safety_evidence_required(self):
        r, d = proofs(); qa.validate_reports(r, d)
        for key in r:
            changed = copy.deepcopy(r); changed.pop(key)
            with self.subTest(key=key), self.assertRaises(ValueError):
                qa.validate_reports(changed, d)
        for key in ("status", "stage", "source_commit", "comparison"):
            changed = copy.deepcopy(d); changed.pop(key)
            with self.subTest(key=key), self.assertRaises(ValueError):
                qa.validate_reports(r, changed)

    def test_truthy_string_is_not_boolean_proof(self):
        r, d = proofs(); r["internal_only_export"] = "true"
        with self.assertRaises(ValueError): qa.validate_reports(r, d)

    def test_production_unit_or_extra_qa_define_is_rejected(self):
        r, d = proofs(); r["test_unit"] = "production"
        with self.assertRaises(ValueError): qa.validate_reports(r, d)
        r, d = proofs(); r["dart_defines"].append("OYNIKA_UMP_DEBUG_EEA=true")
        with self.assertRaises(ValueError): qa.validate_reports(r, d)

    def test_apple_json_errors_are_not_absence(self):
        for value in (b'{}', b'null', b'{"errors": []}', b'not-json', b'{"data": {}}'):
            with self.subTest(value=value), self.assertRaises((ValueError, TypeError)):
                qa.resources(value)

    def test_existing_app_then_empty_build_list_is_required(self):
        app = [{"id": "1234567890", "attributes": {"bundleId": qa.BUNDLE}}]
        calls = []
        def run(args, env):
            calls.append(args)
            return json.dumps(app if args[1] == "apps" else []).encode()
        with patch.object(qa, "command", side_effect=run): qa.assert_absent("1234567890", {})
        self.assertIn("--pre-release-version", calls[1]); self.assertIn("--build-version-number", calls[1])
        self.assertNotIn("--not-expired", calls[1])

    def test_existing_even_failed_or_expired_build_stops(self):
        app = [{"id": "1234567890", "attributes": {"bundleId": qa.BUNDLE}}]
        with patch.object(qa, "command", side_effect=[json.dumps(app).encode(), b'[{"id":"existing"}]']):
            with self.assertRaisesRegex(ValueError, "already exists"): qa.assert_absent("1234567890", {})

    def test_wrong_apple_application_stops(self):
        for data in ([], [{"id": "1234567890", "attributes": {"bundleId": "other"}}]):
            with patch.object(qa, "command", return_value=json.dumps(data).encode()), self.assertRaises(ValueError):
                qa.assert_absent("1234567890", {})

    def test_automatic_internal_group_access_is_blocked(self):
        group = lambda internal, auto: SimpleNamespace(attributes=SimpleNamespace(isInternalGroup=internal, hasAccessToAllBuilds=auto))
        qa.validate_groups([group(True, False), group(False, True)])
        qa.validate_groups([])
        for auto in (True, None, "false"):
            with self.assertRaises(ValueError): qa.validate_groups([group(True, auto)])

    def test_existing_apple_sdk_group_check_is_read_only_and_does_not_cache_or_log_keys(self):
        calls = []
        groups = SimpleNamespace(Filter=lambda **kw: kw, list=lambda query: calls.append(query) or [])
        def client(**kwargs):
            self.assertFalse(kwargs["log_requests"])
            self.assertFalse(kwargs["enable_jwt_cache"])
            self.assertEqual(kwargs["private_key"], env()["APP_STORE_CONNECT_PRIVATE_KEY"])
            return SimpleNamespace(beta_groups=groups)
        with patch.dict(sys.modules, {"codemagic.apple": SimpleNamespace(AppStoreConnectApiClient=client)}):
            qa.assert_no_automatic_distribution("1234567890", env())
        self.assertEqual(calls, [{"app": "1234567890"}])

    def verify_payload(self, *, change=None, bad_signature=False, bad_group=False, bad_hash=False):
        body = synthetic_ipa()
        baseline = qa.load_baseline(ROOT / "tool/fixtures/ios_build7_keychain_baseline.json")
        ent = copy.deepcopy(baseline["signed_entitlements"])
        profile = copy.deepcopy(baseline["profile"])
        profile["ExpirationDate"] = datetime.now() + timedelta(days=3)
        if bad_group: ent["keychain-access-groups"] = ["com.apple.token"]
        diag = proofs()[1]
        calls = []
        def run(args, env):
            calls.append(args)
            if args[0] == "ditto":
                with zipfile.ZipFile(args[3]) as z: z.extractall(args[4])
                if change:
                    p = Path(args[4]) / "Payload/Runner.app/Info.plist"
                    info = plistlib.loads(p.read_bytes()); info.update(change); p.write_bytes(plistlib.dumps(info))
                return b""
            if args[:2] == ["codesign", "--verify"]:
                if bad_signature: raise ValueError("signature failure")
                return b""
            if args[0] == "codesign": return plistlib.dumps(ent)
            if args[0] == "security": return plistlib.dumps(profile)
            self.fail("Unexpected operation")
        with tempfile.TemporaryDirectory() as directory:
            temp = Path(directory); ipa = temp / "test.ipa"; ipa.write_bytes(body)
            with patch.object(qa, "SIZE", len(body)), patch.object(qa, "SHA256", "f" * 64 if bad_hash else hashlib.sha256(body).hexdigest()), \
                    patch.object(qa, "command", side_effect=run):
                qa.validate_ipa(ipa, temp, "MD4K9HY4UP", baseline, diag, {})
        return calls

    def test_signed_internal_only_qa_payload_passes(self):
        calls = self.verify_payload()
        self.assertTrue(any(c[:2] == ["codesign", "--verify"] for c in calls))
        self.assertFalse(any(c[0] in ("flutter", "xcodebuild", "xcode-project") for c in calls))

    def test_missing_internal_only_marker_stops(self):
        with self.assertRaisesRegex(ValueError, "internal-only"): self.verify_payload(change={"TFInternalTestingOnly": False})

    def test_invalid_signature_stops(self):
        with self.assertRaises(ValueError): self.verify_payload(bad_signature=True)

    def test_new_keychain_access_stops(self):
        with self.assertRaises(ValueError): self.verify_payload(bad_group=True)

    def test_wrong_windows_hash_stops_before_native_tools(self):
        with self.assertRaisesRegex(ValueError, "Windows-approved"): self.verify_payload(bad_hash=True)

    def test_production_qa_marker_version_or_bundle_substitution_stops(self):
        for change in ({"OynikaInternalAdsQA": False}, {"CFBundleIdentifier": "other"},
                       {"CFBundleVersion": "9"}, {"CFBundleShortVersionString": "1.0.0"}):
            with self.subTest(change=change), self.assertRaises(ValueError): self.verify_payload(change=change)

    def test_subprocess_failure_never_echoes_sensitive_output(self):
        sentinel = b"PRIVATE_KEY_TOKEN_SIGNED_URL_SENTINEL"
        with patch.object(qa.subprocess, "run", return_value=subprocess.CompletedProcess([], 1, sentinel, sentinel)):
            with self.assertRaises(ValueError) as error: qa.command(["codesign"], {})
        self.assertNotIn(sentinel.decode(), str(error.exception))

    def exercise(self, *, fail=None, packed=False, archive_type="bundle"):
        r, d = proofs(); m = metadata(); body = synthetic_ipa()
        # Synthetic bytes exercise the orchestration only. Native payload rules have independent tests above.
        sha = hashlib.sha256(body).hexdigest()
        docs = {"verified-qa.ipa": body, "report.json": json.dumps(r).encode(), "entitlements-summary.json": json.dumps(d).encode()}
        if packed:
            package = io.BytesIO()
            with zipfile.ZipFile(package, "w", compression=zipfile.ZIP_DEFLATED) as z:
                for name in qa.REPORT_NAMES: z.writestr(qa.REPORT_DIRECTORY + name, docs.pop(name))
            docs["Oynika_2_artifacts.zip"] = package.getvalue()
            m["data"]["artifacts"] = [m["data"]["artifacts"][0],
                {"name": "Oynika_2_artifacts.zip", "size_in_bytes": len(package.getvalue()), "type": archive_type,
                 "short_lived_download_url": "https://api.codemagic.io/artifacts/Oynika_2_artifacts.zip"}]
        for a in m["data"]["artifacts"]: a["size_in_bytes"] = len(docs[a["name"]])
        e = env(); e["OYNIKA_QA_IPA_SHA256"] = sha
        calls = []
        def fetch(url, **kwargs):
            if "api/v3/builds" in url:
                if fail == "metadata": raise ValueError("secret-token-in-network-error")
                return json.dumps(m).encode()
            return docs[url.rsplit("/", 1)[1]]
        def check(stage):
            if fail == stage: raise ValueError("synthetic-private-key-sentinel")
        def run(args, env, **kwargs):
            calls.append((args, env)); check("upload"); return b""
        with tempfile.TemporaryDirectory() as path:
            with patch.object(sys, "argv", ["helper", "--root", path]), patch.object(qa.os, "environ", e), \
                 patch.object(qa.platform, "system", return_value="Darwin"), patch.object(qa, "manifest"), \
                 patch.object(qa, "load_baseline"), patch.object(qa, "fetch", side_effect=fetch), \
                 patch.object(qa.apple_api_diagnostics, "quiet_sdk", return_value=nullcontext()), \
                 patch.object(qa, "zip_reports", wraps=qa.zip_reports) as zip_reader, \
                 patch.object(qa, "validate_ipa", side_effect=lambda *a: check("signature")), \
                 patch.object(qa, "assert_absent", side_effect=lambda *a: check("duplicate")), \
                 patch.object(qa, "assert_no_automatic_distribution", side_effect=lambda *a: check("groups")), \
                 patch.object(qa, "command", side_effect=run), patch.object(qa, "SHA256", sha), patch.object(qa, "SIZE", len(body)):
                code = qa.main()
            if packed and archive_type in qa.REPORT_ARCHIVE_TYPES:
                self.assertEqual(zip_reader.call_count, 1)
                self.assertEqual(zip_reader.call_args.args[0], docs["Oynika_2_artifacts.zip"])
            else:
                self.assertEqual(zip_reader.call_count, 0)
            report = json.loads((Path(path) / "build/ios_qa_upload/upload-report.json").read_text())
            self.assertEqual(list((Path(path) / "build/ios_qa_upload").iterdir()),
                             [Path(path) / "build/ios_qa_upload/upload-report.json"])
        return code, report, calls

    def test_upload_only_success_never_requests_review_or_groups(self):
        code, report, calls = self.exercise()
        self.assertEqual(code, 0); self.assertTrue(report["uploaded"])
        self.assertEqual(len(calls), 1)
        args, clean = calls[0]
        self.assertEqual(args[:2], ["app-store-connect", "publish"])
        self.assertIn("--enable-package-validation", args)
        for forbidden in ("--testflight", "--app-store", "--beta-group", "--release-type"):
            self.assertNotIn(forbidden, args)
        self.assertNotIn("OYNIKA_CODEMAGIC_API_TOKEN", clean)
        self.assertFalse(report["review_requested"]); self.assertFalse(report["tester_distribution_requested"])

    def test_packaged_pass_reports_reach_same_gated_upload_without_rebuilding(self):
        code, report, calls = self.exercise(packed=True)
        self.assertEqual(code, 0)
        self.assertEqual(len(calls), 1)
        discovery = report["artifact_discovery"]
        self.assertEqual(discovery["report_match_counts"], {name: 1 for name in qa.REPORT_NAMES})
        self.assertEqual(discovery["zip_checks"][0]["status"], "PASS")
        self.assertEqual(discovery["inventory"][1]["type"], "bundle")
        self.assertEqual(discovery["zip_selection"]["status"], "PASS")
        for phase in ("download_status", "open_status", "validation_status", "report_matching_status"):
            self.assertEqual(discovery["zip_checks"][0][phase], "PASS")
        self.assertEqual(report["version"], "1.0.1"); self.assertEqual(report["build"], "8")
        self.assertNotIn("short_lived_download_url", json.dumps(report))

    def test_legacy_glob_archive_still_reaches_real_zip_reader_in_workflow(self):
        code, report, calls = self.exercise(packed=True, archive_type="glob_matched")
        self.assertEqual(code, 0); self.assertEqual(len(calls), 1)
        self.assertEqual(report["artifact_discovery"]["zip_checks"][0]["artifact_type"], "glob_matched")

    def test_unknown_archive_type_stops_workflow_before_zip_and_upload(self):
        code, report, calls = self.exercise(packed=True, archive_type="directory")
        self.assertEqual(code, 1); self.assertEqual(calls, [])
        discovery = report["artifact_discovery"]
        self.assertEqual(discovery["zip_selection"]["candidates"][0]["status"], "REJECTED")
        self.assertEqual(discovery["zip_selection"]["candidates"][0]["reason"], "unsupported_artifact_type")

    def test_validation_failures_prevent_any_upload(self):
        for stage in ("metadata", "signature", "duplicate", "groups"):
            with self.subTest(stage=stage):
                code, report, calls = self.exercise(fail=stage)
                self.assertEqual(code, 1); self.assertFalse(report["uploaded"]); self.assertEqual(calls, [])
                self.assertNotIn("secret", json.dumps(report)); self.assertNotIn("private-key", json.dumps(report))

    def test_uncertain_upload_is_not_retried_or_claimed_successful(self):
        code, report, calls = self.exercise(fail="upload")
        self.assertEqual(code, 1); self.assertEqual(len(calls), 1)
        self.assertFalse(report["uploaded"])
        self.assertIn("CHECK_APP_STORE_CONNECT_BEFORE_RETRY", report["upload_result"])

    def test_new_workflow_keeps_existing_workflows_and_has_no_build_sign_or_publishing(self):
        before = yaml.safe_load(subprocess.check_output(["git", "show", "HEAD:codemagic.yaml"], cwd=ROOT))["workflows"]
        current = yaml.safe_load((ROOT / "codemagic.yaml").read_text())["workflows"]
        from tool.test_ios_qa_runtime import expected_workflow
        for key, value in before.items():
            self.assertEqual(expected_workflow(key, value), current[key])
        config = current["ios-denied-qa-upload"]
        self.assertNotIn("triggering", config); self.assertNotIn("publishing", config)
        self.assertNotIn("ios_signing", config["environment"])
        self.assertEqual(config["integrations"]["app_store_connect"], "Oynika Codemagic API")
        self.assertEqual(config["artifacts"], ["build/ios_qa_upload/upload-report.json", "build/ios_qa_upload/runtime-bootstrap-report.json"])
        self.assertEqual(len(config["scripts"]), 1)
        self.assertIn('python3 tool/ios_qa_runtime.py --root "$CM_BUILD_DIR" --task upload', config["scripts"][0]["script"])


class SimpleUploadTests(unittest.TestCase):
    """Execute the YAML shell locally with a fake downloader/publisher, never Apple."""

    def config(self):
        return yaml.safe_load((ROOT / "codemagic.yaml").read_text())["workflows"]["ios-denied-qa-simple-upload"]

    def test_simple_upload_uses_only_native_publishing_and_exact_artifact(self):
        config = self.config()
        self.assertEqual(config["integrations"], {"app_store_connect": "Oynika Codemagic API"})
        self.assertEqual(config["publishing"], {"app_store_connect": {
            "auth": "integration", "submit_to_testflight": False, "submit_to_app_store": False}})
        self.assertEqual(config["artifacts"], ["build/ios_qa_simple_upload/verified-qa.ipa"])
        self.assertNotIn("triggering", config)
        self.assertNotIn("ios_signing", config["environment"])
        body = config["scripts"][0]["script"]
        for forbidden in ("python", "flutter", "xcodebuild", "codesign", "use-profiles", "--location", "--verbose", "--beta-group"):
            self.assertNotIn(forbidden, body)
        self.assertIn("--config -", body)
        self.assertIn("set +x", body)

    def shell_case(self, *, hash_ok=True, size_ok=True, status="200", curl_ok=True,
                   approved=True, branch="qa/ios-denied-ads", bad_url=False, missing_token=False):
        import shutil
        bash = Path("C:/Program Files/Git/bin/bash.exe") if os.name == "nt" else Path(shutil.which("bash"))
        self.assertTrue(bash.is_file(), "Bash required to execute the workflow safety tests")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            output = root / "build/ios_qa_simple_upload/verified-qa.ipa"
            output.parent.mkdir(parents=True); output.write_bytes(b"stale artifact must not survive failure")
            secret = "SYNTHETIC_TOKEN_NOT_FOR_LOGS"
            url = "https://api.codemagic.io/artifacts/synthetic/source/verified-qa.ipa"
            env = {**os.environ, "CM_BUILD_DIR": root.as_posix(), "CM_BRANCH": branch,
                   "CM_WORKFLOW_NAME": "ios-denied-qa-simple-upload", "CM_TRIGGER_SOURCE": "api",
                   "OYNIKA_QA_SIMPLE_UPLOAD_APPROVED": "1.0.1(8)" if approved else "",
                   "OYNIKA_QA_IPA_ARTIFACT_URL": "https://foreign.invalid/private" if bad_url else url,
                   "OYNIKA_CODEMAGIC_API_TOKEN": "" if missing_token else secret}
            stubs = '''uname() { printf Darwin; }
curl() {
  cat >/dev/null
  printf downloaded > "$tmp"
  printf '%s' "''' + status + '''"
  return ''' + ("0" if curl_ok else "22") + '''
}
wc() { printf '%s' "''' + ("35642164" if size_ok else "10") + '''"; }
shasum() { printf '%s  %s\\n' "''' + ("65a58550806a15191046f38cf83c9f509032bac2bd1dec7efa19d75302062f4a" if hash_ok else "0" * 64) + '''" "$tmp"; }
'''
            script = root / "exercise.sh"
            script.write_text(stubs + self.config()["scripts"][0]["script"] + '\nprintf publisher-called > "$CM_BUILD_DIR/publisher-called"\n', encoding="utf-8")
            result = subprocess.run([str(bash), "--noprofile", "--norc", script.as_posix()], env=env, capture_output=True, timeout=30)
            logs = (result.stdout + result.stderr).decode(errors="replace")
            self.assertNotIn(secret, logs); self.assertNotIn(url, logs)
            return result.returncode, output.exists(), (root / "publisher-called").exists(), logs

    def test_verified_hash_is_only_path_to_publishable_artifact(self):
        code, artifact, publisher, _ = self.shell_case()
        self.assertEqual(code, 0); self.assertTrue(artifact); self.assertTrue(publisher)

    def test_wrong_hash_blocks_publishing_and_removes_stale_artifact(self):
        code, artifact, publisher, logs = self.shell_case(hash_ok=False)
        self.assertNotEqual(code, 0); self.assertFalse(artifact); self.assertFalse(publisher)
        self.assertIn("SHA-256 mismatch", logs)

    def test_wrong_size_blocks_publishing(self):
        code, artifact, publisher, _ = self.shell_case(size_ok=False)
        self.assertNotEqual(code, 0); self.assertFalse(artifact); self.assertFalse(publisher)

    def test_download_failure_and_redirect_block_publishing(self):
        for options in ({"curl_ok": False}, {"status": "302"}):
            code, artifact, publisher, _ = self.shell_case(**options)
            self.assertNotEqual(code, 0); self.assertFalse(artifact); self.assertFalse(publisher)

    def test_manual_distribution_approval_is_required(self):
        code, artifact, publisher, _ = self.shell_case(approved=False)
        self.assertNotEqual(code, 0); self.assertFalse(artifact); self.assertFalse(publisher)

    def test_main_branch_and_bad_credentials_or_url_are_blocked(self):
        for options in ({"branch": "main"}, {"bad_url": True}, {"missing_token": True}):
            code, artifact, publisher, _ = self.shell_case(**options)
            self.assertNotEqual(code, 0); self.assertFalse(artifact); self.assertFalse(publisher)


if __name__ == "__main__":
    unittest.main()
