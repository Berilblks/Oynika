import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'support/responsive_harness.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  setUpAll(loadResponsiveFont);
  test('Matrix covers requested sizes, scales, themes and platforms', () {
    final cases = responsiveCases().toList();
    expect(cases, hasLength(144));
    expect(cases.map((c) => c.size).toSet(), responsiveSizes.toSet());
    expect(responsiveCases(phoneLandscape: true).length, 208);
  });

  Future<void> open(WidgetTester t, Widget body, {double scale = 1}) async {
    configureResponsiveView(
      t,
      ResponsiveCase(
        const Size(320, 568),
        scale,
        false,
        TargetPlatform.android,
      ),
    );
    addTearDown(() => resetResponsiveView(t));
    await t.pumpWidget(
      MaterialApp(
        theme: ThemeData(fontFamily: 'Nunito'),
        home: Scaffold(body: SafeArea(child: body)),
      ),
    );
    await t.pump();
  }

  testWidgets('Detect overlapping visible text', (t) async {
    await open(
      t,
      const Stack(
        children: [
          Positioned(top: 0, left: 0, child: Text('Birinci metin')),
          Positioned(top: 2, left: 0, child: Text('İkinci metin')),
        ],
      ),
    );
    expect(inspectLayout(t).map((e) => e.kind), contains('text_overlap'));
  });
  testWidgets('Detect truncated real text paragraph', (t) async {
    await open(
      t,
      const SizedBox(
        width: 50,
        child: Text(
          'Çağrı Şahin ve arkadaşlarının çok uzun takım adı',
          maxLines: 1,
          overflow: TextOverflow.ellipsis,
        ),
      ),
    );
    expect(inspectLayout(t).map((e) => e.kind), contains('text_truncated'));
  });
  testWidgets('Offscreen required card is not accepted', (t) async {
    await open(
      t,
      SingleChildScrollView(
        child: Column(
          children: [
            const SizedBox(height: 650),
            const SizedBox(key: ValueKey('card'), width: 250, height: 200),
          ],
        ),
      ),
    );
    expect(
      inspectLayout(
        t,
        requiredCards: [find.byKey(const ValueKey('card'))],
      ).map((e) => e.kind),
      contains('required_target_outside_viewport'),
    );
  });
  testWidgets('Paint clipping prevents ghost overlap reports', (t) async {
    await open(
      t,
      const Stack(
        children: [
          Positioned(
            left: 0,
            top: 0,
            child: ClipRect(
              child: SizedBox(
                width: 280,
                height: 8,
                child: OverflowBox(
                  alignment: Alignment.topLeft,
                  maxHeight: 80,
                  child: Text(
                    'Gerçekte kırpılan satır',
                    style: TextStyle(fontSize: 30),
                  ),
                ),
              ),
            ),
          ),
          Positioned(left: 0, top: 15, child: Text('Ayrı ve görünür satır')),
        ],
      ),
    );
    expect(inspectLayout(t).where((e) => e.kind == 'text_overlap'), isEmpty);
  });
  testWidgets('Downscaling accessibility text is measured', (t) async {
    await open(
      t,
      const SizedBox(
        width: 70,
        child: FittedBox(
          child: Text('Okunabilirlik', style: TextStyle(fontSize: 24)),
        ),
      ),
      scale: 2,
    );
    expect(
      inspectLayout(t).map((e) => e.kind),
      contains('accessibility_text_shrunk'),
    );
  });
  testWidgets('Ordinary wrapped layout has no false overlap', (t) async {
    await open(
      t,
      const Column(
        children: [
          Text('Çağrı Şahin'),
          SizedBox(height: 12),
          Text('İkinci bağımsız metin'),
        ],
      ),
    );
    expect(inspectLayout(t), isEmpty);
  });
}
