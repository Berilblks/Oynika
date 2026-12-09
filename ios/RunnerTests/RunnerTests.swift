import UIKit
import XCTest
@testable import Runner

class RunnerTests: XCTestCase {
  private func withConsentDefaults(_ body: (UserDefaults, String) -> Void) {
    let applicationID = "com.oynika.tests.consent.\(UUID().uuidString)"
    let defaults = UserDefaults(suiteName: applicationID)!
    defer { defaults.removePersistentDomain(forName: applicationID) }
    body(defaults, applicationID)
  }

  func testConsentSnapshotIncludesTCFAndDynamicGPPSectionKeys() {
    withConsentDefaults { defaults, applicationID in
      let preferences: [String: Any] = [
        "IABTCF_TCString": "consent", "IABTCF_PublisherRestrictions42": "0",
        "IABGPP_HDR_GppString": "gpp", "IABGPP_7_SaleOptOut": 1,
        "IABUSPrivacy_String": "1YYY", "playerName": "Private name"
      ]
      defaults.setPersistentDomain(preferences, forName: applicationID)
      let signals = adsConsentSignals(defaults: defaults, applicationID: applicationID)
      XCTAssertEqual(signals.count, 5)
      XCTAssertNil(signals["playerName"])
      for key in preferences.keys where key.hasPrefix("IAB") {
        XCTAssertEqual(signals[key] as? NSObject, preferences[key] as? NSObject)
      }
    }
  }

  func testConsentSnapshotDetectsChangesAndRemovalInEveryNamespace() {
    for key in ["IABTCF_PurposeConsents", "IABGPP_7_SaleOptOut", "IABUSPrivacy_String"] {
      withConsentDefaults { defaults, applicationID in
        defaults.set("before", forKey: key)
        let before = adsConsentSignals(defaults: defaults, applicationID: applicationID)
        defaults.set("after", forKey: key)
        let after = adsConsentSignals(defaults: defaults, applicationID: applicationID)
        XCTAssertFalse(before.isEqual(after))
        defaults.removeObject(forKey: key)
        XCTAssertFalse(after.isEqual(adsConsentSignals(defaults: defaults, applicationID: applicationID)))
      }
    }
  }

  func testUnrelatedAppPreferencesDoNotChangeConsentSnapshot() {
    withConsentDefaults { defaults, applicationID in
      defaults.set("allowed", forKey: "IABTCF_TCString")
      let before = adsConsentSignals(defaults: defaults, applicationID: applicationID)
      defaults.set("Other player", forKey: "playerName")
      XCTAssertTrue(before.isEqual(adsConsentSignals(defaults: defaults, applicationID: applicationID)))
    }
  }

  func testRegistrationDomainCannotSupplyConsent() {
    withConsentDefaults { defaults, applicationID in
      defaults.register(defaults: ["IABTCF_TCString": "not-persisted"])
      XCTAssertNotNil(defaults.string(forKey: "IABTCF_TCString"))
      XCTAssertEqual(adsConsentSignals(defaults: defaults, applicationID: applicationID).count, 0)
    }
  }

  func testOtherAppDomainCannotSupplyConsent() {
    withConsentDefaults { defaults, applicationID in
      let otherID = "\(applicationID).other"
      defer { defaults.removePersistentDomain(forName: otherID) }
      defaults.setPersistentDomain(["IABGPP_HDR_GppString": "other-app"], forName: otherID)
      XCTAssertEqual(adsConsentSignals(defaults: defaults, applicationID: applicationID).count, 0)
    }
  }

  func testHomeOnLeftMeansNaturalXPointsDown() {
    XCTAssertEqual(whoLandscapeUpSign(for: .landscapeLeft), -1.0)
  }
  func testHomeOnRightMeansNaturalXPointsUp() {
    XCTAssertEqual(whoLandscapeUpSign(for: .landscapeRight), 1.0)
  }
  func testPortraitAndUnknownDoNotInventLandscapeHint() {
    XCTAssertNil(whoLandscapeUpSign(for: .portrait))
    XCTAssertNil(whoLandscapeUpSign(for: .portraitUpsideDown))
    XCTAssertNil(whoLandscapeUpSign(for: .unknown))
  }
}
