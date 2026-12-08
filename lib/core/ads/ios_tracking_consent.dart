import 'package:flutter/services.dart';

/// Reads ATT and a device-local consent revision; never requests permission.
/// UMP exclusively owns the ATT prompt. No IDFA/TC strings cross this channel.
class IosTrackingConsent {
  static const channel = MethodChannel('oynika/ads_privacy');
  Future<String?> snapshot() async {
    final value = await channel
        .invokeMethod<String>('snapshot')
        .timeout(const Duration(seconds: 2));
    return value != null &&
            RegExp(
              r'^(authorized|denied|restricted|notDetermined|unknown):\d+$',
            ).hasMatch(value)
        ? value
        : null;
  }

  Future<String?> authorizedRevision() async {
    final value = await snapshot();
    return value != null && value.startsWith('authorized:') ? value : null;
  }
}
