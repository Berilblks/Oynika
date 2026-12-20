import 'package:flutter/foundation.dart';

/// A developer-signed debug experiment, never a production eligibility flag.
bool deniedQaAllowed({
  required bool debug,
  required bool qa,
  required bool requested,
}) => debug && qa && requested;

bool get iosDeniedQaRequested =>
    kDebugMode && const bool.fromEnvironment('OYNIKA_IOS_DENIED_QA');

const iosQaInterstitialUnit = 'ca-app-pub-3940256099942544/4411468910';
