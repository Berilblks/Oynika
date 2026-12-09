import 'package:flutter/material.dart';
import 'responsive_layout.dart';

/// Keeps live actions outside the scrolling card, without scaling user text.
class AdaptiveGameFrame extends StatelessWidget {
  const AdaptiveGameFrame({
    super.key,
    required this.status,
    required this.card,
    required this.actions,
    required this.timer,
  });
  final Widget status, card, actions, timer;
  @override
  Widget build(BuildContext context) => ResponsiveLayout(
    builder: (context, metrics) {
      final side = metrics.wideLayout || metrics.shortLandscape;
      final padding = metrics.size.width < 360 ? 10.0 : 16.0;
      final statusScroll = SingleChildScrollView(child: status);
      return Padding(
        padding: EdgeInsets.all(padding),
        child: Center(
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 1200),
            child: side
                ? Row(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      Expanded(
                        flex: 2,
                        child: Column(
                          children: [
                            Expanded(child: statusScroll),
                            const SizedBox(height: 8),
                            actions,
                          ],
                        ),
                      ),
                      const SizedBox(width: 16),
                      Expanded(
                        flex: 3,
                        child: Column(
                          children: [
                            timer,
                            const SizedBox(height: 8),
                            Expanded(child: card),
                          ],
                        ),
                      ),
                    ],
                  )
                : Column(
                    children: [
                      SizedBox(
                        height: metrics.size.height * .16,
                        child: statusScroll,
                      ),
                      timer,
                      const SizedBox(height: 10),
                      Expanded(child: card),
                      const SizedBox(height: 10),
                      actions,
                    ],
                  ),
          ),
        ),
      );
    },
  );
}
