"""Pinned existing QA IPA -> upload only. No build, export, signing or review."""

import argparse
from datetime import datetime, timezone
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import platform
import plistlib
import re
import stat
import subprocess
import tempfile
import urllib.error
import urllib.parse
import urllib.request
import zipfile

import apple_api_diagnostics

from ios_keychain_validation import (compare_entitlements, load_baseline,
                                    selected_summary, profile_summary)
from ios_testflight_qa import CONFIGURATION, DEFINES, UNIT, validate_info

BUILD_ID = "6b2c2d9e2ec2fb6a1d43e0e6"
SOURCE = "4da28dfe565c7baad9e77caa6d7121dfec5694d8"
BRANCH = "qa/ios-denied-ads"
BUNDLE = "com.oynika.app"
VERSION, NUMBER = "1.0.1", "8"
SHA256 = "65a58550806a15191046f38cf83c9f509032bac2bd1dec7efa19d75302062f4a"
SIZE = 35642164
APP = "ca-app-pub-8170413007027196~9161134058"
SDKS = {"Google-Mobile-Ads-SDK": "13.13.0", "GoogleUserMessagingPlatform": "3.1.0"}
HOSTS = {"codemagic.io", "api.codemagic.io", "storage.googleapis.com"}
REPORT_NAMES = ("report.json", "entitlements-summary.json")
REPORT_DIRECTORY = "build/ios_testflight_qa/"
MAX_JSON = 2 * 1024 * 1024
MAX_ZIP = 16 * 1024 * 1024
MAX_UNPACKED = 32 * 1024 * 1024
MAX_ENTRY = 8 * 1024 * 1024
MAX_ZIP_ENTRIES = 256
MAX_ARCHIVES = 4
REPORT_ARCHIVE_TYPES = frozenset(("bundle", "glob_matched"))


class UploadCheckError(ValueError):
    """Only controlled, non-secret validation messages may reach the artifact."""


def require(condition, message):
    if not condition:
        raise UploadCheckError(message)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def checked_url(url, *, api=False):
    p = urllib.parse.urlsplit(url)
    require(p.scheme == "https" and p.hostname in ({"codemagic.io"} if api else HOSTS)
            and not p.username and not p.password and p.port in (None, 443)
            and not p.fragment, "Untrusted artifact/API URL (value withheld).")
    if api:
        require(p.path == "/api/v3/builds/" + BUILD_ID and not p.query, "Unexpected metadata endpoint.")
    return url


def fetch(url, *, token=None, limit=2 * 1024 * 1024):
    """Bounded in-memory read. Token never forwarded to artifact/CDN redirects."""
    checked_url(url, api=token is not None)
    opener = urllib.request.build_opener(NoRedirect())
    for attempt in range(5):
        headers = {"x-auth-token": token} if token is not None else {}
        try:
            with opener.open(urllib.request.Request(url, headers=headers), timeout=60) as response:
                require(response.status == 200, "Unexpected HTTP status.")
                body = response.read(limit + 1)
                require(len(body) <= limit, "Response exceeds permitted size.")
                return body
        except urllib.error.HTTPError as error:
            if token is None and error.code in (301, 302, 303, 307, 308) and attempt < 4:
                url = checked_url(urllib.parse.urljoin(url, error.headers.get("Location", "")))
                continue
            # Do not expose response bodies, signed URLs, request headers or tokens.
            raise UploadCheckError("Artifact access failed (HTTP status only: " + str(error.code) + ").") from None
    raise UploadCheckError("Artifact redirect limit reached.")


def manifest(root):
    value = json.loads((root / "tool/fixtures/ios_build8_qa_upload.json").read_text(encoding="utf-8"))
    expected = {"schema": 1, "source_build_id": BUILD_ID, "source_commit": SOURCE,
                "source_branch": BRANCH, "source_workflow": "ios-denied-qa-testflight",
                "bundle": BUNDLE, "version": VERSION, "build": NUMBER,
                "ipa_name": "verified-qa.ipa", "ipa_size": SIZE, "ipa_sha256": SHA256}
    require(all(value.get(k) == v for k, v in expected.items()), "Pinned artifact manifest changed; review required.")
    return value


def inputs(env):
    require(env.get("CM_BRANCH") == BRANCH, "Upload is restricted to the QA branch.")
    require(env.get("CM_WORKFLOW_NAME") == "ios-denied-qa-upload", "Unexpected upload workflow.")
    # Codemagic uses 'api' for both explicit UI and API starts; webhook/schedule are forbidden.
    require(env.get("CM_TRIGGER_SOURCE") == "api", "Only explicitly started UI/API jobs may upload.")
    require(env.get("OYNIKA_QA_VERSION") == VERSION and env.get("OYNIKA_QA_BUILD_NUMBER") == NUMBER,
            "QA version/build environment differs from approved 1.0.1 (8).")
    require(env.get("OYNIKA_QA_IPA_SHA256", "").lower() == SHA256, "Windows IPA SHA-256 is missing or differs.")
    token = env.get("OYNIKA_CODEMAGIC_API_TOKEN", "")
    require(bool(token) and not re.search(r"\s", token), "Missing/invalid Codemagic API token.")
    team = env.get("OYNIKA_QA_APPLE_TEAM_ID", "")
    require(bool(re.fullmatch(r"[A-Z0-9]{10}", team)), "Missing/invalid existing Apple Team ID.")
    apple_id = env.get("OYNIKA_QA_APP_STORE_APPLE_ID", "")
    require(bool(re.fullmatch(r"[1-9][0-9]{5,19}", apple_id)), "Existing App Store Connect Apple ID required.")
    for key in ("APP_STORE_CONNECT_KEY_IDENTIFIER", "APP_STORE_CONNECT_ISSUER_ID", "APP_STORE_CONNECT_PRIVATE_KEY"):
        require(bool(env.get(key)), "Existing Apple API integration credentials unavailable: " + key)
    # Allow-list, rather than inherit CLI options from other workflows/env groups.
    clean = {k: env[k] for k in ("PATH", "HOME", "TMPDIR", "LANG", "LC_ALL", "DEVELOPER_DIR") if k in env}
    clean.update({k: env[k] for k in ("APP_STORE_CONNECT_KEY_IDENTIFIER", "APP_STORE_CONNECT_ISSUER_ID",
                                    "APP_STORE_CONNECT_PRIVATE_KEY")})
    return token, team, apple_id, clean


def safe_name(value):
    # Names/types only; never copy API objects, URLs, query parameters or headers.
    if isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9_.()/ -]{1,200}", value):
        return value
    return "<invalid-or-redacted>"


def source_artifacts(metadata, app_id, diagnostics=None):
    diagnostics = diagnostics if diagnostics is not None else {}
    b = metadata.get("data", {})
    items = b.get("artifacts", [])
    require(isinstance(items, list), "Malformed source artifact inventory.")
    diagnostics["inventory"] = [
        {"name": safe_name(a.get("name")), "type": safe_name(a.get("type")),
         "size_in_bytes": a.get("size_in_bytes") if type(a.get("size_in_bytes")) is int else None}
        for a in items[:100] if isinstance(a, dict)]
    diagnostics["inventory_truncated"] = len(items) > 100
    require(len(items) <= 100 and all(isinstance(a, dict) for a in items), "Source artifact inventory limit/format rejected.")
    require(b.get("id") == BUILD_ID and b.get("app_id") == app_id and b.get("status") == "finished",
            "Source build identity/application/status mismatch.")
    require(b.get("commit", {}).get("hash") == SOURCE and b.get("branch") == BRANCH
            and b.get("workflow", {}).get("id") == "ios-denied-qa-testflight", "Source provenance mismatch.")
    names = [a.get("name") for a in items]
    require(all(isinstance(n, str) for n in names), "Invalid artifact name.")
    require(len({n.casefold() for n in names}) == len(names), "Duplicate/aliased source artifact names.")
    diagnostics["zip_selection"] = {"status": "CHECKING", "candidates": []}
    result = {"report_archives": []}
    for a in items:
        name = a["name"]
        base = PurePosixPath(name).name
        if base.casefold() in ("verified-qa.ipa", *REPORT_NAMES):
            require(base in ("verified-qa.ipa", *REPORT_NAMES)
                    and name in (base, REPORT_DIRECTORY + base), "Unexpected report/IPA artifact path.")
            require(base not in result, "Missing or ambiguous source artifact: " + base)
            limit = SIZE if base.endswith(".ipa") else MAX_JSON
            require(type(a.get("size_in_bytes")) is int and 0 < a["size_in_bytes"] <= limit, "Invalid artifact size.")
            if base.endswith(".ipa"):
                require(a["size_in_bytes"] == SIZE and a.get("type") == "ipa", "IPA artifact metadata mismatch.")
            else:
                require(a.get("type") == "glob_matched", "Unexpected direct report artifact type.")
            checked_url(a.get("short_lived_download_url", ""))
            result[base] = a
        elif name.lower().endswith(".zip"):
            candidate = {"name": safe_name(name), "type": safe_name(a.get("type")), "status": "CHECKING"}
            diagnostics["zip_selection"]["candidates"].append(candidate)
            if not isinstance(a.get("type"), str) or a["type"] not in REPORT_ARCHIVE_TYPES:
                candidate.update(status="REJECTED", reason="unsupported_artifact_type")
                continue
            require(type(a.get("size_in_bytes")) is int and 0 < a["size_in_bytes"] <= MAX_ZIP, "ZIP artifact exceeds size limit.")
            checked_url(a.get("short_lived_download_url", ""))
            result["report_archives"].append(a)
            candidate["status"] = "SELECTED"
    diagnostics["zip_selection"]["status"] = "PASS" if result["report_archives"] else "NO_SUPPORTED_ARCHIVE"
    require("verified-qa.ipa" in result, "Missing or ambiguous source artifact: verified-qa.ipa")
    require(len(result["report_archives"]) <= MAX_ARCHIVES, "Too many source report archives.")
    require(sum(a["size_in_bytes"] for a in result["report_archives"]) <= MAX_ZIP,
            "Combined report archive size exceeds limit.")
    for name in REPORT_NAMES:
        require(name in result or result["report_archives"], "Missing or ambiguous source artifact: " + name)
    return result


def zip_reports(body, diagnostic):
    """Read only the exact report members into memory; never extract archive paths."""
    diagnostic.update(status="CHECKING", open_status="RUNNING", validation_status="NOT_RUN",
                      report_matching_status="NOT_RUN", entries_checked=0, reports=[])
    try:
        require(len(body) <= MAX_ZIP, "ZIP download exceeds size limit.")
        with zipfile.ZipFile(io.BytesIO(body)) as archive:
            diagnostic.update(open_status="PASS", validation_status="RUNNING")
            infos = archive.infolist()
            require(0 < len(infos) <= MAX_ZIP_ENTRIES, "ZIP entry-count limit exceeded.")
            require(sum(i.file_size for i in infos) <= MAX_UNPACKED, "ZIP expanded size exceeds limit.")
            seen = {}
            selected = {}
            for entry in infos:
                name = entry.filename
                require(name == entry.orig_filename and 0 < len(name) <= 300 and "\\" not in name
                        and ":" not in name and not name.startswith("/") and "\x00" not in name,
                        "Unsafe ZIP member path.")
                parts = name.rstrip("/").split("/")
                require(all(p not in ("", ".", "..") for p in parts), "ZIP path traversal/normalization rejected.")
                canonical = "/".join(parts).casefold()
                require(canonical not in seen, "Duplicate/aliased ZIP member.")
                seen[canonical] = entry.is_dir()
                kind = stat.S_IFMT(entry.external_attr >> 16)
                require(kind in (0, stat.S_IFREG, stat.S_IFDIR), "ZIP link/special-file member forbidden.")
                require(kind != stat.S_IFDIR or entry.is_dir(), "ZIP directory metadata mismatch.")
                require(kind != stat.S_IFREG or not entry.is_dir(), "ZIP file metadata mismatch.")
                require(not entry.flag_bits & 1, "Encrypted ZIP member forbidden.")
                require(entry.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED), "Unsupported ZIP compression.")
                require(0 <= entry.file_size <= MAX_ENTRY and 0 <= entry.compress_size <= MAX_ZIP,
                        "ZIP member size limit exceeded.")
                require(entry.file_size <= max(1, entry.compress_size) * 200, "ZIP compression ratio limit exceeded.")
                require(not entry.is_dir() or entry.file_size == 0, "Invalid ZIP directory payload.")
                diagnostic["entries_checked"] += 1
                base = parts[-1]
                if base.casefold() in REPORT_NAMES:
                    require(name == REPORT_DIRECTORY + base and base in REPORT_NAMES and not entry.is_dir(),
                            "Report found at unexpected ZIP member path.")
                    require(base not in selected and entry.file_size <= MAX_JSON, "Ambiguous or oversized ZIP report.")
                    selected[base] = entry
            for path in seen:
                parts = path.split("/")
                require(all(seen.get("/".join(parts[:i]), True) for i in range(1, len(parts))),
                        "ZIP file/directory path collision.")
            diagnostic.update(validation_status="PASS", report_matching_status="RUNNING")
            result = {}
            for name, entry in selected.items():
                with archive.open(entry) as source:
                    data = source.read(MAX_JSON + 1)
                require(len(data) == entry.file_size and len(data) <= MAX_JSON, "ZIP report size mismatch.")
                result[name] = data
                diagnostic["reports"].append(REPORT_DIRECTORY + name)
            diagnostic.update(status="PASS", report_matching_status="PASS")
            return result
    except (zipfile.BadZipFile, NotImplementedError, RuntimeError, EOFError):
        zip_failure(diagnostic)
        raise UploadCheckError("Corrupt or unsupported report ZIP.") from None
    except UploadCheckError as error:
        zip_failure(diagnostic)
        diagnostic["safe_detail"] = str(error)
        raise
    except Exception:
        zip_failure(diagnostic)
        raise UploadCheckError("Report ZIP processing failed; raw detail withheld.") from None


def zip_failure(diagnostic):
    diagnostic["status"] = "FAIL"
    for key in ("open_status", "validation_status", "report_matching_status"):
        if diagnostic.get(key) == "RUNNING":
            diagnostic[key] = "FAIL"


def load_source_reports(artifacts, diagnostic):
    found = {name: [] for name in REPORT_NAMES}
    diagnostic["zip_checks"] = []
    diagnostic["report_matching"] = {"status": "NOT_RUN"}
    for name in REPORT_NAMES:
        if name in artifacts:
            a = artifacts[name]
            body = fetch(a["short_lived_download_url"], limit=MAX_JSON)
            require(len(body) == a["size_in_bytes"], "Artifact JSON size mismatch.")
            found[name].append(body)
    for a in artifacts["report_archives"]:
        check = {"artifact_name": safe_name(a["name"]), "artifact_type": safe_name(a["type"]),
                 "status": "DOWNLOADING", "download_status": "RUNNING", "open_status": "NOT_RUN",
                 "validation_status": "NOT_RUN", "report_matching_status": "NOT_RUN"}
        diagnostic["zip_checks"].append(check)
        try:
            body = fetch(a["short_lived_download_url"], limit=MAX_ZIP)
            require(len(body) == a["size_in_bytes"], "ZIP download size mismatch.")
            check["download_status"] = "PASS"
        except Exception:
            check["status"] = "FAIL"
            check["download_status"] = "FAIL"
            raise
        for name, data in zip_reports(body, check).items():
            found[name].append(data)
    diagnostic["report_match_counts"] = {name: len(values) for name, values in found.items()}
    diagnostic["report_matching"]["status"] = "CHECKING"
    for name in REPORT_NAMES:
        if len(found[name]) != 1:
            diagnostic["report_matching"].update(status="FAIL", report=name, count=len(found[name]))
            raise UploadCheckError("Missing or ambiguous report across direct/ZIP artifacts: " + name)
    diagnostic["report_matching"]["status"] = "PASS"
    try:
        docs = {name: json.loads(values[0]) for name, values in found.items()}
    except (json.JSONDecodeError, UnicodeDecodeError):
        raise UploadCheckError("Report artifact contains invalid JSON; content withheld.") from None
    require(all(isinstance(value, dict) for value in docs.values()), "Report artifact must contain a JSON object.")
    return docs


def validate_reports(report, diag):
    for key in ("signed", "signature_verified", "entitlements_verified", "internal_only_export",
                "ipa_exported", "export_options_verified"):
        require(report.get(key) is True, "Source proof missing: " + key)
    require(report.get("status") == "PASS" and report.get("stage") == "verified-artifact"
            and report.get("source_commit") == SOURCE and report.get("uploaded") is False,
            "Source report failed or provenance/upload state differs.")
    require((report.get("bundle"), report.get("version"), report.get("build")) == (BUNDLE, VERSION, NUMBER),
            "Source report version mismatch.")
    require(report.get("test_unit") == UNIT and report.get("inspector") is False
            and sorted(report.get("dart_defines", [])) == sorted(DEFINES), "QA-only advertisement proof mismatch.")
    require(report.get("native_sdks") == SDKS, "Unexpected source SDK versions.")
    settings = report.get("runner_settings", {})
    require(settings.get("CONFIGURATION") == CONFIGURATION and settings.get("FLUTTER_BUILD_MODE") == "release"
            and settings.get("PLATFORM_NAME") == "iphoneos" and settings.get("PRODUCT_BUNDLE_IDENTIFIER") == BUNDLE
            and settings.get("INFOPLIST_FILE") == "Runner/Info-AdsQA.plist"
            and "OYNIKA_INTERNAL_ADS_QA" in settings.get("SWIFT_ACTIVE_COMPILATION_CONDITIONS", "").split()
            and "DEBUG" not in settings.get("SWIFT_ACTIVE_COMPILATION_CONDITIONS", "").split(), "QA native settings mismatch.")
    require(diag.get("status") == "PASS" and diag.get("stage") == "entitlements-verified"
            and diag.get("source_commit") == SOURCE and diag.get("rejected") is None
            and diag.get("failed_stage") is None and diag.get("comparison", {}).get("access_preserved") is True,
            "Source entitlement proof missing/failed.")
    require(not report.get("error") and not report.get("failed_stage"), "Source report contains failure evidence.")


def command(args, env, *, timeout=120):
    """Never echo command output or exception text; SDK tools can contain secrets."""
    result = subprocess.run(args, env=env, capture_output=True, timeout=timeout)
    require(result.returncode == 0, "External verification/upload command failed; raw output withheld.")
    return result.stdout


def sha256(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def validate_ipa(ipa, temp, team, baseline, diag, env):
    require(ipa.stat().st_size == SIZE and sha256(ipa) == SHA256,
            "Downloaded IPA does not match the Windows-approved bytes.")
    with zipfile.ZipFile(ipa) as archive:
        names = archive.namelist()
        require(len(names) == len(set(names)), "Duplicate IPA entries forbidden.")
        require(sum(i.file_size for i in archive.infolist()) <= 1024 * 1024 * 1024, "IPA unpacked size exceeds limit.")
        for name in names:
            p = PurePosixPath(name)
            require(not p.is_absolute() and ".." not in p.parts and "\\" not in name, "Unsafe IPA entry.")
    command(["ditto", "-x", "-k", str(ipa), str(temp)], env)
    apps = list((temp / "Payload").glob("*.app"))
    require(len(apps) == 1, "Ambiguous IPA app payload.")
    app = apps[0]
    info = plistlib.loads((app / "Info.plist").read_bytes())
    validate_info(info, APP, NUMBER, VERSION)
    require(info.get("TFInternalTestingOnly") is True, "Signed IPA internal-only marker missing.")
    require(b"TestFlight QA privacy state unavailable" in (app / "Runner").read_bytes(), "Native QA bridge marker missing.")
    require((app / "PrivacyInfo.xcprivacy").is_file(), "Runner privacy manifest missing.")
    for bundle, sdk in (("GoogleMobileAdsResources.bundle", "Google-Mobile-Ads-SDK"),
                        ("UserMessagingPlatformResources.bundle", "GoogleUserMessagingPlatform")):
        matches = list(app.rglob(bundle + "/Info.plist"))
        require(bool(matches), "SDK resource missing.")
        for path in matches:
            require(plistlib.loads(path.read_bytes()).get("CFBundleShortVersionString") == SDKS[sdk]
                    and (path.parent / "PrivacyInfo.xcprivacy").is_file(), "IPA SDK identity/manifest mismatch.")
    command(["codesign", "--verify", "--deep", "--strict", str(app)], env)
    ent = plistlib.loads(command(["codesign", "-d", "--entitlements", ":-", "--xml", str(app)], env))
    profile = plistlib.loads(command(["security", "cms", "-D", "-i", str(app / "embedded.mobileprovision")], env))
    comparison = compare_entitlements(ent, profile, team, baseline)
    require(selected_summary(ent) == diag.get("signed_application") and profile_summary(profile) == diag.get("provisioning_profile")
            and comparison == diag.get("comparison"), "IPA entitlements differ from PASS source proof.")
    require(not profile.get("ProvisionedDevices") and not profile.get("ProvisionsAllDevices"), "Not an App Store distribution profile.")
    require(profile.get("ExpirationDate", datetime.min).replace(tzinfo=timezone.utc) > datetime.now(timezone.utc), "Expired profile.")


def resources(raw):
    data = json.loads(raw)
    if isinstance(data, dict):
        data = data.get("data")
    require(isinstance(data, list) and all(isinstance(v, dict) for v in data), "Apple API returned unexpected JSON.")
    return data


def assert_absent(apple_id, env):
    apps = resources(command(["app-store-connect", "apps", "list", "--app-id", apple_id,
                             "--bundle-id-identifier", BUNDLE, "--strict-match-identifier",
                             "--json", "--disable-jwt-cache"], env))
    require(len(apps) == 1 and str(apps[0].get("id")) == apple_id
            and apps[0].get("attributes", {}).get("bundleId") == BUNDLE, "Existing App Store application not verified.")
    builds = resources(command(["app-store-connect", "builds", "list", "--app-id", apple_id,
                               "--build-version-number", NUMBER, "--pre-release-version", VERSION,
                               "--platform", "IOS", "--json", "--disable-jwt-cache"], env))
    require(not builds, "Build 1.0.1 (8) already exists; upload stopped without changing version.")


def validate_groups(groups):
    for group in groups:
        attributes = group.attributes
        require(isinstance(attributes.isInternalGroup, bool), "Unknown tester group classification.")
        if attributes.isInternalGroup:
            require(attributes.hasAccessToAllBuilds is False,
                    "Internal group automatically receives all builds, or status unknown; disable automatic distribution manually.")


def assert_no_automatic_distribution(apple_id, env):
    # Read-only existing Codemagic SDK client; never create/update groups or invitations.
    apple_api_diagnostics.step("legacy.sdk_import")
    from codemagic.apple import AppStoreConnectApiClient
    apple_api_diagnostics.step("legacy.client_init")
    client = AppStoreConnectApiClient(
        key_identifier=env["APP_STORE_CONNECT_KEY_IDENTIFIER"],
        issuer_id=env["APP_STORE_CONNECT_ISSUER_ID"],
        private_key=env["APP_STORE_CONNECT_PRIVATE_KEY"],
        log_requests=False, enable_jwt_cache=False, request_timeout=30)
    apple_api_diagnostics.step("legacy.groups_list")
    validate_groups(client.beta_groups.list(client.beta_groups.Filter(app=apple_id)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    args = parser.parse_args()
    root = args.root.resolve()
    out = root / "build/ios_qa_upload"
    out.mkdir(parents=True, exist_ok=True)
    report = {"status": "FAIL", "stage": "preflight", "uploaded": False,
              "source_build_id": BUILD_ID, "source_commit": SOURCE, "ipa_sha256": SHA256,
              "bundle": BUNDLE, "version": VERSION, "build": NUMBER,
              "review_requested": False, "tester_distribution_requested": False}
    try:
        manifest(root)
        token, team, apple_id, env = inputs(dict(os.environ))
        require(platform.system() == "Darwin", "Upload-only task requires a Codemagic macOS worker.")
        app_id = os.environ.get("CM_PROJECT_ID", "")
        require(bool(re.fullmatch(r"[a-f0-9]{24}", app_id)), "Codemagic application identity missing.")
        baseline = load_baseline(root / "tool/fixtures/ios_build7_keychain_baseline.json")
        report["stage"] = "authenticated-source-discovery"
        metadata = json.loads(fetch("https://codemagic.io/api/v3/builds/" + BUILD_ID, token=token))
        report["stage"] = "source-artifact-selection"
        report["artifact_discovery"] = {}
        artifacts = source_artifacts(metadata, app_id, report["artifact_discovery"])
        with tempfile.TemporaryDirectory(prefix="oynika-upload-") as directory:
            temp = Path(directory)
            report["stage"] = "source-report-resolution"
            docs = load_source_reports(artifacts, report["artifact_discovery"])
            report["stage"] = "source-report-validation"
            validate_reports(docs["report.json"], docs["entitlements-summary.json"])
            report["stage"] = "ipa-byte-identity"
            ipa = temp / "verified-qa.ipa"
            ipa.write_bytes(fetch(artifacts[ipa.name]["short_lived_download_url"], limit=SIZE))
            report["stage"] = "ipa-signature-and-entitlements"
            validate_ipa(ipa, temp, team, baseline, docs["entitlements-summary.json"], env)
            report.update(signature_verified=True, entitlements_verified=True, internal_only_verified=True)
            report["stage"] = "apple-duplicate-check"
            assert_absent(apple_id, env)
            report["stage"] = "apple-automatic-distribution-check"
            report["apple_distribution_diagnostic"] = {}
            apple_api_diagnostics.capture_legacy(lambda: assert_no_automatic_distribution(apple_id, env),
                                                 report["apple_distribution_diagnostic"])
            report["automatic_distribution_disabled_at_preflight"] = True
            # Hash immediately before the only mutating remote operation; no rebuild/re-sign/export.
            require(sha256(ipa) == SHA256, "IPA changed after verification.")
            report["stage"] = "upload"
            report["upload_attempted"] = True
            command(["app-store-connect", "publish", "--path", str(ipa), "--enable-package-validation",
                     "--disable-jwt-cache", "--altool-retries", "1"], env, timeout=600)
            report.update(status="PASS", stage="uploaded-awaiting-apple-processing", uploaded=True,
                          apple_internal_only_status="MANUAL CHECK REQUIRED")
    except Exception as error:
        # Never stringify transport/subprocess/JSON/native errors: may include signed URLs, tokens or raw profiles.
        selection = report.get("artifact_discovery", {}).get("zip_selection", {})
        if selection.get("status") == "CHECKING":
            selection["status"] = "FAIL"
        for candidate in selection.get("candidates", []):
            if candidate.get("status") == "CHECKING":
                candidate["status"] = "FAIL"
        report["error"] = "Stopped at the recorded stage. Sensitive command/network output intentionally withheld."
        if isinstance(error, UploadCheckError):
            report["safe_detail"] = str(error)
        if report.get("upload_attempted"):
            report["upload_result"] = "UNKNOWN_OR_FAILED_CHECK_APP_STORE_CONNECT_BEFORE_RETRY"
        print("QA upload stopped at " + report["stage"] + "; no review/distribution requested.")
    finally:
        (out / "upload-report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
