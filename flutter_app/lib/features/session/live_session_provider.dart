import 'dart:async';

import 'package:flutter/services.dart';
import 'package:flutter/widgets.dart';

import '../../core/api/volt_api.dart';
import '../wallet/wallet_models.dart';
import '../wallet/wallet_provider.dart';

class LiveSessionProvider extends ChangeNotifier with WidgetsBindingObserver {
  final VoltApi api;
  final WalletProvider walletProvider;
  static const MethodChannel _notifChannel = MethodChannel('voltroute/local_notifications');

  LiveSessionModel? _session;
  bool _loading = false;
  String? _error;
  Timer? _pollTimer;
  Timer? _visualTimer;
  DateTime _lastSyncAt = DateTime.now();
  bool _observerAttached = false;
  String? _autoStopDialogShownForSessionId;

  LiveSessionProvider({
    required this.api,
    required this.walletProvider,
  }) {
    WidgetsBinding.instance.addObserver(this);
    _observerAttached = true;
  }

  LiveSessionModel? get session => _session;
  bool get loading => _loading;
  String? get error => _error;
  bool get hasActiveCharging => _session?.isCharging ?? false;

  int get animatedBalancePaise {
    final s = _session;
    if (s == null) return walletProvider.summary?.availableBalancePaise ?? 0;
    if (!s.isCharging) return s.walletBalancePaise;
    final dt = DateTime.now().difference(_lastSyncAt).inMilliseconds / 1000.0;
    final delta = (s.ratePaisePerSecond * dt).round();
    final val = s.walletBalancePaise - delta;
    return val < 0 ? 0 : val;
  }

  int get animatedCostPaise {
    final s = _session;
    if (s == null) return 0;
    if (!s.isCharging) return s.costSoFarPaise;
    final dt = DateTime.now().difference(_lastSyncAt).inMilliseconds / 1000.0;
    final delta = (s.ratePaisePerSecond * dt).round();
    return s.costSoFarPaise + delta;
  }

  int get animatedElapsedSeconds {
    final s = _session;
    if (s == null) return 0;
    if (!s.isCharging) return s.elapsedSeconds;
    return s.elapsedSeconds + DateTime.now().difference(_lastSyncAt).inSeconds;
  }

  bool get shouldPromptAutoStopDialog {
    final s = _session;
    return s != null &&
        s.isWalletExhaustedStop &&
        _autoStopDialogShownForSessionId != s.sessionId;
  }

  void markAutoStopDialogShown(String sessionId) {
    _autoStopDialogShownForSessionId = sessionId;
  }

  void clearSession() {
    _pollTimer?.cancel();
    _pollTimer = null;
    _visualTimer?.cancel();
    _visualTimer = null;
    _session = null;
    _error = null;
    _cancelLocalOngoingNotification();
    notifyListeners();
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    // Re-sync strictly from backend when returning from background (never trust local timers for billing)
    if (state == AppLifecycleState.resumed && (_session?.isCharging ?? false)) {
      syncActiveOrCurrent();
    }
  }

  void _syncTimersAndNotification() {
    final s = _session;
    if (s != null && s.isCharging) {
      _pollTimer ??= Timer.periodic(const Duration(seconds: 5), (_) {
        fetchLive(s.sessionId, silent: true);
      });
      _visualTimer ??= Timer.periodic(const Duration(seconds: 1), (_) {
        notifyListeners();
      });
      _showLocalOngoingNotification(s);
    } else {
      _pollTimer?.cancel();
      _pollTimer = null;
      _visualTimer?.cancel();
      _visualTimer = null;
      _cancelLocalOngoingNotification();
      if (s != null && s.isWalletExhaustedStop) {
        _showAutoStopNotice(s);
      }
    }
  }

  Future<void> _showLocalOngoingNotification(LiveSessionModel s) async {
    try {
      await _notifChannel.invokeMethod('showOngoing', {
        'title': 'Charging Live · ${s.stationName}',
        'body':
            '${s.kwhMetered.toStringAsFixed(2)} kWh (${s.meterLabel}) · Cost ${formatInrFromPaise(s.costSoFarPaise)} · Bal ${formatInrFromPaise(s.walletBalancePaise)}',
      });
    } catch (_) {
      // Safe no-op on iOS/tests/missing plugin
    }
  }

  Future<void> _showAutoStopNotice(LiveSessionModel s) async {
    try {
      await _notifChannel.invokeMethod('showNotice', {
        'title': 'Charging stopped: wallet balance finished',
        'body': '${s.stationName} settled ${formatInrFromPaise(s.costSoFarPaise)}. Top up to resume.',
      });
    } catch (_) {}
  }

  Future<void> _cancelLocalOngoingNotification() async {
    try {
      await _notifChannel.invokeMethod('cancelOngoing');
    } catch (_) {}
  }

  Future<void> restoreActiveSession() async {
    try {
      final res = await api.fetchActiveSession();
      final data = res['session'] as Map<String, dynamic>?;
      if (res['active'] == true && data != null) {
        _session = LiveSessionModel.fromJson(data);
        _lastSyncAt = DateTime.now();
        _syncTimersAndNotification();
        notifyListeners();
      }
    } catch (_) {
      // Non-fatal on offline boot
    }
  }

  Future<void> syncActiveOrCurrent() async {
    final id = _session?.sessionId;
    if (id != null && id.isNotEmpty) {
      await fetchLive(id, silent: true);
    } else {
      await restoreActiveSession();
    }
    await walletProvider.syncWallet(silent: true);
  }

  Future<LiveSessionModel> activate({
    required String bookingId,
    required String activationCode,
  }) async {
    _loading = true;
    _error = null;
    notifyListeners();
    try {
      final json = await api.activateSession(
        bookingId: bookingId,
        activationCode: activationCode,
      );
      _session = LiveSessionModel.fromJson(json);
      _lastSyncAt = DateTime.now();
      _autoStopDialogShownForSessionId = null;
      _syncTimersAndNotification();
      await walletProvider.syncWallet(silent: true);
      return _session!;
    } catch (e) {
      _error = e.toString();
      rethrow;
    } finally {
      _loading = false;
      notifyListeners();
    }
  }

  Future<void> fetchLive(String sessionOrBookingId, {bool silent = false}) async {
    if (!silent) {
      _loading = true;
      _error = null;
      notifyListeners();
    }
    try {
      final json = await api.fetchLiveSession(sessionOrBookingId);
      _session = LiveSessionModel.fromJson(json);
      _lastSyncAt = DateTime.now();
      _error = null;
      _syncTimersAndNotification();
      if (_session?.isCompleted == true) {
        await walletProvider.syncWallet(silent: true);
      }
    } catch (e) {
      if (!silent) _error = e.toString();
    } finally {
      _loading = false;
      notifyListeners();
    }
  }

  Future<LiveSessionModel> stopCurrentSession() async {
    final id = _session?.sessionId;
    if (id == null || id.isEmpty) {
      throw StateError('No active session to stop');
    }
    _loading = true;
    notifyListeners();
    try {
      final json = await api.stopSession(id);
      _session = LiveSessionModel.fromJson(json);
      _lastSyncAt = DateTime.now();
      _syncTimersAndNotification();
      await walletProvider.syncWallet(silent: true);
      return _session!;
    } finally {
      _loading = false;
      notifyListeners();
    }
  }

  @override
  void dispose() {
    if (_observerAttached) {
      WidgetsBinding.instance.removeObserver(this);
    }
    _pollTimer?.cancel();
    _visualTimer?.cancel();
    super.dispose();
  }
}
