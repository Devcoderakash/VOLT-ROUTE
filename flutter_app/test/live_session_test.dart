import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:google_fonts/google_fonts.dart';
import 'package:provider/provider.dart';

import 'package:voltroute_app/core/api/dio_client.dart';
import 'package:voltroute_app/core/api/volt_api.dart';
import 'package:voltroute_app/features/booking/booking_provider.dart';
import 'package:voltroute_app/features/session/live_session_provider.dart';
import 'package:voltroute_app/features/session/live_session_screen.dart';
import 'package:voltroute_app/features/wallet/wallet_provider.dart';

class _MockBillingApi extends VoltApi {
  Map<String, dynamic> liveResponse;
  Map<String, dynamic> walletResponse;

  _MockBillingApi({
    required this.liveResponse,
    required this.walletResponse,
  }) : super(DioClient());

  @override
  Future<Map<String, dynamic>> fetchLiveSession(String sessionOrBookingId) async =>
      Map<String, dynamic>.from(liveResponse);

  @override
  Future<Map<String, dynamic>> fetchActiveSession() async => {
        'active': liveResponse['status'] == 'CHARGING',
        'session': liveResponse,
      };

  @override
  Future<Map<String, dynamic>> fetchWallet() async => Map<String, dynamic>.from(walletResponse);
}

Map<String, dynamic> _sampleWallet({int balPaise = 14850, bool inProgress = false}) => {
      'wallet_mode': 'simulated',
      'simulated': true,
      'balance_paise': balPaise,
      'active_hold_paise': inProgress ? 5000 : 0,
      'available_balance_paise': balPaise - (inProgress ? 5000 : 0),
      'session_due_paise': 0,
      'green_credits': 40,
      'min_start_balance_paise': 2000,
      'preauth_hold_paise': 20000,
      'transactions': [],
    };

Map<String, dynamic> _sampleSession({
  String status = 'CHARGING',
  int balPaise = 9500,
  int costPaise = 500,
  String? warning,
  bool autoStopPending = false,
  String? stopReason,
  bool showPlatformFee = false,
}) =>
    {
      'session_id': 'SES-12345678',
      'booking_id': 'BKG-111',
      'station_id': 'ST-001',
      'station_name': 'Volt Haven Whitefield',
      'station_type': 'public',
      'status': status,
      'billing_mode': 'wallet',
      'elapsed_seconds': 75,
      'kwh_metered': 1.25,
      'kwh_delivered': 1.25,
      'meter_source': 'simulated',
      'meter_label': 'Estimated (demo metering)',
      'is_estimated': true,
      'charger_kw': 50.0,
      'effective_kw': 50.0,
      'price_per_kwh': 18.0,
      'price_per_kwh_paise': 1800,
      'cost_so_far_paise': costPaise,
      'rate_paise_per_second': 25.0,
      'reserved_paise': 10000,
      'hold_remaining_paise': 9500,
      'wallet_balance_paise': balPaise,
      'available_balance_paise': balPaise,
      'session_due_paise': 0,
      'minutes_of_balance_left': warning == 'low_balance' ? 1.8 : 10.5,
      'warning': warning,
      'auto_stop_pending': autoStopPending,
      'can_continue': warning != 'low_balance',
      'stop_reason': stopReason,
      'payment_status': status == 'COMPLETED' ? 'PAID_WALLET' : 'UNPAID',
      'show_platform_fee': showPlatformFee,
      'platform_fee_paise': showPlatformFee ? 125 : null,
      'co2_saved_kg': 0.88,
      'green_credits_awarded': 13,
      'balance_after_paise': balPaise,
      'ledger': [],
    };

Widget _wrapScreen(_MockBillingApi api) {
  return MultiProvider(
    providers: [
      ChangeNotifierProvider<WalletProvider>(
        create: (_) => WalletProvider(api: api),
      ),
      ChangeNotifierProxyProvider<WalletProvider, LiveSessionProvider>(
        create: (ctx) => LiveSessionProvider(
          api: api,
          walletProvider: ctx.read<WalletProvider>(),
        ),
        update: (_, wp, prev) =>
            prev ?? LiveSessionProvider(api: api, walletProvider: wp),
      ),
      ChangeNotifierProvider<BookingProvider>(
        create: (_) => BookingProvider(api: api),
      ),
    ],
    child: const MaterialApp(
      home: LiveSessionScreen(sessionId: 'SES-12345678'),
    ),
  );
}

void main() {
  GoogleFonts.config.allowRuntimeFetching = false;

  testWidgets('LiveSessionScreen renders running state with Estimated badge & controls', (tester) async {
    final api = _MockBillingApi(
      liveResponse: _sampleSession(status: 'CHARGING', balPaise: 9500, costPaise: 500),
      walletResponse: _sampleWallet(balPaise: 9500, inProgress: true),
    );
    await tester.pumpWidget(_wrapScreen(api));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 50));

    expect(find.text('CHARGING LIVE'), findsOneWidget);
    expect(find.text('Estimated (demo metering)'), findsOneWidget);
    expect(find.textContaining('95.00'), findsWidgets);
    expect(find.text('Add Money'), findsOneWidget);
    expect(find.text('Stop'), findsOneWidget);

    await tester.pumpWidget(const SizedBox.shrink());
    await tester.pump();
  });

  testWidgets('LiveSessionScreen shows low-balance warning banner cleanly', (tester) async {
    final api = _MockBillingApi(
      liveResponse: _sampleSession(
        status: 'CHARGING',
        balPaise: 150,
        costPaise: 1850,
        warning: 'low_balance',
        autoStopPending: true,
      ),
      walletResponse: _sampleWallet(balPaise: 150, inProgress: true),
    );
    await tester.pumpWidget(_wrapScreen(api));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 50));

    expect(find.textContaining('auto-stop imminent'), findsOneWidget);
    expect(find.text('Add Money'), findsWidgets);

    await tester.pumpWidget(const SizedBox.shrink());
    await tester.pump();
  });

  testWidgets('LiveSessionScreen displays auto-stopped wallet exhausted dialog with Top-up & Resume', (tester) async {
    final api = _MockBillingApi(
      liveResponse: _sampleSession(
        status: 'COMPLETED',
        balPaise: 0,
        costPaise: 2000,
        stopReason: 'wallet_exhausted',
      ),
      walletResponse: _sampleWallet(balPaise: 0),
    );
    await tester.pumpWidget(_wrapScreen(api));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 100));

    expect(find.text('Charging stopped: wallet balance finished'), findsWidgets);
    expect(find.text('Top-up'), findsOneWidget);
    expect(find.text('Resume'), findsOneWidget);
  });

  testWidgets('LiveSessionScreen shows completed summary with CO2 & Green Credits', (tester) async {
    final api = _MockBillingApi(
      liveResponse: _sampleSession(
        status: 'COMPLETED',
        balPaise: 8000,
        costPaise: 2500,
        stopReason: 'driver_stop',
        showPlatformFee: true,
      ),
      walletResponse: _sampleWallet(balPaise: 8000),
    );
    await tester.pumpWidget(_wrapScreen(api));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 50));

    expect(find.text('Session Completed'), findsOneWidget);
    expect(find.text('+13 credits'), findsOneWidget);
    expect(find.text('0.88 kg'), findsOneWidget);
    expect(find.text('Platform Fee'), findsOneWidget);
    expect(find.text('Rate Station'), findsOneWidget);
  });
}
