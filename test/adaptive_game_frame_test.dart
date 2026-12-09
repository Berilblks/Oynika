import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:oynika/app/theme/app_theme.dart';
import 'package:oynika/features/games/tabu/domain/tabu_models.dart';
import 'package:oynika/features/games/tabu/presentation/tabu_screen.dart';
import 'package:oynika/features/games/tabu/presentation/tabu_widgets.dart';
import 'package:oynika/features/games/charades/presentation/charades_screen.dart';
import 'package:oynika/features/games/charades/presentation/charades_card_widget.dart';
import 'support/responsive_fixtures.dart';
import 'support/responsive_harness.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  setUpAll(loadResponsiveFont);
  for (final tabu in [true, false]) {
    for (final size in [const Size(320, 568), const Size(568, 320)]) {
      testWidgets(
        'Card content scrolls independently of live controls: $tabu/$size',
        (t) async {
          final f = ResponsiveFixtures();
          final dark = size.width > size.height;
          final c = f.container(
            dark: dark,
            tabu: tabu ? f.tabu(GamePhase.playing) : null,
            charades: tabu ? null : f.charades(GamePhase.playing),
          );
          configureResponsiveView(
            t,
            ResponsiveCase(size, 2, dark, TargetPlatform.android),
          );
          addTearDown(() => resetResponsiveView(t));
          await t.pumpWidget(
            UncontrolledProviderScope(
              container: c,
              child: MaterialApp(
                theme: dark ? AppTheme.dark : AppTheme.light,
                home: tabu ? const TabuScreen() : const CharadesScreen(),
              ),
            ),
          );
          await t.pumpAndSettle();
          final card = tabu
              ? find.byType(TabuCardWidget)
              : find.byType(CharadesCardWidget);
          final scroll = find.descendant(
            of: card,
            matching: find.byType(Scrollable),
          );
          expect(scroll, findsOneWidget);
          final before = t.getRect(
            find.widgetWithText(ElevatedButton, 'Doğru'),
          );
          await t.drag(scroll, const Offset(0, -2000));
          await t.pumpAndSettle();
          expect(
            t.getRect(find.widgetWithText(ElevatedButton, 'Doğru')),
            before,
          );
          expect(find.text('01:30').hitTestable(), findsOneWidget);
          if (tabu) {
            expect(
              find.text(f.longestTabu.forbidden.last).hitTestable(),
              findsOneWidget,
            );
          }
          final actions = [
            find.widgetWithText(ElevatedButton, 'Doğru'),
            find.widgetWithText(ElevatedButton, tabu ? 'Pas (1)' : 'Pas'),
          ];
          expect(
            inspectLayout(t, requiredVisible: actions, requiredCards: [card]),
            isEmpty,
          );
          expect(t.takeException(), isNull);
          await t.pumpWidget(const SizedBox.shrink());
          c.dispose();
          await t.pumpAndSettle();
        },
      );
    }
  }
}
