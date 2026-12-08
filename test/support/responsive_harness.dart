import 'dart:convert';
import 'dart:io';
import 'dart:math' as math;

import 'package:flutter/material.dart';
import 'package:flutter/rendering.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';

const responsiveSizes = <Size>[
  Size(320, 568),
  Size(360, 800),
  Size(390, 844),
  Size(430, 932),
  Size(600, 960),
  Size(800, 1280),
  Size(1280, 800),
  Size(1024, 1366),
  Size(1366, 1024),
];
const responsiveScales = <double>[1, 1.3, 1.5, 2];

class ResponsiveCase {
  const ResponsiveCase(this.size, this.scale, this.dark, this.platform);
  final Size size;
  final double scale;
  final bool dark;
  final TargetPlatform platform;
  String get id =>
      '${size.width.toInt()}x${size.height.toInt()}'
      '/$scale/${dark ? 'dark' : 'light'}/${platform.name}';
  EdgeInsets get safeInsets {
    if (size.width > size.height && size.height < 600) {
      return const EdgeInsets.fromLTRB(32, 0, 0, 16);
    }
    return EdgeInsets.only(top: size.width < 600 ? 32 : 24, bottom: 20);
  }

  ResponsiveCase get rotated =>
      ResponsiveCase(Size(size.height, size.width), scale, dark, platform);
}

Iterable<ResponsiveCase> responsiveCases({bool phoneLandscape = false}) sync* {
  final sizes = <Size>{...responsiveSizes};
  if (phoneLandscape) {
    sizes.addAll(
      responsiveSizes
          .where((s) => s.width < 600)
          .map((s) => Size(s.height, s.width)),
    );
  }
  for (final size in sizes) {
    for (final scale in responsiveScales) {
      for (final dark in [false, true]) {
        for (final platform in [TargetPlatform.android, TargetPlatform.iOS]) {
          yield ResponsiveCase(size, scale, dark, platform);
        }
      }
    }
  }
}

Future<void>? _font;
Future<void> loadResponsiveFont() => _font ??= () async {
  await (FontLoader(
    'Nunito',
  )..addFont(rootBundle.load('assets/fonts/Nunito-Variable.ttf'))).load();
  await (FontLoader(
    'MaterialIcons',
  )..addFont(rootBundle.load('fonts/MaterialIcons-Regular.otf'))).load();
}();

void configureResponsiveView(
  WidgetTester tester,
  ResponsiveCase scenario, {
  double keyboard = 0,
}) {
  tester.view.devicePixelRatio = 1;
  tester.view.physicalSize = scenario.size;
  final safe = scenario.safeInsets;
  tester.view.padding = FakeViewPadding(
    left: safe.left,
    top: safe.top,
    right: safe.right,
    bottom: keyboard > 0 ? 0 : safe.bottom,
  );
  tester.view.viewPadding = FakeViewPadding(
    left: safe.left,
    top: safe.top,
    right: safe.right,
    bottom: safe.bottom,
  );
  tester.view.viewInsets = FakeViewPadding(bottom: keyboard);
  tester.platformDispatcher.textScaleFactorTestValue = scenario.scale;
}

void resetResponsiveView(WidgetTester tester) {
  tester.view.resetPhysicalSize();
  tester.view.resetDevicePixelRatio();
  tester.view.resetPadding();
  tester.view.resetViewPadding();
  tester.view.resetViewInsets();
  tester.platformDispatcher.clearTextScaleFactorTestValue();
}

class LayoutIssue {
  const LayoutIssue(this.kind, this.detail);
  final String kind, detail;
  Map<String, String> toJson() => {'kind': kind, 'detail': detail};
}

class ResponsiveReport {
  ResponsiveReport(this.name);
  final String name;
  final rows = <Map<String, Object?>>[];
  String get outputPath =>
      Platform.environment['OYNIKA_RESPONSIVE_OUTPUT'] ??
      'build/responsive_phase_a';
  void add(String screen, ResponsiveCase scenario, List<LayoutIssue> issues) {
    rows.add({
      'screen': screen,
      'case': scenario.id,
      'passed': issues.isEmpty,
      'issues': issues.map((e) => e.toJson()).toList(),
    });
    // Incremental output survives a failing test or interrupted matrix run.
    final file = File('$outputPath/$name.json');
    file.parent.createSync(recursive: true);
    file.writeAsStringSync(
      const JsonEncoder.withIndent('  ').convert({
        'font': 'Nunito-Variable.ttf',
        'logicalPixelRatio': 1,
        'cases': rows.length,
        'passed': rows.where((e) => e['passed'] == true).length,
        'failed': rows.where((e) => e['passed'] == false).length,
        'results': rows,
      }),
    );
  }

  void expectClean() {
    final failures = rows.where((e) => e['passed'] == false).toList();
    expect(
      failures,
      isEmpty,
      reason:
          '$name: ${failures.length}/${rows.length} failing measurements. '
          'Full evidence: $outputPath/$name.json\n'
          '${failures.take(3).map((e) => '${e['screen']} ${e['case']}: ${e['issues']}').join('\n')}',
    );
  }
}

Rect renderRect(RenderBox box) =>
    MatrixUtils.transformRect(box.getTransformTo(null), Offset.zero & box.size);

Rect visibleRect(RenderBox box, Rect viewport) {
  var result = renderRect(box).intersect(viewport);
  RenderObject child = box;
  for (var parent = child.parent; parent != null; parent = child.parent) {
    final clip = parent.describeApproximatePaintClip(child);
    if (clip != null) {
      result = result.intersect(
        MatrixUtils.transformRect(parent.getTransformTo(null), clip),
      );
    }
    child = parent;
  }
  return result;
}

/// Geometry checks are deliberately strict; scrollable offscreen content is not
/// itself an error. Required in-game cards/actions must fit without scrolling.
List<LayoutIssue> inspectLayout(
  WidgetTester tester, {
  List<Finder> requiredVisible = const [],
  List<Finder> requiredCards = const [],
}) {
  final issues = <LayoutIssue>[];
  final size = tester.view.physicalSize / tester.view.devicePixelRatio;
  final padding = tester.view.padding;
  final viewport = Rect.fromLTRB(
    padding.left,
    padding.top,
    size.width - padding.right,
    size.height - math.max(padding.bottom, tester.view.viewInsets.bottom),
  );
  final paragraphs = <(RenderParagraph, Rect, String)>[];
  final sheets = find.byType(BottomSheet);
  final textFinder = sheets.evaluate().isEmpty
      ? find.byType(RichText)
      : find.descendant(of: sheets.last, matching: find.byType(RichText));
  for (final element in textFinder.evaluate()) {
    if (element.findAncestorWidgetOfExactType<Icon>() != null) continue;
    final render = element.renderObject;
    if (render is! RenderParagraph || !render.hasSize) continue;
    final rect = visibleRect(render, viewport);
    if (rect.isEmpty) continue;
    final text = render.text.toPlainText();
    if (text.trim().isEmpty) continue;
    if (render.didExceedMaxLines) {
      issues.add(LayoutIssue('text_truncated', text));
    }
    final painter = TextPainter(
      text: render.text,
      textDirection: render.textDirection,
      textScaler: render.textScaler,
      maxLines: render.maxLines,
      ellipsis: render.overflow == TextOverflow.ellipsis ? '\u2026' : null,
      strutStyle: render.strutStyle,
      textHeightBehavior: render.textHeightBehavior,
      textWidthBasis: render.textWidthBasis,
    )..layout(maxWidth: render.size.width);
    if (painter.height > render.size.height + .5 ||
        painter.computeLineMetrics().any(
          (line) => line.width > render.size.width + .5,
        )) {
      issues.add(LayoutIssue('text_paint_clipped', text));
    }
    painter.dispose();
    final transform = render.getTransformTo(null);
    final m = transform.storage;
    final geometricScale = math.min(
      math.sqrt(m[0] * m[0] + m[1] * m[1]),
      math.sqrt(m[4] * m[4] + m[5] * m[5]),
    );
    // InputDecorator deliberately scales floating field labels. That is not
    // the same as FittedBox shrinking user-requested large body/button text.
    if (element.findAncestorWidgetOfExactType<FittedBox>() != null &&
        element.findAncestorWidgetOfExactType<InputDecorator>() == null &&
        render.textScaler.scale(14) > 14 &&
        geometricScale < .95) {
      issues.add(
        LayoutIssue(
          'accessibility_text_shrunk',
          '$text [paint scale=${geometricScale.toStringAsFixed(3)}]',
        ),
      );
    }
    // Fully offscreen text is ordinary scrolling; intersecting text is checked
    // only against other paragraphs in the visible viewport.
    paragraphs.add((render, rect.intersect(viewport), text));
  }
  for (var i = 0; i < paragraphs.length; i++) {
    for (var j = i + 1; j < paragraphs.length; j++) {
      final a = paragraphs[i], b = paragraphs[j];
      final overlap = a.$2.deflate(.5).intersect(b.$2.deflate(.5));
      if (!overlap.isEmpty && overlap.width > 1 && overlap.height > 1) {
        issues.add(LayoutIssue('text_overlap', '${a.$3} <> ${b.$3}'));
      }
    }
  }
  for (final finder in [...requiredVisible, ...requiredCards]) {
    if (finder.evaluate().length != 1) {
      issues.add(LayoutIssue('required_target_missing', finder.toString()));
      continue;
    }
    final rect = tester.getRect(finder);
    if (rect.left < viewport.left - .5 ||
        rect.top < viewport.top - .5 ||
        rect.right > viewport.right + .5 ||
        rect.bottom > viewport.bottom + .5) {
      issues.add(
        LayoutIssue(
          'required_target_outside_viewport',
          '$finder: $rect outside $viewport',
        ),
      );
    }
    if (requiredVisible.contains(finder) &&
        finder.hitTestable().evaluate().isEmpty) {
      issues.add(LayoutIssue('action_not_hit_testable', finder.toString()));
    }
  }
  return issues;
}
