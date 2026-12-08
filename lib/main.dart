import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'app/app.dart';
import 'core/utils/app_orientation.dart';
import 'core/utils/device_profile.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  final views = WidgetsBinding.instance.platformDispatcher.views;
  final device = await DeviceProfile.detect(views.isEmpty ? null : views.first);
  try {
    await AppOrientation.instance.initialize(device);
  } catch (_) {
    // An unsupported/ignored orientation request must never prevent startup.
  }
  LicenseRegistry.addLicense(() async* {
    final license = await rootBundle.loadString('assets/fonts/OFL.txt');
    yield LicenseEntryWithLineBreaks(['Nunito'], license);
  });
  runApp(const ProviderScope(child: OynikaApp()));
}
