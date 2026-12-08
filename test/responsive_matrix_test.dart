import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:oynika/app/app.dart';
import 'package:oynika/app/router/app_router.dart';
import 'package:oynika/app/theme/app_theme.dart';
import 'package:oynika/features/games/tabu/domain/tabu_models.dart';
import 'package:oynika/features/games/tabu/presentation/tabu_screen.dart';
import 'package:oynika/features/games/tabu/presentation/tabu_widgets.dart';
import 'package:oynika/features/games/charades/presentation/charades_screen.dart';
import 'package:oynika/features/games/charades/presentation/charades_card_widget.dart';
import 'package:oynika/features/games/undercover/application/undercover_controller.dart';
import 'package:oynika/features/games/undercover/presentation/undercover_setup_screen.dart';
import 'package:oynika/features/games/undercover/presentation/undercover_distribution_screen.dart';
import 'package:oynika/features/games/undercover/presentation/undercover_round_screen.dart';
import 'package:oynika/features/games/undercover/presentation/undercover_results_screen.dart';
import 'package:oynika/features/games/who_am_i/domain/who_models.dart';
import 'package:oynika/features/games/who_am_i/presentation/who_screen.dart';
import 'package:oynika/features/games/who_am_i/presentation/who_page.dart';
import 'package:oynika/features/games/who_am_i/presentation/who_landscape_board.dart';

import 'support/responsive_fixtures.dart';
import 'support/responsive_harness.dart';

class _Screen {
  const _Screen(
    this.name, {
    this.route,
    this.tabu,
    this.charades,
    this.who,
    this.casAfter,
    this.setup = false,
    this.rules = false,
    this.secret = false,
    this.hold = false,
    this.voting = false,
    this.result = false,
    this.longForbidden = false,
    this.keyboard = false,
    this.cardOnly = false,
  });
  final String name;
  final String? route;
  final GamePhase? tabu, charades;
  final WhoPhase? who;
  final UndercoverPhase? casAfter;
  final bool setup,
      rules,
      secret,
      hold,
      voting,
      result,
      longForbidden,
      keyboard,
      cardOnly;
}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  setUpAll(loadResponsiveFont);
  final f = ResponsiveFixtures();
  const screens = <_Screen>[
    _Screen('home', route: '/'),
    _Screen('games', route: '/games'),
    _Screen('settings', route: '/settings'),
    _Screen('tabu-setup', tabu: GamePhase.setup),
    _Screen('tabu-rules', tabu: GamePhase.setup, rules: true),
    _Screen('tabu-keyboard', tabu: GamePhase.setup, keyboard: true),
    _Screen('tabu-ready', tabu: GamePhase.preRound),
    _Screen('tabu-playing-long-target', tabu: GamePhase.playing),
    _Screen(
      'tabu-playing-long-forbidden',
      tabu: GamePhase.playing,
      longForbidden: true,
    ),
    _Screen('tabu-round-result', tabu: GamePhase.roundResult),
    _Screen('tabu-winner', tabu: GamePhase.result),
    _Screen('charades-setup', charades: GamePhase.setup),
    _Screen('charades-rules', charades: GamePhase.setup, rules: true),
    _Screen('charades-keyboard', charades: GamePhase.setup, keyboard: true),
    _Screen('charades-ready', charades: GamePhase.preRound),
    _Screen('charades-playing', charades: GamePhase.playing),
    _Screen('charades-round-result', charades: GamePhase.roundResult),
    _Screen('charades-winner', charades: GamePhase.result),
    _Screen('undercover-setup-20', setup: true),
    _Screen('undercover-rules', setup: true, rules: true),
    _Screen('undercover-keyboard-20', setup: true, keyboard: true),
    _Screen('undercover-handoff'),
    _Screen('undercover-secret-hidden', secret: true),
    _Screen('undercover-secret-hold', secret: true, hold: true),
    _Screen('undercover-clue', casAfter: UndercoverPhase.clue),
    _Screen(
      'undercover-voting',
      casAfter: UndercoverPhase.voting,
      voting: true,
    ),
    _Screen('undercover-tie', casAfter: UndercoverPhase.tie),
    _Screen('undercover-elimination', casAfter: UndercoverPhase.elimination),
    _Screen(
      'undercover-winner',
      casAfter: UndercoverPhase.elimination,
      result: true,
    ),
    _Screen('undercover-results-20', result: true),
    _Screen('who-setup-20', setup: true),
    _Screen('who-rules', setup: true, rules: true),
    _Screen('who-keyboard-20', setup: true, keyboard: true),
    _Screen('who-ready', who: WhoPhase.ready),
    _Screen('who-countdown', who: WhoPhase.countdown),
    _Screen('who-orienting', who: WhoPhase.orienting),
    _Screen('who-playing', who: WhoPhase.playing, cardOnly: true),
    _Screen('who-paused', who: WhoPhase.paused),
    _Screen('who-round-result-20', who: WhoPhase.roundResult),
    _Screen('who-winner-20', who: WhoPhase.winner),
  ];

  for (final screen in screens) {
    testWidgets('responsive matrix ${screen.name}', (t) async {
      final report = ResponsiveReport(screen.name);
      addTearDown(() {
        resetResponsiveView(t);
        debugDefaultTargetPlatformOverride = null;
      });
      for (final c in responsiveCases(
        phoneLandscape:
            screen.who == WhoPhase.playing ||
            screen.tabu == GamePhase.playing ||
            screen.charades == GamePhase.playing,
      )) {
        // Active Who UI is landscape by product design. Its portrait gates have
        // separate scenarios; never pretend the active card can appear portrait.
        if (screen.who == WhoPhase.playing && c.size.width <= c.size.height) {
          continue;
        }
        final issues = <LayoutIssue>[];
        final previousError = FlutterError.onError;
        FlutterError.onError = (details) => issues.add(
          LayoutIssue(
            'framework_error',
            '${details.exceptionAsString()}\n${details.stack}',
          ),
        );
        final container = f.container(
          dark: c.dark,
          tabu: screen.tabu == null
              ? null
              : f.tabu(screen.tabu!, forbidden: screen.longForbidden),
          charades: screen.charades == null
              ? null
              : f.charades(screen.charades!),
          who: screen.who == null || screen.cardOnly
              ? null
              : f.who(screen.who!),
        );
        TestGesture? gesture;
        try {
          configureResponsiveView(t, c);
          debugDefaultTargetPlatformOverride = c.platform;
          Widget body;
          if (screen.route != null) {
            body = const OynikaApp();
          } else if (screen.tabu != null) {
            body = const TabuScreen();
          } else if (screen.charades != null) {
            body = const CharadesScreen();
          } else if (screen.name.startsWith('who-')) {
            body = screen.cardOnly
                ? WhoPage(
                    showAppBar: false,
                    landscapeGame: true,
                    onBack: () {},
                    body: WhoLandscapeBoard(
                      session: f.who(WhoPhase.playing),
                      onCorrect: () {},
                      onPass: () {},
                      onPause: () {},
                      onExit: () {},
                      onResetMotion: () {},
                    ),
                  )
                : const WhoScreen();
          } else if (screen.setup) {
            body = const UndercoverSetupScreen();
          } else if (screen.casAfter != null) {
            final round = UndercoverRound(
              number: 3,
              order: List.generate(20, (i) => i),
              phase: screen.casAfter!,
              leaders: const [0, 1],
              eliminatedId: 0,
              winner: screen.result ? UndercoverRole.normal : null,
            );
            body = UndercoverRoundScreen(
              round: round,
              names: {for (var i = 0; i < 20; i++) i: twentyNames[i]},
              activeCount: 20,
              eliminatedRole: UndercoverRole.spy,
              onBeginVoting: () {},
              onVote: (_) {},
              onTie: () {},
              onElimination: () {},
              onResults: () {},
              onExit: () {},
              enablePrivacy: () async {},
              releasePrivacy: () async {},
            );
          } else if (screen.result) {
            body = UndercoverResultsScreen(
              session: f.undercover(),
              busy: false,
              onBack: () {},
              onReplay: () {},
              onHome: () {},
            );
          } else {
            body = UndercoverDistributionScreen(
              playerName: twentyNames.last,
              playerCount: 20,
              playerIndex: 19,
              hasSeenWord: true,
              onReveal: () => (
                role: UndercoverRole.normal,
                word: f.undercover().secretWord,
              ),
              onNext: () {},
              onExit: () {},
            );
          }
          await t.pumpWidget(
            UncontrolledProviderScope(
              container: container,
              child: screen.route != null
                  ? body
                  : MaterialApp(
                      theme: (c.dark ? AppTheme.dark : AppTheme.light).copyWith(
                        platform: c.platform,
                      ),
                      home: body,
                    ),
            ),
          );
          if (screen.route != null) {
            container.read(appRouterProvider).go(screen.route!);
            await t.pump(const Duration(seconds: 3));
          }
          await t.pumpAndSettle();
          if (screen.setup && !screen.rules) {
            final who = screen.name.startsWith('who-');
            final plus = find.byTooltip('Oyuncu artır');
            for (var n = who ? 4 : 6; n < 20; n++) {
              await t.ensureVisible(plus);
              await t.tap(plus);
              await t.pump();
            }
          }
          if (screen.rules) {
            await t.tap(find.byTooltip('Oyun kuralları'));
            await t.pumpAndSettle();
          }
          if (screen.secret) {
            final reveal = find.text('Bilgimi Gör');
            await t.ensureVisible(reveal);
            await t.pumpAndSettle();
            await t.tap(reveal);
            await t.pumpAndSettle();
            if (screen.hold) {
              final card = find.byKey(const ValueKey('undercover-hold'));
              await t.ensureVisible(card);
              gesture = await t.startGesture(t.getCenter(card));
              await t.pump(const Duration(milliseconds: 650));
            }
          }
          if (screen.voting) {
            await t.tap(find.text('Oy Vermeye Başla'));
            await t.pumpAndSettle();
          }
          if (screen.keyboard) {
            final fields = find.byType(TextFormField);
            final last = fields.last;
            await t.ensureVisible(last);
            await t.enterText(last, 'Şule Çağrı Yıldız');
            configureResponsiveView(t, c, keyboard: c.size.height * .38);
            await t.pumpAndSettle();
            await t.ensureVisible(last);
            await t.pumpAndSettle();
            issues.addAll(inspectLayout(t, requiredVisible: [last]));
          } else {
            final actions = <Finder>[];
            final cards = <Finder>[];
            if (screen.tabu == GamePhase.playing) {
              for (final label in ['Tabu', 'Pas (1)', 'Doğru']) {
                actions.add(find.widgetWithText(ElevatedButton, label));
              }
              cards.add(find.byType(TabuCardWidget));
            } else if (screen.charades == GamePhase.playing) {
              for (final label in ['Pas', 'Doğru']) {
                actions.add(find.widgetWithText(ElevatedButton, label));
              }
              cards.add(find.byType(CharadesCardWidget));
            } else if (screen.cardOnly) {
              actions.addAll([
                find.widgetWithText(FilledButton, 'Doğru +1'),
                find.widgetWithText(FilledButton, 'Pas'),
              ]);
              cards.add(find.byKey(const ValueKey('who-word-surface')));
            } else if (screen.tabu == GamePhase.setup && !screen.rules) {
              actions.add(find.byKey(const ValueKey('tabu-start')));
            } else if (screen.charades == GamePhase.setup && !screen.rules) {
              actions.add(find.byKey(const ValueKey('charades-start')));
            } else if (screen.setup && !screen.rules) {
              actions.add(find.text('Oyunu Başlat'));
            }
            issues.addAll(
              inspectLayout(t, requiredVisible: actions, requiredCards: cards),
            );
            if (screen.rules) {
              final sheet = find.byType(BottomSheet);
              final end = find
                  .descendant(of: sheet, matching: find.byType(FilledButton))
                  .last;
              await t.ensureVisible(end);
              await t.pumpAndSettle();
              issues.addAll(inspectLayout(t, requiredVisible: [end]));
            }
            // Scrollable forms/results must remain operable at their far end.
            if ((screen.setup ||
                    screen.result ||
                    screen.who == WhoPhase.roundResult) &&
                !screen.rules) {
              final end = screen.setup
                  ? find.byType(TextFormField).last
                  : find.byType(Text).last;
              if (end.evaluate().isNotEmpty) {
                await t.ensureVisible(end);
                await t.pumpAndSettle();
                issues.addAll(inspectLayout(t));
              }
            }
          }
        } catch (error, stack) {
          issues.add(LayoutIssue('scenario_exception', '$error\n$stack'));
        } finally {
          await gesture?.up();
          await t.pumpWidget(const SizedBox.shrink());
          await t.pumpAndSettle();
          container.dispose();
          FlutterError.onError = previousError;
          resetResponsiveView(t);
          debugDefaultTargetPlatformOverride = null;
        }
        report.add(screen.name, c, issues);
      }
      report.expectClean();
    });
  }
}
