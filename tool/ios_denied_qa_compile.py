"""Manual macOS CI compile proof only: no signing, installation or publishing."""

import argparse
import base64
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys

FLUTTER = "3.38.10"
DEFINES = (
    "OYNIKA_ADS_QA=true",
    "OYNIKA_ADS_TEST_MODE=true",
    "OYNIKA_IOS_DENIED_QA=true",
)
# Flutter 3.38.10 injects these SDK metadata defines itself. They are not
# application/privacy flags and must not make an otherwise valid build fail.
FLUTTER_METADATA = {
    "FLUTTER_VERSION", "FLUTTER_CHANNEL", "FLUTTER_GIT_URL",
    "FLUTTER_FRAMEWORK_REVISION", "FLUTTER_ENGINE_REVISION", "FLUTTER_DART_VERSION",
    "FLUTTER_ENABLED_FEATURE_FLAGS",
}
TEST_UNIT = "ca-app-pub-3940256099942544/4411468910"
XCCONFIG = """// Ephemeral QA job only. Never include in Runner project files.
SWIFT_ACTIVE_COMPILATION_CONDITIONS = $(inherited) DEBUG
CODE_SIGNING_ALLOWED = NO
CODE_SIGNING_REQUIRED = NO
"""


def require(condition, message):
    if not condition:
        raise ValueError(message)


def validate_source(expected, actual):
    require(bool(re.fullmatch(r"[0-9a-f]{40}", expected or "")),
            "A full explicit candidate commit SHA is required; no historical fallback.")
    require(expected == actual.strip(), "Checkout SHA does not match requested candidate.")


def validate_versions(lock):
    versions = {}
    for name, minimum in (("Google-Mobile-Ads-SDK", (13, 13, 0)),
                          ("GoogleUserMessagingPlatform", (3, 1, 0))):
        match = re.search(r"^  - " + re.escape(name) + r" \((\d+\.\d+(?:\.\d+)?)\):?\s*$",
                          lock, re.MULTILINE)
        require(match is not None, f"Missing resolved {name} version in Podfile.lock.")
        version = tuple(int(n) for n in match[1].split("."))
        version += (0,) * (3 - len(version))
        # Deliberately stop at a new major; SDK privacy/API changes need review.
        require(version[0] == minimum[0] and version >= minimum,
                f"Unsupported {name} {match[1]}; review required (baseline {minimum}).")
        versions[name] = match[1]
    return versions


def validate_settings(records):
    runners = [r["buildSettings"] for r in records if r.get("target") == "Runner"]
    require(len(runners) == 1, "Expected exactly one Runner build-settings record.")
    s = runners[0]
    require(s.get("CONFIGURATION") == "Debug", "Runner must use Debug.")
    require(s.get("PLATFORM_NAME") == "iphoneos", "Must target physical iOS, not simulator.")
    require("DEBUG" in s.get("SWIFT_ACTIVE_COMPILATION_CONDITIONS", "").split(),
            "Runner Swift DEBUG condition is absent.")
    require(s.get("CODE_SIGNING_ALLOWED") == "NO", "Signing must be disabled.")
    require(s.get("PRODUCT_BUNDLE_IDENTIFIER") == "com.oynika.app", "Unexpected bundle ID.")
    return {k: s.get(k) for k in (
        "CONFIGURATION", "PLATFORM_NAME", "SWIFT_ACTIVE_COMPILATION_CONDITIONS",
        "CODE_SIGNING_ALLOWED", "PRODUCT_BUNDLE_IDENTIFIER", "ARCHS",
        "IPHONEOS_DEPLOYMENT_TARGET")}


def validate_generated(config):
    entries = dict(line.split("=", 1) for line in config.splitlines()
                   if "=" in line and not line.startswith("//"))
    # Flutter 3.38.10 does not always emit FLUTTER_BUILD_MODE here: Xcode's
    # validated Debug CONFIGURATION is the source of truth in that case.
    require(entries.get("FLUTTER_BUILD_MODE", "debug") == "debug",
            "Flutter build mode override is not Debug.")
    decoded = tuple(base64.b64decode(v, validate=True).decode() for v in
                    entries.get("DART_DEFINES", "").split(",") if v)
    require(all("=" in value for value in decoded), "Invalid generated dart-define.")
    keys = [value.split("=", 1)[0] for value in decoded]
    require(len(set(keys)) == len(keys), "Duplicate generated dart-define key.")
    application = [value for value in decoded if value.split("=", 1)[0] not in FLUTTER_METADATA]
    require(set(application) == set(DEFINES) and len(application) == len(DEFINES),
            "Unexpected/missing dart-defines; only the three QA flags are allowed.")


def validate_bridge(source):
    # Each production fallback must remain intact; no native source is rewritten.
    branch = re.search(r'if call.method == "configureDeniedQa" \{\s*#if DEBUG(.*?)#else(.*?)#endif',
                       source, re.DOTALL)
    require(branch is not None, "Missing DEBUG-gated candidate bridge.")
    for token in ("publisherPrivacyPersonalizationState = .disabled",
                  "coarseLocationCollectionEnabled = false",
                  "QA privacy state unavailable"):
        require(token in branch[1], f"Missing native candidate control: {token}")
    require('code: "debugOnly"' in branch[2], "Native release fallback must remain blocked.")


def validate_executable(data):
    # This long string exists only inside #if DEBUG's candidate branch. Merely
    # finding the method-channel name (present in Release too) is not evidence.
    require(b"QA privacy state unavailable" in data,
            "DEBUG-only bridge marker missing from compiled Runner executable.")


def clean_environment(parent, config_path):
    env = dict(parent)
    for key in tuple(env):
        if key in ("DART_DEFINES", "FLUTTER_BUILD_ARGS", "FLUTTER_BUILD_MODE",
                   "XCODE_XCCONFIG_FILE") or key.startswith("OYNIKA_"):
            env.pop(key)
    env["XCODE_XCCONFIG_FILE"] = str(config_path)
    env["COCOAPODS_DISABLE_STATS"] = "true"
    return env


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--source-commit", required=True)
    args = parser.parse_args()
    root = args.root.resolve()
    output = root / "build/ios_denied_qa_compile"
    output.mkdir(parents=True, exist_ok=True)
    report = {"status": "FAIL", "scope": "unsigned device Debug compilation only",
              "runtime_verified": False, "signed": False, "published": False}
    config_path = output / "qa-only.xcconfig"
    env = clean_environment(os.environ, config_path)

    def run(label, command, cwd=root):
        # No shell interpolation, environment dump, signing inputs or device IDs.
        with (output / f"{label}.log").open("w", encoding="utf-8") as log, \
             (output / f"{label}-stderr.log").open("w", encoding="utf-8") as errors:
            result = subprocess.run(command, cwd=cwd, env=env, stdout=log,
                                    stderr=errors, text=True)
        require(result.returncode == 0, f"{label} failed; see {label}.log.")
        return (output / f"{label}.log").read_text(encoding="utf-8")

    try:
        require(platform.system() == "Darwin", "Run only on a Codemagic macOS worker.")
        sha = run("source", ["git", "rev-parse", "HEAD"]).strip()
        validate_source(args.source_commit, sha)
        require(not run("tracked-state", ["git", "diff", "HEAD", "--name-only"]).strip(),
                "Tracked checkout changes exist before compilation.")
        report["source_commit"] = sha
        version = json.loads(run("flutter-version", ["flutter", "--version", "--machine"]))
        require(version.get("frameworkVersion") == FLUTTER, "Unexpected Flutter version.")
        report["flutter"] = version
        validate_bridge((root / "ios/Runner/AppDelegate.swift").read_text())
        require(TEST_UNIT in (root / "lib/core/ads/ios_denied_qa.dart").read_text(),
                "Missing official iOS test unit guard.")
        config_path.write_text(XCCONFIG, encoding="utf-8")
        run("pub-get", ["flutter", "pub", "get", "--enforce-lockfile"])
        command = ["flutter", "build", "ios", "--debug", "--no-codesign", "--no-pub",
                   "--target=lib/main.dart"]
        command += ["--dart-define=" + value for value in DEFINES]
        run("configure", command + ["--config-only"])
        run("pods", ["pod", "install"], root / "ios")
        report["native_sdks"] = validate_versions((root / "ios/Podfile.lock").read_text())
        run("xcode-version", ["xcodebuild", "-version"])

        def settings(label):
            records = json.loads(run(label, ["xcodebuild", "-workspace", "Runner.xcworkspace",
                "-scheme", "Runner", "-configuration", "Debug", "-sdk", "iphoneos",
                "-destination", "generic/platform=iOS", "-showBuildSettings", "-json"], root / "ios"))
            return validate_settings(records)

        report["runner_settings"] = settings("settings-before")
        run("compile", command)
        report["runner_settings_after"] = settings("settings-after")
        validate_generated((root / "ios/Flutter/Generated.xcconfig").read_text())
        executable = root / "build/ios/iphoneos/Runner.app/Runner"
        require(executable.is_file(), "Missing physical-device Runner executable.")
        # Xcode may place app code into Runner.debug.dylib, leaving a launch stub.
        native_images = [executable]
        debug_dylib = executable.parent / "Runner.debug.dylib"
        if debug_dylib.is_file():
            native_images.append(debug_dylib)
        validate_executable(b"".join(image.read_bytes() for image in native_images))
        report["native_images_checked"] = [image.name for image in native_images]
        architectures = run("architectures", ["lipo", "-archs", str(executable)]).split()
        require("arm64" in architectures, "Device arm64 executable missing.")
        require(not (executable.parent / "embedded.mobileprovision").exists(),
                "Unexpected provisioning profile in unsigned build.")
        # codesign --verify must fail for the unsigned device artifact.
        with (output / "unsigned-check.log").open("w") as log:
            signed = subprocess.run(["codesign", "--verify", str(executable.parent)],
                                    stdout=log, stderr=subprocess.STDOUT).returncode == 0
        require(not signed, "Unexpected valid signature in compile-only artifact.")
        require("not signed at all" in (output / "unsigned-check.log").read_text(),
                "codesign failed for a reason other than an unsigned artifact.")
        report.update(status="PASS", dart_defines=list(DEFINES),
                      test_interstitial_unit=TEST_UNIT, architectures=architectures,
                      debug_bridge_marker_present=True)
    except Exception as error:
        report["error"] = str(error)
        print(f"QA compile verification failed: {error}", file=sys.stderr)
    finally:
        (output / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        (output / "summary.txt").write_text(
            f"Result: {report['status']}\nCompile proof only; no runtime, signing, install or upload.\n"
            + report.get("error", "Native debug bridge compiled; physical iPhone testing still required.")
            + "\n", encoding="utf-8")
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
