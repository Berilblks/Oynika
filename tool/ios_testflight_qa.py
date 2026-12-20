"""Build/export a policy-isolated INTERNAL-ONLY Oynika QA artifact; never upload it."""

import argparse
import base64
import json
import os
from pathlib import Path
import platform
import plistlib
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from datetime import datetime, timezone

from ios_denied_qa_compile import FLUTTER, FLUTTER_METADATA, require, validate_source, validate_versions

BUNDLE = "com.oynika.app"
FLAVOR = "iosAdsQa"
CONFIGURATION = "Release-iosAdsQa"
UNIT = "ca-app-pub-3940256099942544/4411468910"
DEFINES = ("OYNIKA_ADS_QA=true", "OYNIKA_ADS_TEST_MODE=true", "OYNIKA_IOS_TESTFLIGHT_QA=true")
EXPORT = {"testFlightInternalTestingOnly": True, "destination": "export",
          "manageAppVersionAndBuildNumber": False}


def existing_app_id(root):
    """Reuse the source app identity, never accept a new QA AdMob identity."""
    production = plistlib.loads((root / "ios/Runner/Info.plist").read_bytes())
    qa = plistlib.loads((root / "ios/Runner/Info-AdsQA.plist").read_bytes())
    app = production.get("GADApplicationIdentifier")
    require(app == "ca-app-pub-8170413007027196~9161134058", "Existing Oynika AdMob identity changed.")
    expected = {**production, "OynikaInternalAdsQA": True,
                "OynikaQaConfiguration": "$(CONFIGURATION)", "OynikaAdsBuildVariant": "internalTestflightQa"}
    require(qa == expected, "QA plist must preserve production identity/permissions, adding only QA markers.")
    return app


def validate_inputs(env, app):
    require("OYNIKA_QA_ADMOB_APP_ID" not in env, "Remove the obsolete separate-QA AdMob variable.")
    require(app == "ca-app-pub-8170413007027196~9161134058", "Existing Oynika App ID required.")
    number = env.get("OYNIKA_QA_BUILD_NUMBER", "")
    require(bool(re.fullmatch(r"[1-9][0-9]{0,8}", number)), "Choose a fresh build number from the existing App Store Connect record.")
    version = env.get("OYNIKA_QA_VERSION", "")
    require(bool(re.fullmatch(r"(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)", version)),
            "Choose an uploadable marketing version in the existing App Store Connect record; no automatic version bump.")
    team = env.get("OYNIKA_QA_APPLE_TEAM_ID", "")
    require(bool(re.fullmatch(r"[A-Z0-9]{10}", team)), "Set the QA signing Team ID.")
    return app, number, team


def validate_export(options, team):
    for key, value in EXPORT.items():
        require(options.get(key) == value, f"Unsafe export option: {key}.")
    require(options.get("method") in ("app-store", "app-store-connect"), "Must use App Store distribution.")
    require(options.get("teamID") == team, "Unexpected export Team ID.")
    require(set(options.get("provisioningProfiles", {})) == {BUNDLE}, "Export must target only the existing Oynika profile.")


def validate_settings(records, app, team):
    runners = [r["buildSettings"] for r in records if r.get("target") == "Runner"]
    require(len(runners) == 1, "Runner settings missing or ambiguous.")
    s = runners[0]
    for key, value in {"CONFIGURATION": CONFIGURATION, "PLATFORM_NAME": "iphoneos",
                       "PRODUCT_BUNDLE_IDENTIFIER": BUNDLE, "DEVELOPMENT_TEAM": team}.items():
        require(s.get(key) == value, f"Unexpected QA setting: {key}.")
    flags = s.get("SWIFT_ACTIVE_COMPILATION_CONDITIONS", "").split()
    require("OYNIKA_INTERNAL_ADS_QA" in flags and "DEBUG" not in flags,
            "QA native flag required; global DEBUG forbidden.")
    require(s.get("FLUTTER_BUILD_MODE") == "release", "QA must be Release/AOT.")
    require(s.get("INFOPLIST_FILE") == "Runner/Info-AdsQA.plist", "Production plist forbidden.")
    require(s.get("CODE_SIGNING_ALLOWED", "YES") != "NO", "QA IPA must be distribution signed.")
    identity = s.get("CODE_SIGN_IDENTITY", "")
    require(identity.startswith(("Apple Distribution", "iPhone Distribution"))
            or bool(re.fullmatch(r"[A-Fa-f0-9]{40}", identity)), "Distribution signing identity required.")
    return {k: s.get(k) for k in ("CONFIGURATION", "PLATFORM_NAME", "PRODUCT_BUNDLE_IDENTIFIER",
             "SWIFT_ACTIVE_COMPILATION_CONDITIONS", "FLUTTER_BUILD_MODE", "INFOPLIST_FILE")}


def validate_defines(config):
    entries = dict(line.split("=", 1) for line in config.splitlines() if "=" in line and not line.startswith("//"))
    decoded = [base64.b64decode(v, validate=True).decode() for v in entries.get("DART_DEFINES", "").split(",") if v]
    keys = [v.split("=", 1)[0] for v in decoded]
    require(len(keys) == len(set(keys)), "Duplicate Dart defines.")
    # Flutter adds the flavor and SDK metadata itself.
    application = {v for v in decoded if v.split("=", 1)[0] not in FLUTTER_METADATA | {"FLUTTER_APP_FLAVOR"}}
    require(application == set(DEFINES), "Unexpected/missing QA application defines.")
    require("FLUTTER_APP_FLAVOR=iosAdsQa" in decoded, "Flutter QA flavor missing.")


def validate_info(info, app, number, version):
    for key, value in {"CFBundleIdentifier": BUNDLE, "CFBundleDisplayName": "Oynika",
        "CFBundleShortVersionString": version, "CFBundleVersion": number,
        "GADApplicationIdentifier": app, "OynikaInternalAdsQA": True,
        "OynikaQaConfiguration": CONFIGURATION, "OynikaAdsBuildVariant": "internalTestflightQa",
        "GADDelayAppMeasurementInit": True}.items():
        require(info.get(key) == value, f"Invalid archive Info.plist field: {key}.")
    require(bool(info.get("NSUserTrackingUsageDescription")), "Missing ATT description.")


def validate_entitlements(entitlements, team, *, profile=False):
    require(entitlements.get("application-identifier") == team + "." + BUNDLE, "Unexpected signed app identifier.")
    require(entitlements.get("get-task-allow", False) is False, "Debug entitlement forbidden.")
    for key in ("com.apple.security.application-groups", "com.apple.developer.icloud-container-identifiers"):
        require(not entitlements.get(key), "Shared production data capability forbidden.")
    # Apple profiles can authorize TEAM.*; the SIGNED app may only request its
    # existing app group. Profile permissions are not the effective entitlements.
    permitted = {team + "." + BUNDLE}
    if profile:
        permitted.add(team + ".*")
    require(set(entitlements.get("keychain-access-groups", [])) <= permitted,
            "Shared keychain access forbidden.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--source-commit", required=True)
    args = parser.parse_args()
    root = args.root.resolve()
    out = root / "build/ios_testflight_qa"
    out.mkdir(parents=True, exist_ok=True)
    verified_ipa = out / "verified-qa.ipa"
    # Never publish a leftover artifact after a failed rerun.
    verified_ipa.unlink(missing_ok=True)
    report = {"status": "FAIL", "signed": False, "runtime_verified": False,
              "uploaded": False, "internal_only_export": False}
    env = dict(os.environ)
    for key in ("DART_DEFINES", "FLUTTER_BUILD_ARGS", "FLUTTER_BUILD_MODE", "XCODE_XCCONFIG_FILE"):
        env.pop(key, None)
    for key in tuple(env):
        if key.startswith("OYNIKA_") and not key.startswith("OYNIKA_QA_"):
            env.pop(key)

    def run(label, command, cwd=root):
        with (out / f"{label}.log").open("w", encoding="utf-8") as log, \
             (out / f"{label}-stderr.log").open("w", encoding="utf-8") as errors:
            process = subprocess.run(command, cwd=cwd, env=env, stdout=log, stderr=errors, text=True)
        require(process.returncode == 0, f"{label} failed; inspect private QA logs.")
        return (out / f"{label}.log").read_text(encoding="utf-8")

    try:
        app, number, team = validate_inputs(env, existing_app_id(root))
        version_name = env["OYNIKA_QA_VERSION"]
        require(platform.system() == "Darwin", "Codemagic macOS worker required.")
        sha = run("source", ["git", "rev-parse", "HEAD"]).strip()
        validate_source(args.source_commit, sha)
        require(not run("tracked-state", ["git", "diff", "HEAD", "--name-only"]).strip(), "Dirty tracked checkout.")
        report["source_commit"] = sha
        version = json.loads(run("flutter-version", ["flutter", "--version", "--machine"]))
        require(version.get("frameworkVersion") == FLUTTER, "Flutter version mismatch.")
        report["flutter"] = version
        run("pub", ["flutter", "pub", "get", "--enforce-lockfile"])
        flags = ["--release", "--flavor", FLAVOR, "--no-pub", "--target=lib/main.dart",
                 "--build-name=" + version_name, "--build-number=" + number]
        flags += ["--dart-define=" + value for value in DEFINES]
        run("configure", ["flutter", "build", "ios", "--config-only", "--no-codesign"] + flags)
        run("pods", ["pod", "install"], root / "ios")
        report["native_sdks"] = validate_versions((root / "ios/Podfile.lock").read_text())
        export_path = out / "internal-export.plist"
        run("signing", ["xcode-project", "use-profiles", "--project", "ios/Runner.xcodeproj",
            "--export-options-plist", str(export_path), "--custom-export-options=" + json.dumps(EXPORT)])
        validate_export(plistlib.loads(export_path.read_bytes()), team)
        settings = json.loads(run("settings", ["xcodebuild", "-workspace", "Runner.xcworkspace",
            "-scheme", FLAVOR, "-configuration", CONFIGURATION, "-sdk", "iphoneos",
            "-destination", "generic/platform=iOS", "-showBuildSettings", "-json"], root / "ios"))
        report["runner_settings"] = validate_settings(settings, app, team)
        for old_ipa in (root / "build/ios/ipa").glob("*.ipa"):
            old_ipa.unlink()  # CI output only: stale artifacts must never pass validation.
        # configuration-only --no-codesign does not persist a signing override;
        # settings above must be signed Release before invoking build ipa.
        run("archive", ["flutter", "build", "ipa", "--export-options-plist=" + str(export_path)] + flags)
        validate_defines((root / "ios/Flutter/Generated.xcconfig").read_text())
        validate_export(plistlib.loads(export_path.read_bytes()), team)
        ipas = list((root / "build/ios/ipa").glob("*.ipa"))
        require(len(ipas) == 1, "Expected exactly one fresh QA IPA.")
        with tempfile.TemporaryDirectory(prefix="oynika-qa-") as directory:
            temp = Path(directory)
            with zipfile.ZipFile(ipas[0]) as archive:
                for entry in archive.namelist():
                    require(not entry.startswith("/") and ".." not in Path(entry).parts, "Unsafe IPA path.")
            subprocess.run(["ditto", "-x", "-k", str(ipas[0]), str(temp)],
                           capture_output=True, check=True)
            apps = list((temp / "Payload").glob("*.app"))
            require(len(apps) == 1, "Ambiguous QA payload.")
            app_path = apps[0]
            validate_info(plistlib.loads((app_path / "Info.plist").read_bytes()), app, number, version_name)
            binary = (app_path / "Runner").read_bytes()
            require(b"TestFlight QA privacy state unavailable" in binary, "QA native branch missing in archive.")
            for name in ("PrivacyInfo.xcprivacy",):
                require((app_path / name).is_file(), "Runner privacy manifest missing.")
            for bundle, sdk in (("GoogleMobileAdsResources.bundle", "Google-Mobile-Ads-SDK"),
                                ("UserMessagingPlatformResources.bundle", "GoogleUserMessagingPlatform")):
                matches = list(app_path.rglob(bundle + "/Info.plist"))
                require(bool(matches), "Missing SDK version resource: " + sdk)
                for info_path in matches:
                    require(plistlib.loads(info_path.read_bytes()).get("CFBundleShortVersionString") == report["native_sdks"][sdk],
                            "Native archive SDK version differs from Podfile.lock: " + sdk)
                    require((info_path.parent / "PrivacyInfo.xcprivacy").is_file(), "SDK privacy manifest missing: " + sdk)
            run("signature", ["codesign", "--verify", "--deep", "--strict", str(app_path)])
            # Never place raw entitlements/profile contents (may contain device IDs)
            # in logs or artifacts. Inspect them in memory only.
            ent = subprocess.run(["codesign", "-d", "--entitlements", ":-", str(app_path)],
                                 capture_output=True, check=True).stdout
            validate_entitlements(plistlib.loads(ent), team)
            profile = subprocess.run(["security", "cms", "-D", "-i", str(app_path / "embedded.mobileprovision")],
                                     capture_output=True, check=True).stdout
            profile = plistlib.loads(profile)
            validate_entitlements(profile.get("Entitlements", {}), team, profile=True)
            require(not profile.get("ProvisionedDevices") and not profile.get("ProvisionsAllDevices"),
                    "Development/Ad Hoc/Enterprise profile forbidden.")
            require(profile.get("ExpirationDate", datetime.min).replace(tzinfo=timezone.utc) > datetime.now(timezone.utc),
                    "Expired distribution profile.")
        shutil.copy2(ipas[0], verified_ipa)
        report.update(status="PASS", signed=True, internal_only_export=True,
                      bundle=BUNDLE, version=version_name, build=number, test_unit=UNIT,
                      inspector=False, dart_defines=list(DEFINES))
    except Exception as error:
        report["error"] = str(error)
        print("QA preparation/build stopped: " + str(error), file=sys.stderr)
    finally:
        (out / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
