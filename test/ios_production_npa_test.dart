import 'dart:async';
import 'dart:io';

import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:google_mobile_ads/google_mobile_ads.dart';
// ignore: implementation_imports
import 'package:google_mobile_ads/src/ad_instance_manager.dart';
// ignore: implementation_imports
import 'package:google_mobile_ads/src/ump/user_messaging_codec.dart';
import 'package:oynika/core/ads/ad_units.dart';
import 'package:oynika/core/ads/google_ads_backend.dart';
import 'package:oynika/core/ads/ios_ad_policy.dart';
import 'package:oynika/core/ads/ios_tracking_consent.dart';

// Channels are test doubles; default policy follows the approved source gate.
class _Backend extends GoogleAdsBackend {
  _Backend({
    this.gate = iosProductionNpaEnabled,
    this.ios = true,
    bool qa = false,
    bool tf = false,
    List<String> devices = const [],
  }) : super(devices, qa: qa, testflightQa: tf, qaTestAds: tf);
  final bool gate;
  final bool ios;
  @override
  bool get isIOS => ios;
  @override
  bool get productionNpaRequested => gate;
  @override
  bool get isReleaseBuild => true;
  @override
  bool get isQaFlavor => false;
}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  final messenger =
      TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger;
  final ump = MethodChannel(
    'plugins.flutter.io/google_mobile_ads/ump',
    StandardMethodCodec(UserMessagingCodec()),
  );
  final live = interstitialAdUnitFor(TargetPlatform.iOS, release: true)!;
  var snapshot = 'denied:1';
  var allowed = true;
  var native = true;
  var failFpf = false;
  var failUmp = false;
  bool? afterForm;
  bool? afterPrivacy;
  String? privacySnapshot;
  Completer<void>? formGate;
  Completer<void>? controlsGate;
  Completer<void>? loadGate;
  final events = <String>[];
  final requests = <AdRequest>[];
  final units = <String>[];
  final ads = <InterstitialAd>[];
  final umpMethods = <String>[];
  final consentParameters = <ConsentRequestParameters>[];

  setUp(() {
    snapshot = 'denied:1';
    allowed = true;
    native = true;
    failFpf = false;
    failUmp = false;
    afterForm = null;
    afterPrivacy = null;
    privacySnapshot = null;
    formGate = null;
    controlsGate = null;
    loadGate = null;
    events.clear();
    requests.clear();
    units.clear();
    ads.clear();
    umpMethods.clear();
    consentParameters.clear();
    debugDefaultTargetPlatformOverride = TargetPlatform.iOS;
    messenger.setMockMethodCallHandler(IosTrackingConsent.channel, (
      call,
    ) async {
      if (call.method == 'snapshot') return snapshot;
      if (call.method == 'configureProductionNpa') {
        events.add('production-controls');
        final expected = call.arguments['expectedSnapshot'];
        await controlsGate?.future;
        if (expected != snapshot) {
          throw PlatformException(code: 'privacyChanged');
        }
        return native;
      }
      if (call.method == 'testflightQaCapability') {
        return {
          'variant': 'internalTestflightQa',
          'bundle': 'com.oynika.app',
          'configuration': 'Release-iosAdsQa',
          'testUnit': 'ca-app-pub-3940256099942544/4411468910',
          'valid': true,
        };
      }
      if (call.method == 'configureTestflightQa') {
        events.add('qa-controls');
        return true;
      }
      throw PlatformException(code: 'unexpected');
    });
    messenger.setMockMethodCallHandler(ump, (call) async {
      umpMethods.add(call.method);
      if (call.method == 'ConsentInformation#canRequestAds') return allowed;
      if (failUmp) throw PlatformException(code: 'offline');
      if (call.method == 'ConsentInformation#requestConsentInfoUpdate') {
        consentParameters.add(
          call.arguments['params'] as ConsentRequestParameters,
        );
      }
      if (call.method ==
          'ConsentInformation#getPrivacyOptionsRequirementStatus') {
        return 1; // Required; same native codec used by existing UMP tests.
      }
      if (call.method ==
          'UserMessagingPlatform#loadAndShowConsentFormIfRequired') {
        await formGate?.future;
        if (afterForm != null) allowed = afterForm!;
      }
      if (call.method == 'UserMessagingPlatform#showPrivacyOptionsForm') {
        if (afterPrivacy != null) allowed = afterPrivacy!;
        if (privacySnapshot != null) snapshot = privacySnapshot!;
      }
      return null;
    });
    messenger.setMockMethodCallHandler(instanceManager.channel, (call) async {
      if (call.method == '_init') return null;
      events.add(call.method);
      if (call.method == 'MobileAds#setSameAppKeyEnabled') {
        expect(call.arguments, {'isEnabled': false});
        if (failFpf) throw PlatformException(code: 'fpf-failed');
      }
      if (call.method == 'MobileAds#initialize') {
        return InitializationStatus(<String, AdapterStatus>{});
      }
      if (call.method == 'loadInterstitialAd') {
        units.add(call.arguments['adUnitId'] as String);
        requests.add(call.arguments['request'] as AdRequest);
        final ad =
            instanceManager.adFor(call.arguments['adId'])! as InterstitialAd;
        ads.add(ad);
        unawaited(() async {
          await loadGate?.future;
          ad.adLoadCallback.onAdLoaded(ad);
        }());
      }
      if (call.method == 'showAdWithoutView') {
        final ad =
            instanceManager.adFor(call.arguments['adId'])! as InterstitialAd;
        ad.fullScreenContentCallback?.onAdShowedFullScreenContent?.call(ad);
        ad.fullScreenContentCallback?.onAdDismissedFullScreenContent?.call(ad);
      }
      return null;
    });
  });
  tearDown(() async {
    for (final ad in ads) {
      await ad.dispose();
    }
    messenger.setMockMethodCallHandler(ump, null);
    messenger.setMockMethodCallHandler(instanceManager.channel, null);
    messenger.setMockMethodCallHandler(IosTrackingConsent.channel, null);
    debugDefaultTargetPlatformOverride = null;
  });
  Future<void> consent(_Backend b) async {
    await b.updateConsent();
    await b.showConsentIfRequired();
  }

  // These scenarios provide SDK results. They do not calculate TCF/GPP consent
  // or emulate Google's regional backend, creatives, cookies or legal bases.
  for (final scenario in [
    (name: 'EEA accept', permitsRequest: true),
    (name: 'EEA refuse / no eligible ads', permitsRequest: false),
    (name: 'EEA refuse / SDK allows limited delivery', permitsRequest: true),
  ]) {
    test(
      '${scenario.name}: SDK eligibility follows completed form, not ATT',
      () async {
        final b = _Backend();
        allowed = false;
        afterForm = scenario.permitsRequest;
        formGate = Completer<void>();
        await b.updateConsent();
        final form = b.showConsentIfRequired();
        await Future<void>.delayed(Duration.zero);
        expect(await b.canRequestAds(), isFalse);
        expect(await b.loadInterstitial(live), isNull);
        formGate!.complete();
        await form;
        expect(await b.canRequestAds(), scenario.permitsRequest);
        if (scenario.permitsRequest) {
          await b.initialize();
          final ad = await b.loadInterstitial(live);
          expect(requests.single.nonPersonalizedAds, isTrue);
          ad!.dispose();
        } else {
          await expectLater(b.initialize(), throwsStateError);
          expect(await b.loadInterstitial(live), isNull);
          expect(requests, isEmpty);
        }
        expect(
          umpMethods,
          contains('UserMessagingPlatform#loadAndShowConsentFormIfRequired'),
        );
        expect(snapshot, 'denied:1');
      },
    );
  }
  for (final permitsRequest in [false, true]) {
    test(
      'EEA custom preferences: new revision, SDK eligibility=$permitsRequest',
      () async {
        final b = _Backend();
        await consent(b);
        await b.initialize();
        final cached = await b.loadInterstitial(live);
        expect(await b.privacyOptionsRequired(), isTrue);
        afterPrivacy = permitsRequest;
        privacySnapshot = 'denied:2';
        await b.showPrivacyOptions();
        await expectLater(cached!.show(), throwsStateError);
        expect(await b.canRequestAds(), permitsRequest);
        if (permitsRequest) {
          final next = await b.loadInterstitial(live);
          expect(requests.last.nonPersonalizedAds, isTrue);
          next!.dispose();
        } else {
          expect(await b.loadInterstitial(live), isNull);
          expect(requests, hasLength(1));
        }
        expect(
          umpMethods,
          contains('UserMessagingPlatform#showPrivacyOptionsForm'),
        );
        expect(events, isNot(contains('showAdWithoutView')));
      },
    );
  }
  test(
    'US opt-out via UMP invalidates cache; eligible request stays NPA',
    () async {
      final b = _Backend();
      await consent(b);
      await b.initialize();
      final cached = await b.loadInterstitial(live);
      afterPrivacy =
          true; // SDK may allow restricted/limited delivery after opt-out.
      privacySnapshot =
          'denied:2'; // Native GPP revision changed; no app writes.
      await b.showPrivacyOptions();
      await expectLater(cached!.show(), throwsStateError);
      final next = await b.loadInterstitial(live);
      expect(requests.last.nonPersonalizedAds, isTrue);
      expect(events, isNot(contains('showAdWithoutView')));
      next!.dispose();
    },
  );
  test(
    'Production consent requests have no debug geography, IDs or consent reset',
    () async {
      final b = _Backend(devices: ['SYNTHETIC_TEST_DEVICE']);
      await consent(b);
      expect(consentParameters, hasLength(1));
      expect(consentParameters.single.consentDebugSettings, isNull);
      expect(consentParameters.single.consentSyncId, isNull);
      expect(
        umpMethods.where((method) => method.toLowerCase().contains('reset')),
        isEmpty,
      );
      final source = File(
        'lib/core/ads/google_ads_backend.dart',
      ).readAsStringSync();
      expect(source, isNot(contains('ConsentInformation.instance.reset(')));
    },
  );

  test(
    'Approved Dart and native production policy retains QA/native constraints',
    () {
      expect(iosProductionNpaEnabled, isTrue);
      expect(GoogleAdsBackend([]).productionNpaRequested, isTrue);
      final source = File(
        'ios/Runner/AppDelegate.swift',
      ).readAsStringSync().replaceAll('\r\n', '\n');
      expect(source, contains('private let productionNpaEnabled = true'));
      final block = source.substring(
        source.indexOf('if call.method == "configureProductionNpa"'),
        source.indexOf('guard call.method == "snapshot"'),
      );
      expect(block, contains('#if !DEBUG && !OYNIKA_INTERNAL_ADS_QA'));
      for (final check in [
        'self.productionNpaEnabled',
        '!self.isTestflightQaArtifact',
        'applicationState == .active',
        'self.adsPrivacyState() == expected',
        'setPublisherFirstPartyIDEnabled(false)',
        'publisherPrivacyPersonalizationState = .disabled',
        'coarseLocationCollectionEnabled = false',
      ]) {
        expect(block, contains(check));
      }
    },
  );
  test(
    'Explicitly disabled policy never initializes or loads a live request',
    () async {
      final b = _Backend(gate: false);
      await consent(b);
      expect(await b.canRequestAds(), isFalse);
      await expectLater(b.initialize(), throwsStateError);
      expect(await b.loadInterstitial(live), isNull);
      expect(events, isEmpty);
      expect(requests, isEmpty);
    },
  );
  for (final state in ['denied:1', 'restricted:1']) {
    test(
      'Prepared $state path configures privacy before SDK, load and show',
      () async {
        snapshot = state;
        final b = _Backend();
        await consent(b);
        expect(await b.loadInterstitial(live), isNull);
        await b.initialize();
        expect(
          events.indexOf('MobileAds#setSameAppKeyEnabled'),
          lessThan(events.indexOf('production-controls')),
        );
        expect(
          events.indexOf('production-controls'),
          lessThan(events.indexOf('MobileAds#initialize')),
        );
        final ad = await b.loadInterstitial(live);
        expect(ad, isNotNull);
        expect(units, [live]);
        expect(requests.single.nonPersonalizedAds, isTrue);
        await ad!.show();
        ad.dispose();
        expect(events.where((v) => v == 'production-controls'), hasLength(3));
        expect(events, contains('showAdWithoutView'));
        expect(await b.privacyRevision(), '$state|production-npa');
      },
    );
  }
  test(
    'QA keeps sample units and its native gate even if production requested',
    () async {
      final b = _Backend(qa: true, tf: true);
      await consent(b);
      await b.initialize();
      expect(await b.loadInterstitial(live), isNull);
      final ad = await b.loadInterstitial(
        'ca-app-pub-3940256099942544/4411468910',
      );
      expect(ad, isNotNull);
      ad!.dispose();
      expect(events, contains('qa-controls'));
      expect(events, isNot(contains('production-controls')));
      expect(units, ['ca-app-pub-3940256099942544/4411468910']);
    },
  );
  test(
    'Unresolved ATT, incomplete consent and regional refusal block requests',
    () async {
      final b = _Backend();
      expect(await b.canRequestAds(), isFalse);
      await consent(b);
      for (final state in ['notDetermined:2', 'unknown:2']) {
        snapshot = state;
        expect(await b.canRequestAds(), isFalse);
        await expectLater(b.initialize(), throwsStateError);
        expect(await b.loadInterstitial(live), isNull);
      }
      snapshot = 'denied:3';
      allowed = false;
      await expectLater(b.initialize(), throwsStateError);
      expect(await b.loadInterstitial(live), isNull);
      expect(requests, isEmpty);
      expect(events, isEmpty);
    },
  );
  test(
    'Offline consent refresh invalidates a previously loaded placement',
    () async {
      final b = _Backend();
      await consent(b);
      await b.initialize();
      final ad = await b.loadInterstitial(live);
      failUmp = true;
      await expectLater(b.updateConsent(), throwsA(isA<FormError>()));
      await expectLater(ad!.show(), throwsStateError);
      expect(events, isNot(contains('showAdWithoutView')));
      expect(await b.loadInterstitial(live), isNull);
    },
  );
  test(
    'FPF or native control failure stops SDK, with controlled retry',
    () async {
      final b = _Backend();
      await consent(b);
      failFpf = true;
      await expectLater(b.initialize(), throwsA(isA<PlatformException>()));
      failFpf = false;
      native = false;
      await expectLater(b.initialize(), throwsStateError);
      expect(events, isNot(contains('MobileAds#initialize')));
      expect(await b.loadInterstitial(live), isNull);
      native = true;
      await b.initialize();
      await b.initialize();
      expect(events.where((e) => e == 'MobileAds#initialize'), hasLength(1));
    },
  );
  test(
    'Changed ATT while native controls await prevents initialization',
    () async {
      final b = _Backend();
      await consent(b);
      controlsGate = Completer<void>();
      final pending = b.initialize();
      final failure = expectLater(pending, throwsA(isA<PlatformException>()));
      await Future<void>.delayed(Duration.zero);
      snapshot = 'notDetermined:2';
      controlsGate!.complete();
      await failure;
      expect(events, isNot(contains('MobileAds#initialize')));
    },
  );
  test('Native failure at load or show never sends/shows an ad', () async {
    final b = _Backend();
    await consent(b);
    await b.initialize();
    native = false;
    await expectLater(b.loadInterstitial(live), throwsStateError);
    expect(requests, isEmpty);
    native = true;
    final ad = await b.loadInterstitial(live);
    native = false;
    await expectLater(ad!.show(), throwsStateError);
    expect(events, isNot(contains('showAdWithoutView')));
  });
  test(
    'Regional permission revoked after preload blocks show and new load',
    () async {
      final b = _Backend();
      await consent(b);
      await b.initialize();
      final ad = await b.loadInterstitial(live);
      allowed = false;
      await expectLater(ad!.show(), throwsStateError);
      expect(await b.loadInterstitial(live), isNull);
      expect(requests, hasLength(1));
      expect(events, isNot(contains('showAdWithoutView')));
    },
  );
  test('Consent revision changed during load discards late callback', () async {
    final b = _Backend();
    await consent(b);
    await b.initialize();
    loadGate = Completer<void>();
    final pending = b.loadInterstitial(live);
    await Future<void>.delayed(Duration.zero);
    snapshot = 'denied:2';
    loadGate!.complete();
    expect(await pending, isNull);
    expect(events, contains('disposeAd'));
  });
  test(
    'Authorized cache cannot survive transition to production NPA',
    () async {
      final b = _Backend();
      snapshot = 'authorized:1';
      await consent(b);
      await b.initialize();
      final ad = await b.loadInterstitial(live);
      expect(requests.single.nonPersonalizedAds, isNull);
      snapshot = 'denied:2';
      await expectLater(ad!.show(), throwsStateError);
      expect(events, isNot(contains('showAdWithoutView')));
      final next = await b.loadInterstitial(live);
      expect(requests.last.nonPersonalizedAds, isTrue);
      next!.dispose();
      snapshot = 'authorized:3';
      await b.canRequestAds();
      expect(b.adRequest.nonPersonalizedAds, isTrue);
      expect(await b.privacyRevision(), 'authorized:3|production-npa');
      final fresh = _Backend();
      await consent(fresh);
      await fresh.initialize();
      expect(fresh.adRequest.nonPersonalizedAds, isNull);
    },
  );
  test('Android ignores production iOS request and native controls', () async {
    final b = _Backend(ios: false);
    await b.initialize();
    final androidUnit = interstitialAdUnitFor(
      TargetPlatform.android,
      release: true,
    )!;
    final ad = await b.loadInterstitial(androidUnit);
    ad!.dispose();
    expect(b.adRequest.nonPersonalizedAds, isNull);
    expect(events, isNot(contains('production-controls')));
    expect(events, isNot(contains('MobileAds#setSameAppKeyEnabled')));
    expect(units, [androidUnit]);
  });
}
