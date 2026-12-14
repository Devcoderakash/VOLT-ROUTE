import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:google_fonts/google_fonts.dart';
import 'package:package_info_plus/package_info_plus.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:voltroute_app/core/api/dio_client.dart';
import 'package:voltroute_app/core/api/volt_api.dart';
import 'package:voltroute_app/features/auth/auth_models.dart';
import 'package:voltroute_app/features/splash/splash_screen.dart';
import 'package:voltroute_app/features/vehicle/vehicle_model.dart';
import 'package:voltroute_app/main.dart';

class _StubApi extends VoltApi {
  Future<UserProfile> Function()? onFetchAuthMe;
  Future<List<UserVehicle>> Function()? onFetchVehicles;

  _StubApi() : super(DioClient());

  @override
  Future<UserProfile> fetchAuthMe({Duration? timeout}) async {
    if (onFetchAuthMe != null) return onFetchAuthMe!();
    return const UserProfile(id: 'u-1', name: 'Test Driver', email: 'driver@test.com');
  }

  @override
  Future<List<UserVehicle>> fetchVehicles() async {
    if (onFetchVehicles != null) return onFetchVehicles!();
    return const [];
  }
}

void main() {
  GoogleFonts.config.allowRuntimeFetching = false;

  setUp(() {
    PackageInfo.setMockInitialValues(
      appName: 'VoltRoute',
      packageName: 'com.voltroute.voltroute_app',
      version: '1.2.0',
      buildNumber: '7',
      buildSignature: '',
    );
  });

  testWidgets('Splash renders cleanly on small 320x568 phone, respects Semantics & version',
      (tester) async {
    await tester.binding.setSurfaceSize(const Size(320, 568));
    addTearDown(() => tester.binding.setSurfaceSize(null));

    SharedPreferences.setMockInitialValues({});
    FlutterSecureStorage.setMockInitialValues({});

    final completer = Completer<SplashDestination>();
    await tester.pumpWidget(
      MaterialApp(
        home: SplashScreen(
          resolveRoute: () => completer.future,
          buildNextScreen: (_) => const SizedBox.shrink(),
        ),
      ),
    );
    await tester.pump(const Duration(milliseconds: 1900));

    expect(find.bySemanticsLabel('VoltRoute is loading'), findsOneWidget);
    expect(find.text('VoltRoute'), findsOneWidget);
    expect(find.text('Never run out of charge.'), findsOneWidget);
    expect(find.text('v1.2.0+7'), findsOneWidget);

    completer.complete(SplashDestination.login);
    await tester.pumpAndSettle();
  });

  testWidgets('Splash supports Reduce Motion accessibility flag without animation errors',
      (tester) async {
    await tester.binding.setSurfaceSize(const Size(412, 915));
    addTearDown(() => tester.binding.setSurfaceSize(null));

    SharedPreferences.setMockInitialValues({});
    FlutterSecureStorage.setMockInitialValues({});

    await tester.pumpWidget(
      MediaQuery(
        data: const MediaQueryData(disableAnimations: true),
        child: MaterialApp(
          home: SplashScreen(
            resolveRoute: () async => SplashDestination.login,
            buildNextScreen: (_) => const Scaffold(body: Text('NextDone')),
          ),
        ),
      ),
    );
    await tester.pump(const Duration(milliseconds: 450));
    await tester.pumpAndSettle();
    expect(find.text('NextDone'), findsOneWidget);
  });

  testWidgets('Case 1: First launch routes from Splash to Onboarding', (tester) async {
    SharedPreferences.setMockInitialValues({});
    FlutterSecureStorage.setMockInitialValues({});

    final api = _StubApi();
    await tester.pumpWidget(
      VoltRouteApp(
        overrideApi: api,
        skipInitialNetworkSync: true,
        splashAnimationDuration: const Duration(milliseconds: 80),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('Reachable Chargers First'), findsOneWidget);
    expect(find.text('Skip'), findsOneWidget);
  });

  testWidgets('Case 2: Not logged in (after onboarding) routes to Login with Continue as guest',
      (tester) async {
    SharedPreferences.setMockInitialValues({'volt_onboarding_seen_v2': true});
    FlutterSecureStorage.setMockInitialValues({});

    final api = _StubApi();
    await tester.pumpWidget(
      VoltRouteApp(
        overrideApi: api,
        skipInitialNetworkSync: true,
        splashAnimationDuration: const Duration(milliseconds: 80),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('Continue with Google'), findsOneWidget);
    expect(find.text('Continue as guest'), findsOneWidget);
  });

  testWidgets('Case 2b: Expired 401 token clears session and routes to Login', (tester) async {
    SharedPreferences.setMockInitialValues({
      'volt_onboarding_seen_v2': true,
      'volt_cached_user_json': '{"id":"u1","name":"Cached"}',
    });
    FlutterSecureStorage.setMockInitialValues({'voltroute_user_jwt': 'expired.jwt.token'});

    final api = _StubApi()
      ..onFetchAuthMe = () async => throw const ApiException(401, 'Session expired');

    await tester.pumpWidget(
      VoltRouteApp(
        overrideApi: api,
        skipInitialNetworkSync: true,
        splashAnimationDuration: const Duration(milliseconds: 80),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('Continue as guest'), findsOneWidget);
    expect(await api.client.readJwt(), isNull);
  });

  testWidgets('Case 3: Logged in WITH cached vehicle & offline network trusts cache -> Home',
      (tester) async {
    SharedPreferences.setMockInitialValues({
      'volt_onboarding_seen_v2': true,
      'volt_cached_user_json': '{"id":"u-off","name":"Offline Driver","role":"driver"}',
      'volt_cached_vehicle_json':
          '{"id":"v1","model":"MG ZS EV","range_km":461,"battery_kwh":50.3,"connector_type":"CCS2","is_default":true}',
    });
    FlutterSecureStorage.setMockInitialValues({'voltroute_user_jwt': 'valid.offline.jwt'});

    final api = _StubApi()
      ..onFetchAuthMe = () async => throw const ApiException(0, 'Connection timed out');

    await tester.pumpWidget(
      VoltRouteApp(
        overrideApi: api,
        skipInitialNetworkSync: true,
        splashAnimationDuration: const Duration(milliseconds: 80),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('MG ZS EV'), findsOneWidget);
    expect(find.text('Find Chargers'), findsOneWidget);
  });

  testWidgets('Case 4: Logged in WITHOUT vehicle routes to Add Your Vehicle screen',
      (tester) async {
    SharedPreferences.setMockInitialValues({
      'volt_onboarding_seen_v2': true,
      'volt_cached_user_json': '{"id":"u-new","name":"New Driver","role":"driver"}',
    });
    FlutterSecureStorage.setMockInitialValues({'voltroute_user_jwt': 'valid.fresh.jwt'});

    final api = _StubApi();
    api.onFetchAuthMe = () async => const UserProfile(id: 'u-new', name: 'New Driver');
    api.onFetchVehicles = () async => [];

    await tester.pumpWidget(
      VoltRouteApp(
        overrideApi: api,
        skipInitialNetworkSync: true,
        splashAnimationDuration: const Duration(milliseconds: 80),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('Add Your Vehicle'), findsOneWidget);
    expect(find.text('Save Vehicle & Find Chargers'), findsOneWidget);
  });

  testWidgets('6-second maximum timeout prevents hanging when startup stalls', (tester) async {
    SharedPreferences.setMockInitialValues({'volt_onboarding_seen_v2': true});
    FlutterSecureStorage.setMockInitialValues({});

    final neverCompletes = Completer<SplashDestination>();

    await tester.pumpWidget(
      VoltRouteApp(
        overrideApi: _StubApi(),
        skipInitialNetworkSync: true,
        overrideResolveSplash: () => neverCompletes.future,
        splashAnimationDuration: const Duration(milliseconds: 2200),
        splashMaxTimeout: const Duration(seconds: 6),
      ),
    );

    // Still on splash at 2.5 seconds waiting on stalled startup
    await tester.pump(const Duration(milliseconds: 2500));
    expect(find.text('Never run out of charge.'), findsOneWidget);

    // At 6 seconds, fallback moves on cleanly to LoginScreen
    await tester.pump(const Duration(seconds: 4));
    await tester.pumpAndSettle();
    expect(find.text('Continue as guest'), findsOneWidget);
  });
}
