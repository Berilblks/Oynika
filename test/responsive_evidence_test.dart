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

import 'support/responsive_fixtures.dart';
import 'support/responsive_harness.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  setUpAll(loadResponsiveFont);
  for (final name in [
    'home-font2',
    'tabu-playing',
    'charades-playing-font2',
    'who-rules-font2',
  ]) {
    testWidgets('Save test-renderer evidence $name', (t) async {
      const boundary = ValueKey('phase-a-evidence');
      final scenario = ResponsiveCase(
        const Size(320, 568),
        name.contains('font2') ? 2 : 1,
        false,
        TargetPlatform.android,
      );
      final fixtures = ResponsiveFixtures();
      final container = fixtures.container(
        dark: false,
        tabu: name == 'tabu-playing' ? fixtures.tabu(GamePhase.playing) : null,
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
        _ => const WhoScreen(),
      };
      await t.pumpWidget(
        RepaintBoundary(
          key: boundary,
          child: UncontrolledProviderScope(
            container: container,
            child: MaterialApp(
              debugShowCheckedModeBanner: false,
              theme: AppTheme.light,
              home: screen,
            ),
          ),
        ),
      );
      await t.pumpAndSettle();
      if (name.startsWith('who-')) {
        await t.tap(find.byTooltip('Oyun kuralları'));
        await t.pumpAndSettle();
      }
      final render = t.renderObject<RenderRepaintBoundary>(
        find.byKey(boundary),
      );
      final bytes = await t.runAsync(() async {
        final image = await render.toImage(pixelRatio: 2);
        final data = await image.toByteData(format: ui.ImageByteFormat.png);
        image.dispose();
        return data!.buffer.asUint8List();
      });
      final file = File('build/responsive_phase_a/widget_evidence/$name.png');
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
