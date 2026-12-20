"""Read-only isolation audit for a future clean production archive. No build/upload."""

import argparse
import base64
import hashlib
import json
from pathlib import Path
import plistlib
import sys
import zipfile

from ios_denied_qa_compile import require

BUNDLE = "com.oynika.app"
APP_ID = "ca-app-pub-8170413007027196~9161134058"
QA_KEYS = {"OynikaInternalAdsQA", "OynikaQaConfiguration", "OynikaAdsBuildVariant"}
QA_FLAGS = {"OYNIKA_ADS_QA", "OYNIKA_ADS_TEST_MODE", "OYNIKA_IOS_DENIED_QA",
            "OYNIKA_IOS_TESTFLIGHT_QA", "OYNIKA_UMP_DEBUG_EEA"}


def validate_settings(records):
    runners = [r["buildSettings"] for r in records if r.get("target") == "Runner"]
    require(len(runners) == 1, "Ambiguous production Runner settings.")
    s = runners[0]
    for key, expected in {"CONFIGURATION": "Release", "PLATFORM_NAME": "iphoneos",
                          "PRODUCT_BUNDLE_IDENTIFIER": BUNDLE, "INFOPLIST_FILE": "Runner/Info.plist"}.items():
        require(s.get(key) == expected, "Production setting mismatch: " + key)
    flags = s.get("SWIFT_ACTIVE_COMPILATION_CONDITIONS", "").split()
    require("OYNIKA_INTERNAL_ADS_QA" not in flags and "DEBUG" not in flags, "QA/DEBUG native flag in production.")
    require(s.get("FLUTTER_BUILD_MODE", "release") == "release", "Production must be Release/AOT.")


def validate_defines(config):
    entries = dict(line.split("=", 1) for line in config.splitlines() if "=" in line and not line.startswith("//"))
    require(entries.get("FLUTTER_BUILD_MODE", "release") == "release", "Unexpected production mode override.")
    values = [base64.b64decode(v, validate=True).decode() for v in entries.get("DART_DEFINES", "").split(",") if v]
    require(all("=" in v for v in values), "Malformed production Dart define.")
    definitions = dict(v.split("=", 1) for v in values)
    require(len(definitions) == len(values), "Duplicate production Dart define.")
    for name in QA_FLAGS:
        require(definitions.get(name, "false") == "false", "Enabled/invalid QA production flag: " + name)
    require(not definitions.get("OYNIKA_ADMOB_TEST_DEVICE_IDS"), "Test devices in clean production configuration.")
    require(not definitions.get("FLUTTER_APP_FLAVOR"), "Production must use the normal Runner scheme.")


def validate_info(info):
    require(info.get("CFBundleIdentifier") == BUNDLE and info.get("GADApplicationIdentifier") == APP_ID,
            "Production identity changed.")
    require(not QA_KEYS.intersection(info), "QA metadata in production plist.")
    require(info.get("GADDelayAppMeasurementInit") is True, "Production delayed measurement configuration changed.")


def validate_export(options):
    require(options.get("testFlightInternalTestingOnly", False) is False, "Internal-only QA export cannot become production.")
    require(options.get("method") in ("app-store", "app-store-connect"), "Not an App Store export.")
    require(options.get("destination", "export") == "export", "Audit local export before any upload.")


def validate_binary(data):
    require(b"TestFlight QA privacy state unavailable" not in data, "Release QA implementation in production executable.")
    require(b"QA privacy state unavailable" not in data, "Debug QA implementation in production executable.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ipa", type=Path, required=True)
    parser.add_argument("--settings-json", type=Path, required=True)
    parser.add_argument("--generated-xcconfig", type=Path, required=True)
    parser.add_argument("--export-options", type=Path, required=True)
    args = parser.parse_args()
    result = {"status": "FAIL", "scope": "configuration and artifact QA isolation only",
              "runtime_verified": False, "signature_verified": False, "uploaded": False}
    try:
        validate_settings(json.loads(args.settings_json.read_text()))
        validate_defines(args.generated_xcconfig.read_text())
        validate_export(plistlib.loads(args.export_options.read_bytes()))
        with zipfile.ZipFile(args.ipa) as archive:
            infos = [name for name in archive.namelist() if name.startswith("Payload/") and name.count("/") == 2 and name.endswith(".app/Info.plist")]
            require(len(infos) == 1, "Unexpected IPA payload.")
            validate_info(plistlib.loads(archive.read(infos[0])))
            prefix = infos[0].removesuffix("Info.plist")
            validate_binary(archive.read(prefix + "Runner"))
        digest = hashlib.sha256()
        with args.ipa.open("rb") as artifact:
            for chunk in iter(lambda: artifact.read(1024 * 1024), b""):
                digest.update(chunk)
        result.update(status="PASS", ipa_sha256=digest.hexdigest())
    except Exception as error:
        result["error"] = str(error)
    print(json.dumps(result, indent=2))
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
