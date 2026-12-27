import 'dart:async';
import 'dart:io';

import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart' show appFlavor;
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:google_mobile_ads/google_mobile_ads.dart';

import 'ad_units.dart';
import 'ads_service.dart';
import 'ads_diagnostics.dart';
import 'ios_tracking_consent.dart';
import 'ios_ad_policy.dart';
import 'ios_denied_qa.dart';
import 'ios_testflight_qa.dart';

final adsServiceProvider = Provider<AdsService>((ref) {
  const testDevices = kReleaseMode
      ? ''
      : String.fromEnvironment('OYNIKA_ADMOB_TEST_DEVICE_IDS');
  final qa = ref.watch(adsQaEnabledProvider);
  final diagnostics = qa ? AdsDiagnostics() : null;
  if (diagnostics != null) ref.onDispose(diagnostics.dispose);
  final backend = GoogleAdsBackend(
    testDevices
        .split(',')
        .map((id) => id.trim())
        .where((id) => id.isNotEmpty)
        .toList(),
    diagnostics: diagnostics,
    qa: qa,
    deniedQa: iosDeniedQaRequested,
    testflightQa: iosTestflightQaRequested,
    qaTestAds: iosTestflightQaTestAds,
  );
  // Flutter's visual platform can be overridden by tests and themes.
  final platform = kIsWeb
      ? null
      : Platform.isAndroid
      ? TargetPlatform.android
      : Platform.isIOS
      ? TargetPlatform.iOS
      : null;
  final service = AdsService(
    backend,
    platform == null
        ? null
        : platform == TargetPlatform.iOS && iosTestflightQaIntent
        ? iosQaInterstitialUnit
        : interstitialAdUnitFor(
            platform,
            release: kReleaseMode,
            qa: qa,
            testMode:
                const bool.fromEnvironment('OYNIKA_ADS_TEST_MODE') ||
                backend.testDevices.isNotEmpty,
          ),
    qaEnabled: qa,
    diagnostics: diagnostics,
  );
  ref.onDispose(service.dispose);
  return service;
});

void _logAdQa(String message) {
  if (kDebugMode) debugPrint('OynikaAds: $message');
}

class GoogleAdsBackend
    implements AdsBackend, AdsPrivacyBackend, AdsInspectorBackend {
  GoogleAdsBackend(
    this.testDevices, {
    this.diagnostics,
    bool qa = false,
    bool deniedQa = false,
    bool testflightQa = false,
    bool qaTestAds = false,
  }) : _qa = qa,
       _deniedQa = deniedQa,
       _testflightQa = testflightQa,
       _qaTestAds = qaTestAds;
  final bool _qa;
  final bool _deniedQa;
  final bool _testflightQa;
  final bool _qaTestAds;
  bool _releaseQaVerified = false;
  @visibleForTesting
  bool get isReleaseBuild => kReleaseMode;
  @visibleForTesting
  bool get isQaFlavor => appFlavor == iosAdsQaFlavor;
  bool get testflightQaIntent => isIOS && (_testflightQa || isQaFlavor);
  bool get _candidate => deniedQaEnabled || testflightQaIntent;
  @visibleForTesting
  bool get productionNpaRequested => iosProductionNpaEnabled;
  bool get _productionNpaAvailable =>
      isIOS && isReleaseBuild && !_qa && !_candidate && productionNpaRequested;
  bool _productionNpaSession = false;

  Future<bool> _verifyReleaseQa() async {
    if (!testflightQaIntent) return false;
    _releaseQaVerified = false;
    try {
      if (!isReleaseBuild || !_qa || !_testflightQa || !_qaTestAds) {
        diagnostics?.set(
          AdQaField.variant,
          'QA parametreleri eksik; reklam kapalı',
        );
        return false;
      }
      final result = await IosTrackingConsent.channel
          .invokeMethod<Object?>(
            'testflightQaCapability',
            testflightQaArguments(
              release: isReleaseBuild,
              qa: _qa,
              requested: _testflightQa,
              testAds: _qaTestAds,
            ),
          )
          .timeout(const Duration(seconds: 2));
      _releaseQaVerified = testflightQaCapabilityAllowed(
        release: isReleaseBuild,
        qa: _qa,
        requested: _testflightQa,
        testAds: _qaTestAds,
        capability: result,
      );
    } catch (_) {
      _releaseQaVerified = false;
    }
    diagnostics?.set(
      AdQaField.variant,
      _releaseQaVerified
          ? 'Oynika / Internal QA / test-only'
          : 'QA doğrulaması başarısız; reklam kapalı',
    );
    return _releaseQaVerified;
  }

  bool _npaSession = false;
  bool _pptApplied = false;
  bool _sdkInitialized = false;
  String? _nativeSnapshot;
  IosAdMode _mode = IosAdMode.disabled;
  bool get deniedQaEnabled =>
      isIOS &&
      deniedQaAllowed(debug: kDebugMode, qa: _qa, requested: _deniedQa);
  final AdsDiagnostics? diagnostics;
  final List<String> testDevices;
  final _tracking = IosTrackingConsent();
  bool _consentFlowComplete = false;
  Future<void>? _sdkInitialization;
  @override
  bool get requiresCompletedConsentFlow => isIOS;
  @override
  Future<String?> privacyRevision() async {
    if (!isIOS) return 'android';
    if (testflightQaIntent && !await _verifyReleaseQa()) return null;
    final snapshot = await _tracking.snapshot();
    _nativeSnapshot = snapshot;
    if (_productionNpaAvailable &&
        snapshot != null &&
        (snapshot.startsWith('denied:') ||
            snapshot.startsWith('restricted:'))) {
      _productionNpaSession = true;
    }
    if (deniedQaEnabled &&
        snapshot != null &&
        (snapshot.startsWith('denied:') ||
            snapshot.startsWith('restricted:'))) {
      _npaSession = true;
    }
    diagnostics?.set(
      AdQaField.tracking,
      snapshot?.split(':').first ?? 'unknown',
    );
    final policy = IosAdPolicy.evaluate(
      consentFlowComplete: _consentFlowComplete,
      trackingSnapshot: snapshot,
      debugQaCandidate: deniedQaEnabled,
      testflightQaCandidate: testflightQaIntent && _releaseQaVerified,
      sessionNpa: _npaSession,
      productionNpaEnabled: _productionNpaAvailable,
      productionSessionNpa: _productionNpaSession,
    );
    _mode = policy.mode;
    diagnostics?.set(AdQaField.policy, '${policy.mode.name}/${policy.reason}');
    return policy.revision;
  }

  @visibleForTesting
  AdRequest get adRequest =>
      testflightQaIntent ||
          (deniedQaEnabled && _npaSession) ||
          _mode == IosAdMode.nonPersonalized
      ? const AdRequest(nonPersonalizedAds: true)
      : const AdRequest();

  @visibleForTesting
  bool get isIOS => Platform.isIOS;

  @override
  Future<void> updateConsent() async {
    _consentFlowComplete = false;
    if (testflightQaIntent && !await _verifyReleaseQa()) {
      throw StateError('Release QA configuration unavailable');
    }
    final productionIos = isIOS && isReleaseBuild && !testflightQaIntent;
    final forceEea =
        !productionIos &&
        kDebugMode &&
        const bool.fromEnvironment('OYNIKA_UMP_DEBUG_EEA');
    final result = Completer<void>();
    _logAdQa('UMP update started (EEA override: $forceEea)');
    diagnostics?.set(AdQaField.umpUpdate, 'Güncelleniyor');
    ConsentInformation.instance.requestConsentInfoUpdate(
      ConsentRequestParameters(
        consentDebugSettings:
            productionIos || (testDevices.isEmpty && !forceEea)
            ? null
            : ConsentDebugSettings(
                testIdentifiers: testDevices,
                debugGeography: forceEea
                    ? DebugGeography.debugGeographyEea
                    : null,
              ),
      ),
      () {
        _logAdQa('UMP update succeeded');
        diagnostics?.set(AdQaField.umpUpdate, 'Başarılı');
        result.complete();
      },
      (error) {
        final safe = safeAdError('UMP', error.errorCode, error.message);
        _logAdQa('UMP update failed: $safe');
        diagnostics?.set(AdQaField.umpUpdate, 'Başarısız — $safe');
        result.completeError(error);
      },
    );
    return result.future;
  }

  @override
  Future<void> showConsentIfRequired() async {
    await ConsentForm.loadAndShowConsentFormIfRequired((error) {
      if (error != null) {
        final safe = safeAdError('UMP', error.errorCode, error.message);
        _logAdQa('UMP startup form failed: $safe');
        diagnostics?.event('UMP formu tamamlanamadı — $safe');
        throw error;
      }
      _logAdQa('UMP startup form flow completed');
    });
    _consentFlowComplete = true;
  }

  @override
  Future<bool> privacyOptionsRequired() async {
    final status = await ConsentInformation.instance
        .getPrivacyOptionsRequirementStatus();
    _logAdQa('UMP privacy options: ${status.name}');
    diagnostics?.set(AdQaField.privacyOptions, status.name);
    if (diagnostics != null) {
      try {
        final consent = await ConsentInformation.instance
            .getConsentStatus()
            .timeout(const Duration(seconds: 2));
        diagnostics?.set(AdQaField.consent, consent.name);
      } catch (_) {
        diagnostics?.set(AdQaField.consent, 'Sorgulanamadı');
      }
    }
    return status == PrivacyOptionsRequirementStatus.required;
  }

  @override
  Future<void> showPrivacyOptions() async {
    _consentFlowComplete = false;
    await ConsentForm.showPrivacyOptionsForm((error) {
      if (error != null) {
        final safe = safeAdError('UMP', error.errorCode, error.message);
        _logAdQa('UMP privacy form failed: $safe');
        diagnostics?.event('Gizlilik formu tamamlanamadı — $safe');
        throw error;
      }
      _logAdQa('UMP privacy form completed');
    });
    _consentFlowComplete = true;
  }

  @override
  Future<bool> canRequestAds() async {
    final allowed = await ConsentInformation.instance.canRequestAds();
    _logAdQa('UMP canRequestAds(): $allowed');
    diagnostics?.set(AdQaField.canRequest, '$allowed');
    return allowed && (!isIOS || await privacyRevision() != null);
  }

  @override
  Future<void> initialize() async {
    if (isIOS) {
      if (!await canRequestAds()) {
        throw StateError('iOS consent flow or ATT authorization incomplete');
      }
      try {
        await MobileAds.instance.setSameAppKeyEnabled(false);
      } catch (_) {
        _logAdQa('Publisher first-party ID configuration failed');
        diagnostics?.event('iOS reklam gizlilik yapılandırması tamamlanamadı');
        // Do not initialize or request ads with an unconfirmed privacy setting.
        // AdsService catches this failure and permits a later controlled retry.
        rethrow;
      }
    }
    if (!kReleaseMode && testDevices.isNotEmpty) {
      await MobileAds.instance.updateRequestConfiguration(
        RequestConfiguration(testDeviceIds: testDevices),
      );
    }
    // Native configuration is asynchronous: authorization may have been revoked
    // while it was pending. Do not start the SDK using the earlier decision.
    if (isIOS && !await canRequestAds()) {
      throw StateError('iOS consent changed before SDK initialization');
    }
    if ((deniedQaEnabled && _npaSession) || testflightQaIntent) {
      await _applyQaPrivacy();
      if (!await canRequestAds()) {
        throw StateError('Consent changed while applying QA controls');
      }
    }
    if (_mode == IosAdMode.nonPersonalized) {
      await _applyProductionPrivacy();
    }
    final pending = _sdkInitialization ??= MobileAds.instance
        .initialize()
        .then<void>((_) {});
    try {
      await pending;
      _sdkInitialized = true;
    } catch (_) {
      if (identical(_sdkInitialization, pending)) _sdkInitialization = null;
      rethrow;
    }
  }

  @override
  Future<InterstitialPlacement?> loadInterstitial(String unit) async {
    // No production or Android ad unit is accepted by the iOS experiment.
    if (_candidate && unit != iosQaInterstitialUnit) return null;
    if (_candidate && !_sdkInitialized) return null;
    if (!await canRequestAds()) return null;
    if (_productionNpaAvailable && !_sdkInitialized) return null;
    final checkedPrivacy = testflightQaIntent || _productionNpaAvailable;
    final loadRevision = checkedPrivacy ? await privacyRevision() : null;
    if (checkedPrivacy &&
        (loadRevision == null || (testflightQaIntent && !_releaseQaVerified))) {
      return null;
    }
    // The SDK can already be initialized when ATT changes in system settings.
    // Apply the stricter session configuration before a new request as well.
    if (((deniedQaEnabled && _npaSession) || testflightQaIntent) &&
        !_pptApplied) {
      await _applyQaPrivacy();
      if (!await canRequestAds()) return null;
    }
    if (_mode == IosAdMode.qaCandidate && !_pptApplied) return null;
    if (_mode == IosAdMode.nonPersonalized) {
      await _applyProductionPrivacy();
    }
    if (checkedPrivacy &&
        (!await canRequestAds() || await privacyRevision() != loadRevision)) {
      return null;
    }
    final result = Completer<InterstitialPlacement?>();
    try {
      await InterstitialAd.load(
        adUnitId: unit,
        request: adRequest,
        adLoadCallback: InterstitialAdLoadCallback(
          onAdLoaded: (ad) {
            _logAdQa('Interstitial loaded');
            if (result.isCompleted) {
              _disposeAd(ad);
            } else {
              result.complete(_GoogleInterstitial(ad, diagnostics));
            }
          },
          onAdFailedToLoad: (error) {
            final safe = safeAdError(error.domain, error.code, error.message);
            _logAdQa('Interstitial load failed: $safe');
            diagnostics?.set(AdQaField.loadError, safe);
            if (!result.isCompleted) result.complete(null);
          },
        ),
      ).timeout(const Duration(seconds: 15));
      final placement = await result.future.timeout(
        const Duration(seconds: 15),
      );
      if (checkedPrivacy) {
        if (!await canRequestAds() || await privacyRevision() != loadRevision) {
          placement?.dispose();
          return null;
        }
        if (placement != null) {
          return _PrivacyCheckedPlacement(placement, () async {
            if (!await canRequestAds() ||
                await privacyRevision() != loadRevision) {
              return false;
            }
            if (_mode == IosAdMode.nonPersonalized) {
              await _applyProductionPrivacy();
            }
            return await canRequestAds() &&
                await privacyRevision() == loadRevision;
          });
        }
      }
      return placement;
    } catch (error) {
      diagnostics?.set(
        AdQaField.loadError,
        safeAdError(
          error is TimeoutException ? 'timeout' : 'platform',
          null,
          error is TimeoutException ? 'timeout' : 'SDK failed',
        ),
      );
      if (result.isCompleted) {
        (await result.future)?.dispose();
      } else {
        result.complete(null);
      }
      return null;
    }
  }

  Future<void> _applyProductionPrivacy() async {
    final expected = _nativeSnapshot;
    if (!_productionNpaAvailable ||
        _mode != IosAdMode.nonPersonalized ||
        expected == null) {
      throw StateError('Production NPA policy unavailable');
    }
    final applied = await IosTrackingConsent.channel
        .invokeMethod<bool>('configureProductionNpa', {
          'expectedSnapshot': expected,
        })
        .timeout(const Duration(seconds: 3));
    if (applied != true ||
        !await canRequestAds() ||
        _nativeSnapshot != expected ||
        _mode != IosAdMode.nonPersonalized) {
      throw StateError('Production NPA controls or consent changed');
    }
  }

  Future<void> _applyQaPrivacy() async {
    _pptApplied = false;
    diagnostics?.set(
      AdQaField.privacyControls,
      'FPF ID kapalı; PPT doğrulanıyor',
    );
    try {
      final applied = await IosTrackingConsent.channel
          .invokeMethod<bool>(
            testflightQaIntent ? 'configureTestflightQa' : 'configureDeniedQa',
            {'expectedSnapshot': _nativeSnapshot},
          )
          .timeout(const Duration(seconds: 3));
      if (applied != true) {
        throw StateError('Native QA privacy controls unavailable');
      }
    } catch (_) {
      diagnostics?.set(
        AdQaField.privacyControls,
        'Native QA kontrolü başarısız; reklam kapalı',
      );
      rethrow;
    }
    _pptApplied = true;
    diagnostics?.set(
      AdQaField.privacyControls,
      'FPF ID kapalı; PPT disabled; NPA; yalnız test',
    );
  }

  @override
  bool get supportsAdInspector => !testflightQaIntent && deniedQaEnabled;

  @override
  Future<void> openAdInspector() async {
    if (testflightQaIntent ||
        !deniedQaEnabled ||
        !_sdkInitialized ||
        !await canRequestAds()) {
      return;
    }
    if (_mode == IosAdMode.qaCandidate && !_pptApplied) return;
    final done = Completer<void>();
    MobileAds.instance.openAdInspector((error) {
      if (error == null) {
        if (!done.isCompleted) done.complete();
      } else {
        diagnostics?.event(
          'Ad Inspector: ${safeAdError(error.domain ?? 'other', int.tryParse(error.code ?? ''), error.message ?? '')}',
        );
        if (!done.isCompleted) {
          done.completeError(StateError('Ad Inspector unavailable'));
        }
      }
    });
    await done.future.timeout(const Duration(minutes: 5));
  }
}

class _PrivacyCheckedPlacement implements InterstitialPlacement {
  _PrivacyCheckedPlacement(this.inner, this.allowed);
  final InterstitialPlacement inner;
  final Future<bool> Function() allowed;
  bool _disposed = false;
  bool _used = false;
  @override
  Future<void> show() async {
    if (_disposed || _used) return;
    _used = true;
    try {
      if (!await allowed() || _disposed) {
        throw StateError('Ad consent revision changed');
      }
    } catch (_) {
      dispose();
      rethrow;
    }
    await inner.show();
  }

  @override
  void dispose() {
    if (_disposed) return;
    _disposed = true;
    inner.dispose();
  }
}

void _disposeAd(Ad ad) => unawaited(ad.dispose().catchError((Object _) {}));

class _GoogleInterstitial implements InterstitialPlacement {
  _GoogleInterstitial(this.ad, this.diagnostics);
  final AdsDiagnostics? diagnostics;
  final InterstitialAd ad;

  @override
  Future<void> show() async {
    final done = Completer<void>();
    void finish() {
      if (!done.isCompleted) done.complete();
    }

    void fail() {
      if (!done.isCompleted) {
        done.completeError(StateError('Ad presentation failed'));
      }
    }

    final watchdog = Timer(const Duration(seconds: 5), () {
      diagnostics?.event('Gösterim zaman aşımı');
      fail();
    });
    ad.fullScreenContentCallback = FullScreenContentCallback(
      onAdShowedFullScreenContent: (_) {
        _logAdQa('Interstitial shown');
        diagnostics?.event('Reklam gösterildi');
        watchdog.cancel();
      },
      onAdDismissedFullScreenContent: (_) {
        _logAdQa('Interstitial dismissed');
        diagnostics?.event('Reklam kapatıldı');
        finish();
      },
      onAdFailedToShowFullScreenContent: (_, error) {
        final safe = safeAdError(error.domain, error.code, error.message);
        _logAdQa('Interstitial show failed: $safe');
        diagnostics?.event('Gösterim hatası — $safe');
        fail();
      },
    );
    try {
      unawaited(ad.show().catchError((Object _) => fail()));
      await done.future;
    } finally {
      watchdog.cancel();
    }
  }

  @override
  void dispose() => _disposeAd(ad);
}
