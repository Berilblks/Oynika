import 'dart:async';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:oynika/core/utils/app_orientation.dart';
import 'package:oynika/core/utils/device_profile.dart';
import 'package:oynika/core/responsive/responsive_layout.dart';
import 'support/responsive_harness.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  for (final kind in DeviceKind.values) {
    test('Default/landscape/release preserves $kind policy', () async {
      final calls = <List<DeviceOrientation>>[];
      final manager = AppOrientation((list) async {
        calls.add(list);
      }, device: DeviceProfile(kind));
      await manager.restoreDefault();
      final lease = manager.acquire();
      await lease.setLandscape(true);
      await lease.setLandscape(false);
      await lease.close();
      final expected = kind == DeviceKind.tablet
          ? <DeviceOrientation>[]
          : [DeviceOrientation.portraitUp];
      expect(calls.first, expected);
      expect(calls[1], [
        DeviceOrientation.landscapeLeft,
        DeviceOrientation.landscapeRight,
      ]);
      expect(calls[2], expected);
      expect(calls.last, expected);
    });
  }
  test(
    'Failed/hung native request does not block default restoration',
    () async {
      final pending = Completer<void>();
      final calls = <List<DeviceOrientation>>[];
      final manager = AppOrientation(
        (list) {
          calls.add(list);
          return list.isEmpty ? Future.value() : pending.future;
        },
        device: const DeviceProfile(DeviceKind.tablet),
        requestTimeout: const Duration(milliseconds: 10),
      );
      final lease = manager.acquire();
      await expectLater(
        lease.setLandscape(true),
        throwsA(isA<TimeoutException>()),
      );
      expect(await lease.close(), isTrue);
      expect(calls.last, isEmpty);
      pending.complete();
    },
  );
  test('Old tablet owner cannot force portrait on newer owner', () async {
    final calls = <List<DeviceOrientation>>[];
    final manager = AppOrientation((list) async {
      calls.add(list);
    }, device: const DeviceProfile(DeviceKind.tablet));
    final old = manager.acquire();
    await old.setLandscape(true);
    final newer = manager.acquire();
    await newer.setLandscape(true);
    expect(await old.close(), isFalse);
    expect(calls.last, contains(DeviceOrientation.landscapeLeft));
    await newer.close();
    expect(calls.last, isEmpty);
  });

  for (final tablet in [false, true]) {
    testWidgets(
      'Native device kind stays stable on rotation and split window: $tablet',
      (t) async {
        const channel = MethodChannel('oynika/device_profile');
        TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger
            .setMockMethodCallHandler(channel, (call) async {
              expect(call.method, 'isTablet');
              return tablet;
            });
        addTearDown(() {
          t.view.resetPhysicalSize();
          TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger
              .setMockMethodCallHandler(channel, null);
        });
        for (final size in [
          const Size(800, 1280),
          const Size(1280, 800),
          const Size(360, 800),
        ]) {
          t.view.physicalSize = size;
          final profile = await DeviceProfile.detect(t.view);
          expect(profile.isTablet, tablet);
          expect(profile.source, 'native');
        }
      },
    );
  }
  testWidgets(
    'Missing native profile falls back to display rather than MediaQuery window',
    (t) async {
      const channel = MethodChannel('oynika/device_profile');
      TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger
          .setMockMethodCallHandler(channel, (_) async => null);
      addTearDown(
        () => TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger
            .setMockMethodCallHandler(channel, null),
      );
      final profile = await DeviceProfile.detect(t.view);
      expect(profile.source, 'display-fallback');
    },
  );
  test('Central window breakpoints have exact boundaries', () {
    expect(ResponsiveBreakpoints.classify(599), WindowClass.compact);
    expect(ResponsiveBreakpoints.classify(600), WindowClass.medium);
    expect(ResponsiveBreakpoints.classify(839), WindowClass.medium);
    expect(ResponsiveBreakpoints.classify(840), WindowClass.expanded);
  });
  testWidgets(
    'Local constraints, safe area, keyboard and text scaling stay separate',
    (t) async {
      addTearDown(() => resetResponsiveView(t));
      const scenario = ResponsiveCase(
        Size(1280, 800),
        2,
        false,
        TargetPlatform.android,
      );
      configureResponsiveView(t, scenario, keyboard: 280);
      ResponsiveMetrics? metrics;
      await t.pumpWidget(
        MaterialApp(
          home: Center(
            child: SizedBox(
              width: 420,
              height: 360,
              child: ResponsiveLayout(
                builder: (_, value) {
                  metrics = value;
                  return const SizedBox();
                },
              ),
            ),
          ),
        ),
      );
      final m = metrics!;
      expect(m.size, const Size(420, 360));
      expect(m.windowClass, WindowClass.compact);
      expect(m.orientation, Orientation.landscape);
      expect(m.shortLandscape, isTrue);
      expect(m.keyboardOpen, isTrue);
      expect(m.textScaler.scale(20), 40);
      expect(m.rootUsableSize.height, 56);
      expect(m.contentWidth(), 420);
      expect(m.contentWidth(narrow: true), 420);
      expect(m.pagePadding, 20);
      expect(m.sectionSpacing, 12);
    },
  );
}
