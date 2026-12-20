/// App policy is distinct from the ad mode selected by Google using UMP/TCF.
enum IosAdMode { consented, verifiedNonTracking, qaCandidate, disabled }

class IosAdPolicy {
  const IosAdPolicy._(this.mode, this.reason, this.revision);

  final IosAdMode mode;
  final String reason;
  final String? revision;

  /// Production never asserts third-party non-tracking behavior. The caller can
  /// enable an explicitly unverified debug/test-only candidate, not verification.
  factory IosAdPolicy.evaluate({
    required bool consentFlowComplete,
    required String? trackingSnapshot,
    bool debugQaCandidate = false,
    bool testflightQaCandidate = false,
    bool sessionNpa = false,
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
