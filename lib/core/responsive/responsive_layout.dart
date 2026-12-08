import 'dart:math' as math;
import 'package:flutter/material.dart';

enum WindowClass { compact, medium, expanded }

abstract final class ResponsiveBreakpoints {
  static const medium = 600.0;
  static const expanded = 840.0;
  static const shortHeight = 480.0;
  static WindowClass classify(double width) => width < medium
      ? WindowClass.compact
      : width < expanded
      ? WindowClass.medium
      : WindowClass.expanded;
}

/// Local layout information, intentionally independent of DeviceProfile.
class ResponsiveMetrics {
  ResponsiveMetrics({required this.constraints, required this.media}) {
    assert(constraints.hasBoundedWidth && constraints.hasBoundedHeight);
  }
  final BoxConstraints constraints;
  final MediaQueryData media;
  Size get size => constraints.biggest;
  WindowClass get windowClass => ResponsiveBreakpoints.classify(size.width);
  Orientation get orientation =>
      size.width > size.height ? Orientation.landscape : Orientation.portrait;
  TextScaler get textScaler => media.textScaler;
  EdgeInsets get safeArea => media.padding;
  EdgeInsets get viewPadding => media.viewPadding;
  EdgeInsets get keyboardInsets => media.viewInsets;
  bool get keyboardOpen => media.viewInsets.bottom > 0;

  /// Only use at a root viewport; nested SafeArea/Scaffold may already deduct it.
  Size get rootUsableSize => Size(
    math.max(0, size.width - safeArea.horizontal),
    math.max(
      0,
      size.height -
          safeArea.top -
          math.max(safeArea.bottom, keyboardInsets.bottom),
    ),
  );
  bool get shortLandscape =>
      orientation == Orientation.landscape &&
      size.height < ResponsiveBreakpoints.shortHeight;
  bool get wideLayout => windowClass != WindowClass.compact;
  double get pagePadding => switch (windowClass) {
    WindowClass.compact => 20,
    WindowClass.medium => 24,
    WindowClass.expanded => 32,
  };
  double get sectionSpacing => shortLandscape
      ? 12
      : wideLayout
      ? 28
      : 24;
  double contentWidth({bool narrow = false}) => math.min(
    size.width,
    narrow
        ? 480
        : switch (windowClass) {
            WindowClass.compact => 600,
            WindowClass.medium => 840,
            WindowClass.expanded => 1200,
          },
  );
}

class ResponsiveLayout extends StatelessWidget {
  const ResponsiveLayout({super.key, required this.builder});
  final Widget Function(BuildContext, ResponsiveMetrics) builder;
  @override
  Widget build(BuildContext context) => LayoutBuilder(
    builder: (context, constraints) => builder(
      context,
      ResponsiveMetrics(
        constraints: constraints,
        media: MediaQuery.of(context),
      ),
    ),
  );
}
