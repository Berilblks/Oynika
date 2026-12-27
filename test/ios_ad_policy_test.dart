import 'package:flutter_test/flutter_test.dart';
import 'package:oynika/core/ads/ios_ad_policy.dart';
import 'package:oynika/core/ads/ios_denied_qa.dart';

void main() {
  test(
    'Production NPA requires policy opt-in and never claims verified non-tracking',
    () {
      for (final state in ['denied', 'restricted']) {
        expect(
          IosAdPolicy.evaluate(
            consentFlowComplete: true,
            trackingSnapshot: '$state:1',
          ).revision,
          isNull,
        );
        final ready = IosAdPolicy.evaluate(
          consentFlowComplete: true,
          trackingSnapshot: '$state:1',
          productionNpaEnabled: true,
        );
        expect(ready.mode, IosAdMode.nonPersonalized);
        expect(ready.revision, '$state:1|production-npa');
        expect(ready.mode, isNot(IosAdMode.verifiedNonTracking));
      }
      for (final snapshot in [
        'notDetermined:1',
        'unknown:1',
        null,
        'other:1',
      ]) {
        expect(
          IosAdPolicy.evaluate(
            consentFlowComplete: true,
            trackingSnapshot: snapshot,
            productionNpaEnabled: true,
          ).revision,
          isNull,
        );
      }
      expect(
        IosAdPolicy.evaluate(
          consentFlowComplete: false,
          trackingSnapshot: 'denied:1',
          productionNpaEnabled: true,
        ).revision,
        isNull,
      );
    },
  );
  test('Candidate requires debug, QA and explicit experiment together', () {
    for (final debug in [false, true]) {
      for (final qa in [false, true]) {
        for (final requested in [false, true]) {
          expect(
            deniedQaAllowed(debug: debug, qa: qa, requested: requested),
            debug && qa && requested,
          );
        }
      }
    }
  });
  test(
    'Denied candidate has a distinct cache revision, never verified mode',
    () {
      for (final state in ['denied', 'restricted']) {
        final p = IosAdPolicy.evaluate(
          consentFlowComplete: true,
          trackingSnapshot: '$state:2',
          debugQaCandidate: true,
        );
        expect(p.mode, IosAdMode.qaCandidate);
        expect(p.revision, '$state:2|qa-npa');
      }
      expect(
        IosAdPolicy.evaluate(
          consentFlowComplete: true,
          trackingSnapshot: 'notDetermined:1',
          debugQaCandidate: true,
        ).revision,
        isNull,
      );
      expect(
        IosAdPolicy.evaluate(
          consentFlowComplete: false,
          trackingSnapshot: 'denied:1',
          debugQaCandidate: true,
        ).revision,
        isNull,
      );
    },
  );
  test('QA session cannot silently return to personalized requests', () {
    final p = IosAdPolicy.evaluate(
      consentFlowComplete: true,
      trackingSnapshot: 'authorized:3',
      debugQaCandidate: true,
      sessionNpa: true,
    );
    expect(p.mode, IosAdMode.qaCandidate);
    expect(p.revision, 'authorized:3|qa-npa');
  });
  for (final snapshot in ['authorized:1', 'denied:2', 'restricted:3']) {
    test('Incomplete consent never grants a policy: $snapshot', () {
      final p = IosAdPolicy.evaluate(
        consentFlowComplete: false,
        trackingSnapshot: snapshot,
      );
      expect(p.mode, IosAdMode.disabled);
      expect(p.revision, isNull);
    });
  }
  for (final snapshot in [null, '', 'authorized', 'authorized:-1', 'other:1']) {
    test('Malformed native result fails closed: $snapshot', () {
      final p = IosAdPolicy.evaluate(
        consentFlowComplete: true,
        trackingSnapshot: snapshot,
      );
      expect(p.mode, IosAdMode.disabled);
      expect(p.revision, isNull);
    });
  }
  test('Revocation cannot reuse the authorized cache revision', () {
    final authorized = IosAdPolicy.evaluate(
      consentFlowComplete: true,
      trackingSnapshot: 'authorized:10',
    );
    expect(authorized.mode, IosAdMode.consented);
    expect(authorized.revision, 'authorized:10');
    for (final state in ['denied', 'restricted', 'notDetermined', 'unknown']) {
      final revoked = IosAdPolicy.evaluate(
        consentFlowComplete: true,
        trackingSnapshot: '$state:11',
      );
      expect(revoked.mode, IosAdMode.disabled);
      expect(revoked.revision, isNull);
    }
  });
}
