import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:oynika/app/theme/app_theme.dart';
import 'package:oynika/features/games/tabu/application/game_controller.dart';
import 'package:oynika/features/games/tabu/domain/tabu_models.dart';
import 'package:oynika/features/games/tabu/presentation/tabu_screen.dart';
import 'package:oynika/features/games/charades/application/charades_controller.dart';
import 'package:oynika/features/games/charades/domain/charades_models.dart'
    show CharadesState, CharadesOutcome;
import 'package:oynika/features/games/charades/presentation/charades_screen.dart';
import 'package:oynika/features/games/undercover/application/undercover_controller.dart';
import 'package:oynika/features/games/undercover/presentation/undercover_setup_screen.dart';
import 'package:oynika/features/games/who_am_i/application/who_controller.dart';
import 'package:oynika/features/games/who_am_i/domain/who_card_deck.dart';
import 'package:oynika/features/games/who_am_i/domain/who_models.dart';
import 'package:oynika/features/games/who_am_i/presentation/who_screen.dart';
import 'support/responsive_fixtures.dart';
import 'support/responsive_harness.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  setUpAll(loadResponsiveFont);
  for (final game in ['tabu', 'charades', 'undercover', 'who']) {
    testWidgets('resize retains live $game session, score, deck and clock', (
      t,
    ) async {
      final fixture = ResponsiveFixtures();
      final c = fixture.container(dark: false);
      addTearDown(c.dispose);
      addTearDown(() {
        resetResponsiveView(t);
        debugDefaultTargetPlatformOverride = null;
      });
      debugDefaultTargetPlatformOverride = TargetPlatform.android;
      const first = ResponsiveCase(
        Size(800, 1280),
        1,
        false,
        TargetPlatform.android,
      );
      configureResponsiveView(t, first);
      await t.pumpWidget(
        UncontrolledProviderScope(
          container: c,
          child: MaterialApp(
            theme: AppTheme.light,
            home: switch (game) {
              'tabu' => const TabuScreen(),
              'charades' => const CharadesScreen(),
              'undercover' => const UndercoverSetupScreen(),
              _ => const WhoScreen(),
            },
          ),
        ),
      );
      await t.pumpAndSettle();
      final settings = GameSession(names: longNames, seconds: 90);
      Object snapshot;
      if (game == 'tabu') {
        final ctrl = c.read(tabuGameProvider.notifier);
        ctrl.configure(settings, fixture.tabuCards);
        ctrl.startRound();
        ctrl.answer(c.read(tabuGameProvider).card!.id, CardOutcome.correct);
        snapshot = c.read(tabuGameProvider);
      } else if (game == 'charades') {
        final ctrl = c.read(charadesGameProvider.notifier);
        ctrl.configure(settings, fixture.charadesCards);
        ctrl.startRound();
        ctrl.answer(
          c.read(charadesGameProvider).card!.id,
          CharadesOutcome.correct,
        );
        snapshot = c.read(charadesGameProvider);
      } else if (game == 'undercover') {
        c.read(undercoverSessionProvider.notifier).start(twentyNames);
        snapshot = c.read(undercoverSessionProvider)!;
      } else {
        final ctrl = c.read(whoSessionProvider.notifier);
        ctrl.start(names: twentyNames, duration: WhoRoundDuration.standard);
        await t.pumpAndSettle();
        ctrl.beginCountdown(WhoCardDeck(cards: fixture.whoCards));
        await t.pumpAndSettle();
        fixture.now += const Duration(seconds: 3);
        ctrl.tick();
        configureResponsiveView(t, first.rotated);
        await t.pumpAndSettle();
        await t.tap(find.text('Dokunmatik Devam Et'));
        await t.pump();
        expect(c.read(whoSessionProvider)!.phase, WhoPhase.playing);
        ctrl.answer(c.read(whoSessionProvider)!.card!.id, WhoOutcome.correct);
        fixture.now += const Duration(milliseconds: 301);
        ctrl.tick();
        snapshot = c.read(whoSessionProvider)!;
      }
      await t.pump(const Duration(milliseconds: 350));
      if (game == 'who') snapshot = c.read(whoSessionProvider)!;
      for (final size in [
        const Size(1280, 800),
        const Size(800, 1280),
        const Size(1366, 1024),
        const Size(1024, 1366),
      ]) {
        configureResponsiveView(
          t,
          ResponsiveCase(size, 1, false, TargetPlatform.android),
        );
        await t.pump(const Duration(milliseconds: 150));
        if (game == 'tabu') {
          final before = snapshot as GameState,
              after = c.read(tabuGameProvider);
          expect(
            after.teams.map((e) => e.score),
            before.teams.map((e) => e.score),
          );
          expect(after.card!.id, before.card!.id);
          expect(after.remaining, before.remaining);
          expect(after.round, before.round);
          expect(identical(after.session, before.session), isTrue);
        } else if (game == 'charades') {
          final before = snapshot as CharadesState,
              after = c.read(charadesGameProvider);
          expect(
            after.teams.map((e) => e.score),
            before.teams.map((e) => e.score),
          );
          expect(after.card!.id, before.card!.id);
          expect(after.remaining, before.remaining);
          expect(after.round, before.round);
          expect(identical(after.session, before.session), isTrue);
        } else if (game == 'undercover') {
          expect(
            identical(c.read(undercoverSessionProvider), snapshot),
            isTrue,
          );
        } else {
          final before = snapshot as WhoGameSession,
              after = c.read(whoSessionProvider)!;
          expect(after.totals, before.totals);
          expect(after.remaining, before.remaining);
          expect(after.round, before.round);
          expect(identical(after.settings, before.settings), isTrue);
          // Portrait intentionally pauses and hides the card today. This is
          // measured behavior, not a request to remove that safety policy.
          expect(
            after.phase,
            size.width < size.height
                ? WhoPhase.paused
                : anyOf(WhoPhase.playing, WhoPhase.paused),
          );
        }
        expect(t.takeException(), isNull);
      }
      if (game == 'tabu') {
        fixture.now += const Duration(seconds: 1);
        c.read(tabuGameProvider.notifier).tick();
        expect(
          c.read(tabuGameProvider).remaining,
          (snapshot as GameState).remaining - const Duration(seconds: 1),
        );
      } else if (game == 'who') {
        configureResponsiveView(t, first.rotated);
        await t.pumpAndSettle();
        await t.tap(find.text('Devam Et'));
        await t.pumpAndSettle();
        await t.tap(find.text('Dokunmatik Devam Et'));
        await t.pumpAndSettle();
        final original = snapshot as WhoGameSession;
        final resumed = c.read(whoSessionProvider)!;
        expect(resumed.phase, WhoPhase.playing);
        expect(resumed.card!.id, original.card!.id);
        expect(resumed.totals, original.totals);
        expect(resumed.remaining, original.remaining);
      }
      await t.pumpWidget(const SizedBox.shrink());
      c.dispose();
      await t.pumpAndSettle();
      debugDefaultTargetPlatformOverride = null;
    });
  }
}
