import 'dart:math' as math;
import 'package:flutter/material.dart';
import '../../../../app/theme/app_theme.dart';
import '../domain/who_models.dart';
import 'who_motion_debug_panel.dart';

class WhoLandscapeBoard extends StatelessWidget {
  const WhoLandscapeBoard({
    super.key,
    required this.session,
    required this.onCorrect,
    required this.onPass,
    required this.onPause,
    required this.onExit,
    this.motionDiagnostics,
    this.onResetMotion,
  });
  final WhoGameSession session;
  final VoidCallback? onCorrect, onPass, onResetMotion;
  final VoidCallback onPause, onExit;
  final String? motionDiagnostics;
  @override
  Widget build(BuildContext context) => LayoutBuilder(
    builder: (context, box) {
      final theme = Theme.of(context), s = session;
      final short = box.maxHeight <= 300;
      final dark = theme.brightness == Brightness.dark;
      final seconds = (s.remaining.inMilliseconds + 999) ~/ 1000;
      final time =
          '${(seconds ~/ 60).toString().padLeft(2, '0')}:${(seconds % 60).toString().padLeft(2, '0')}';
      final colors = s.feedback == WhoOutcome.correct
          ? const [Color(0xFF218A5E), Color(0xFF146343)]
          : s.feedback == WhoOutcome.pass
          ? const [Color(0xFFBE6A24), Color(0xFF995016)]
          : dark
          ? const [Color(0xFF6548BB), Color(0xFF49328F)]
          : const [Color(0xFF6950C5), Color(0xFF4D359F)];
      Widget action(
        String label,
        IconData icon,
        VoidCallback? callback,
        Color color,
      ) => Expanded(
        child: FilledButton(
          onPressed: callback,
          style: FilledButton.styleFrom(
            backgroundColor: color,
            foregroundColor: Colors.white,
            padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 8),
            minimumSize: const Size(0, 48),
            shape: RoundedRectangleBorder(
              borderRadius: BorderRadius.circular(22),
            ),
          ),
          child: Wrap(
            alignment: WrapAlignment.center,
            crossAxisAlignment: WrapCrossAlignment.center,
            spacing: 8,
            children: [
              if (!short) Icon(icon, color: Colors.white),
              Text(
                label,
                textAlign: TextAlign.center,
                style: TextStyle(
                  fontSize: short ? 16 : 18,
                  height: 1,
                  color: Colors.white,
                  fontWeight: FontWeight.w800,
                ),
              ),
            ],
          ),
        ),
      );
      return Padding(
        padding: const EdgeInsets.all(4),
        child: Column(
          children: [
            Row(
              children: [
                IconButton(
                  tooltip: 'Geri',
                  onPressed: onExit,
                  icon: const Icon(Icons.arrow_back_rounded),
                ),
                Expanded(
                  child: Text(
                    s.currentPlayer.name,
                    textAlign: TextAlign.center,
                    style: theme.textTheme.titleMedium?.copyWith(
                      fontSize: short ? 12 : 14,
                      height: 1,
                    ),
                  ),
                ),
                const SizedBox(width: 4),
                Text(
                  time,
                  style: theme.textTheme.titleMedium?.copyWith(
                    fontSize: short ? 12 : 14,
                    height: 1,
                    color: seconds <= 10
                        ? theme.colorScheme.error
                        : theme.colorScheme.primary,
                  ),
                ),
                const SizedBox(width: 8),
                Text(
                  '${s.correct} puan',
                  semanticsLabel: 'Tur puanı ${s.correct}',
                  style: theme.textTheme.titleMedium?.copyWith(
                    fontSize: short ? 12 : 14,
                    height: 1,
                  ),
                ),
                if (onResetMotion != null)
                  IconButton(
                    tooltip: 'Sensörü yeniden ayarla',
                    onPressed: onResetMotion,
                    icon: const Icon(Icons.restart_alt_rounded),
                  ),
                IconButton(
                  tooltip: 'Duraklat',
                  onPressed: onPause,
                  icon: const Icon(Icons.pause_rounded),
                ),
              ],
            ),
            if (motionDiagnostics != null)
              WhoMotionDebugPanel(diagnostics: motionDiagnostics!),
            const SizedBox(height: 4),
            Expanded(
              child: AnimatedContainer(
                key: const ValueKey('who-word-surface'),
                duration: const Duration(milliseconds: 150),
                width: double.infinity,
                padding: const EdgeInsets.all(6),
                decoration: BoxDecoration(
                  gradient: LinearGradient(colors: colors),
                  borderRadius: BorderRadius.circular(28),
                  boxShadow: [
                    BoxShadow(
                      color: Colors.black.withValues(alpha: .12),
                      blurRadius: 20,
                      offset: const Offset(0, 6),
                    ),
                  ],
                ),
                child: s.feedback == null
                    ? WhoAdaptiveWord(
                        word: s.card!.name.replaceAll('i', 'İ').toUpperCase(),
                      )
                    : Center(
                        child: SingleChildScrollView(
                          child: Column(
                            mainAxisSize: MainAxisSize.min,
                            children: [
                              Icon(
                                s.feedback == WhoOutcome.correct
                                    ? Icons.check_circle_rounded
                                    : Icons.skip_next_rounded,
                                color: Colors.white,
                                size: 40,
                              ),
                              Text(
                                s.feedback == WhoOutcome.correct
                                    ? '+1 Doğru'
                                    : 'Pas',
                                style: theme.textTheme.headlineMedium?.copyWith(
                                  color: Colors.white,
                                ),
                              ),
                            ],
                          ),
                        ),
                      ),
              ),
            ),
            const SizedBox(height: 4),
            Row(
              children: [
                action(
                  'Doğru +1',
                  Icons.check_rounded,
                  onCorrect,
                  const Color(0xFF16774F),
                ),
                const SizedBox(width: 8),
                action(
                  'Pas',
                  Icons.skip_next_rounded,
                  onPass,
                  const Color(0xFFAD591A),
                ),
              ],
            ),
          ],
        ),
      );
    },
  );
}

/// Measures with the real font, width, height and accessibility scale.
class WhoAdaptiveWord extends StatelessWidget {
  const WhoAdaptiveWord({super.key, required this.word});
  final String word;
  @override
  Widget build(BuildContext context) => LayoutBuilder(
    builder: (context, box) {
      final base = Theme.of(context).textTheme.headlineLarge!.copyWith(
        color: Colors.white,
        height: 1.05,
        fontVariations: AppTheme.displayWeight,
      );
      final scaler = MediaQuery.textScalerOf(context);
      var low = 1.0;
      var high = math.min(160.0, box.maxHeight);
      for (var i = 0; i < 14; i++) {
        final size = (low + high) / 2;
        final painter = TextPainter(
          text: TextSpan(
            text: word,
            style: base.copyWith(fontSize: size),
          ),
          textDirection: Directionality.of(context),
          textScaler: scaler,
          maxLines: 2,
        );
        painter.layout(maxWidth: box.maxWidth);
        final fits =
            !painter.didExceedMaxLines &&
            painter.height <= box.maxHeight &&
            painter.width <= box.maxWidth &&
            painter.computeLineMetrics().every(
              (line) => line.width <= box.maxWidth,
            );
        painter.dispose();
        if (fits) {
          low = size;
        } else {
          high = size;
        }
      }
      return Center(
        child: Text(
          word,
          key: const ValueKey('who-active-card'),
          textAlign: TextAlign.center,
          maxLines: 2,
          softWrap: true,
          style: base.copyWith(fontSize: low * .98),
        ),
      );
    },
  );
}
