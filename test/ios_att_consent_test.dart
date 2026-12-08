import 'dart:async';
import 'dart:io';
import 'package:flutter_test/flutter_test.dart';
import 'package:oynika/core/ads/ads_service.dart';
import 'package:oynika/core/ads/ios_tracking_consent.dart';

class Placement implements InterstitialPlacement {
  int shows = 0;
  bool disposed = false;
  @override
  Future<void> show() async {
    shows++;
  }

  @override
  void dispose() {
    disposed = true;
  }
}

class PrivacyBackend implements AdsBackend, AdsPrivacyBackend {
  bool ios = true, allowed = true, fail = false, complete = false;
  String? revision = 'authorized:1';
  int updates = 0, initializations = 0, loads = 0;
  Completer<void>? form;
  Completer<InterstitialPlacement?>? load;
  final placements = <Placement>[];
  void Function()? beforeEligibility;
  @override
  bool get requiresCompletedConsentFlow => ios;
  @override
  Future<String?> privacyRevision() async => complete ? revision : null;
  @override
  Future<void> updateConsent() async {
    updates++;
    complete = false;
    if (fail) throw StateError('offline');
  }

  @override
  Future<void> showConsentIfRequired() async {
    await form?.future;
    complete = true;
  }

  @override
  Future<void> showPrivacyOptions() async {
    complete = true;
  }

  @override
  Future<bool> privacyOptionsRequired() async => true;
  @override
  Future<bool> canRequestAds() async {
    beforeEligibility?.call();
    return allowed;
  }

  @override
  Future<void> initialize() async {
    initializations++;
  }

  @override
  Future<InterstitialPlacement?> loadInterstitial(String unit) async {
    loads++;
    if (load != null) return load!.future;
    final ad = Placement();
    placements.add(ad);
    return ad;
  }
}

Future<void> flush() => Future<void>.delayed(Duration.zero);

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  for (final status in [
    'authorized:1',
    'denied:1',
    'restricted:1',
    'notDetermined:1',
    'unknown:1',
  ]) {
    test(
      'Native ATT status is read without requesting authorization: $status',
      () async {
        final messenger =
            TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger;
        messenger.setMockMethodCallHandler(IosTrackingConsent.channel, (
          call,
        ) async {
          expect(call.method, 'snapshot');
          return status;
        });
        addTearDown(
          () => messenger.setMockMethodCallHandler(
            IosTrackingConsent.channel,
            null,
          ),
        );
        expect(
          await IosTrackingConsent().authorizedRevision(),
          status.startsWith('authorized:') ? status : null,
        );
      },
    );
  }
  for (final revision in [null, 'authorized:1']) {
    test('First install waits for all UMP forms; ATT=$revision', () async {
      final b = PrivacyBackend()
        ..form = Completer<void>()
        ..revision = revision;
      final service = AdsService(b, 'unit');
      addTearDown(service.dispose);
      final pending = service.start();
      await flush();
      expect(b.initializations, 0);
      expect(b.loads, 0);
      b.form!.complete();
      await pending;
      await flush();
      expect(b.initializations, revision == null ? 0 : 1);
      expect(b.loads, revision == null ? 0 : 1);
      expect(service.status.value.privacyOptions, isTrue);
    });
  }
  test('GDPR refusal blocks ads even when ATT is authorized', () async {
    final b = PrivacyBackend()..allowed = false;
    final service = AdsService(b, 'unit');
    addTearDown(service.dispose);
    await service.start();
    await flush();
    expect(b.loads, 0);
    expect(b.initializations, 0);
    var exits = 0;
    final result = Object();
    service.recordCompletion(result);
    service.leaveResult(result, () => true, () {
      exits++;
    });
    expect(exits, 1);
  });
  test(
    'iOS offline cannot reuse prior authorization; controlled retry recovers',
    () async {
      final b = PrivacyBackend()..fail = true;
      final service = AdsService(b, 'unit', retryCooldown: Duration.zero);
      addTearDown(service.dispose);
      await service.start();
      expect(b.initializations, 0);
      expect(service.status.value.privacyOptions, isTrue);
      b.fail = false;
      await service.retryConsent();
      await flush();
      expect(b.loads, 1);
      expect(b.initializations, 1);
    },
  );
  test(
    'Android retains SDK previous-consent fallback after update error',
    () async {
      final b = PrivacyBackend()
        ..ios = false
        ..fail = true;
      final service = AdsService(b, 'unit');
      addTearDown(service.dispose);
      await service.start();
      await flush();
      expect(b.initializations, 1);
      expect(b.loads, 1);
    },
  );
  test(
    'Revocation before showing discards cached ad and continues navigation',
    () async {
      final b = PrivacyBackend();
      final service = AdsService(b, 'unit');
      addTearDown(service.dispose);
      await service.start();
      await flush();
      final ad = b.placements.single;
      b.revision = null;
      final result = Object();
      service.recordCompletion(result);
      var exits = 0;
      service.leaveResult(result, () => true, () {
        exits++;
      });
      await flush();
      expect(ad.shows, 0);
      expect(ad.disposed, isTrue);
      expect(exits, 1);
      expect(service.status.value.ready, isFalse);
    },
  );
  test(
    'Consent changed during final eligibility check cannot show an old ad',
    () async {
      final b = PrivacyBackend();
      final service = AdsService(b, 'unit');
      addTearDown(service.dispose);
      await service.start();
      await flush();
      final ad = b.placements.single;
      b.beforeEligibility = () {
        b.revision = 'authorized:2';
      };
      final result = Object();
      service.recordCompletion(result);
      var exits = 0;
      service.leaveResult(result, () => true, () {
        exits++;
      });
      await flush();
      expect(ad.shows, 0);
      expect(ad.disposed, isTrue);
      expect(exits, 1);
    },
  );
  test('Custom GDPR changes invalidate an in-flight ad', () async {
    final b = PrivacyBackend()..load = Completer<InterstitialPlacement?>();
    final service = AdsService(b, 'unit');
    addTearDown(service.dispose);
    await service.start();
    await flush();
    final ad = Placement();
    b.revision = 'authorized:2';
    b.load!.complete(ad);
    await flush();
    expect(ad.disposed, isTrue);
    expect(service.status.value.ready, isFalse);
  });
  test(
    'Background/reopen refreshes consent, discards ads, initializes SDK once',
    () async {
      final b = PrivacyBackend();
      final service = AdsService(b, 'unit');
      addTearDown(service.dispose);
      await service.start();
      await flush();
      final old = b.placements.single;
      service.suspendPrivacy();
      expect(old.disposed, isTrue);
      await service.resumePrivacy();
      await flush();
      expect(b.updates, 2);
      expect(b.initializations, 1);
      expect(b.loads, 2);
      await service.start();
      expect(b.updates, 2);
    },
  );
  test(
    'Privacy options refresh and repeated requests preserve one preload',
    () async {
      final b = PrivacyBackend();
      final service = AdsService(b, 'unit');
      addTearDown(service.dispose);
      await Future.wait([service.start(), service.start()]);
      await flush();
      expect(b.initializations, 1);
      expect(b.loads, 1);
      final old = b.placements.single;
      b.revision = 'authorized:2';
      await service.openPrivacyOptions();
      await flush();
      expect(old.disposed, isTrue);
      expect(b.loads, 2);
      expect(b.initializations, 1);
    },
  );
  test(
    'Native configuration contains localizations/framework and no second ATT prompt',
    () {
      final plist = File('ios/Runner/Info.plist').readAsStringSync();
      expect(plist, contains('NSUserTrackingUsageDescription'));
      final swift = File('ios/Runner/AppDelegate.swift').readAsStringSync();
      expect(swift, contains('ATTrackingManager.trackingAuthorizationStatus'));
      expect(swift, isNot(contains('requestTrackingAuthorization')));
      expect(swift, isNot(contains('advertisingIdentifier')));
      for (final lang in ['tr', 'en']) {
        expect(
          File('ios/Runner/$lang.lproj/InfoPlist.strings').readAsStringSync(),
          contains('NSUserTrackingUsageDescription'),
        );
      }
      final project = File(
        'ios/Runner.xcodeproj/project.pbxproj',
      ).readAsStringSync();
      expect(
        project,
        contains('AppTrackingTransparency.framework in Frameworks'),
      );
      expect(project, contains('InfoPlist.strings in Resources'));
    },
  );
}
