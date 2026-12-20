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
import 'package:oynika/core/ads/ads_diagnostics.dart';
import 'package:oynika/core/ads/google_ads_backend.dart';
import 'package:oynika/core/ads/ios_denied_qa.dart';
import 'package:oynika/core/ads/ios_tracking_consent.dart';

class _IosBackend extends GoogleAdsBackend {
  _IosBackend({bool qa = true, bool deniedQa = true})
    : super([], qa: qa, deniedQa: deniedQa, diagnostics: AdsDiagnostics());
  @override
  bool get isIOS => true;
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
  var nativePpt = true;
  Completer<void>? configure;
  final events = <String>[];
  final requests = <AdRequest>[];
  final ads = <Ad>[];
  setUp(() {
    att = 'denied:1';
    allowed = true;
    nativePpt = true;
    configure = null;
    events.clear();
    requests.clear();
    ads.clear();
    debugDefaultTargetPlatformOverride = TargetPlatform.iOS;
    messenger.setMockMethodCallHandler(IosTrackingConsent.channel, (
      call,
    ) async {
      if (call.method == 'snapshot') return att;
      if (call.method == 'configureDeniedQa') {
        events.add('ppt');
        final expected = call.arguments['expectedSnapshot'];
        await configure?.future;
        if (expected != att) throw PlatformException(code: 'privacyChanged');
        return nativePpt;
      }
      throw PlatformException(code: 'unexpected');
    });
    messenger.setMockMethodCallHandler(ump, (call) async {
      if (call.method == 'ConsentInformation#canRequestAds') return allowed;
      return null;
    });
    messenger.setMockMethodCallHandler(instanceManager.channel, (call) async {
      if (call.method == '_init') return null;
      events.add(call.method);
      if (call.method == 'MobileAds#initialize') {
        return InitializationStatus(<String, AdapterStatus>{});
      }
      if (call.method == 'loadInterstitialAd') {
        final ad = instanceManager.adFor(call.arguments['adId']);
        if (ad != null) ads.add(ad);
        requests.add(call.arguments['request'] as AdRequest);
        throw PlatformException(code: 'test-load-failure');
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

  Future<void> consent(_IosBackend b) async {
    await b.updateConsent();
    await b.showConsentIfRequired();
  }

  for (final status in ['denied:1', 'restricted:1']) {
    test(
      'Debug $status configures FPF/PPT before init and sends NPA test request',
      () async {
        att = status;
        final b = _IosBackend();
        await consent(b);
        await b.initialize();
        expect(
          events.indexOf('MobileAds#setSameAppKeyEnabled'),
          lessThan(events.indexOf('ppt')),
        );
        expect(
          events.indexOf('ppt'),
          lessThan(events.indexOf('MobileAds#initialize')),
        );
        await b.loadInterstitial(iosQaInterstitialUnit);
        expect(requests.single.nonPersonalizedAds, isTrue);
        expect(await b.loadInterstitial('ca-app-pub-production'), isNull);
        expect(requests, hasLength(1));
      },
    );
  }
  test(
    'Normal QA alone and experiment alone cannot open denied policy',
    () async {
      for (final b in [_IosBackend(deniedQa: false), _IosBackend(qa: false)]) {
        await consent(b);
        expect(await b.canRequestAds(), isFalse);
        await expectLater(b.initialize(), throwsStateError);
      }
      expect(events, isEmpty);
    },
  );
  test('NotDetermined and UMP refusal never initialize or load', () async {
    final b = _IosBackend();
    await consent(b);
    att = 'notDetermined:1';
    expect(await b.canRequestAds(), isFalse);
    att = 'denied:2';
    allowed = false;
    await expectLater(b.initialize(), throwsStateError);
    expect(await b.loadInterstitial(iosQaInterstitialUnit), isNull);
    expect(events, isEmpty);
  });
  test('Native PPT failure cannot initialize or send a request', () async {
    final b = _IosBackend();
    await consent(b);
    nativePpt = false;
    await expectLater(b.initialize(), throwsStateError);
    expect(await b.loadInterstitial(iosQaInterstitialUnit), isNull);
    expect(events, isNot(contains('MobileAds#initialize')));
    expect(requests, isEmpty);
  });
  test(
    'Initialized candidate rechecks UMP before load and Inspector',
    () async {
      final b = _IosBackend();
      await consent(b);
      expect(await b.loadInterstitial(iosQaInterstitialUnit), isNull);
      await b.initialize();
      allowed = false;
      expect(await b.loadInterstitial(iosQaInterstitialUnit), isNull);
      await b.openAdInspector();
      expect(requests, isEmpty);
      expect(events, isNot(contains('MobileAds#openAdInspector')));
    },
  );
  test('Consent changes during PPT wait cannot start SDK', () async {
    final b = _IosBackend();
    await consent(b);
    configure = Completer<void>();
    final pending = b.initialize();
    final rejected = expectLater(pending, throwsA(isA<PlatformException>()));
    await Future<void>.delayed(Duration.zero);
    att = 'notDetermined:2';
    configure!.complete();
    await rejected;
    expect(events, isNot(contains('MobileAds#initialize')));
  });
  test(
    'Authorized remains unchanged until denied, then session stays NPA',
    () async {
      final b = _IosBackend();
      att = 'authorized:1';
      await consent(b);
      await b.initialize();
      expect(b.adRequest.nonPersonalizedAds, isNull);
      expect(events, isNot(contains('ppt')));
      att = 'denied:2';
      await b.loadInterstitial(iosQaInterstitialUnit);
      expect(events, contains('ppt'));
      att = 'authorized:3';
      await b.canRequestAds();
      expect(b.adRequest.nonPersonalizedAds, isTrue);
      expect(await b.privacyRevision(), 'authorized:3|qa-npa');
    },
  );
  test(
    'Inspector requires permitted QA and never a normal denied backend',
    () async {
      final normal = _IosBackend(deniedQa: false);
      await consent(normal);
      await normal.openAdInspector();
      expect(events, isNot(contains('MobileAds#openAdInspector')));
      final b = _IosBackend();
      await consent(b);
      await b.initialize();
      await b.openAdInspector();
      expect(events, contains('MobileAds#openAdInspector'));
    },
  );
  test('Native QA controls are excluded from non-debug iOS builds', () {
    final source = File(
      'ios/Runner/AppDelegate.swift',
    ).readAsStringSync().replaceAll('\r\n', '\n');
    expect(source, contains('#if DEBUG\nimport GoogleMobileAds'));
    expect(
      source,
      contains('publisherPrivacyPersonalizationState = .disabled'),
    );
    expect(source, contains('coarseLocationCollectionEnabled = false'));
    expect(source, contains('code: "debugOnly"'));
  });
}
