import 'dart:async';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:oynika/core/ads/ads_diagnostics.dart';
import 'package:oynika/core/ads/ads_qa_screen.dart';
import 'package:oynika/core/ads/ads_service.dart';
import 'package:oynika/core/ads/google_ads_backend.dart';
import 'package:oynika/core/ads/ios_denied_qa.dart';

class _Ad implements InterstitialPlacement {
  bool disposed = false;
  @override
  void dispose() => disposed = true;
  @override
  Future<void> show() async {}
}

class _Backend implements AdsBackend, AdsPrivacyBackend, AdsInspectorBackend {
  bool allowed = true;
  String revision = 'denied:1|qa-npa';
  int inspected = 0;
  final ads = <_Ad>[];
  Completer<void>? inspector;
  @override
  bool get supportsAdInspector => true;
  @override
  bool get requiresCompletedConsentFlow => true;
  @override
  Future<String?> privacyRevision() async => allowed ? revision : null;
  @override
  Future<bool> canRequestAds() async => allowed;
  @override
  Future<void> updateConsent() async {}
  @override
  Future<void> showConsentIfRequired() async {}
  @override
  Future<void> showPrivacyOptions() async {}
  @override
  Future<bool> privacyOptionsRequired() async => true;
  @override
  Future<void> initialize() async {}
  @override
  Future<InterstitialPlacement?> loadInterstitial(String unit) async {
    final ad = _Ad();
    ads.add(ad);
    return ad;
  }

  @override
  Future<void> openAdInspector() async {
    inspected++;
    await inspector?.future;
  }
}

void main() {
  for (final qa in [false, true]) {
    testWidgets('Inspector UI is QA-only and opens the service: $qa', (
      tester,
    ) async {
      final b = _Backend();
      final d = AdsDiagnostics();
      final s = AdsService(
        b,
        iosQaInterstitialUnit,
        qaEnabled: qa,
        diagnostics: d,
      );
      addTearDown(() {
        s.dispose();
        d.dispose();
      });
      await s.start();
      await tester.pumpWidget(
        ProviderScope(
          overrides: [
            adsQaEnabledProvider.overrideWithValue(qa),
            adsServiceProvider.overrideWithValue(s),
          ],
          child: const MaterialApp(home: AdsQaScreen()),
        ),
      );
      await tester.pumpAndSettle();
      final button = find.text('Ad Inspector aç');
      expect(button, qa ? findsOneWidget : findsNothing);
      if (qa) {
        await tester.ensureVisible(button);
        await tester.tap(button);
        await tester.pumpAndSettle();
        expect(b.inspected, 1);
      }
    });
  }
  test(
    'Inspector refreshes cache and preserves gameplay counters/cooldown',
    () async {
      final b = _Backend()..inspector = Completer<void>();
      final s = AdsService(b, iosQaInterstitialUnit, qaEnabled: true);
      addTearDown(s.dispose);
      await s.start();
      await Future<void>.delayed(Duration.zero);
      final old = b.ads.single;
      expect(s.qaCanInspect, isTrue);
      final pending = s.inspectQaAds();
      await Future<void>.delayed(Duration.zero);
      expect(b.inspected, 1);
      expect(s.qaCanLoad, isFalse);
      b.revision = 'restricted:2|qa-npa';
      b.inspector!.complete();
      await pending;
      await Future<void>.delayed(Duration.zero);
      expect(old.disposed, isTrue);
      expect(s.completedGames, 0);
      expect(s.completedRounds, 0);
      expect(s.lastFullscreenAt, isNull);
    },
  );
  test('Inspector cannot bypass UMP or non-QA service', () async {
    final b = _Backend();
    final normal = AdsService(b, iosQaInterstitialUnit);
    addTearDown(normal.dispose);
    await normal.start();
    await Future<void>.delayed(Duration.zero);
    await normal.inspectQaAds();
    expect(b.inspected, 0);
    final qa = AdsService(b, iosQaInterstitialUnit, qaEnabled: true);
    addTearDown(qa.dispose);
    await qa.start();
    await Future<void>.delayed(Duration.zero);
    b.allowed = false;
    await qa.inspectQaAds();
    expect(b.inspected, 0);
    expect(qa.status.value.ready, isFalse);
  });
}
