import 'dart:async';
import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:google_mobile_ads/google_mobile_ads.dart';
// ignore: implementation_imports
import 'package:google_mobile_ads/src/ad_instance_manager.dart';
// ignore: implementation_imports
import 'package:google_mobile_ads/src/ump/user_messaging_codec.dart';
import 'package:oynika/core/ads/google_ads_backend.dart';
import 'package:oynika/core/ads/ios_ad_policy.dart';
import 'package:oynika/core/ads/ios_denied_qa.dart';
import 'package:oynika/core/ads/ios_testflight_qa.dart';
import 'package:oynika/core/ads/ios_tracking_consent.dart';
import 'package:oynika/core/ads/ads_diagnostics.dart';
import 'package:oynika/core/ads/ads_service.dart';
import 'package:oynika/core/ads/ads_qa_screen.dart';

class _ReleaseQa extends GoogleAdsBackend {
  _ReleaseQa({
    bool qa = true,
    bool requested = true,
    bool testAds = true,
    this.release = true,
    this.flavor = true,
    this.ios = true,
    AdsDiagnostics? diagnostics,
  }) : super(
         [],
         qa: qa,
         testflightQa: requested,
         qaTestAds: testAds,
         diagnostics: diagnostics,
       );
  final bool release;
  final bool flavor;
  final bool ios;
  @override
  bool get isIOS => ios;
  @override
  bool get isReleaseBuild => release;
  @override
  bool get isQaFlavor => flavor;
}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  final messenger =
      TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger;
  final ump = MethodChannel(
    'plugins.flutter.io/google_mobile_ads/ump',
    StandardMethodCodec(UserMessagingCodec()),
  );
  var att = 'denied:1';
  var allowed = true;
  var capability = <String, Object>{};
  var ppt = true;
  var failUmp = false;
  var failInit = false;
  Completer<void>? controls;
  Completer<void>? loaded;
  final events = <String>[];
  final requests = <AdRequest>[];
  final ads = <Ad>[];
  setUp(() {
    att = 'denied:1';
    allowed = true;
    ppt = true;
    failUmp = false;
    failInit = false;
    controls = null;
    loaded = null;
    capability = {
      'variant': 'internalTestflightQa',
      'bundle': iosAdsQaBundle,
      'configuration': iosAdsQaConfiguration,
      'testUnit': iosQaInterstitialUnit,
      'valid': true,
    };
    events.clear();
    requests.clear();
    ads.clear();
    debugDefaultTargetPlatformOverride = TargetPlatform.iOS;
    messenger.setMockMethodCallHandler(IosTrackingConsent.channel, (
      call,
    ) async {
      if (call.method == 'testflightQaCapability') {
        events.add('capability');
        return capability;
      }
      if (call.method == 'snapshot') return att;
      if (call.method == 'configureTestflightQa') {
        events.add('ppt');
        final expected = call.arguments['expectedSnapshot'];
        await controls?.future;
        if (att != expected) throw PlatformException(code: 'privacyChanged');
        return ppt;
      }
      throw PlatformException(code: 'unexpected');
    });
    messenger.setMockMethodCallHandler(ump, (call) async {
      events.add(call.method);
      if (call.method == 'ConsentInformation#canRequestAds') return allowed;
      if (failUmp) throw PlatformException(code: 'offline');
      return null;
    });
    messenger.setMockMethodCallHandler(instanceManager.channel, (call) async {
      if (call.method == '_init') return null;
      events.add(call.method);
      if (call.method == 'MobileAds#initialize') {
        if (failInit) throw PlatformException(code: 'init-failed');
        return InitializationStatus(<String, AdapterStatus>{});
      }
      if (call.method == 'loadInterstitialAd') {
        expect(call.arguments['adUnitId'], iosQaInterstitialUnit);
        requests.add(call.arguments['request'] as AdRequest);
        final ad =
            instanceManager.adFor(call.arguments['adId'])! as InterstitialAd;
        ads.add(ad);
        unawaited(() async {
          await loaded?.future;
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
  Future<void> consent(_ReleaseQa b) async {
    await b.updateConsent();
    await b.showConsentIfRequired();
  }

  test(
    'Release QA capability requires all flags and exact native identity',
    () {
      for (final release in [false, true]) {
        for (final qa in [false, true]) {
          for (final requested in [false, true]) {
            for (final testAds in [false, true]) {
              expect(
                testflightQaCapabilityAllowed(
                  release: release,
                  qa: qa,
                  requested: requested,
                  testAds: testAds,
                  capability: capability,
                ),
                release && qa && requested && testAds,
              );
            }
          }
        }
      }
      for (final bad in [
        null,
        true,
        {},
        {...capability, 'bundle': 'com.oynika.other'},
        {...capability, 'configuration': 'Release'},
        {...capability, 'testUnit': 'production-unit'},
        {...capability, 'valid': false},
        {...capability, 'variant': 'production'},
      ]) {
        expect(
          testflightQaCapabilityAllowed(
            release: true,
            qa: true,
            requested: true,
            testAds: true,
            capability: bad,
          ),
          isFalse,
        );
      }
    },
  );
  for (final state in ['authorized:1', 'denied:1', 'restricted:1']) {
    test(
      'Release QA $state only initializes with controls and requests sample NPA',
      () async {
        att = state;
        final b = _ReleaseQa();
        await consent(b);
        await b.initialize();
        final ad = await b.loadInterstitial(iosQaInterstitialUnit);
        expect(ad, isNotNull);
        expect(requests.single.nonPersonalizedAds, isTrue);
        expect(
          events.indexOf('MobileAds#setSameAppKeyEnabled'),
          lessThan(events.indexOf('ppt')),
        );
        expect(
          events.indexOf('ppt'),
          lessThan(events.indexOf('MobileAds#initialize')),
        );
        expect(await b.privacyRevision(), '$state|testflight-qa-npa');
        for (final other in [
          'ca-app-pub-8170413007027196/3293392996',
          'ca-app-pub-3940256099942544/1033173712',
          '',
        ]) {
          expect(await b.loadInterstitial(other), isNull);
        }
        expect(requests, hasLength(1));
        expect(b.supportsAdInspector, isFalse);
        await b.openAdInspector();
        expect(events, isNot(contains('MobileAds#openAdInspector')));
        ad!.dispose();
      },
    );
  }
  test(
    'Normal Release denied/restricted policy remains closed without a capability',
    () {
      for (final state in ['denied:1', 'restricted:1']) {
        expect(
          IosAdPolicy.evaluate(
            consentFlowComplete: true,
            trackingSnapshot: state,
          ).mode,
          IosAdMode.disabled,
        );
      }
    },
  );
  test(
    'Same-bundle normal Release preserves authorized path without QA capability',
    () async {
      final b = _ReleaseQa(
        qa: false,
        requested: false,
        testAds: false,
        flavor: false,
      );
      att = 'authorized:1';
      await consent(b);
      await b.initialize();
      expect(await b.privacyRevision(), 'authorized:1');
      expect(b.adRequest.nonPersonalizedAds, isNull);
      expect(events, isNot(contains('capability')));
      expect(events, isNot(contains('ppt')));
      att = 'denied:2';
      expect(await b.canRequestAds(), isTrue);
      expect(await b.privacyRevision(), 'denied:2|production-npa');
      expect(b.adRequest.nonPersonalizedAds, isTrue);
      expect(events, isNot(contains('capability')));
    },
  );
  test(
    'Same Bundle ID and all QA flags cannot activate a production native variant',
    () async {
      capability = {
        'variant': 'production',
        'bundle': iosAdsQaBundle,
        'valid': true,
        'configuration': 'Release',
        'testUnit': iosQaInterstitialUnit,
      };
      for (final state in ['authorized:1', 'denied:1', 'restricted:1']) {
        att = state;
        final b = _ReleaseQa();
        await expectLater(b.updateConsent(), throwsStateError);
        await expectLater(b.initialize(), throwsStateError);
        expect(await b.loadInterstitial(iosQaInterstitialUnit), isNull);
      }
      expect(events, isNot(contains('MobileAds#initialize')));
      expect(requests, isEmpty);
    },
  );
  test(
    'QA missing flags/profile mode or invalid native capability stops before UMP/init',
    () async {
      for (final b in [
        _ReleaseQa(qa: false),
        _ReleaseQa(requested: false),
        _ReleaseQa(testAds: false),
        _ReleaseQa(release: false),
        _ReleaseQa(requested: true, flavor: false, qa: false),
      ]) {
        await expectLater(b.updateConsent(), throwsStateError);
        expect(await b.canRequestAds(), isFalse);
      }
      capability['valid'] = false;
      final b = _ReleaseQa();
      await expectLater(b.updateConsent(), throwsStateError);
      await expectLater(b.initialize(), throwsStateError);
      expect(
        events,
        isNot(contains('ConsentInformation#requestConsentInfoUpdate')),
      );
      expect(events, isNot(contains('MobileAds#initialize')));
      expect(requests, isEmpty);
    },
  );
  test('Android ignores the new iOS release experiment', () async {
    final b = _ReleaseQa(ios: false);
    await b.updateConsent();
    await b.showConsentIfRequired();
    expect(await b.privacyRevision(), 'android');
    expect(b.adRequest.nonPersonalizedAds, isNull);
    expect(events, isNot(contains('capability')));
  });
  test(
    'Unresolved ATT, incomplete consent and UMP refusal cannot initialize',
    () async {
      final b = _ReleaseQa();
      expect(await b.canRequestAds(), isFalse);
      await consent(b);
      for (final state in ['notDetermined:1', 'unknown:1']) {
        att = state;
        await expectLater(b.initialize(), throwsStateError);
      }
      att = 'denied:2';
      allowed = false;
      await expectLater(b.initialize(), throwsStateError);
      expect(events, isNot(contains('MobileAds#initialize')));
    },
  );
  test('Offline and native controls failure fail closed', () async {
    final b = _ReleaseQa();
    failUmp = true;
    await expectLater(b.updateConsent(), throwsA(anything));
    expect(await b.canRequestAds(), isFalse);
    failUmp = false;
    await consent(b);
    ppt = false;
    await expectLater(b.initialize(), throwsStateError);
    expect(events, isNot(contains('MobileAds#initialize')));
  });
  test(
    'Consent changing during native configuration blocks SDK startup',
    () async {
      final b = _ReleaseQa();
      await consent(b);
      controls = Completer<void>();
      final pending = b.initialize();
      final rejected = expectLater(pending, throwsA(anything));
      await Future<void>.delayed(Duration.zero);
      att = 'notDetermined:2';
      controls!.complete();
      await rejected;
      expect(events, isNot(contains('MobileAds#initialize')));
    },
  );
  test(
    'Late load callback is discarded after consent revision changes',
    () async {
      final b = _ReleaseQa();
      await consent(b);
      await b.initialize();
      loaded = Completer<void>();
      final pending = b.loadInterstitial(iosQaInterstitialUnit);
      await Future<void>.delayed(Duration.zero);
      att = 'restricted:2';
      loaded!.complete();
      expect(await pending, isNull);
      expect(events, contains('disposeAd'));
    },
  );
  test('Loaded QA placement rechecks consent before showing', () async {
    final b = _ReleaseQa();
    await consent(b);
    await b.initialize();
    final ad = await b.loadInterstitial(iosQaInterstitialUnit);
    expect(ad, isNotNull);
    att = 'authorized:2';
    await expectLater(ad!.show(), throwsStateError);
    expect(events, isNot(contains('showAdWithoutView')));
  });
  test(
    'Failed initialization retries; successful initialization is memoized',
    () async {
      final b = _ReleaseQa();
      await consent(b);
      failInit = true;
      await expectLater(b.initialize(), throwsA(anything));
      failInit = false;
      await b.initialize();
      await b.initialize();
      expect(events.where((e) => e == 'MobileAds#initialize'), hasLength(2));
    },
  );
  testWidgets('Release QA has diagnostics but no Ad Inspector', (tester) async {
    final diagnostics = AdsDiagnostics();
    final b = _ReleaseQa(diagnostics: diagnostics);
    final service = AdsService(
      b,
      iosQaInterstitialUnit,
      qaEnabled: true,
      diagnostics: diagnostics,
    );
    addTearDown(() {
      service.dispose();
      diagnostics.dispose();
    });
    await service.start();
    await tester.pumpWidget(
      ProviderScope(
        overrides: [
          adsQaEnabledProvider.overrideWithValue(true),
          adsServiceProvider.overrideWithValue(service),
        ],
        child: const MaterialApp(home: AdsQaScreen()),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.text('Ad Inspector aç'), findsNothing);
    expect(
      find.textContaining('Oynika / Internal QA / test-only'),
      findsOneWidget,
    );
    expect(
      find.textContaining('takip yapılmadığının kanıtı değildir'),
      findsOneWidget,
    );
    expect(service.completedGames, 0);
    expect(service.completedRounds, 0);
    expect(service.lastFullscreenAt, isNull);
    debugDefaultTargetPlatformOverride = null;
  });
}
