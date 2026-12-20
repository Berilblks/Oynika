# Faz 3.2 — iOS denied QA compile workflow

## Scope and status

Prepared `ios-denied-qa-compile` as an independent, manually started Codemagic
workflow. This phase validates an **unsigned physical-device Debug build**, not
runtime ad behavior or installation. No build, signing setup, deployment,
commit or push was performed during preparation. Phase 3/3.1 candidate source,
production policy, Android behavior, game opportunities and cooldown remain
unchanged. The existing iPad workflow block is unchanged; production Workflow
Editor settings are not edited by this work.

## Completed Codemagic compile verification (user-supplied evidence)

The user subsequently reported the successful Codemagic execution below. This
updates the preparation-time status; it does not claim a local Windows native
build or an independently downloaded/verified artifact.

| Evidence | Reported result |
| --- | --- |
| Build ID | `6b27c3006ab779f54a446573` |
| Branch | `qa/ios-denied-ads` |
| Source commit | `d6626c1e3f43017367c2201bd49ee68bd1394455` |
| report.json status | PASS |
| Flutter | 3.38.10 |
| Google Mobile Ads native SDK | 13.13.0 |
| UMP native SDK | 3.1.0 |
| Configuration / platform | Debug / iphoneos |
| Swift DEBUG / architecture | enabled / arm64 |
| debug_bridge_marker_present | true |
| Three QA dart-defines / official Google test unit | correct |
| runtime_verified / signed / published | false / false / false |

**Phase 3.2 native compile: PASS, according to the supplied report.json results.**
The candidate native branch containing PPT and coarse-location API calls compiled.
Runtime property readback, consent transitions, SDK network/storage behavior and
physical iPhone ad display remain unverified. No installable, signed IPA or
TestFlight upload is established by this compile result.

## Workflow

- macOS M2 worker; Flutter **3.38.10**; Xcode **26.6**; CocoaPods available on worker.
- Manual only: no `triggering`, signing integration or `publishing` section.
- 25-minute maximum. No interactive wait or VNC session.
- Checkout must match the full `CM_COMMIT` SHA. No historical source fallback.
- Reject tracked modifications before dependency/configuration steps.
- Enforce pubspec.lock; resolve native pods with `pod install` (no deliberate
  package upgrade or `pod update`). Record actual resolved GMA/UMP versions.
- Accept GMA 13.x >= 13.13.0 and UMP 3.x >= 3.1.0 (Build 7 baseline); stop on
  older or new-major versions for review. These are validation bounds, not a
  claim about every future build. The execution reported above resolved
  GMA 13.13.0 / UMP 3.1.0.
- Build explicitly uses `flutter build ios --debug --no-codesign --no-pub`,
  `--target=lib/main.dart`, plus exactly:

```text
--dart-define=OYNIKA_ADS_QA=true
--dart-define=OYNIKA_ADS_TEST_MODE=true
--dart-define=OYNIKA_IOS_DENIED_QA=true
```

Inherited Dart build arguments, build mode, Xcode override and OYNIKA flags are
removed from the helper's child-process environment. No debug geography,
test-device identifier or consent reset is supplied.

## Swift/native proof

The helper creates a **job-local**, ignored `build/ios_denied_qa_compile/qa-only.xcconfig`.
It sets `SWIFT_ACTIVE_COMPILATION_CONDITIONS = $(inherited) DEBUG` and disables
code signing for this process only, via `XCODE_XCCONFIG_FILE`. It does not edit
Runner project/xcconfig files or weaken the existing `#if DEBUG` guard.

Before and after compilation, `xcodebuild -showBuildSettings -json` must report
Runner / Debug / iphoneos / Swift DEBUG / signing disabled / com.oynika.app.
RunnerTests DEBUG is insufficient. The helper checks the native candidate source
retains PPT `.disabled`, coarse-location collection `false`, and the release
`debugOnly` fallback.

Success additionally requires an arm64 device executable and the DEBUG-only
`QA privacy state unavailable` marker in Runner or Runner.debug.dylib. Merely
finding the method name is insufficient because it also exists in Release.
Together with effective DEBUG and successful compilation, this checks that the
candidate branch containing the GMA APIs is type-checked and included.
It does **not** verify runtime PPT readback or tracking behavior.

`codesign --verify` must confirm the app is unsigned; no provisioning profile
may be embedded. No IPA is exported. The app bundle is deliberately not an artifact.

## Test ads and existing safety gates

All three application Dart flags are checked in generated Flutter configuration;
Flutter 3.38.10's own injected version/feature metadata is separately allowlisted.
Unknown application flags and duplicate keys fail verification. Existing
Dart policy tests check official-unit selection and production/debug gating.
The candidate backend's official-unit guard remains intact. The iOS interstitial
test unit is `ca-app-pub-3940256099942544/4411468910`.
This compile job does not initialize the SDK on a device or send ad requests.
Production AdMob IDs, Info.plist and production SDK/consent policy are unchanged.

## Artifacts and failures

`build/ios_denied_qa_compile/` contains:

- `report.json`: source SHA, Flutter and resolved native versions, selected Runner
  build settings, compile result, architecture and native marker evidence.
- `summary.txt`: PASS/FAIL and scope limitation.
- Per-step `.log` files, including compile diagnostics and unsigned verification.

Failure produces a nonzero exit status and report where the helper can run.
Checkout/tool startup failure or job timeout can prevent report finalization;
Codemagic job logs remain the fallback. Never interpret configuration tests alone
as a native build PASS. Logs must remain private and be reviewed before sharing.
No environment dump, certificate, private key or provisioning artifact is collected.

## Codemagic user steps — after separate source-delivery approval

1. Approve the eventual scoped commit/push of Phase 3/3.1 candidate sources and
   this workflow. Local uncommitted changes are not available to Codemagic.
   **No commit/push is authorized by the current preparation task.**
2. In Codemagic, select this repository and YAML workflow
   **ios-denied-qa-compile**, using the exact candidate commit/branch. Do not
   select the App Store or iPad screenshot workflow.
3. Do not add certificates, profiles, App Store publishing, external build flags
   or signing variable groups. The three QA flags are supplied by the helper.
4. Confirm the worker offers Xcode 26.6. If unavailable, stop and choose a
   compatible version through a reviewed configuration change; no silent fallback.
5. Manually start only after build authorization. Download the report and logs
   from artifacts. Verify the reported SHA, native versions, DEBUG settings,
   `debug_bridge_marker_present: true`, unsigned result and overall PASS.
6. If SDK resolution or native compilation fails, preserve logs for diagnosis.
   Do not remove guards or switch to Release to obtain a green result.

No Apple Development certificate, provisioning profile or registered device is
needed for this stage. A successful result is not an installable iPhone QA build.
Physical-device Debug launch/debugger connectivity remains a later phase.

## Local checks

Run portable helper tests (including mocked process orchestration), existing
screenshot/static tests, relevant Flutter ad/ATT regression tests,
`fvm flutter analyze` and `git diff --check`.
The native compilation and dependency-resolution check has now passed according
to the user-supplied Codemagic result above. Runtime iPhone validation remains
**MANUAL CHECK REQUIRED**.

Preparation results on Windows:

- `fvm flutter analyze`: PASS, no issues (also repeated with `--no-pub`).
- Relevant seven Flutter ad/ATT test files: **94 tests PASS**.
- Python QA helper + existing screenshot + release-static suite: **54 tests PASS**
  (18 QA helper, 30 screenshot, 6 static).
- `git diff --check`: PASS. Git's CRLF conversion notices are not whitespace failures.
- Existing screenshot workflow content: unchanged, verified by regression check.
- At preparation time no native build had run. The later Codemagic result is
  recorded separately above; no runtime result is claimed.

## References

- [Codemagic Flutter builds](https://docs.codemagic.io/yaml-quick-start/building-a-flutter-app/)
- [Apple build settings](https://developer.apple.com/documentation/xcode/build-settings-reference)
- [Flutter 3.38.10 iOS debug launch restriction](https://github.com/flutter/flutter/blob/3.38.10/engine/src/flutter/shell/platform/darwin/ios/framework/Source/FlutterEngine.mm#L248)
