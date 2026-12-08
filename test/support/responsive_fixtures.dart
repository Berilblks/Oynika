import 'dart:io';
import 'dart:math';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:package_info_plus/package_info_plus.dart';
import 'package:oynika/app/theme/theme_mode_provider.dart';
import 'package:oynika/core/ads/ads_service.dart';
import 'package:oynika/core/ads/google_ads_backend.dart';
import 'package:oynika/core/utils/app_orientation.dart';
import 'package:oynika/core/utils/app_package_info.dart';
import 'package:oynika/features/games/tabu/application/game_controller.dart';
import 'package:oynika/features/games/tabu/data/card_repository.dart';
import 'package:oynika/features/games/tabu/domain/tabu_models.dart';
import 'package:oynika/features/games/charades/application/charades_controller.dart';
import 'package:oynika/features/games/charades/data/charades_repository.dart';
import 'package:oynika/features/games/charades/domain/charades_models.dart';
import 'package:oynika/features/games/undercover/application/undercover_controller.dart';
import 'package:oynika/features/games/who_am_i/application/who_controller.dart';
import 'package:oynika/features/games/who_am_i/application/who_deck_provider.dart';
import 'package:oynika/features/games/who_am_i/application/who_motion_provider.dart';
import 'package:oynika/features/games/who_am_i/data/who_card_repository.dart';
import 'package:oynika/features/games/who_am_i/domain/who_models.dart';
import 'package:oynika/features/games/who_am_i/presentation/who_orientation_provider.dart';

const longNames = ['Çağrı Şahin ve Arkadaşları', 'Gökçe Yıldız ve Dostları'];
final twentyNames = List.generate(20, (i) => 'Çağrı Şahin Oyuncu ${i + 1}');

class _NoAds implements AdsBackend {
  @override
  Future<bool> canRequestAds() async => false;
  @override
  Future<void> initialize() async {}
  @override
  Future<InterstitialPlacement?> loadInterstitial(String unit) async => null;
  @override
  Future<bool> privacyOptionsRequired() async => false;
  @override
  Future<void> showConsentIfRequired() async {}
  @override
  Future<void> showPrivacyOptions() async {}
  @override
  Future<void> updateConsent() async {}
}

class FrozenTabu extends GameController {
  FrozenTabu(this.initial);
  final GameState initial;
  @override
  GameState build() {
    super.build();
    return initial;
  }
}

class FrozenCharades extends CharadesController {
  FrozenCharades(this.initial);
  final CharadesState initial;
  @override
  CharadesState build() {
    super.build();
    return initial;
  }
}

class FrozenWho extends WhoController {
  FrozenWho(this.initial);
  final WhoGameSession initial;
  @override
  WhoGameSession? build() {
    super.build();
    return initial;
  }
}

class ResponsiveFixtures {
  final tabuCards = CardRepository.decode(
    File('assets/data/tabu_cards.json').readAsStringSync(),
  );
  final charadesCards = CharadesRepository.decode(
    File('assets/data/sessiz_sinema_cards.json').readAsStringSync(),
  );
  final whoCards = WhoCardRepository.decode(
    File(WhoCardRepository.assetPath).readAsStringSync(),
  );
  Duration now = Duration.zero;
  TabuCard get longestTabu =>
      tabuCards.reduce((a, b) => a.word.length > b.word.length ? a : b);
  TabuCard get longestForbidden => tabuCards.reduce(
    (a, b) =>
        a.forbidden.map((w) => w.length).reduce(max) >
            b.forbidden.map((w) => w.length).reduce(max)
        ? a
        : b,
  );
  CharadesCard get longestCharades =>
      charadesCards.reduce((a, b) => a.title.length > b.title.length ? a : b);
  WhoGameSession who(WhoPhase phase) => WhoGameSession(
    settings: WhoGameSettings(names: twentyNames),
    phase: phase,
    card: whoCards.reduce((a, b) => a.name.length > b.name.length ? a : b),
    totals: [20, ...List.filled(19, 9)],
    correct: 7,
    passed: 3,
    winnerIndex: phase == WhoPhase.winner ? 0 : null,
    history: const [
      WhoTurnResult(playerIndex: 0, cycle: 1, correct: 7, passed: 3, total: 20),
    ],
  );
  GameState tabu(GamePhase phase, {bool forbidden = false}) => GameState(
    phase: phase,
    session: GameSession(names: longNames, seconds: 90),
    teams: [
      Team(longNames[0], phase == GamePhase.result ? 20 : 12),
      Team(longNames[1], 9),
    ],
    deck: [forbidden ? longestForbidden : longestTabu],
    cardIndex: 0,
    remaining: const Duration(seconds: 90),
    correct: 7,
    passed: 2,
    rounds: const [RoundScore(0, 7, 1, 2)],
  );
  CharadesState charades(GamePhase phase) => CharadesState(
    phase: phase,
    session: GameSession(names: longNames, seconds: 90),
    teams: [
      Team(longNames[0], phase == GamePhase.result ? 20 : 12),
      Team(longNames[1], 9),
    ],
    deck: [longestCharades],
    cardIndex: 0,
    remaining: const Duration(seconds: 90),
    correct: 7,
    passed: 4,
    rounds: const [RoundScore(0, 7, 0, 4)],
  );
  UndercoverSession undercover() => UndercoverSession(
    players: List.generate(
      20,
      (i) => (
        id: i,
        name: twentyNames[i],
        role: i < 3 ? UndercoverRole.spy : UndercoverRole.normal,
      ),
    ),
    secretWord: undercoverWords.reduce((a, b) => a.length > b.length ? a : b),
    spyCount: 3,
    eliminationOrder: const [2, 1, 0],
    round: UndercoverRound(
      number: 3,
      order: List.generate(20, (i) => i),
      phase: UndercoverPhase.elimination,
      eliminatedId: 0,
      winner: UndercoverRole.normal,
    ),
  );

  ProviderContainer container({
    required bool dark,
    GameState? tabu,
    CharadesState? charades,
    WhoGameSession? who,
  }) {
    final ads = AdsService(_NoAds(), null);
    final c = ProviderContainer(
      overrides: [
        adsServiceProvider.overrideWith((ref) {
          ref.onDispose(ads.dispose);
          return ads;
        }),
        appPackageInfoProvider.overrideWith(
          (ref) async => PackageInfo(
            appName: 'Oynika',
            packageName: 'com.oynika.app',
            version: '1.0.0',
            buildNumber: '6',
          ),
        ),
        tabuClockProvider.overrideWithValue(() => now),
        charadesClockProvider.overrideWithValue(() => now),
        whoClockProvider.overrideWithValue(() => now),
        tabuCardsProvider.overrideWith((ref) async => tabuCards),
        charadesCardsProvider.overrideWith((ref) async => charadesCards),
        whoCardsProvider.overrideWith((ref) async => whoCards),
        whoCardRandomProvider.overrideWithValue(Random(65)),
        whoMotionPreferredProvider.overrideWithValue(false),
        whoOrientationProvider.overrideWithValue(AppOrientation((_) async {})),
        if (tabu != null) tabuGameProvider.overrideWith(() => FrozenTabu(tabu)),
        if (charades != null)
          charadesGameProvider.overrideWith(() => FrozenCharades(charades)),
        if (who != null) whoSessionProvider.overrideWith(() => FrozenWho(who)),
      ],
    );
    c
        .read(themeModeProvider.notifier)
        .select(dark ? ThemeMode.dark : ThemeMode.light);
    return c;
  }
}
