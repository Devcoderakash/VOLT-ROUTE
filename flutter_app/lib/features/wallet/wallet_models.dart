class SessionLedgerRow {
  final int minuteBucket;
  final double kwhDelta;
  final int amountPaise;
  final int tickCount;

  const SessionLedgerRow({
    required this.minuteBucket,
    required this.kwhDelta,
    required this.amountPaise,
    required this.tickCount,
  });

  factory SessionLedgerRow.fromJson(Map<String, dynamic> j) => SessionLedgerRow(
        minuteBucket: (j['minute_bucket'] as num? ?? 0).toInt(),
        kwhDelta: (j['kwh_delta'] as num? ?? 0).toDouble(),
        amountPaise: (j['amount_paise'] as num? ?? 0).toInt(),
        tickCount: (j['tick_count'] as num? ?? 1).toInt(),
      );
}

class WalletTx {
  final String txId;
  final String txType;
  final String direction;
  final int amountPaise;
  final int balanceAfterPaise;
  final String? sessionId;
  final String? stationId;
  final String? stationName;
  final String description;
  final String createdAt;
  final bool inProgress;
  final String displayStatus;
  final double? kwhDelivered;
  final double? kwhMetered;
  final double? co2SavedKg;
  final int? greenCreditsAwarded;
  final List<SessionLedgerRow> ledger;

  const WalletTx({
    required this.txId,
    required this.txType,
    required this.direction,
    required this.amountPaise,
    required this.balanceAfterPaise,
    this.sessionId,
    this.stationId,
    this.stationName,
    required this.description,
    required this.createdAt,
    this.inProgress = false,
    this.displayStatus = 'SETTLED',
    this.kwhDelivered,
    this.kwhMetered,
    this.co2SavedKg,
    this.greenCreditsAwarded,
    this.ledger = const [],
  });

  factory WalletTx.fromJson(Map<String, dynamic> j) => WalletTx(
        txId: j['tx_id'] as String? ?? '',
        txType: j['tx_type'] as String? ?? '',
        direction: j['direction'] as String? ?? 'debit',
        amountPaise: (j['amount_paise'] as num? ?? 0).toInt(),
        balanceAfterPaise: (j['balance_after_paise'] as num? ?? 0).toInt(),
        sessionId: j['session_id'] as String?,
        stationId: j['station_id'] as String?,
        stationName: j['station_name'] as String?,
        description: j['description'] as String? ?? '',
        createdAt: j['created_at'] as String? ?? '',
        inProgress: j['in_progress'] == true,
        displayStatus: j['display_status'] as String? ?? 'SETTLED',
        kwhDelivered: (j['kwh_delivered'] as num?)?.toDouble(),
        kwhMetered: (j['kwh_metered'] as num?)?.toDouble(),
        co2SavedKg: (j['co2_saved_kg'] as num?)?.toDouble(),
        greenCreditsAwarded: (j['green_credits_awarded'] as num?)?.toInt(),
        ledger: (j['ledger'] as List<dynamic>? ?? [])
            .map((e) => SessionLedgerRow.fromJson(e as Map<String, dynamic>))
            .toList(),
      );
}

class WalletSummary {
  final String walletMode;
  final bool simulated;
  final int balancePaise;
  final int activeHoldPaise;
  final int availableBalancePaise;
  final int sessionDuePaise;
  final int greenCredits;
  final int minStartBalancePaise;
  final int preauthHoldPaise;
  final List<WalletTx> transactions;

  const WalletSummary({
    this.walletMode = 'simulated',
    this.simulated = true,
    this.balancePaise = 0,
    this.activeHoldPaise = 0,
    this.availableBalancePaise = 0,
    this.sessionDuePaise = 0,
    this.greenCredits = 0,
    this.minStartBalancePaise = 2000,
    this.preauthHoldPaise = 20000,
    this.transactions = const [],
  });

  factory WalletSummary.fromJson(Map<String, dynamic> j) => WalletSummary(
        walletMode: j['wallet_mode'] as String? ?? 'simulated',
        simulated: j['simulated'] as bool? ?? true,
        balancePaise: (j['balance_paise'] as num? ?? 0).toInt(),
        activeHoldPaise: (j['active_hold_paise'] as num? ?? 0).toInt(),
        availableBalancePaise: (j['available_balance_paise'] as num? ?? 0).toInt(),
        sessionDuePaise: (j['session_due_paise'] as num? ?? 0).toInt(),
        greenCredits: (j['green_credits'] as num? ?? 0).toInt(),
        minStartBalancePaise: (j['min_start_balance_paise'] as num? ?? 2000).toInt(),
        preauthHoldPaise: (j['preauth_hold_paise'] as num? ?? 20000).toInt(),
        transactions: (j['transactions'] as List<dynamic>? ?? [])
            .map((e) => WalletTx.fromJson(e as Map<String, dynamic>))
            .toList(),
      );
}

class LiveSessionModel {
  final String sessionId;
  final String bookingId;
  final String stationId;
  final String stationName;
  final String stationType;
  final String status;
  final String billingMode;
  final int elapsedSeconds;
  final double kwhMetered;
  final double kwhDelivered;
  final String meterSource;
  final String meterLabel;
  final bool isEstimated;
  final double chargerKw;
  final double vehicleMaxKw;
  final double effectiveKw;
  final double pricePerKwh;
  final int pricePerKwhPaise;
  final int costSoFarPaise;
  final double ratePaisePerSecond;
  final int reservedPaise;
  final int holdRemainingPaise;
  final int walletBalancePaise;
  final int availableBalancePaise;
  final int sessionDuePaise;
  final double minutesOfBalanceLeft;
  final String? warning;
  final bool autoStopPending;
  final bool canContinue;
  final String? stopReason;
  final String paymentStatus;
  final bool showPlatformFee;
  final int? platformFeePaise;
  final double co2SavedKg;
  final int greenCreditsAwarded;
  final int balanceAfterPaise;
  final List<SessionLedgerRow> ledger;

  const LiveSessionModel({
    required this.sessionId,
    required this.bookingId,
    required this.stationId,
    required this.stationName,
    this.stationType = 'public',
    required this.status,
    this.billingMode = 'wallet',
    this.elapsedSeconds = 0,
    this.kwhMetered = 0.0,
    this.kwhDelivered = 0.0,
    this.meterSource = 'simulated',
    this.meterLabel = 'Estimated (demo metering)',
    this.isEstimated = true,
    this.chargerKw = 7.4,
    this.vehicleMaxKw = 0.0,
    this.effectiveKw = 7.4,
    this.pricePerKwh = 18.0,
    this.pricePerKwhPaise = 1800,
    this.costSoFarPaise = 0,
    this.ratePaisePerSecond = 0.0,
    this.reservedPaise = 0,
    this.holdRemainingPaise = 0,
    this.walletBalancePaise = 0,
    this.availableBalancePaise = 0,
    this.sessionDuePaise = 0,
    this.minutesOfBalanceLeft = 0.0,
    this.warning,
    this.autoStopPending = false,
    this.canContinue = true,
    this.stopReason,
    this.paymentStatus = 'UNPAID',
    this.showPlatformFee = false,
    this.platformFeePaise,
    this.co2SavedKg = 0.0,
    this.greenCreditsAwarded = 0,
    this.balanceAfterPaise = 0,
    this.ledger = const [],
  });

  bool get isCharging => status == 'CHARGING';
  bool get isCompleted => status == 'COMPLETED';
  bool get isLowBalance => warning == 'low_balance';
  bool get isWalletExhaustedStop => isCompleted && stopReason == 'wallet_exhausted';

  factory LiveSessionModel.fromJson(Map<String, dynamic> j) => LiveSessionModel(
        sessionId: j['session_id'] as String? ?? '',
        bookingId: j['booking_id'] as String? ?? '',
        stationId: j['station_id'] as String? ?? '',
        stationName: j['station_name'] as String? ?? 'Charging Station',
        stationType: j['station_type'] as String? ?? 'public',
        status: j['status'] as String? ?? 'READY',
        billingMode: j['billing_mode'] as String? ?? 'wallet',
        elapsedSeconds: (j['elapsed_seconds'] as num? ?? 0).toInt(),
        kwhMetered: (j['kwh_metered'] as num? ?? 0).toDouble(),
        kwhDelivered: (j['kwh_delivered'] as num? ?? 0).toDouble(),
        meterSource: j['meter_source'] as String? ?? 'simulated',
        meterLabel: j['meter_label'] as String? ?? 'Estimated (demo metering)',
        isEstimated: j['is_estimated'] as bool? ?? true,
        chargerKw: (j['charger_kw'] as num? ?? 7.4).toDouble(),
        vehicleMaxKw: (j['vehicle_max_kw'] as num? ?? 0).toDouble(),
        effectiveKw: (j['effective_kw'] as num? ?? 7.4).toDouble(),
        pricePerKwh: (j['price_per_kwh'] as num? ?? 18.0).toDouble(),
        pricePerKwhPaise: (j['price_per_kwh_paise'] as num? ?? 1800).toInt(),
        costSoFarPaise: (j['cost_so_far_paise'] as num? ?? 0).toInt(),
        ratePaisePerSecond: (j['rate_paise_per_second'] as num? ?? 0).toDouble(),
        reservedPaise: (j['reserved_paise'] as num? ?? 0).toInt(),
        holdRemainingPaise: (j['hold_remaining_paise'] as num? ?? 0).toInt(),
        walletBalancePaise: (j['wallet_balance_paise'] as num? ?? 0).toInt(),
        availableBalancePaise: (j['available_balance_paise'] as num? ?? 0).toInt(),
        sessionDuePaise: (j['session_due_paise'] as num? ?? 0).toInt(),
        minutesOfBalanceLeft: (j['minutes_of_balance_left'] as num? ?? 0).toDouble(),
        warning: j['warning'] as String?,
        autoStopPending: j['auto_stop_pending'] == true,
        canContinue: j['can_continue'] as bool? ?? true,
        stopReason: j['stop_reason'] as String?,
        paymentStatus: j['payment_status'] as String? ?? 'UNPAID',
        showPlatformFee: j['show_platform_fee'] == true,
        platformFeePaise: (j['platform_fee_paise'] as num?)?.toInt(),
        co2SavedKg: (j['co2_saved_kg'] as num? ?? 0).toDouble(),
        greenCreditsAwarded: (j['green_credits_awarded'] as num? ?? 0).toInt(),
        balanceAfterPaise: (j['balance_after_paise'] as num? ?? 0).toInt(),
        ledger: (j['ledger'] as List<dynamic>? ?? [])
            .map((e) => SessionLedgerRow.fromJson(e as Map<String, dynamic>))
            .toList(),
      );
}
