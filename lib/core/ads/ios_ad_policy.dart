/// App policy is distinct from the ad mode selected by Google using UMP/TCF.
// Enabled by release-policy approval, never by a QA/remote switch. NPA is not
// a claim that the SDK and every recipient perform no data processing.
const iosProductionNpaEnabled = true;

enum IosAdMode {
  consented,
  verifiedNonTracking,
  qaCandidate,
  nonPersonalized,
  disabled,
}

class IosAdPolicy {
  const IosAdPolicy._(this.mode, this.reason, this.revision);

  final IosAdMode mode;
  final String reason;
  final String? revision;

  /// App-selected NPA is not a verification of third-party tracking behavior.
  /// Regional eligibility and native controls remain independently required.
  factory IosAdPolicy.evaluate({
    required bool consentFlowComplete,
    required String? trackingSnapshot,
    bool debugQaCandidate = false,
    bool testflightQaCandidate = false,
    bool sessionNpa = false,
    bool productionNpaEnabled = false,
    bool productionSessionNpa = false,
  }) {
    if (!consentFlowComplete) {
      return const IosAdPolicy._(IosAdMode.disabled, 'consentIncomplete', null);
    }
    final match = RegExp(
      r'^(authorized|denied|restricted|notDetermined|unknown):\d+$',
    ).firstMatch(trackingSnapshot ?? '');
    if (match == null) {
      return const IosAdPolicy._(IosAdMode.disabled, 'invalidSnapshot', null);
    }
    if (testflightQaCandidate &&
        const ['authorized', 'denied', 'restricted'].contains(match.group(1))) {
      return IosAdPolicy._(
        IosAdMode.qaCandidate,
        'testflightTestAdsOnly',
        '$trackingSnapshot|testflight-qa-npa',
      );
    }
    switch (match.group(1)) {
      case 'authorized':
        if (debugQaCandidate && sessionNpa) {
          return IosAdPolicy._(
            IosAdMode.qaCandidate,
            'conservativeQaSession',
            '$trackingSnapshot|qa-npa',
          );
        }
        if (productionNpaEnabled && productionSessionNpa) {
          return IosAdPolicy._(
            IosAdMode.nonPersonalized,
            'conservativeProductionSession',
            '$trackingSnapshot|production-npa',
          );
        }
        return IosAdPolicy._(
          IosAdMode.consented,
          'authorized',
          trackingSnapshot,
        );
      case 'denied':
      case 'restricted':
        if (debugQaCandidate) {
          return IosAdPolicy._(
            IosAdMode.qaCandidate,
            'debugTestAdsOnly',
            '$trackingSnapshot|qa-npa',
          );
        }
        if (productionNpaEnabled) {
          return IosAdPolicy._(
            IosAdMode.nonPersonalized,
            'productionNpa',
            '$trackingSnapshot|production-npa',
          );
        }
        return const IosAdPolicy._(
          IosAdMode.disabled,
          'nonTrackingNotValidated',
          null,
        );
      default:
        return const IosAdPolicy._(
          IosAdMode.disabled,
          'trackingUnresolved',
          null,
        );
    }
  }
}
