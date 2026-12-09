import 'dart:io';
import 'dart:ui' as ui;

import 'package:flutter/material.dart';
import 'package:flutter/rendering.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:oynika/app/theme/app_theme.dart';
import 'package:oynika/features/home/presentation/home_screen.dart';
import 'package:oynika/features/games/tabu/domain/tabu_models.dart';
import 'package:oynika/features/games/tabu/presentation/tabu_screen.dart';
import 'package:oynika/features/games/charades/presentation/charades_screen.dart';
import 'package:oynika/features/games/who_am_i/presentation/who_screen.dart';
import 'package:oynika/features/games/who_am_i/presentation/who_page.dart';
import 'package:oynika/features/games/who_am_i/presentation/who_landscape_board.dart';
import 'package:oynika/features/games/who_am_i/domain/who_models.dart';

import 'support/responsive_fixtures.dart';
import 'support/responsive_harness.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  setUpAll(loadResponsiveFont);
  for (final view in [
    (label: 'small', size: const Size(320, 568), scale: 1.0),
    (label: 'standard', size: const Size(390, 844), scale: 1.0),
    (label: 'large', size: const Size(430, 932), scale: 1.0),
    (label: 'tablet-portrait', size: const Size(800, 1280), scale: 1.0),
    (label: 'tablet-landscape', size: const Size(1280, 800), scale: 1.0),
    (label: 'large-type', size: const Size(320, 568), scale: 2.0),
  ]) {
    for (final dark in [false, true]) {
      for (final name in [
        'home-font2',
        'tabu-playing',
        'charades-playing-font2',
        'who-rules-font2',
        'who-playing',
      ]) {
        testWidgets('Phase C render $name / ${view.label} / dark=$dark', (
          t,
        ) async {
          const boundary = ValueKey('phase-a-evidence');
          final scenario = ResponsiveCase(
            name == 'who-playing' && view.size.width < view.size.height
                ? Size(view.size.height, view.size.width)
                : view.size,
            view.scale,
            dark,
            TargetPlatform.android,
          );
          final fixtures = ResponsiveFixtures();
          final container = fixtures.container(
            dark: dark,
            tabu: name == 'tabu-playing'
                ? fixtures.tabu(GamePhase.playing)
                : null,
            charades: name.startsWith('charades')
                ? fixtures.charades(GamePhase.playing)
                : null,
          );
          configureResponsiveView(t, scenario);
          addTearDown(() => resetResponsiveView(t));
          final screen = switch (name) {
            'home-font2' => const Scaffold(body: HomeScreen()),
            'tabu-playing' => const TabuScreen(),
            'charades-playing-font2' => const CharadesScreen(),
            'who-playing' => WhoPage(
              showAppBar: false,
              landscapeGame: true,
              onBack: () {},
              body: WhoLandscapeBoard(
                session: fixtures.who(WhoPhase.playing),
                onCorrect: () {},
                onPass: () {},
                onPause: () {},
                onExit: () {},
              ),
            ),
            _ => const WhoScreen(),
          };
          await t.pumpWidget(
            RepaintBoundary(
              key: boundary,
              child: UncontrolledProviderScope(
                container: container,
                child: MaterialApp(
                  debugShowCheckedModeBanner: false,
                  theme: dark ? AppTheme.dark : AppTheme.light,
                  home: screen,
                ),
              ),
            ),
          );
          await t.pumpAndSettle();
          if (name.contains('rules')) {
            await t.tap(find.byTooltip('Oyun kuralları'));
            await t.pumpAndSettle();
          }
          expect(inspectLayout(t), isEmpty);
          final render = t.renderObject<RenderRepaintBoundary>(
            find.byKey(boundary),
          );
          final bytes = await t.runAsync(() async {
            final image = await render.toImage(pixelRatio: 2);
            final data = await image.toByteData(format: ui.ImageByteFormat.png);
            image.dispose();
            return data!.buffer.asUint8List();
          });
          final file = File(
            'build/responsive_phase_c_full/widget_evidence/${view.label}-${dark ? 'dark' : 'light'}-$name.png',
          );
          file.parent.createSync(recursive: true);
          file.writeAsBytesSync(bytes!);
          // These are real Flutter test renders, not emulator screenshots and not
          // visual approval. Strict geometry assertions live in the matrix suite.
          await t.pumpWidget(const SizedBox.shrink());
          container.dispose();
          await t.pumpAndSettle();
          expect(t.takeException(), isNull);
        });
      }
    }
  }
}
