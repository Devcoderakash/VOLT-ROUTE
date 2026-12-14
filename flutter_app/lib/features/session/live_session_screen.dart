import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../core/theme/volt_theme.dart';
import '../../shared/volt_widgets.dart';
import '../booking/booking_provider.dart';
import '../booking/rating_dialog.dart';
import '../wallet/wallet_models.dart';
import '../wallet/wallet_provider.dart';
import '../wallet/wallet_screen.dart';
import 'live_session_provider.dart';

class LiveSessionScreen extends StatefulWidget {
  final String? sessionId;
  final String? initialBookingId;
  final String? initialCode;

  const LiveSessionScreen({
    super.key,
    this.sessionId,
    this.initialBookingId,
    this.initialCode,
  });

  @override
  State<LiveSessionScreen> createState() => _LiveSessionScreenState();
}

class _LiveSessionScreenState extends State<LiveSessionScreen> {
  late final TextEditingController _bookingCtrl;
  late final TextEditingController _codeCtrl;
  bool _actBusy = false;

  @override
  void initState() {
    super.initState();
    _bookingCtrl = TextEditingController(text: widget.initialBookingId ?? '');
    _codeCtrl = TextEditingController(text: widget.initialCode ?? '');
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!mounted) return;
      final sp = context.read<LiveSessionProvider>();
      final wp = context.read<WalletProvider>();
      wp.syncWallet(silent: true);
      if (widget.sessionId != null && widget.sessionId!.isNotEmpty) {
        sp.fetchLive(widget.sessionId!);
      } else {
        sp.restoreActiveSession();
      }
    });
  }

  @override
  void dispose() {
    _bookingCtrl.dispose();
    _codeCtrl.dispose();
    super.dispose();
  }

  String _formatElapsed(int seconds) {
    final s = seconds < 0 ? 0 : seconds;
    final hh = s ~/ 3600;
    final mm = (s % 3600) ~/ 60;
    final ss = s % 60;
    if (hh > 0) {
      return '${hh.toString().padLeft(2, '0')}:${mm.toString().padLeft(2, '0')}:${ss.toString().padLeft(2, '0')}';
    }
    return '${mm.toString().padLeft(2, '0')}:${ss.toString().padLeft(2, '0')}';
  }

  String _stopReasonLabel(String? r) {
    switch (r) {
      case 'wallet_exhausted':
        return 'Charging stopped: wallet balance finished';
      case 'driver_stop':
        return 'Stopped by driver';
      case 'host_complete':
        return 'Completed by host';
      case 'target_kwh_reached':
        return 'Target energy reached';
      case 'booking_window_ended':
        return 'Booking window ended';
      case 'admin_force_stop':
        return 'Stopped by administrator';
      default:
        return 'Session settled';
    }
  }

  Future<void> _activate() async {
    final bid = _bookingCtrl.text.trim();
    final code = _codeCtrl.text.trim();
    if (bid.isEmpty || code.length != 6) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Enter Booking ID and 6-digit activation code')),
      );
      return;
    }
    setState(() => _actBusy = true);
    try {
      await context.read<LiveSessionProvider>().activate(bookingId: bid, activationCode: code);
      if (mounted) {
        context.read<BookingProvider>().syncBookings(silent: true);
      }
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(e.toString())));
      }
    } finally {
      if (mounted) setState(() => _actBusy = false);
    }
  }

  Future<void> _confirmAndStop(LiveSessionProvider lsp) async {
    final ok = await showConfirmDialog(
      context,
      title: 'Stop Charging?',
      message:
          'Charging will end now, settle ${formatInrFromPaise(lsp.animatedCostPaise)}, release any unused hold, and credit your Green Credits.',
      confirmLabel: 'Stop & Settle',
      destructive: true,
    );
    if (!ok || !mounted) return;
    try {
      await lsp.stopCurrentSession();
      if (mounted) {
        context.read<BookingProvider>().syncBookings(silent: true);
      }
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(e.toString())));
      }
    }
  }

  void _checkAndShowAutoStopDialog(LiveSessionProvider lsp) {
    if (!lsp.shouldPromptAutoStopDialog) return;
    final s = lsp.session!;
    lsp.markAutoStopDialogShown(s.sessionId);
    WidgetsBinding.instance.addPostFrameCallback((_) async {
      if (!mounted) return;
      await showDialog<void>(
        context: context,
        builder: (ctx) => AlertDialog(
          title: Text('Charging stopped: wallet balance finished', style: VoltTheme.display(size: 18)),
          content: Text(
            'Your wallet reached zero at ${s.stationName} after delivering ${s.kwhDelivered.toStringAsFixed(3)} kWh (${formatInrFromPaise(s.costSoFarPaise)}).\n\n'
            'Top up your wallet to continue or start a new charging session if your booking permits.',
            style: VoltTheme.body(size: 13.5, color: VoltColors.inkSecondary),
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.pop(ctx),
              child: const Text('Close'),
            ),
            OutlinedButton(
              onPressed: () async {
                Navigator.pop(ctx);
                final added = await showWalletTopupBottomSheet(context);
                if (added && mounted) {
                  final bp = context.read<BookingProvider>();
                  await bp.syncBookings(silent: true);
                  final hasReady = bp.bookings.any(
                    (b) => const {'CONFIRMED', 'ACCEPTED'}.contains(b.status) && (b.activationCode?.isNotEmpty ?? false),
                  );
                  if (mounted) {
                    ScaffoldMessenger.of(context).showSnackBar(
                      SnackBar(
                        content: Text(
                          hasReady
                              ? 'Wallet topped up! Tap Activate to resume with your ready booking.'
                              : 'Wallet topped up! Book a new slot from Home/Map to resume charging.',
                        ),
                      ),
                    );
                  }
                }
              },
              child: const Text('Top-up'),
            ),
            FilledButton(
              onPressed: () async {
                Navigator.pop(ctx);
                final bp = context.read<BookingProvider>();
                await bp.syncBookings(silent: true);
                if (!mounted) return;
                final ready = bp.bookings.where(
                  (b) => const {'CONFIRMED', 'ACCEPTED'}.contains(b.status) && (b.activationCode?.isNotEmpty ?? false),
                );
                if (ready.isEmpty) {
                  ScaffoldMessenger.of(context).showSnackBar(
                    const SnackBar(
                      content: Text('Booking already settled; reserve a new bay from Home or Map to resume.'),
                    ),
                  );
                  return;
                }
                final b = ready.first;
                _bookingCtrl.text = b.bookingId;
                _codeCtrl.text = b.activationCode!;
                await _activate();
              },
              child: const Text('Resume'),
            ),
          ],
        ),
      );
    });
  }

  @override
  Widget build(BuildContext context) {
    final lsp = context.watch<LiveSessionProvider>();
    final wp = context.watch<WalletProvider>();
    final s = lsp.session;
    _checkAndShowAutoStopDialog(lsp);

    return Scaffold(
      appBar: AppBar(
        title: Text(s != null ? s.stationName : 'Activate & Live Session'),
        actions: [
          TextButton.icon(
            onPressed: () => Navigator.push(
              context,
              MaterialPageRoute(builder: (_) => const WalletScreen()),
            ),
            icon: const Icon(Icons.account_balance_wallet_outlined, size: 17),
            label: Text(
              formatInrFromPaise(
                s != null && s.isCharging ? lsp.animatedBalancePaise : (wp.summary?.availableBalancePaise ?? 0),
              ),
              style: VoltTheme.body(size: 12.5, weight: FontWeight.w700, color: VoltColors.emeraldBright),
            ),
          ),
        ],
      ),
      body: ListView(
        padding: const EdgeInsets.fromLTRB(16, 12, 16, 32),
        children: [
          if (s == null) _buildActivateCard(wp),
          if (s != null && s.isCharging) _buildChargingView(lsp, s),
          if (s != null && s.isCompleted) _buildCompletedView(s),
        ],
      ),
    );
  }

  Widget _buildActivateCard(WalletProvider wp) {
    final bp = context.watch<BookingProvider>();
    final readyBookings = bp.bookings
        .where((b) => const {'CONFIRMED', 'ACCEPTED'}.contains(b.status))
        .toList();

    return Card(
      child: Padding(
        padding: const EdgeInsets.all(18),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text('Activate Charging Bay', style: VoltTheme.display(size: 20)),
            const SizedBox(height: 4),
            Text(
              'Enter your Booking ID & 6-digit code. Minimum wallet balance ${formatInrFromPaise(wp.summary?.minStartBalancePaise ?? 2000)} required.',
              style: VoltTheme.body(size: 13, color: VoltColors.inkMuted),
            ),
            if ((wp.summary?.availableBalancePaise ?? 0) < (wp.summary?.minStartBalancePaise ?? 2000)) ...[
              const SizedBox(height: 12),
              Container(
                padding: const EdgeInsets.all(12),
                decoration: BoxDecoration(
                  color: VoltColors.amberSoft,
                  borderRadius: BorderRadius.circular(12),
                  border: Border.all(color: VoltColors.amberBorder),
                ),
                child: Row(
                  children: [
                    Expanded(
                      child: Text(
                        'Wallet balance low (${formatInrFromPaise(wp.summary?.availableBalancePaise ?? 0)}).',
                        style: VoltTheme.body(size: 12.5, weight: FontWeight.w700, color: VoltColors.amber),
                      ),
                    ),
                    TextButton(
                      onPressed: () => showWalletTopupBottomSheet(context),
                      child: const Text('Add Money'),
                    ),
                  ],
                ),
              ),
            ],
            if (readyBookings.isNotEmpty) ...[
              const SizedBox(height: 12),
              Text('Ready Bookings', style: VoltTheme.body(size: 12, weight: FontWeight.w700)),
              const SizedBox(height: 6),
              Wrap(
                spacing: 8,
                runSpacing: 8,
                children: readyBookings.map((b) {
                  return ActionChip(
                    label: Text('${b.stationName} (${b.activationCode ?? 'Ready'})'),
                    onPressed: () {
                      _bookingCtrl.text = b.bookingId;
                      if (b.activationCode != null) _codeCtrl.text = b.activationCode!;
                    },
                  );
                }).toList(),
              ),
            ],
            const SizedBox(height: 14),
            TextField(
              controller: _bookingCtrl,
              decoration: const InputDecoration(labelText: 'Booking ID'),
            ),
            const SizedBox(height: 12),
            TextField(
              controller: _codeCtrl,
              keyboardType: TextInputType.number,
              maxLength: 6,
              decoration: const InputDecoration(labelText: '6-Digit Activation Code'),
            ),
            const SizedBox(height: 12),
            SizedBox(
              width: double.infinity,
              child: FilledButton.icon(
                onPressed: _actBusy ? null : _activate,
                icon: const Icon(Icons.bolt_rounded),
                label: Text(_actBusy ? 'Starting…' : 'Activate & Start Charging'),
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildChargingView(LiveSessionProvider lsp, LiveSessionModel s) {
    final pct = (s.minutesOfBalanceLeft / 15.0).clamp(0.05, 1.0);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        if (s.isLowBalance)
          Container(
            margin: const EdgeInsets.only(bottom: 12),
            padding: const EdgeInsets.all(14),
            decoration: BoxDecoration(
              color: VoltColors.emergencySoft,
              borderRadius: BorderRadius.circular(16),
              border: Border.all(color: VoltColors.emergencyBorder),
            ),
            child: Row(
              children: [
                const Icon(Icons.warning_amber_rounded, color: VoltColors.emergencyRed),
                const SizedBox(width: 10),
                Expanded(
                  child: Text(
                    s.autoStopPending
                        ? 'Low balance: auto-stop imminent unless topped up!'
                        : 'Low wallet balance (~${s.minutesOfBalanceLeft.toStringAsFixed(1)} min remaining).',
                    style: VoltTheme.body(size: 12.5, weight: FontWeight.w700, color: VoltColors.emergencyRed),
                  ),
                ),
                TextButton(
                  onPressed: () => showWalletTopupBottomSheet(context),
                  child: const Text('Add Money'),
                ),
              ],
            ),
          ),
        Container(
          padding: const EdgeInsets.all(18),
          decoration: BoxDecoration(
            color: VoltColors.darkCard,
            borderRadius: BorderRadius.circular(20),
          ),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Wrap(
                spacing: 8,
                runSpacing: 6,
                children: [
                  const VoltBadge(
                    label: 'CHARGING LIVE',
                    fg: Color(0xFF34D399),
                    bg: VoltColors.darkCardMuted,
                  ),
                  if (s.isEstimated)
                    VoltBadge(
                      label: s.meterLabel,
                      fg: const Color(0xFFFBBF24),
                      bg: VoltColors.darkCardMuted,
                    ),
                ],
              ),
              const SizedBox(height: 16),
              Text(
                'LIVE WALLET BALANCE',
                style: VoltTheme.body(size: 11, weight: FontWeight.w700, color: Colors.white60),
              ),
              const SizedBox(height: 4),
              Text(
                formatInrFromPaise(lsp.animatedBalancePaise),
                style: VoltTheme.display(size: 36, color: const Color(0xFF34D399)),
              ),
              const SizedBox(height: 2),
              Text(
                'Hold reserved: ${formatInrFromPaise(s.holdRemainingPaise)} · ₹${s.pricePerKwh.toStringAsFixed(2)}/kWh · ${s.effectiveKw} kW',
                style: VoltTheme.body(size: 12, color: Colors.white70),
              ),
              const SizedBox(height: 16),
              Row(
                children: [
                  Expanded(
                    child: _DarkMetric(
                      label: 'Elapsed',
                      value: _formatElapsed(lsp.animatedElapsedSeconds),
                    ),
                  ),
                  const SizedBox(width: 8),
                  Expanded(
                    child: _DarkMetric(
                      label: 'kWh',
                      value: s.kwhMetered.toStringAsFixed(3),
                    ),
                  ),
                  const SizedBox(width: 8),
                  Expanded(
                    child: _DarkMetric(
                      label: 'Cost So Far',
                      value: formatInrFromPaise(lsp.animatedCostPaise),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 16),
              Row(
                children: [
                  Text('Balance / time left', style: VoltTheme.body(size: 12, color: Colors.white70)),
                  const Spacer(),
                  Text(
                    '~${s.minutesOfBalanceLeft.toStringAsFixed(1)} min left',
                    style: VoltTheme.body(size: 12, weight: FontWeight.w700, color: const Color(0xFF34D399)),
                  ),
                ],
              ),
              const SizedBox(height: 6),
              ClipRRect(
                borderRadius: BorderRadius.circular(8),
                child: LinearProgressIndicator(
                  value: pct,
                  minHeight: 8,
                  backgroundColor: VoltColors.darkCardMuted,
                  color: s.isLowBalance ? VoltColors.emergencyRed : VoltColors.emerald,
                ),
              ),
              const SizedBox(height: 18),
              Row(
                children: [
                  Expanded(
                    child: OutlinedButton.icon(
                      onPressed: () => showWalletTopupBottomSheet(context),
                      style: OutlinedButton.styleFrom(
                        foregroundColor: Colors.white,
                        side: const BorderSide(color: VoltColors.darkCardBorder),
                      ),
                      icon: const Icon(Icons.add_rounded, size: 18),
                      label: const Text('Add Money'),
                    ),
                  ),
                  const SizedBox(width: 10),
                  Expanded(
                    child: FilledButton.icon(
                      onPressed: () => _confirmAndStop(lsp),
                      style: FilledButton.styleFrom(backgroundColor: VoltColors.emergencyRed),
                      icon: const Icon(Icons.stop_rounded, size: 18),
                      label: const Text('Stop'),
                    ),
                  ),
                ],
              ),
            ],
          ),
        ),
      ],
    );
  }

  Widget _buildCompletedView(LiveSessionModel s) {
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(18),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                const Icon(Icons.check_circle_rounded, color: VoltColors.emeraldBright, size: 28),
                const SizedBox(width: 10),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text('Session Completed', style: VoltTheme.display(size: 20)),
                      Text(
                        _stopReasonLabel(s.stopReason),
                        style: VoltTheme.body(size: 12.5, color: VoltColors.inkMuted),
                      ),
                    ],
                  ),
                ),
              ],
            ),
            const SizedBox(height: 16),
            _SummaryRow(label: 'Energy Delivered', value: '${s.kwhDelivered.toStringAsFixed(3)} kWh (${s.isEstimated ? s.meterLabel : 'Verified'})'),
            _SummaryRow(label: 'Final Amount', value: formatInrFromPaise(s.costSoFarPaise)),
            if (s.showPlatformFee && s.platformFeePaise != null)
              _SummaryRow(label: 'Platform Fee', value: formatInrFromPaise(s.platformFeePaise!)),
            _SummaryRow(label: 'Wallet Balance After', value: formatInrFromPaise(s.balanceAfterPaise)),
            _SummaryRow(label: 'CO₂ Saved (estimated)', value: '${s.co2SavedKg.toStringAsFixed(2)} kg'),
            _SummaryRow(label: 'Green Credits Earned', value: '+${s.greenCreditsAwarded} credits'),
            const SizedBox(height: 16),
            Row(
              children: [
                Expanded(
                  child: OutlinedButton(
                    onPressed: () => Navigator.push(
                      context,
                      MaterialPageRoute(builder: (_) => const WalletScreen()),
                    ),
                    child: const Text('Wallet History'),
                  ),
                ),
                const SizedBox(width: 10),
                Expanded(
                  child: FilledButton.icon(
                    onPressed: () => showRatingDialog(
                      context,
                      stationId: s.stationId,
                      stationName: s.stationName,
                      bookingId: s.bookingId,
                    ),
                    icon: const Icon(Icons.star_outline_rounded, size: 18),
                    label: const Text('Rate Station'),
                  ),
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }
}

class _DarkMetric extends StatelessWidget {
  final String label;
  final String value;

  const _DarkMetric({required this.label, required this.value});

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(10),
      decoration: BoxDecoration(
        color: VoltColors.darkCardMuted,
        borderRadius: BorderRadius.circular(12),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(label, style: VoltTheme.body(size: 10.5, color: Colors.white60)),
          const SizedBox(height: 2),
          Text(value, style: VoltTheme.display(size: 15.5, color: Colors.white)),
        ],
      ),
    );
  }
}

class _SummaryRow extends StatelessWidget {
  final String label;
  final String value;

  const _SummaryRow({required this.label, required this.value});

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 6),
      child: Row(
        children: [
          Text(label, style: VoltTheme.body(size: 13, color: VoltColors.inkMuted)),
          const Spacer(),
          Text(value, style: VoltTheme.body(size: 13.5, weight: FontWeight.w700, color: VoltColors.ink)),
        ],
      ),
    );
  }
}
