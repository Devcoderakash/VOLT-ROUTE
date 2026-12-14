import 'package:flutter/material.dart';
import 'package:flutter_map/flutter_map.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:google_fonts/google_fonts.dart';
import 'package:provider/provider.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:voltroute_app/core/api/dio_client.dart';
import 'package:voltroute_app/core/api/local_cache.dart';
import 'package:voltroute_app/core/api/volt_api.dart';
import 'package:voltroute_app/core/theme/volt_theme.dart';
import 'package:voltroute_app/features/auth/auth_provider.dart';
import 'package:voltroute_app/features/stations/station_card.dart';
import 'package:voltroute_app/features/stations/station_model.dart';
import 'package:voltroute_app/features/vehicle/obd_service.dart';
import 'package:voltroute_app/features/vehicle/vehicle_model.dart';
import 'package:voltroute_app/features/vehicle/vehicle_presets.dart';
import 'package:voltroute_app/features/vehicle/vehicle_provider.dart';
import 'package:voltroute_app/features/vehicle/vehicle_setup_screen.dart';
import 'package:voltroute_app/main.dart';

class _FakeVoltApi extends VoltApi {
  _FakeVoltApi() : super(DioClient());

  UserVehicle? createdVehicle;

  @override
  Future<Map<String, dynamic>> loginWithEmail({
    required String email,
    required String password,
  }) async {
    return {
      'access_token': 'mock-jwt-token',
      'user': {'id': 'u-test', 'name': 'Test Driver', 'email': email, 'role': 'driver'},
    };
  }

  @override
  Future<List<Map<String, dynamic>>> geocode(String query) async {
    return [
      {
        'name': query,
        'display_name': '$query, India',
        'lat': 22.7196,
        'lng': 75.8577,
      }
    ];
  }

  @override
  Future<Map<String, dynamic>> recommendRaw({
    required double batteryLevel,
    required double requiredCharge,
    required double userLat,
    required double userLng,
    required double vehicleRangeKm,
    String? vehicleConnectorType,
    bool includeHost = true,
  }) async {
    final st = {
      'station_id': 'MVP-PUB-BPL-01',
      'name': 'MP Nagar Zone 1 Fast Hub',
      'lat': 23.2332,
      'lng': 77.4343,
      'total_slots': 8,
      'available_slots': 5,
      'fast_charger_count': 4,
      'charging_rate': 60.0,
      'charger_kw': 60.0,
      'connector_type': 'CCS2',
      'compatible': true,
      'pricing': 'off-peak',
      'price_per_kwh': 18.0,
      'estimated_cost': 450.0,
      'rating': 4.7,
      'rating_count': 46,
      'image': '',
      'address': 'MP Nagar Zone 1, Bhopal, Madhya Pradesh',
      'station_type': 'public',
      'open_from': '00:00',
      'open_to': '23:59',
      'is_open_now': true,
      'host_status': 'available',
      'verified': true,
      'is_slow_charger': false,
      'last_resort_rescue': false,
      'reason_tags': ['Top match', 'Open now'],
      'source': 'voltroute',
      'can_book': true,
      'distance_km': 2.1,
      'travel_time_min': 5.0,
      'wait_time_min': 0.0,
      'charging_time_min': 25.0,
      'reachable': true,
      'score': 94.0,
    };
    return {
      'best': st,
      'ranked': [st],
      'emergency_mode': false,
      'remaining_range_km': (batteryLevel / 100.0) * vehicleRangeKm,
    };
  }

  @override
  Future<ExplainResult> explain({
    required StationModel station,
    required double batteryLevel,
    required double requiredCharge,
    required bool emergencyMode,
  }) async {
    return const ExplainResult(
      explanation: 'Closest verified CCS2 hub in Bhopal.',
      source: 'fallback',
    );
  }

  @override
  Future<List<UserVehicle>> fetchVehicles() async => [];

  @override
  Future<UserVehicle> createVehicle(Map<String, dynamic> payload) async {
    createdVehicle = UserVehicle(
      id: 'veh-1',
      model: payload['model'] as String,
      rangeKm: (payload['range_km'] as num).toDouble(),
      batteryKwh: (payload['battery_kwh'] as num).toDouble(),
      connectorType: payload['connector_type'] as String,
      plateNumber: payload['plate_number'] as String?,
      isDefault: payload['is_default'] as bool? ?? true,
    );
    return createdVehicle!;
  }
}

void main() {
  GoogleFonts.config.allowRuntimeFetching = false;

  setUp(() {
    SharedPreferences.setMockInitialValues({});
    FlutterSecureStorage.setMockInitialValues({});
  });

  testWidgets('Onboarding -> Login screen -> Guest 4-tab Driver Shell renders cleanly at 360x780',
      (tester) async {
    await tester.binding.setSurfaceSize(const Size(360, 780));
    addTearDown(() => tester.binding.setSurfaceSize(null));

    final api = _FakeVoltApi();
    await tester.pumpWidget(
      VoltRouteApp(
        overrideApi: api,
        skipInitialNetworkSync: true,
        splashAnimationDuration: const Duration(milliseconds: 50),
      ),
    );
    await tester.pumpAndSettle();

    // First launch shows Onboarding slides + Skip
    expect(find.text('Reachable Chargers First'), findsOneWidget);
    expect(find.text('Skip'), findsOneWidget);

    await tester.tap(find.text('Skip'));
    await tester.pumpAndSettle();

    // Login screen shows Email auth, Google CTA, Forgot password, Guest, Legal
    expect(find.text('Sign In'), findsWidgets);
    expect(find.text('Create Account'), findsOneWidget);
    expect(find.text('Continue with Google'), findsOneWidget);
    expect(find.text('Forgot password?'), findsOneWidget);
    expect(find.text('Continue as guest'), findsOneWidget);
    expect(find.text('Privacy Policy'), findsOneWidget);

    await tester.tap(find.text('Continue as guest'));
    await tester.pumpAndSettle();

    // 4-tab driver-only navigation bar (Home, Map, Bookings, Profile — no Host tab)
    expect(find.text('Find Chargers'), findsOneWidget);
    expect(find.text('Tata Nexon EV Max'), findsOneWidget);
    expect(find.byIcon(Icons.home_rounded), findsOneWidget);
    expect(find.byIcon(Icons.map_outlined), findsOneWidget);
    expect(find.byIcon(Icons.receipt_long_outlined), findsOneWidget);
    expect(find.byIcon(Icons.person_outline_rounded), findsOneWidget);

    // Profile shows auth gate + external website link to host a charger
    await tester.tap(find.byIcon(Icons.person_outline_rounded));
    await tester.pumpAndSettle();
    expect(find.text('Sign in to view your Profile'), findsOneWidget);
    expect(find.text('Want to host a charger? Open the website'), findsOneWidget);
  });

  testWidgets('VehicleSetupScreen preset pick, manual form & honest OBD fallback work cleanly',
      (tester) async {
    await tester.binding.setSurfaceSize(const Size(390, 844));
    addTearDown(() => tester.binding.setSurfaceSize(null));

    final api = _FakeVoltApi();
    final cache = LocalCache();
    final auth = AuthProvider(api: api, cache: cache);
    final vehicle = VehicleProvider(api: api, cache: cache);
    await vehicle.initLocal();

    await tester.pumpWidget(
      MultiProvider(
        providers: [
          ChangeNotifierProvider.value(value: auth),
          ChangeNotifierProvider.value(value: vehicle),
        ],
        child: MaterialApp(
          theme: VoltTheme.build(),
          home: const VehicleSetupScreen(),
        ),
      ),
    );
    await tester.pumpAndSettle();

    expect(kVehiclePresets.length, 10);
    expect(find.text('Popular Indian EVs (10 Presets)'), findsOneWidget);
    expect(find.text('Tata Nexon EV Max'), findsWidgets);

    // Scroll horizontal presets ListView to Ather 450X preset -> switches connector to 15A socket
    final presetList = find.byType(ListView).first;
    await tester.drag(presetList, const Offset(-1020, 0));
    await tester.pumpAndSettle();
    await tester.ensureVisible(find.text('Ather 450X'));
    await tester.tap(find.text('Ather 450X'));
    await tester.pumpAndSettle();
    expect(find.text('15A socket'), findsWidgets);

    // Switch to Bluetooth tab -> honest message for Indian EVs with no fabricated telemetry
    await tester.ensureVisible(find.text('Bluetooth'));
    await tester.tap(find.text('Bluetooth'));
    await tester.pumpAndSettle();
    expect(
      find.text('Live battery not supported for this vehicle yet, enter battery % manually.'),
      findsOneWidget,
    );
    expect(find.text('Use manual battery % instead'), findsOneWidget);

    await tester.tap(find.text('Use manual battery % instead'));
    await tester.pumpAndSettle();

    // Save vehicle in guest mode -> saves cleanly to provider & cache
    await tester.ensureVisible(find.text('Save Vehicle & Find Chargers'));
    await tester.tap(find.text('Save Vehicle & Find Chargers'));
    await tester.pumpAndSettle();
    expect(vehicle.activeVehicle.model, 'Ather 450X');
    expect(vehicle.activeVehicle.connectorType, '15A socket');
  });

  testWidgets('StationCard displays rescue host badges and connector compatibility states',
      (tester) async {
    await tester.binding.setSurfaceSize(const Size(360, 780));
    addTearDown(() => tester.binding.setSurfaceSize(null));

    const hostStation = StationModel(
      stationId: 'HST-101',
      name: 'Highway Chai & Plug',
      lat: 12.97,
      lng: 77.60,
      totalSlots: 1,
      availableSlots: 1,
      fastChargerCount: 0,
      chargingRate: 3.3,
      chargerKw: 3.3,
      connectorType: '15A socket',
      compatible: false,
      pricing: 'host',
      pricePerKwh: 14.0,
      estimatedCost: 350.0,
      rating: 4.7,
      ratingCount: 15,
      image: '',
      address: 'MG Road Service Lane, Bengaluru',
      stationType: 'host',
      hostCategory: 'shop',
      hostName: 'Ramesh',
      hostPhone: '98****1234',
      openFrom: '06:00',
      openTo: '23:00',
      isOpenNow: true,
      hostStatus: 'available',
      verified: true,
      isSlowCharger: true,
      lastResortRescue: true,
      emergencyNote: 'Slow charge: ~82 min for +30 km',
      reasonTags: ['Rescue option', 'Verified host', 'Open now', 'Cheapest'],
      distanceKm: 1.4,
      travelTimeMin: 4.0,
      waitTimeMin: 0.0,
      chargingTimeMin: 90.0,
      reachable: true,
      score: 88.5,
    );

    await tester.pumpWidget(
      MaterialApp(
        theme: VoltTheme.build(),
        home: Scaffold(
          body: ListView(
            padding: const EdgeInsets.all(16),
            children: [
              StationCard(
                station: hostStation,
                rank: 1,
                onTap: () {},
                onBookTap: () {},
              ),
            ],
          ),
        ),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('Host · Shop'), findsOneWidget);
    expect(find.text('Highway Chai & Plug'), findsOneWidget);
    expect(find.text('15A socket · Incompatible'), findsOneWidget);
    expect(find.text('Last-resort rescue'), findsOneWidget);
    expect(find.text('Slow charger (<11 kW)'), findsOneWidget);
    expect(find.text('Slow charge: ~82 min for +30 km'), findsOneWidget);
    expect(find.text('Request Slot'), findsOneWidget);

    // Live external OSM station renders OSM Live badge and Navigate action (no misleading bay booking)
    const osmStation = StationModel(
      stationId: 'EXT-OSM-n123',
      name: 'RNT Marg Fast Hub',
      lat: 22.7196,
      lng: 75.8577,
      totalSlots: 4,
      availableSlots: 4,
      fastChargerCount: 4,
      chargingRate: 50.0,
      chargerKw: 50.0,
      connectorType: 'CCS2',
      compatible: true,
      pricing: 'osm_live',
      pricePerKwh: 18.0,
      estimatedCost: 450.0,
      rating: 4.2,
      ratingCount: 0,
      image: '',
      address: 'RNT Marg, Indore, Madhya Pradesh',
      stationType: 'public',
      openFrom: '00:00',
      openTo: '23:59',
      isOpenNow: true,
      hostStatus: 'available',
      verified: true,
      isSlowCharger: false,
      lastResortRescue: false,
      reasonTags: ['Top match', 'Open now'],
      source: 'osm_live',
      canBook: false,
      distanceKm: 1.9,
      travelTimeMin: 4.0,
      waitTimeMin: 0.0,
      chargingTimeMin: 30.0,
      reachable: true,
      score: 91.0,
    );

    await tester.pumpWidget(
      MaterialApp(
        theme: VoltTheme.build(),
        home: Scaffold(
          body: ListView(
            padding: const EdgeInsets.all(16),
            children: [
              StationCard(
                station: osmStation,
                rank: 1,
                onTap: () {},
                onBookTap: () {},
              ),
            ],
          ),
        ),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('OSM Live'), findsOneWidget);
    expect(find.text('Best Match'), findsOneWidget);
    expect(find.text('Navigate'), findsOneWidget);
    expect(find.text('Book Bay'), findsNothing);
  });

  testWidgets('Signing in transitions directly to Connect Vehicle screen, then Home',
      (tester) async {
    await tester.binding.setSurfaceSize(const Size(390, 844));
    addTearDown(() => tester.binding.setSurfaceSize(null));

    SharedPreferences.setMockInitialValues({'volt_onboarding_seen_v2': true});
    FlutterSecureStorage.setMockInitialValues({});

    final api = _FakeVoltApi();
    await tester.pumpWidget(
      VoltRouteApp(
        overrideApi: api,
        skipInitialNetworkSync: true,
        splashAnimationDuration: const Duration(milliseconds: 50),
      ),
    );
    await tester.pumpAndSettle();

    await tester.enterText(find.widgetWithText(TextFormField, 'Email Address'), 'driver@voltroute.in');
    await tester.enterText(find.widgetWithText(TextFormField, 'Password'), 'Password123!');
    await tester.tap(find.widgetWithText(FilledButton, 'Sign In'));
    await tester.pumpAndSettle();

    // Right after Sign In -> Add Your Vehicle (Manual / Bluetooth / Wi-Fi)
    expect(find.text('Add Your Vehicle'), findsOneWidget);
    expect(find.text('Wi-Fi'), findsOneWidget);
    expect(find.text('Bluetooth'), findsOneWidget);

    await tester.ensureVisible(find.text('Save Vehicle & Find Chargers'));
    await tester.tap(find.text('Save Vehicle & Find Chargers'));
    await tester.pumpAndSettle();

    // Then Home opens cleanly
    expect(find.text('Find Chargers'), findsOneWidget);
  });

  testWidgets('DriverShell adapts seamlessly to tablet layout with NavigationRail at 900x720',
      (tester) async {
    await tester.binding.setSurfaceSize(const Size(900, 720));
    addTearDown(() => tester.binding.setSurfaceSize(null));

    SharedPreferences.setMockInitialValues({'volt_onboarding_seen_v2': true});
    FlutterSecureStorage.setMockInitialValues({});

    final api = _FakeVoltApi();
    await tester.pumpWidget(
      VoltRouteApp(
        overrideApi: api,
        skipInitialNetworkSync: true,
        splashAnimationDuration: const Duration(milliseconds: 50),
      ),
    );
    await tester.pumpAndSettle();

    await tester.tap(find.text('Continue as guest'));
    await tester.pumpAndSettle();

    expect(find.byType(NavigationRail), findsOneWidget);
    expect(find.byType(NavigationBar), findsNothing);
    expect(find.text('Find Chargers'), findsOneWidget);
  });

  testWidgets('Picking Bhopal city loads stations and Map tab renders FlutterMap + Polyline cleanly',
      (tester) async {
    await tester.binding.setSurfaceSize(const Size(390, 844));
    addTearDown(() => tester.binding.setSurfaceSize(null));

    SharedPreferences.setMockInitialValues({'volt_onboarding_seen_v2': true});
    FlutterSecureStorage.setMockInitialValues({});

    final api = _FakeVoltApi();
    await tester.pumpWidget(
      VoltRouteApp(
        overrideApi: api,
        skipInitialNetworkSync: true,
        splashAnimationDuration: const Duration(milliseconds: 50),
      ),
    );
    await tester.pumpAndSettle();

    await tester.tap(find.text('Continue as guest'));
    await tester.pumpAndSettle();

    // Open location picker sheet from Home and tap Bhopal quick city pill
    await tester.tap(find.text('Find Chargers'));
    await tester.pumpAndSettle();
    await tester.ensureVisible(find.text('Bhopal (MP Nagar)'));
    await tester.tap(find.text('Bhopal (MP Nagar)'));
    await tester.pumpAndSettle();

    expect(find.text('MP Nagar Zone 1 Fast Hub'), findsWidgets);

    // Switch to Map tab -> FlutterMap + OSM TileLayer + route polyline + card carousel render cleanly
    await tester.tap(find.byIcon(Icons.map_outlined));
    await tester.pump(const Duration(milliseconds: 250));
    await tester.pump(const Duration(milliseconds: 250));

    expect(find.byType(FlutterMap), findsOneWidget);
    expect(find.byType(PolylineLayer), findsOneWidget);
    expect(find.text('Bhopal (MP Nagar)'), findsOneWidget);
  });

  test('Elm327Parser strictly parses SAE 015B frames and rejects NO DATA', () {
    expect(Elm327Parser.parsePid015BSoc('NO DATA\r>'), isNull);
    expect(Elm327Parser.parsePid015BSoc('UNABLE TO CONNECT\r>'), isNull);
    expect(Elm327Parser.parsePid015BSoc('?'), isNull);
    expect(Elm327Parser.parsePid015BSoc('41 5B 80\r\r>'), closeTo(50.2, 0.1));
    expect(Elm327Parser.parsePid015BSoc('41 5B FF\r>'), 100.0);
  });
}
