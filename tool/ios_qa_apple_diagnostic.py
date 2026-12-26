"""Diagnostic-only Apple connection/groups. No IPA, signing, export or upload imports."""

import argparse
import json
import os
from pathlib import Path
import platform
import re

import apple_api_diagnostics as apple


def legacy_policy(env):
    groups = apple.legacy_groups(env)
    apple.step("legacy.automatic_distribution_policy")
    for group in groups:
        apple.require(type(group.attributes.isInternalGroup) is bool, "GROUP_FIELDS_MISSING_OR_INVALID")
        if group.attributes.isInternalGroup:
            apple.require(group.attributes.hasAccessToAllBuilds is False, "AUTOMATIC_DISTRIBUTION_BLOCKED")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    root = parser.parse_args().root.resolve()
    out = root / "build/ios_qa_apple_diagnostic"
    out.mkdir(parents=True, exist_ok=True)
    report = {"status": "FAIL", "read_only": True, "upload_capable": False, "uploaded": False,
              "review_requested": False, "tester_distribution_requested": False,
              "stage": "preflight", "legacy_probe": {"status": "NOT_RUN"}, "readonly_probe": {"status": "NOT_RUN"}}
    try:
        env = dict(os.environ)
        apple.require(platform.system() == "Darwin", "MACOS_REQUIRED")
        apple.require(env.get("CM_BRANCH") == "qa/ios-denied-ads", "QA_BRANCH_REQUIRED")
        apple.require(env.get("CM_WORKFLOW_NAME") == "ios-denied-qa-apple-diagnostic"
                      and env.get("CM_TRIGGER_SOURCE") == "api", "MANUAL_DIAGNOSTIC_WORKFLOW_REQUIRED")
        apple_id = env.get("OYNIKA_QA_APP_STORE_APPLE_ID", "")
        apple.require(bool(re.fullmatch(r"[1-9][0-9]{5,19}", apple_id)), "APP_ID_REQUIRED")
        report["runtime"] = apple.runtime(env)
        report["stage"] = "readonly-apple-probe"
        readonly_ok = apple.readonly_probe(env, apple_id, report["readonly_probe"])
        if report["readonly_probe"].get("app_identity_verified"):
            report["stage"] = "legacy-sdk-reproduction"
            try:
                apple.capture_legacy(lambda: legacy_policy(env), report["legacy_probe"])
            except Exception:
                pass  # restricted exception fields were captured; never print exception text
        if readonly_ok:
            error = report["legacy_probe"].get("error") or {}
            if report["legacy_probe"]["status"] == "PASS":
                report.update(status="PASS", conclusion="LEGACY_AND_READONLY_PASS")
            elif error.get("reason") == "AUTOMATIC_DISTRIBUTION_BLOCKED":
                report.update(status="PASS", conclusion="POLICY_BLOCKED_AS_EXPECTED")
            else:
                report["conclusion"] = "LEGACY_FAILED_READONLY_SUCCEEDED"
        else:
            report["conclusion"] = "READONLY_PROBE_FAILED"
        report["stage"] = "diagnostic-complete"
    except Exception as error:
        report["error"] = apple.safe_error(error, "readonly.sdk_import")
    finally:
        (out / "apple-diagnostic-report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print("Apple read-only diagnostic: " + report["status"] + "; upload capability absent.")
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
