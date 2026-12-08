import 'dart:ui' as ui;
import 'package:flutter/services.dart';

enum DeviceKind { phone, tablet }

/// A device characteristic, never inferred from the resizable app window.
class DeviceProfile {
  const DeviceProfile(this.kind, {this.source = 'injected'});
  final DeviceKind kind;
  final String source;
  bool get isTablet => kind == DeviceKind.tablet;
  static const _channel = MethodChannel('oynika/device_profile');

  static Future<DeviceProfile> detect(ui.FlutterView? view) async {
    try {
      final tablet = await _channel
          .invokeMethod<bool>('isTablet')
          .timeout(const Duration(seconds: 2));
      if (tablet != null) {
        return DeviceProfile(
          tablet ? DeviceKind.tablet : DeviceKind.phone,
          source: 'native',
        );
      }
    } catch (_) {
      // Older host/plugin or an unavailable platform must not block launch.
    }
    final display = view?.display;
    final shortest = display == null
        ? 0
        : display.size.shortestSide / display.devicePixelRatio;
    return DeviceProfile(
      shortest >= 600 ? DeviceKind.tablet : DeviceKind.phone,
      source: 'display-fallback',
    );
  }
}
