"""Bounded diagnostics and GET-only Apple queries. No upload or mutation path."""

from contextlib import contextmanager, redirect_stderr, redirect_stdout
from contextvars import ContextVar
import hashlib
import importlib
import importlib.metadata
import inspect
import json
import logging
from pathlib import Path
import platform
import re
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from unittest.mock import patch

from ios_qa_runtime import RuntimeCheckError, parse_cli_version, safe_missing_module

BUNDLE = "com.oynika.app"
BASE = "https://api.appstoreconnect.apple.com"
MAX_BODY = 2 * 1024 * 1024
MAX_PAGES = 50
MAX_GROUPS = 200
MAX_MEMBERS = 10000
APPLE_CODES = frozenset(("FORBIDDEN_ERROR", "NOT_FOUND", "NOT_AUTHORIZED", "UNAUTHORIZED",
                        "UNAUTHORIZED_ERROR", "INVALID_AUTHENTICATION", "INVALID_AUTHORIZATION",
                        "INVALID_AUTHENTICATION_CREDENTIALS", "PARAMETER_ERROR", "PARAMETER_ERROR.INVALID",
                        "ENTITY_ERROR", "ENTITY_ERROR.ATTRIBUTE.REQUIRED", "ENTITY_ERROR.ATTRIBUTE.INVALID",
                        "RATE_LIMIT_EXCEEDED", "INTERNAL_ERROR", "UNEXPECTED_ERROR", "SERVICE_UNAVAILABLE"))
OPERATIONS = frozenset(("legacy.group_check", "legacy.sdk_import", "legacy.client_init", "legacy.groups_list",
                        "legacy.automatic_distribution_policy", "runtime.version", "sdk.safety_setup",
                        "readonly.sdk_import", "readonly.credential_resolution", "readonly.client_init",
                        "readonly.auth_headers", "readonly.app", "readonly.groups", "readonly.memberships", "readonly.group_schema"))
_active = ContextVar("apple_diagnostic_operation", default=None)
SAFE_ATTRIBUTES = frozenset(("isInternalGroup", "hasAccessToAllBuilds", "beta_groups", "Filter", "list", "generate_auth_headers"))


class DiagnosticError(ValueError):
    def __init__(self, reason):
        self.reason = reason
        super().__init__("Apple diagnostic stopped; details are restricted.")


def require(condition, reason):
    if not condition:
        raise DiagnosticError(reason)


def step(operation):
    require(operation in OPERATIONS, "UNKNOWN_OPERATION")
    target = _active.get()
    if target is not None:
        target["operation"] = operation


def codes(values):
    result = []
    for value in values[:8]:
        safe = value if isinstance(value, str) and value in APPLE_CODES else "UNRECOGNIZED_REDACTED"
        if safe not in result:
            result.append(safe)
    return result


def safe_error(error, operation):
    """Never call str(error), format a traceback, or copy requests/headers/body."""
    name = type(error).__name__
    result = {"operation": operation if operation in OPERATIONS else "unknown",
              "exception_class": name if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,63}", name) else "REDACTED",
              "http_status": None, "apple_error_codes": []}
    try:
        for value in (getattr(error, "status_code", None), getattr(error, "code", None),
                      getattr(getattr(error, "response", None), "status_code", None)):
            if type(value) is int and 100 <= value <= 599:
                result["http_status"] = value
                break
        supplied = getattr(error, "apple_error_codes", None)
        if isinstance(supplied, list):
            result["apple_error_codes"] = codes(supplied)
        else:
            response = getattr(error, "error_response", None)
            errors = response.get("errors", []) if isinstance(response, dict) else getattr(response, "errors", [])
            if isinstance(errors, list):
                result["apple_error_codes"] = codes([
                    e.get("code") if isinstance(e, dict) else getattr(e, "code", None) for e in errors[:8]])
    except Exception:
        pass  # malformed SDK exception metadata must not leak via another exception
    if isinstance(error, (DiagnosticError, RuntimeCheckError)):
        # reason is generated only by this module's fixed checks, never by the server.
        result["reason"] = error.reason if re.fullmatch(r"[A-Z_]{1,64}", error.reason) else "REDACTED"
    if isinstance(error, AttributeError):
        name = getattr(error, "name", None)
        result["missing_attribute"] = name if isinstance(name, str) and name in SAFE_ATTRIBUTES else None
    if isinstance(error, ModuleNotFoundError):
        result["missing_module"] = safe_missing_module(error)
    return result


class NullOutput:
    def write(self, value):
        return len(value)

    def flush(self):
        pass


@contextmanager
def quiet_sdk():
    """Prevent SDK streams and raw HTTP audit files; restore process-local hooks."""
    previous = logging.root.manager.disable
    logging.disable(logging.CRITICAL)
    try:
        with redirect_stdout(NullOutput()), redirect_stderr(NullOutput()):
            auditing = importlib.import_module("codemagic.utilities.auditing")
            require(callable(getattr(auditing, "save_http_request_audit", None)), "SDK_AUDIT_HOOK_UNAVAILABLE")
            with patch.object(auditing, "save_http_request_audit", lambda *a, **k: None):
                yield
    finally:
        logging.disable(previous)


def capture_legacy(callback, diagnostic):
    """Keep the original policy and exception; add restricted evidence only."""
    diagnostic.update(status="RUNNING", operation="legacy.group_check")
    try:
        diagnostic["sdk_distribution_version"] = version(importlib.metadata.version("codemagic-cli-tools"))
    except importlib.metadata.PackageNotFoundError:
        diagnostic["sdk_distribution_version"] = None
    except Exception as error:
        diagnostic["sdk_distribution_version"] = None
        diagnostic["version_error"] = safe_error(error, "runtime.version")
    token = _active.set(diagnostic)
    try:
        step("legacy.sdk_import")
        with quiet_sdk():
            result = callback()
        diagnostic.update(status="PASS", error=None)
        return result
    except Exception as error:
        # Existing policy exceptions remain failures; no bypass, fallback or waiver.
        operation = diagnostic["operation"]
        if type(error).__name__ == "UploadCheckError":
            operation = "legacy.automatic_distribution_policy"
        diagnostic.update(status="FAIL", error=safe_error(error, operation))
        raise
    finally:
        _active.reset(token)


def version(value):
    return value if isinstance(value, str) and re.fullmatch(r"\d+\.\d+(?:\.\d+)?(?:[a-z]+\d+)?", value) else None


def runtime(env):
    result = {"python": platform.python_version(), "platform": platform.system(),
              "sdk_distribution_version": None, "cli_version": None}
    try:
        result["sdk_distribution_version"] = version(importlib.metadata.version("codemagic-cli-tools"))
    except importlib.metadata.PackageNotFoundError:
        result["sdk_distribution_available"] = False
    except Exception as error:
        result["sdk_version_error"] = safe_error(error, "runtime.version")
    try:
        process = subprocess.run(["app-store-connect", "--version"],
                                 env={k: env[k] for k in ("PATH", "HOME", "TMPDIR") if k in env},
                                 capture_output=True, timeout=15)
        require(process.returncode == 0, "CLI_VERSION_FAILED")
        result["cli_version"] = parse_cli_version(process.stdout, process.stderr)
    except Exception as error:
        result["cli_version_error"] = safe_error(error, "runtime.version")
    result["cli_sdk_versions_match"] = (result["cli_version"] == result["sdk_distribution_version"]
                                         if result["cli_version"] and result["sdk_distribution_version"] else None)
    return result


def key_kind(value):
    if not isinstance(value, str) or not value:
        return "missing"
    if value.startswith("@env:"):
        return "environment_reference"
    if value.startswith("@file:"):
        return "file_reference"
    if value.startswith("-----BEGIN "):
        return "inline_pem"
    return "other"


def resolve(value, env):
    """Same supported reference forms as CLI. No key/path/value in results."""
    seen = set()
    for _ in range(4):
        require(isinstance(value, str) and 0 < len(value) <= 16384, "CREDENTIAL_VALUE_INVALID")
        require(value not in seen, "CREDENTIAL_REFERENCE_CYCLE")
        seen.add(value)
        if value.startswith("@env:"):
            name = value[5:]
            require(bool(re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,100}", name)), "CREDENTIAL_REFERENCE_INVALID")
            value = env.get(name)
        elif value.startswith("@file:"):
            path = Path(value[6:])
            require(path.is_absolute() and path.is_file() and path.stat().st_size <= 16384, "CREDENTIAL_FILE_INVALID")
            with path.open("r", encoding="utf-8") as source:
                value = source.read(16385)
            require(len(value) <= 16384, "CREDENTIAL_VALUE_INVALID")
        else:
            return value
    raise DiagnosticError("CREDENTIAL_REFERENCE_DEPTH")


def make_client(env, *, resolved, diagnostic):
    step("readonly.sdk_import")
    from codemagic.apple import AppStoreConnectApiClient
    parameters = inspect.signature(AppStoreConnectApiClient).parameters
    needed = {"key_identifier", "issuer_id", "private_key", "log_requests", "enable_jwt_cache", "request_timeout"}
    diagnostic["constructor_controls_supported"] = needed <= set(parameters)
    require(diagnostic["constructor_controls_supported"], "SDK_CONSTRUCTOR_INCOMPATIBLE")
    diagnostic["private_key_input_kind"] = key_kind(env.get("APP_STORE_CONNECT_PRIVATE_KEY"))
    step("readonly.credential_resolution")
    values = [env.get(name) for name in ("APP_STORE_CONNECT_KEY_IDENTIFIER", "APP_STORE_CONNECT_ISSUER_ID", "APP_STORE_CONNECT_PRIVATE_KEY")]
    require(all(isinstance(v, str) and v for v in values), "CREDENTIAL_MISSING")
    if resolved:
        values = [resolve(v, env) for v in values]
    diagnostic["credential_references_resolved"] = resolved
    step("readonly.client_init")
    client = AppStoreConnectApiClient(key_identifier=values[0], issuer_id=values[1], private_key=values[2],
                                     log_requests=False, enable_jwt_cache=False, request_timeout=30)
    require(callable(getattr(client, "generate_auth_headers", None)), "SDK_AUTH_METHOD_UNAVAILABLE")
    return client


def legacy_groups(env):
    """Reproduce the upload check's current raw-credential SDK call, read-only."""
    step("legacy.sdk_import")
    from codemagic.apple import AppStoreConnectApiClient
    step("legacy.client_init")
    client = AppStoreConnectApiClient(
        key_identifier=env["APP_STORE_CONNECT_KEY_IDENTIFIER"],
        issuer_id=env["APP_STORE_CONNECT_ISSUER_ID"],
        private_key=env["APP_STORE_CONNECT_PRIVATE_KEY"],
        log_requests=False, enable_jwt_cache=False, request_timeout=30)
    step("legacy.groups_list")
    return client.beta_groups.list(client.beta_groups.Filter(app=env["OYNIKA_QA_APP_STORE_APPLE_ID"]))


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class ReadOnlyApple:
    """Only fixed GET scopes. No SDK HTTP auditing, upload API, or mutation method."""
    def __init__(self, client):
        self.client = client
        self.opener = urllib.request.build_opener(NoRedirect())

    def get(self, url, path, fixed_query):
        p = urllib.parse.urlsplit(url)
        require(p.scheme == "https" and p.netloc == "api.appstoreconnect.apple.com" and p.path == path
                and not p.fragment and not p.username and not p.password, "UNSAFE_PAGINATION_URL")
        query = urllib.parse.parse_qs(p.query, keep_blank_values=True)
        require(set(query) <= {"limit", "cursor", *fixed_query}
                and all(query.get(k) == [v] for k, v in fixed_query.items()), "PAGINATION_SCOPE_CHANGED")
        active = _active.get()
        operation = active.get("operation") if active else None
        step("readonly.auth_headers")
        headers = self.client.generate_auth_headers()
        require(isinstance(headers, dict) and set(headers) == {"Authorization"}
                and isinstance(headers["Authorization"], str) and headers["Authorization"].startswith("Bearer ")
                and "\n" not in headers["Authorization"] and "\r" not in headers["Authorization"], "SDK_AUTH_HEADER_INVALID")
        if operation:
            step(operation)
        try:
            request = urllib.request.Request(url, headers=headers, method="GET")
            with self.opener.open(request, timeout=30) as response:
                require(response.status == 200, "HTTP_STATUS_UNEXPECTED")
                body = response.read(MAX_BODY + 1)
                require(len(body) <= MAX_BODY, "HTTP_BODY_LIMIT")
                return json.loads(body)
        except urllib.error.HTTPError as error:
            try:
                body = error.read(MAX_BODY + 1)
                parsed = json.loads(body) if len(body) <= MAX_BODY else {}
                errors = parsed.get("errors", [])
                error.apple_error_codes = codes([e.get("code") for e in errors[:8] if isinstance(e, dict)])
            except Exception:
                error.apple_error_codes = []
            raise

    def pages(self, path, query, diagnostic, *, maximum):
        url = BASE + path + "?" + urllib.parse.urlencode({**query, "limit": "200"})
        seen_urls, seen_ids, result = set(), set(), []
        diagnostic.update(pages=0, complete=False)
        for _ in range(MAX_PAGES):
            require(url not in seen_urls, "PAGINATION_CYCLE")
            seen_urls.add(url)
            value = self.get(url, path, query)
            require(isinstance(value, dict) and isinstance(value.get("data"), list)
                    and isinstance(value.get("links"), dict), "PAGE_FIELDS_MISSING")
            for row in value["data"]:
                require(isinstance(row, dict) and isinstance(row.get("id"), str)
                        and bool(re.fullmatch(r"[A-Za-z0-9-]{1,100}", row["id"])), "RESOURCE_ID_INVALID")
                require(row["id"] not in seen_ids, "DUPLICATE_PAGED_RESOURCE")
                seen_ids.add(row["id"]); result.append(row)
                require(len(result) <= maximum, "RESOURCE_COUNT_LIMIT")
            diagnostic["pages"] += 1
            following = value["links"].get("next")
            if following is None:
                diagnostic.update(complete=True, count=len(result))
                return result
            require(isinstance(following, str) and len(following) <= 4096, "PAGINATION_LINK_INVALID")
            url = following
        raise DiagnosticError("PAGINATION_PAGE_LIMIT")


def inspect_groups(api, apple_id, diagnostic):
    require(bool(re.fullmatch(r"[1-9][0-9]{5,19}", apple_id)), "APP_ID_INVALID")
    step("readonly.app")
    app = api.get(BASE + "/v1/apps/" + apple_id, "/v1/apps/" + apple_id, {})
    require(isinstance(app, dict) and isinstance(app.get("data"), dict), "APP_FIELDS_MISSING")
    require(app["data"].get("id") == apple_id and app["data"].get("attributes", {}).get("bundleId") == BUNDLE,
            "APP_IDENTITY_MISMATCH")
    diagnostic["app_identity_verified"] = True
    step("readonly.groups")
    diagnostic["group_listing"] = {}
    rows = api.pages("/v1/betaGroups", {"filter[app]": apple_id}, diagnostic["group_listing"], maximum=MAX_GROUPS)
    diagnostic.update(groups=[], schema_errors=[], upload_policy_eligible=True)
    for index, row in enumerate(rows):
        attributes = row.get("attributes", {})
        require(isinstance(attributes, dict), "GROUP_ATTRIBUTES_INVALID")
        summary = {"ordinal": index + 1, "group_ref": hashlib.sha256(row["id"].encode()).hexdigest()[:12],
                   "is_internal": attributes.get("isInternalGroup") if type(attributes.get("isInternalGroup")) is bool else None,
                   "automatic_distribution": attributes.get("hasAccessToAllBuilds")
                   if type(attributes.get("hasAccessToAllBuilds")) is bool else None}
        diagnostic["groups"].append(summary)
        if summary["is_internal"] is None:
            diagnostic["schema_errors"].append({"ordinal": index + 1, "field": "isInternalGroup"})
            diagnostic["upload_policy_eligible"] = False
            continue
        if not summary["is_internal"]:
            continue  # external membership identities are outside this diagnostic's scope
        if summary["automatic_distribution"] is not False:
            diagnostic["upload_policy_eligible"] = False  # even an empty automatic group is NOT waived
        if summary["automatic_distribution"] is None:
            diagnostic["schema_errors"].append({"ordinal": index + 1, "field": "hasAccessToAllBuilds"})
        step("readonly.memberships")
        summary["membership_listing"] = {}
        members = api.pages("/v1/betaGroups/" + row["id"] + "/relationships/betaTesters", {},
                            summary["membership_listing"], maximum=MAX_MEMBERS)
        summary["membership_count"] = len(members)  # IDs/emails/names/acceptance states never serialized
    step("readonly.group_schema")
    require(not diagnostic["schema_errors"], "GROUP_FIELDS_MISSING_OR_INVALID")


def readonly_probe(env, apple_id, diagnostic):
    diagnostic.update(status="RUNNING", operation="readonly.sdk_import")
    token = _active.set(diagnostic)
    try:
        with quiet_sdk():
            client = make_client(env, resolved=True, diagnostic=diagnostic)
            inspect_groups(ReadOnlyApple(client), apple_id, diagnostic)
        diagnostic.update(status="PASS", error=None)
    except Exception as error:
        diagnostic.update(status="FAIL", upload_policy_eligible=False,
                          error=safe_error(error, diagnostic["operation"]))
    finally:
        _active.reset(token)
    return diagnostic["status"] == "PASS"
