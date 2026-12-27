import AppTrackingTransparency
import Flutter
import UIKit
#if DEBUG
import GoogleMobileAds
#endif
#if OYNIKA_INTERNAL_ADS_QA
import GoogleMobileAds
#endif
#if !DEBUG && !OYNIKA_INTERNAL_ADS_QA
import GoogleMobileAds
#endif

// UIKit landscapeLeft has Home on the left: natural device X points down.
// These interface names are opposite to UIDeviceOrientation's landscape names.
func whoLandscapeUpSign(for orientation: UIInterfaceOrientation) -> Double? {
  switch orientation {
  case .landscapeLeft: return -1.0
  case .landscapeRight: return 1.0
  default: return nil
  }
}

// Read only this app's persistent domain, never the global/managed/registration
// search domains included by dictionaryRepresentation(). UMP writes its IAB
// preferences into this same app sandbox. Keep every key in these consent
// namespaces: GPP section and TCF publisher keys can vary by region/version.
func adsConsentSignals(defaults: UserDefaults, applicationID: String) -> NSDictionary {
  let appPreferences = defaults.persistentDomain(forName: applicationID) ?? [:]
  return appPreferences.filter {
    $0.key.hasPrefix("IABTCF_") || $0.key.hasPrefix("IABGPP_") ||
    $0.key.hasPrefix("IABUSPrivacy_")
  } as NSDictionary
}

@main
@objc class AppDelegate: FlutterAppDelegate {
  private var adsPrivacySnapshot: NSDictionary?
  private var adsPrivacyRevision = 0
  private var testflightQaCapabilityGranted = false
  // Independent approved release policy; no environment or QA bypass.
  // NPA/PPT/FPF settings are not a guarantee about every recipient's data use.
  private let productionNpaEnabled = true

  private var isTestflightQaArtifact: Bool {
    return (Bundle.main.object(forInfoDictionaryKey: "OynikaInternalAdsQA") as? Bool == true) ||
      (Bundle.main.object(forInfoDictionaryKey: "OynikaAdsBuildVariant") as? String == "internalTestflightQa")
  }

  #if OYNIKA_INTERNAL_ADS_QA
  private var validTestflightQaConfiguration: Bool {
    guard Bundle.main.bundleIdentifier == "com.oynika.app",
          Bundle.main.object(forInfoDictionaryKey: "OynikaInternalAdsQA") as? Bool == true,
          Bundle.main.object(forInfoDictionaryKey: "OynikaAdsBuildVariant") as? String == "internalTestflightQa",
          Bundle.main.object(forInfoDictionaryKey: "OynikaQaConfiguration") as? String == "Release-iosAdsQa",
          let appID = Bundle.main.object(forInfoDictionaryKey: "GADApplicationIdentifier") as? String,
          appID.range(of: #"^ca-app-pub-[0-9]{16}~[0-9]{10}$"#, options: .regularExpression) != nil,
          appID == "ca-app-pub-8170413007027196~9161134058" else { return false }
    return true
  }
  #endif

  private func adsPrivacyState() -> String {
    #if OYNIKA_INTERNAL_ADS_QA
    if !validTestflightQaConfiguration || !testflightQaCapabilityGranted { return "unknown:0" }
    #endif
    // Even if every Dart QA flag is missing, a QA-marked artifact cannot fall back
    // to the production authorized path without the native QA handshake.
    if isTestflightQaArtifact && !testflightQaCapabilityGranted { return "unknown:0" }
    let status: String
    switch ATTrackingManager.trackingAuthorizationStatus {
    case .authorized: status = "authorized"
    case .denied: status = "denied"
    case .restricted: status = "restricted"
    case .notDetermined: status = "notDetermined"
    @unknown default: status = "unknown"
    }
    // Never return consent strings or device identifiers to Dart/logs.
    guard let applicationID = Bundle.main.bundleIdentifier else { return "unknown:0" }
    let signals = adsConsentSignals(defaults: .standard, applicationID: applicationID)
    let snapshot: NSDictionary = ["att": status, "signals": signals]
    if adsPrivacySnapshot.map({ !snapshot.isEqual($0) }) ?? true {
      adsPrivacyRevision += 1
      adsPrivacySnapshot = snapshot
    }
    return "\(status):\(adsPrivacyRevision)"
  }

  override func application(
    _ application: UIApplication,
    didFinishLaunchingWithOptions launchOptions: [UIApplication.LaunchOptionsKey: Any]?
  ) -> Bool {
    GeneratedPluginRegistrant.register(with: self)
    if let controller = window?.rootViewController as? FlutterViewController {
      FlutterMethodChannel(name: "oynika/ads_privacy", binaryMessenger: controller.binaryMessenger)
        .setMethodCallHandler { [weak self] call, result in
          if call.method == "testflightQaCapability" {
            #if OYNIKA_INTERNAL_ADS_QA
            guard let self = self else { result(nil); return }
            self.testflightQaCapabilityGranted = false
            guard self.validTestflightQaConfiguration,
                  let arguments = call.arguments as? [String: Any],
                  arguments["release"] as? Bool == true,
                  arguments["qa"] as? Bool == true,
                  arguments["requested"] as? Bool == true,
                  arguments["testAds"] as? Bool == true else {
              result(FlutterError(code: "qaConfiguration", message: "Release QA unavailable", details: nil))
              return
            }
            self.testflightQaCapabilityGranted = true
            result(["variant": "internalTestflightQa", "bundle": "com.oynika.app",
              "configuration": "Release-iosAdsQa",
              "testUnit": "ca-app-pub-3940256099942544/4411468910", "valid": true])
            #else
            result(FlutterError(code: "qaUnavailable", message: "Release QA not compiled", details: nil))
            #endif
            return
          }
          if call.method == "configureTestflightQa" {
            #if OYNIKA_INTERNAL_ADS_QA
            guard let self = self, self.testflightQaCapabilityGranted,
                  self.validTestflightQaConfiguration,
                  UIApplication.shared.applicationState == .active,
                  let arguments = call.arguments as? [String: Any],
                  let expected = arguments["expectedSnapshot"] as? String,
                  self.adsPrivacyState() == expected,
                  (expected.hasPrefix("authorized:") || expected.hasPrefix("denied:") || expected.hasPrefix("restricted:")) else {
              result(FlutterError(code: "privacyChanged", message: "TestFlight QA privacy state unavailable", details: nil))
              return
            }
            MobileAds.shared.requestConfiguration.publisherPrivacyPersonalizationState = .disabled
            MobileAds.shared.requestConfiguration.coarseLocationCollectionEnabled = false
            result(MobileAds.shared.requestConfiguration.publisherPrivacyPersonalizationState == .disabled &&
              !MobileAds.shared.requestConfiguration.coarseLocationCollectionEnabled)
            #else
            result(FlutterError(code: "qaUnavailable", message: "Release QA not compiled", details: nil))
            #endif
            return
          }
          if call.method == "configureDeniedQa" {
            #if DEBUG
            guard let self = self,
                  UIApplication.shared.applicationState == .active,
                  let arguments = call.arguments as? [String: Any],
                  let expected = arguments["expectedSnapshot"] as? String,
                  self.adsPrivacyState() == expected,
                  (expected.hasPrefix("authorized:") || expected.hasPrefix("denied:") || expected.hasPrefix("restricted:")) else {
              result(FlutterError(code: "privacyChanged", message: "QA privacy state unavailable", details: nil))
              return
            }
            // Documented GMA 13.x controls. This is NOT a tracking-off switch.
            MobileAds.shared.requestConfiguration.publisherPrivacyPersonalizationState = .disabled
            MobileAds.shared.requestConfiguration.coarseLocationCollectionEnabled = false
            result(MobileAds.shared.requestConfiguration.publisherPrivacyPersonalizationState == .disabled)
            #else
            result(FlutterError(code: "debugOnly", message: "QA unavailable", details: nil))
            #endif
            return
          }
          if call.method == "configureProductionNpa" {
            #if !DEBUG && !OYNIKA_INTERNAL_ADS_QA
            guard let self = self, self.productionNpaEnabled,
                  !self.isTestflightQaArtifact,
                  Bundle.main.bundleIdentifier == "com.oynika.app",
                  UIApplication.shared.applicationState == .active,
                  let arguments = call.arguments as? [String: Any],
                  let expected = arguments["expectedSnapshot"] as? String,
                  self.adsPrivacyState() == expected,
                  (expected.hasPrefix("authorized:") || expected.hasPrefix("denied:") || expected.hasPrefix("restricted:")) else {
              result(FlutterError(code: "productionNpaUnavailable", message: "Production NPA controls unavailable", details: nil))
              return
            }
            MobileAds.shared.requestConfiguration.setPublisherFirstPartyIDEnabled(false)
            MobileAds.shared.requestConfiguration.publisherPrivacyPersonalizationState = .disabled
            MobileAds.shared.requestConfiguration.coarseLocationCollectionEnabled = false
            result(MobileAds.shared.requestConfiguration.publisherPrivacyPersonalizationState == .disabled &&
              !MobileAds.shared.requestConfiguration.coarseLocationCollectionEnabled)
            #else
            result(FlutterError(code: "productionNpaUnavailable", message: "Production NPA excluded from QA/Debug", details: nil))
            #endif
            return
          }
          guard call.method == "snapshot" else {
            result(FlutterMethodNotImplemented)
            return
          }
          result(self?.adsPrivacyState())
        }
      FlutterMethodChannel(name: "oynika/device_profile", binaryMessenger: controller.binaryMessenger)
        .setMethodCallHandler { call, result in
          guard call.method == "isTablet" else {
            result(FlutterMethodNotImplemented)
            return
          }
          result(UIDevice.current.userInterfaceIdiom == .pad)
        }
      FlutterMethodChannel(name: "oynika/who_motion", binaryMessenger: controller.binaryMessenger)
        .setMethodCallHandler { [weak controller] call, result in
          guard call.method == "landscapeUpSign" else {
            result(FlutterMethodNotImplemented)
            return
          }
          guard let controller = controller else {
            result(nil)
            return
          }
          let orientation: UIInterfaceOrientation
          if #available(iOS 13.0, *) {
            orientation = controller.view.window?.windowScene?.interfaceOrientation ?? .unknown
          } else {
            orientation = UIApplication.shared.statusBarOrientation
          }
          result(whoLandscapeUpSign(for: orientation))
        }
    }
    return super.application(application, didFinishLaunchingWithOptions: launchOptions)
  }
}
