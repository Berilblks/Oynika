import 'dart:async';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:oynika/core/ads/google_ads_backend.dart';
import 'package:oynika/core/ads/ios_tracking_consent.dart';
// The installed SDK codec is needed to simulate UMP native responses.
// ignore: implementation_imports
import 'package:google_mobile_ads/src/ump/user_messaging_codec.dart';

class IosBackend extends GoogleAdsBackend {
  IosBackend() : super([]);
  @override
  bool get isIOS => true;
}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  final ump = MethodChannel(
    'plugins.flutter.io/google_mobile_ads/ump',
    StandardMethodCodec(UserMessagingCodec()),
  );
  final messenger =
      TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger;
  late IosBackend backend;
  var att = 'notDetermined:1';
  var allowed = true;
  var failForm = false;
  Completer<void>? form;
  final methods = <String>[];
  setUp(() {
    backend = IosBackend();
    att = 'notDetermined:1';
    allowed = true;
    failForm = false;
    form = null;
    methods.clear();
    messenger.setMockMethodCallHandler(
      IosTrackingConsent.channel,
      (_) async => att,
    );
    messenger.setMockMethodCallHandler(ump, (call) async {
      methods.add(call.method);
      if (call.method == 'ConsentInformation#canRequestAds') return allowed;
      if (call.method ==
          'ConsentInformation#getPrivacyOptionsRequirementStatus') {
        return 1;
      }
      if (call.method ==
          'UserMessagingPlatform#loadAndShowConsentFormIfRequired') {
        await form?.future;
        if (failForm) {
          throw PlatformException(code: '2', message: 'unavailable');
        }
      }
      return null;
    });
  });
  tearDown(() {
    messenger.setMockMethodCallHandler(ump, null);
    messenger.setMockMethodCallHandler(IosTrackingConsent.channel, null);
  });
  for (final status in [
    'denied:1',
    'restricted:1',
    'notDetermined:1',
    'authorized:1',
  ]) {
    test(
      'Real backend gates all ad work on completed UMP and ATT $status',
      () async {
        att = status;
        await backend.updateConsent();
        expect(await backend.canRequestAds(), isFalse);
        await backend.showConsentIfRequired();
        expect(await backend.canRequestAds(), status.startsWith('authorized:'));
        if (!status.startsWith('authorized:')) {
          await expectLater(backend.initialize(), throwsStateError);
          expect(await backend.loadInterstitial('unit'), isNull);
        }
        // No app-level NPA override: SDK consumes current UMP/TCF restrictions.
        expect(backend.adRequest.nonPersonalizedAds, isNull);
      },
    );
  }
  test(
    'Form error does not mark gathering complete even with previous UMP approval',
    () async {
      att = 'authorized:1';
      failForm = true;
      await backend.updateConsent();
      await expectLater(backend.showConsentIfRequired(), throwsA(anything));
      expect(await backend.canRequestAds(), isFalse);
    },
  );
  for (final scenario in [
    'EEA accept',
    'EEA refuse',
    'EEA custom',
    'non-EEA',
  ]) {
    test('UMP result is respected independently of ATT: $scenario', () async {
      att = 'authorized:1';
      allowed = scenario != 'EEA refuse';
      await backend.updateConsent();
      await backend.showConsentIfRequired();
      expect(await backend.canRequestAds(), allowed);
      expect(await backend.privacyOptionsRequired(), isTrue);
      // These are simulated SDK decisions, not proof of regional server forms.
      expect(
        methods,
        contains('UserMessagingPlatform#loadAndShowConsentFormIfRequired'),
      );
    });
  }
  test('UMP future must finish before ads are permitted', () async {
    att = 'authorized:1';
    form = Completer<void>();
    await backend.updateConsent();
    final pending = backend.showConsentIfRequired();
    await Future<void>.delayed(Duration.zero);
    expect(await backend.canRequestAds(), isFalse);
    form!.complete();
    await pending;
    expect(await backend.canRequestAds(), isTrue);
    att = 'denied:2';
    expect(await backend.canRequestAds(), isFalse);
  });
}
