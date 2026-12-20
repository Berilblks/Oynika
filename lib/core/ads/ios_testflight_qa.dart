import 'package:flutter/services.dart';

const iosAdsQaBundle = 'com.oynika.app';
const iosAdsQaConfiguration = 'Release-iosAdsQa';
const iosAdsQaFlavor = 'iosAdsQa';
const iosTestflightQaRequested = bool.fromEnvironment(
  'OYNIKA_IOS_TESTFLIGHT_QA',
);
const iosTestflightQaTestAds = bool.fromEnvironment('OYNIKA_ADS_TEST_MODE');

// Flavor intent also fails closed when an application flag was omitted.
bool get iosTestflightQaIntent =>
    iosTestflightQaRequested || appFlavor == iosAdsQaFlavor;

bool testflightQaCapabilityAllowed({
  required bool release,
  required bool qa,
  required bool requested,
  required bool testAds,
  required Object? capability,
}) =>
    release &&
    qa &&
    requested &&
    testAds &&
    capability is Map &&
    capability['variant'] == 'internalTestflightQa' &&
    capability['bundle'] == iosAdsQaBundle &&
    capability['configuration'] == iosAdsQaConfiguration &&
    capability['testUnit'] == 'ca-app-pub-3940256099942544/4411468910' &&
    capability['valid'] == true;

Map<String, Object> testflightQaArguments({
  required bool release,
  required bool qa,
  required bool requested,
  required bool testAds,
}) => {
  'release': release,
  'qa': qa,
  'requested': requested,
  'testAds': testAds,
};
