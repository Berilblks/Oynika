import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:oynika/features/games/undercover/application/undercover_controller.dart';
import 'package:oynika/features/games/undercover/presentation/undercover_distribution_screen.dart';
import 'package:oynika/features/games/undercover/presentation/undercover_round_screen.dart';
import 'support/responsive_harness.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  setUpAll(loadResponsiveFont);
  testWidgets(
    'Resize hides active secret without changing player or advancing',
    (t) async {
      var next = 0;
      const scenario = ResponsiveCase(
        Size(800, 1280),
        1,
        false,
        TargetPlatform.android,
      );
      configureResponsiveView(t, scenario);
      addTearDown(() => resetResponsiveView(t));
      await t.pumpWidget(
        MaterialApp(
          home: UndercoverDistributionScreen(
            playerName: 'Çağrı Şahin',
            hasSeenWord: true,
            onReveal: () => (role: UndercoverRole.normal, word: 'Dondurma'),
            onNext: () => next++,
            onExit: () {},
          ),
        ),
      );
      await t.pumpAndSettle();
      await t.tap(find.text('Bilgimi Gör'));
      await t.pumpAndSettle();
      final gesture = await t.startGesture(
        t.getCenter(find.byKey(const ValueKey('undercover-hold'))),
      );
      await t.pump(const Duration(milliseconds: 650));
      expect(find.text('Dondurma'), findsOneWidget);
      configureResponsiveView(t, scenario.rotated);
      await t.pumpAndSettle();
      expect(find.text('Dondurma'), findsNothing);
      expect(find.text('Çağrı Şahin'), findsOneWidget);
      expect(next, 0);
      await gesture.up();
    },
  );
  testWidgets('Resize closes private ballot without submitting a vote', (
    t,
  ) async {
    var votes = 0, releases = 0;
    const scenario = ResponsiveCase(
      Size(800, 1280),
      1,
      false,
      TargetPlatform.android,
    );
    configureResponsiveView(t, scenario);
    addTearDown(() => resetResponsiveView(t));
    await t.pumpWidget(
      MaterialApp(
        home: UndercoverRoundScreen(
          round: const UndercoverRound(
            number: 1,
            order: [0, 1, 2],
            phase: UndercoverPhase.voting,
          ),
          names: const {0: 'Çağrı', 1: 'Şule', 2: 'Gökçe'},
          activeCount: 3,
          eliminatedRole: null,
          onBeginVoting: () {},
          onVote: (_) => votes++,
          onTie: () {},
          onElimination: () {},
          onResults: () {},
          onExit: () {},
          enablePrivacy: () async {},
          releasePrivacy: () async {
            releases++;
          },
        ),
      ),
    );
    await t.pumpAndSettle();
    await t.tap(find.text('Oy Vermeye Başla'));
    await t.pumpAndSettle();
    await t.tap(find.text('Şule'));
    await t.pumpAndSettle();
    expect(find.text('Oyumu Onayla'), findsOneWidget);
    configureResponsiveView(t, scenario.rotated);
    await t.pumpAndSettle();
    expect(find.text('Oyumu Onayla'), findsNothing);
    expect(find.text('Oy Vermeye Başla'), findsOneWidget);
    expect(votes, 0);
    expect(releases, 1);
  });
}
