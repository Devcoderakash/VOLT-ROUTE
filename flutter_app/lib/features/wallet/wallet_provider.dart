import 'package:flutter/foundation.dart';

import '../../core/api/volt_api.dart';
import 'wallet_models.dart';

String formatInrFromPaise(int paise) => '₹${(paise / 100.0).toStringAsFixed(2)}';

class WalletProvider extends ChangeNotifier {
  final VoltApi api;

  WalletSummary? _summary;
  bool _loading = false;
  String? _error;

  WalletProvider({required this.api});

  WalletSummary? get summary => _summary;
  bool get loading => _loading;
  String? get error => _error;
  bool get hasInProgressCharge => _summary?.transactions.any((t) => t.inProgress) ?? false;

  void clearSession() {
    _summary = null;
    _error = null;
    notifyListeners();
  }

  Future<void> syncWallet({bool silent = false}) async {
    if (!silent) {
      _loading = true;
      _error = null;
      notifyListeners();
    }
    try {
      final json = await api.fetchWallet();
      _summary = WalletSummary.fromJson(json);
      _error = null;
    } catch (e) {
      if (!silent) _error = e.toString();
    } finally {
      _loading = false;
      notifyListeners();
    }
  }

  Future<WalletSummary> topupPaise(int amountPaise, {String? note}) async {
    final json = await api.topupWallet(amountPaise, note: note);
    _summary = WalletSummary.fromJson(json);
    notifyListeners();
    return _summary!;
  }
}
