"""Read-only SDK/API diagnostic tests. No real credentials, network or uploads."""

from contextlib import redirect_stderr, redirect_stdout
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import patch
import urllib.error
import urllib.parse

import yaml
from tool.test_ios_qa_upload import qa, ROOT, env as upload_env

apple = qa.apple_api_diagnostics
sys.path.insert(0, str(ROOT / "tool"))
spec = importlib.util.spec_from_file_location("apple_diagnostic_cli", ROOT / "tool/ios_qa_apple_diagnostic.py")
script = importlib.util.module_from_spec(spec); spec.loader.exec_module(script)
sys.path.pop(0)
APP_ID = "1234567890"
SENTINEL = "SENSITIVE_PRIVATE_KEY_URL_EMAIL_SENTINEL"
PEM = "-----BEGIN " + "PRIVATE KEY-----\nSYNTHETIC_NOT_A_REAL_KEY\n"


def env():
    return {**upload_env(), "CM_WORKFLOW_NAME": "ios-denied-qa-apple-diagnostic",
            "APP_STORE_CONNECT_PRIVATE_KEY": PEM}


class SDK:
    def __init__(self):
        self.clients = []; self.auto = False; self.sdk_failure = None
        sdk = self
        class Client:
            def __init__(self, key_identifier, issuer_id, private_key, log_requests=False, enable_jwt_cache=False, request_timeout=None):
                self.private_key = private_key
                sdk.clients.append(self)
                if log_requests or enable_jwt_cache: raise AssertionError("Unsafe client configuration")
                self.beta_groups = SimpleNamespace(Filter=lambda **kw: kw, list=self.list_groups)

            def generate_auth_headers(self):
                if self.private_key.startswith("@"):
                    raise ValueError(SENTINEL)
                return {"Authorization": "Bearer " + SENTINEL}

            def list_groups(self, query):
                self.generate_auth_headers()
                if sdk.sdk_failure: raise sdk.sdk_failure
                return [SimpleNamespace(attributes=SimpleNamespace(isInternalGroup=True, hasAccessToAllBuilds=sdk.auto))]
        self.Client = Client
        self.audits = []
        self.auditing = ModuleType("codemagic.utilities.auditing")
        self.auditing.save_http_request_audit = lambda *a, **kw: self.audits.append(SENTINEL)
        self.apple_module = ModuleType("codemagic.apple")
        self.apple_module.AppStoreConnectApiClient = Client

    def modules(self):
        return {"codemagic.apple": self.apple_module, "codemagic.utilities.auditing": self.auditing}


def group(identifier="g1", automatic=False, internal=True):
    return {"id": identifier, "type": "betaGroups", "attributes": {
        "name": SENTINEL, "isInternalGroup": internal, "hasAccessToAllBuilds": automatic}}


class Response(io.BytesIO):
    status = 200


class Network:
    def __init__(self, automatic=False, next_group=None, missing_field=False, error=None):
        self.calls = []; self.automatic = automatic; self.next_group = next_group
        self.missing_field = missing_field; self.error = error

    def open(self, request, **kwargs):
        self.calls.append(request)
        if self.error: raise self.error
        parsed = urllib.parse.urlsplit(request.full_url)
        if parsed.path == "/v1/apps/" + APP_ID:
            value = {"data": {"id": APP_ID, "attributes": {"bundleId": apple.BUNDLE}}}
        elif parsed.path == "/v1/betaGroups":
            row = group(automatic=self.automatic)
            if self.missing_field: row["attributes"].pop("hasAccessToAllBuilds")
            value = {"data": [row], "links": {"next": self.next_group}}
        elif parsed.path == "/v1/betaGroups/g1/relationships/betaTesters":
            cursor = urllib.parse.parse_qs(parsed.query).get("cursor")
            value = {"data": [{"id": "member2" if cursor else "member1", "type": "betaTesters",
                                 "attributes": {"email": SENTINEL}}],
                     "links": {"next": None if cursor else apple.BASE + parsed.path + "?limit=200&cursor=" + SENTINEL}}
        else: raise AssertionError("Unexpected endpoint")
        return Response(json.dumps(value).encode())


class DiagnosticTests(unittest.TestCase):
    def test_safe_exception_fields_exclude_message_url_headers_and_details(self):
        error = RuntimeError(SENTINEL)
        error.response = SimpleNamespace(status_code=403, headers={"Authorization": SENTINEL}, url=SENTINEL)
        error.error_response = {"errors": [{"code": "FORBIDDEN_ERROR", "detail": SENTINEL}, {"code": SENTINEL}]}
        result = apple.safe_error(error, "readonly.groups")
        self.assertEqual(result["exception_class"], "RuntimeError")
        self.assertEqual(result["http_status"], 403)
        self.assertEqual(result["apple_error_codes"], ["FORBIDDEN_ERROR", "UNRECOGNIZED_REDACTED"])
        self.assertNotIn(SENTINEL, json.dumps(result))

    def test_sdk_error_object_codes_supported_without_stringifying(self):
        class Error(Exception):
            def __str__(self): raise AssertionError("Must not stringify")
        error = Error(); error.status_code = 401
        error.error_response = SimpleNamespace(errors=[SimpleNamespace(code="INVALID_AUTHENTICATION_CREDENTIALS")])
        result = apple.safe_error(error, "legacy.groups_list")
        self.assertEqual(result["http_status"], 401)
        self.assertEqual(result["apple_error_codes"], ["INVALID_AUTHENTICATION_CREDENTIALS"])

    def test_quiet_sdk_suppresses_streams_and_failed_request_audit(self):
        sdk = SDK(); output = io.StringIO()
        original = sdk.auditing.save_http_request_audit
        with patch.dict(sys.modules, sdk.modules()), redirect_stdout(output), redirect_stderr(output):
            with apple.quiet_sdk():
                print(SENTINEL); print(SENTINEL, file=sys.stderr)
                sdk.auditing.save_http_request_audit({"Authorization": SENTINEL})
        self.assertEqual(output.getvalue(), ""); self.assertEqual(sdk.audits, [])
        self.assertIs(sdk.auditing.save_http_request_audit, original)

    def test_missing_sdk_safety_hook_stops_before_callback(self):
        module = ModuleType("codemagic.utilities.auditing"); diagnostic = {}
        with patch.dict(sys.modules, {"codemagic.utilities.auditing": module}):
            with patch("builtins.print") as callback, self.assertRaises(apple.DiagnosticError):
                apple.capture_legacy(callback, diagnostic)
            callback.assert_not_called()
        self.assertEqual(diagnostic["error"]["reason"], "SDK_AUDIT_HOOK_UNAVAILABLE")

    def test_runtime_versions_are_separate_and_no_key_is_passed_to_cli(self):
        with patch.object(apple.importlib.metadata, "version", return_value="0.64.0"), \
             patch.object(apple.subprocess, "run", return_value=subprocess.CompletedProcess([], 0, b"app-store-connect 0.65.0\n", b"")) as run:
            result = apple.runtime(env())
        self.assertEqual(result["cli_version"], "0.65.0")
        self.assertFalse(result["cli_sdk_versions_match"])
        self.assertEqual(run.call_args.args[0], ["app-store-connect", "--version"])
        self.assertNotIn("APP_STORE_CONNECT_PRIVATE_KEY", run.call_args.kwargs["env"])

    def test_unknown_version_output_is_not_serialized(self):
        with patch.object(apple.subprocess, "run", return_value=subprocess.CompletedProcess([], 0, SENTINEL.encode(), b"")):
            result = apple.runtime(env())
        self.assertIsNone(result["cli_version"]); self.assertNotIn(SENTINEL, json.dumps(result))

    def test_environment_and_file_references_resolve_in_memory_only(self):
        with tempfile.TemporaryDirectory() as path:
            private = Path(path) / "existing-key.p8"; private.write_text(PEM)
            source = {"KEY_REFERENCE": "@file:" + str(private)}
            self.assertEqual(apple.resolve("@env:KEY_REFERENCE", source), PEM)
            self.assertEqual(private.read_text(), PEM)
        self.assertEqual(apple.key_kind("@env:KEY_REFERENCE"), "environment_reference")
        self.assertEqual(apple.key_kind("@file:/private/path"), "file_reference")

    def test_reference_cycle_missing_file_and_missing_env_fail_closed(self):
        for value, source in (("@env:CYCLE", {"CYCLE": "@env:CYCLE"}), ("@env:MISSING", {}),
                              ("@file:relative/private.p8", {})):
            with self.subTest(value=value), self.assertRaises(apple.DiagnosticError): apple.resolve(value, source)

    def test_unsupported_sdk_constructor_never_drops_safety_flags(self):
        sdk = SDK()
        sdk.apple_module.AppStoreConnectApiClient = lambda private_key: None
        diagnostic = {}
        with patch.dict(sys.modules, sdk.modules()), patch.object(apple.urllib.request, "build_opener") as network:
            self.assertFalse(apple.readonly_probe(env(), APP_ID, diagnostic))
            network.assert_not_called()
        self.assertEqual(diagnostic["error"]["reason"], "SDK_CONSTRUCTOR_INCOMPATIBLE")

    def test_constructor_exception_records_exact_class_and_operation_not_message(self):
        sdk = SDK()
        class Client:
            def __init__(self, key_identifier, issuer_id, private_key, log_requests=False, enable_jwt_cache=False, request_timeout=None):
                raise TypeError(SENTINEL)
        sdk.apple_module.AppStoreConnectApiClient = Client; diagnostic = {}
        with patch.dict(sys.modules, sdk.modules()): apple.readonly_probe(env(), APP_ID, diagnostic)
        self.assertEqual(diagnostic["error"]["exception_class"], "TypeError")
        self.assertEqual(diagnostic["error"]["operation"], "readonly.client_init")
        self.assertNotIn(SENTINEL, json.dumps(diagnostic))

    def probe(self, *, automatic=False, missing_field=False, error=None):
        sdk = SDK(); network = Network(automatic=automatic, missing_field=missing_field, error=error); diagnostic = {}
        with patch.dict(sys.modules, sdk.modules()), \
             patch.object(apple.urllib.request, "build_opener", return_value=network):
            result = apple.readonly_probe(env(), APP_ID, diagnostic)
        return result, diagnostic, network

    def test_readonly_probe_pages_all_internal_memberships_without_identities(self):
        ok, result, network = self.probe()
        self.assertTrue(ok); self.assertTrue(result["app_identity_verified"])
        self.assertEqual(result["groups"][0]["membership_count"], 2)
        self.assertEqual(result["groups"][0]["membership_listing"]["pages"], 2)
        self.assertTrue(result["groups"][0]["membership_listing"]["complete"])
        self.assertNotIn(SENTINEL, json.dumps(result)); self.assertNotIn("member1", json.dumps(result))
        self.assertTrue(all(r.get_method() == "GET" for r in network.calls))
        self.assertTrue(all(r.data is None for r in network.calls))

    def test_automatic_distribution_is_observed_not_disabled_or_waived(self):
        ok, result, network = self.probe(automatic=True)
        self.assertTrue(ok); self.assertFalse(result["upload_policy_eligible"])
        self.assertIs(result["groups"][0]["automatic_distribution"], True)
        self.assertEqual(result["groups"][0]["membership_count"], 2)

    def test_empty_automatic_group_remains_ineligible_under_current_upload_policy(self):
        sdk = SDK(); network = Network(automatic=True); original = network.open
        def open_request(request, **kwargs):
            if "/relationships/betaTesters" in request.full_url:
                network.calls.append(request)
                return Response(b'{"data": [], "links": {"next": null}}')
            return original(request, **kwargs)
        result = {}
        with patch.dict(sys.modules, sdk.modules()), patch.object(apple.urllib.request, "build_opener", return_value=SimpleNamespace(open=open_request)):
            self.assertTrue(apple.readonly_probe(env(), APP_ID, result))
        self.assertEqual(result["groups"][0]["membership_count"], 0)
        self.assertFalse(result["upload_policy_eligible"])

    def test_original_upload_check_gets_sdk_http_class_and_operation_without_bypass(self):
        sdk = SDK()
        class SDKError(Exception): pass
        error = SDKError(SENTINEL); error.status_code = 403
        error.error_response = {"errors": [{"code": "FORBIDDEN_ERROR"}]}
        sdk.sdk_failure = error; diagnostic = {}
        with patch.dict(sys.modules, sdk.modules()), self.assertRaises(SDKError):
            apple.capture_legacy(lambda: qa.assert_no_automatic_distribution(APP_ID, env()), diagnostic)
        self.assertEqual(diagnostic["error"]["operation"], "legacy.groups_list")
        self.assertEqual(diagnostic["error"]["http_status"], 403)
        self.assertEqual(diagnostic["error"]["apple_error_codes"], ["FORBIDDEN_ERROR"])
        self.assertNotIn(SENTINEL, json.dumps(diagnostic))

    def test_missing_automatic_field_is_not_treated_as_manual(self):
        ok, result, network = self.probe(missing_field=True)
        self.assertFalse(ok); self.assertFalse(result["upload_policy_eligible"])
        self.assertEqual(result["error"]["reason"], "GROUP_FIELDS_MISSING_OR_INVALID")
        self.assertEqual(result["schema_errors"][0]["field"], "hasAccessToAllBuilds")
        self.assertEqual(result["groups"][0]["membership_count"], 2)

    def test_forbidden_response_keeps_only_safe_apple_code_and_http_status(self):
        response = io.BytesIO(json.dumps({"errors": [{"code": "FORBIDDEN_ERROR", "detail": SENTINEL}]}).encode())
        error = urllib.error.HTTPError(apple.BASE + "/v1/apps/" + APP_ID, 403, SENTINEL, {"Authorization": SENTINEL}, response)
        ok, result, network = self.probe(error=error)
        self.assertFalse(ok)
        self.assertFalse(result["upload_policy_eligible"])
        self.assertEqual(result["error"]["http_status"], 403)
        self.assertEqual(result["error"]["exception_class"], "HTTPError")
        self.assertEqual(result["error"]["apple_error_codes"], ["FORBIDDEN_ERROR"])
        self.assertNotIn(SENTINEL, json.dumps(result))

    def test_pagination_rejects_cross_host_scope_change_and_cycles(self):
        for next_url in ("https://evil.test/?token=" + SENTINEL,
                         apple.BASE + "/v1/betaGroups?filter%5Bapp%5D=999999999&cursor=x",
                         apple.BASE + "/v1/certificates?cursor=x",
                         apple.BASE + "/v1/betaGroups?filter%5Bapp%5D=" + APP_ID + "&limit=200"):
            sdk = SDK(); network = Network(next_group=next_url); result = {}
            with patch.dict(sys.modules, sdk.modules()), patch.object(apple.urllib.request, "build_opener", return_value=network):
                self.assertFalse(apple.readonly_probe(env(), APP_ID, result))
            self.assertLessEqual(len(network.calls), 2)
            self.assertNotIn(SENTINEL, json.dumps(result))

    def test_group_pagination_reads_all_pages_and_does_not_serialize_ids(self):
        sdk = SDK(); api = apple.ReadOnlyApple(sdk.Client("k", "i", PEM)); diagnostic = {}
        data = [{"data": [group("g1")], "links": {"next": apple.BASE + "/v1/betaGroups?filter%5Bapp%5D=" + APP_ID + "&cursor=x"}},
                {"data": [group("g2")], "links": {"next": None}}]
        with patch.object(api, "get", side_effect=data) as get:
            rows = api.pages("/v1/betaGroups", {"filter[app]": APP_ID}, diagnostic, maximum=200)
        self.assertEqual(len(rows), 2); self.assertEqual(get.call_count, 2)
        self.assertEqual(diagnostic, {"pages": 2, "complete": True, "count": 2})

    def test_missing_page_fields_duplicate_members_and_limit_are_failures(self):
        api = apple.ReadOnlyApple(None)
        for value in ({"data": []}, {"links": {}}, {"data": [{"id": "m1"}, {"id": "m1"}], "links": {}}):
            diagnostic = {}
            with patch.object(api, "get", return_value=value), self.assertRaises(apple.DiagnosticError):
                api.pages("/v1/betaGroups/g1/relationships/betaTesters", {}, diagnostic, maximum=200)
            self.assertFalse(diagnostic["complete"])

    def exercise_script(self, *, automatic=False, reference=False, legacy_error=None):
        sdk = SDK(); sdk.auto = automatic; sdk.sdk_failure = legacy_error
        network = Network(automatic=automatic); e = env()
        if reference:
            e["APP_STORE_CONNECT_PRIVATE_KEY"] = "@env:EXISTING_KEY"
            e["EXISTING_KEY"] = PEM
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(sys, "argv", ["diagnostic", "--root", directory]), patch.object(script.os, "environ", e), \
                 patch.object(script.platform, "system", return_value="Darwin"), patch.dict(sys.modules, sdk.modules()), \
                 patch.object(apple.urllib.request, "build_opener", return_value=network), \
                 patch.object(apple, "runtime", return_value={"sdk_distribution_version": "0.65.0", "cli_version": "0.65.0"}):
                code = script.main()
            report = json.loads((Path(directory) / "build/ios_qa_apple_diagnostic/apple-diagnostic-report.json").read_text())
            self.assertEqual(len(list((Path(directory) / "build/ios_qa_apple_diagnostic").iterdir())), 1)
        self.assertFalse(report["uploaded"]); self.assertFalse(report["upload_capable"])
        self.assertNotIn(SENTINEL, json.dumps(report)); self.assertNotIn("PRIVATE KEY", json.dumps(report))
        return code, report, network

    def test_diagnostic_workflow_full_script_has_no_upload_when_all_reads_pass(self):
        code, report, network = self.exercise_script()
        self.assertEqual(code, 0); self.assertEqual(report["conclusion"], "LEGACY_AND_READONLY_PASS")
        self.assertTrue(all(r.get_method() == "GET" for r in network.calls))

    def test_policy_block_is_not_reported_as_transport_or_sdk_error(self):
        code, report, network = self.exercise_script(automatic=True)
        self.assertEqual(code, 0); self.assertEqual(report["conclusion"], "POLICY_BLOCKED_AS_EXPECTED")
        self.assertFalse(report["readonly_probe"]["upload_policy_eligible"])
        self.assertEqual(report["legacy_probe"]["error"]["reason"], "AUTOMATIC_DISTRIBUTION_BLOCKED")

    def test_raw_sdk_reference_failure_is_separate_from_resolved_readonly_success(self):
        code, report, network = self.exercise_script(reference=True)
        self.assertEqual(code, 1); self.assertEqual(report["conclusion"], "LEGACY_FAILED_READONLY_SUCCEEDED")
        self.assertEqual(report["readonly_probe"]["status"], "PASS")
        self.assertEqual(report["readonly_probe"]["private_key_input_kind"], "environment_reference")
        self.assertEqual(report["legacy_probe"]["error"]["operation"], "legacy.groups_list")
        self.assertEqual(report["legacy_probe"]["error"]["exception_class"], "ValueError")

    def test_legacy_sdk_http_error_preserves_class_status_and_known_code(self):
        class SDKError(Exception): pass
        error = SDKError(SENTINEL); error.status_code = 401
        error.error_response = {"errors": [{"code": "INVALID_AUTHENTICATION_CREDENTIALS", "detail": SENTINEL}]}
        code, report, network = self.exercise_script(legacy_error=error)
        self.assertEqual(code, 1)
        self.assertEqual(report["legacy_probe"]["error"]["http_status"], 401)
        self.assertEqual(report["legacy_probe"]["error"]["exception_class"], "SDKError")

    def test_wrong_branch_or_workflow_stops_before_any_api(self):
        for key, value in (("CM_BRANCH", "main"), ("CM_WORKFLOW_NAME", "ios-denied-qa-upload"), ("CM_TRIGGER_SOURCE", "schedule")):
            with tempfile.TemporaryDirectory() as path, patch.object(sys, "argv", ["diag", "--root", path]), \
                 patch.object(script.os, "environ", {**env(), key: value}), patch.object(script.platform, "system", return_value="Darwin"), \
                 patch.object(apple, "readonly_probe") as api:
                self.assertEqual(script.main(), 1); api.assert_not_called()

    def test_existing_workflows_preserved_and_new_workflow_is_diagnostic_only(self):
        before = yaml.safe_load(subprocess.check_output(["git", "show", "HEAD:codemagic.yaml"], cwd=ROOT))["workflows"]
        current = yaml.safe_load((ROOT / "codemagic.yaml").read_text())["workflows"]
        from tool.test_ios_qa_runtime import expected_workflow
        for key, value in before.items():
            self.assertEqual(current[key], expected_workflow(key, value))
        config = current["ios-denied-qa-apple-diagnostic"]
        self.assertNotIn("publishing", config); self.assertNotIn("triggering", config)
        self.assertNotIn("ios_signing", config["environment"])
        self.assertEqual(config["artifacts"], ["build/ios_qa_apple_diagnostic/apple-diagnostic-report.json", "build/ios_qa_apple_diagnostic/runtime-bootstrap-report.json"])
        self.assertEqual(config["integrations"]["app_store_connect"], "Oynika Codemagic API")
        self.assertNotIn("ios_qa_upload", (ROOT / "tool/ios_qa_apple_diagnostic.py").read_text())


if __name__ == "__main__":
    unittest.main()
