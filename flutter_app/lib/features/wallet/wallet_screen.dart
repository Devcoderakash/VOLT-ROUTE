import 'dart:async';

import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../core/theme/volt_theme.dart';
import '../../shared/empty_error_view.dart';
import '../../shared/skeletons.dart';
import '../session/live_session_provider.dart';
import '../session/live_session_screen.dart';
import 'wallet_models.dart';
import 'wallet_provider.dart';

Future<bool> showWalletTopupBottomSheet(BuildContext context) async {
  final ctrl = TextEditingController(text: '100');
  bool busy = false;
  bool added = false;

  await showModalBottomSheet<void>(
    context: context,
    isScrollControlled: true,
    useSafeArea: true,
    builder: (ctx) => StatefulBuilder(
      builder: (ctx, setModalState) {
        Future<void> runTopup(int rupees) async {
          if (rupees < 1 || rupees > 20000) {
            ScaffoldMessenger.of(context).showSnackBar(
              const SnackBar(content: Text('Enter between ₹1 and ₹20,000')),
            );
            return;
          }
          setModalState(() => busy = true);
          try {
            await context.read<WalletProvider>().topupPaise(rupees * 100);
            if (context.mounted) {
              await context.read<LiveSessionProvider>().syncActiveOrCurrent();
            }
            added = true;
            if (ctx.mounted) Navigator.pop(ctx);
            if (context.mounted) {
              ScaffoldMessenger.of(context).showSnackBar(
                SnackBar(content: Text('Added ₹$rupees (Simulated, no real charge)')),
              );
            }
          } catch (e) {
            if (context.mounted) {
              ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(e.toString())));
            }
          } finally {
            if (ctx.mounted) setModalState(() => busy = false);
          }
        }

        return Padding(
          padding: EdgeInsets.fromLTRB(
            20,
            20,
            20,
            MediaQuery.of(ctx).viewInsets.bottom + 20,
          ),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text('Add Money (Simulated)', style: VoltTheme.display(size: 20)),
              const SizedBox(height: 4),
              Text(
                'Demo top-up adds simulated funds instantly. Real money requires Razorpay webhooks.',
                style: VoltTheme.body(size: 12.5, color: VoltColors.inkMuted),
              ),
              const SizedBox(height: 14),
              Wrap(
                spacing: 8,
                runSpacing: 8,
                children: [50, 100, 250, 500].map((amt) {
                  return ActionChip(
                    label: Text('+₹$amt'),
                    onPressed: busy ? null : () => runTopup(amt),
                  );
                }).toList(),
              ),
              const SizedBox(height: 14),
              TextField(
                controller: ctrl,
                keyboardType: TextInputType.number,
                decoration: const InputDecoration(
                  labelText: 'Custom Amount (₹)',
                  prefixText: '₹ ',
                ),
              ),
              const SizedBox(height: 16),
              SizedBox(
                width: double.infinity,
                child: FilledButton(
                  onPressed: busy
                      ? null
                      : () => runTopup(int.tryParse(ctrl.text.trim()) ?? 0),
                  child: Text(busy ? 'Adding…' : 'Add to Wallet'),
                ),
              ),
            ],
          ),
        );
      },
    ),
  );
  ctrl.dispose();
  return added;
}

class WalletScreen extends StatefulWidget {
  const WalletScreen({super.key});

  @override
  State<WalletScreen> createState() => _WalletScreenState();
}

class _WalletScreenState extends State<WalletScreen> {
  Timer? _pollTimer;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      context.read<WalletProvider>().syncWallet();
    });
    _pollTimer = Timer.periodic(const Duration(seconds: 6), (_) {
      if (!mounted) return;
      final wp = context.read<WalletProvider>();
      if (wp.hasInProgressCharge) {
        wp.syncWallet(silent: true);
      }
    });
  }

  @override
  void dispose() {
    _pollTimer?.cancel();
    super.dispose();
  }

  void _showBreakdown(WalletTx tx) {
    showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      useSafeArea: true,
      builder: (ctx) => Padding(
        padding: const EdgeInsets.all(20),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(tx.stationName ?? 'Charging Breakdown', style: VoltTheme.display(size: 19)),
            const SizedBox(height: 4),
            Text(
              'Session ${tx.sessionId ?? ''} · ${tx.displayStatus}',
              style: VoltTheme.body(size: 12.5, color: VoltColors.inkMuted),
            ),
            const SizedBox(height: 12),
            Row(
              children: [
                Expanded(
                  child: _MiniTile(
                    label: 'Billed',
                    value: formatInrFromPaise(tx.amountPaise),
                  ),
                ),
                const SizedBox(width: 10),
                Expanded(
                  child: _MiniTile(
                    label: 'Energy',
                    value: '${(tx.kwhDelivered ?? tx.kwhMetered ?? 0).toStringAsFixed(3)} kWh',
                  ),
                ),
              ],
            ),
            if ((tx.co2SavedKg ?? 0) > 0 || (tx.greenCreditsAwarded ?? 0) > 0) ...[
              const SizedBox(height: 10),
              Row(
                children: [
                  Expanded(
                    child: _MiniTile(
                      label: 'CO₂ Saved (est.)',
                      value: '${(tx.co2SavedKg ?? 0).toStringAsFixed(2)} kg',
                    ),
                  ),
                  const SizedBox(width: 10),
                  Expanded(
                    child: _MiniTile(
                      label: 'Green Credits',
                      value: '+${tx.greenCreditsAwarded ?? 0}',
                    ),
                  ),
                ],
              ),
            ],
            if (tx.ledger.isNotEmpty) ...[
              const SizedBox(height: 14),
              Text('Per-Minute Ledger', style: VoltTheme.display(size: 15)),
              const SizedBox(height: 6),
              ConstrainedBox(
                constraints: const BoxConstraints(maxHeight: 180),
                child: ListView.separated(
                  shrinkWrap: true,
                  itemCount: tx.ledger.length,
                  separatorBuilder: (_, _) => const Divider(height: 1),
                  itemBuilder: (_, i) {
                    final row = tx.ledger[i];
                    return Padding(
                      padding: const EdgeInsets.symmetric(vertical: 8),
                      child: Row(
                        children: [
                          Text('Min ${row.minuteBucket + 1} (${row.tickCount} ticks)'),
                          const Spacer(),
                          Text(
                            '${row.kwhDelta.toStringAsFixed(4)} kWh · ${formatInrFromPaise(row.amountPaise)}',
                            style: VoltTheme.body(weight: FontWeight.w700, color: VoltColors.ink),
                          ),
                        ],
                      ),
                    );
                  },
                ),
              ),
            ],
            const SizedBox(height: 14),
            if (tx.inProgress && tx.sessionId != null)
              SizedBox(
                width: double.infinity,
                child: FilledButton.icon(
                  onPressed: () {
                    Navigator.pop(ctx);
                    Navigator.push(
                      context,
                      MaterialPageRoute(builder: (_) => LiveSessionScreen(sessionId: tx.sessionId)),
                    );
                  },
                  icon: const Icon(Icons.bolt_rounded),
                  label: const Text('Open Live Session'),
                ),
              ),
          ],
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final wp = context.watch<WalletProvider>();
    final sum = wp.summary;

    return Scaffold(
      appBar: AppBar(title: const Text('Charging Wallet')),
      body: wp.loading && sum == null
          ? ListView(
              padding: const EdgeInsets.all(16),
              children: const [StationCardSkeletonList(count: 3)],
            )
          : wp.error != null && sum == null
              ? Padding(
                  padding: const EdgeInsets.all(20),
                  child: EmptyErrorView(
                    icon: Icons.error_outline_rounded,
                    title: 'Wallet unavailable',
                    subtitle: wp.error!,
                    isError: true,
                    actionLabel: 'Retry',
                    onAction: wp.syncWallet,
                  ),
                )
              : RefreshIndicator(
                  onRefresh: () => wp.syncWallet(),
                  child: ListView(
                    padding: const EdgeInsets.fromLTRB(16, 12, 16, 32),
                    children: [
                      Container(
                        padding: const EdgeInsets.all(18),
                        decoration: BoxDecoration(
                          color: VoltColors.darkCard,
                          borderRadius: BorderRadius.circular(20),
                        ),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              'AVAILABLE WALLET BALANCE (SIMULATED)',
                              style: VoltTheme.body(size: 11, weight: FontWeight.w700, color: Colors.white60),
                            ),
                            const SizedBox(height: 6),
                            Text(
                              formatInrFromPaise(sum?.availableBalancePaise ?? 0),
                              style: VoltTheme.display(size: 32, color: Colors.white),
                            ),
                            const SizedBox(height: 6),
                            Text(
                              'Total: ${formatInrFromPaise(sum?.balancePaise ?? 0)} · Active Hold: ${formatInrFromPaise(sum?.activeHoldPaise ?? 0)}',
                              style: VoltTheme.body(size: 12.5, color: Colors.white70),
                            ),
                            const SizedBox(height: 14),
                            Row(
                              children: [
                                Expanded(
                                  child: FilledButton.icon(
                                    onPressed: () => showWalletTopupBottomSheet(context),
                                    icon: const Icon(Icons.add_rounded, size: 18),
                                    label: const Text('Add Money'),
                                  ),
                                ),
                                const SizedBox(width: 10),
                                Container(
                                  padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 14),
                                  decoration: BoxDecoration(
                                    color: VoltColors.darkCardMuted,
                                    borderRadius: BorderRadius.circular(14),
                                  ),
                                  child: Row(
                                    children: [
                                      const Icon(Icons.eco_rounded, size: 16, color: Color(0xFF34D399)),
                                      const SizedBox(width: 6),
                                      Text(
                                        '${sum?.greenCredits ?? 0} credits',
                                        style: VoltTheme.body(size: 13, weight: FontWeight.w700, color: Colors.white),
                                      ),
                                    ],
                                  ),
                                ),
                              ],
                            ),
                          ],
                        ),
                      ),
                      const SizedBox(height: 12),
                      Container(
                        padding: const EdgeInsets.all(12),
                        decoration: BoxDecoration(
                          color: VoltColors.publicBlueSoft,
                          borderRadius: BorderRadius.circular(14),
                          border: Border.all(color: VoltColors.publicBlueBorder),
                        ),
                        child: Text(
                          'Simulated Wallet: top-ups add demo balance with no real bank charge. Live per-kWh deductions update every few seconds while charging.',
                          style: VoltTheme.body(size: 12, color: VoltColors.publicBlue),
                        ),
                      ),
                      if ((sum?.sessionDuePaise ?? 0) > 0) ...[
                        const SizedBox(height: 12),
                        Container(
                          padding: const EdgeInsets.all(14),
                          decoration: BoxDecoration(
                            color: VoltColors.emergencySoft,
                            borderRadius: BorderRadius.circular(14),
                            border: Border.all(color: VoltColors.emergencyBorder),
                          ),
                          child: Row(
                            children: [
                              const Icon(Icons.warning_amber_rounded, color: VoltColors.emergencyRed),
                              const SizedBox(width: 10),
                              Expanded(
                                child: Text(
                                  'Shortfall due: ${formatInrFromPaise(sum!.sessionDuePaise)}. Top up to start your next session.',
                                  style: VoltTheme.body(
                                    size: 12.5,
                                    weight: FontWeight.w700,
                                    color: VoltColors.emergencyRed,
                                  ),
                                ),
                              ),
                            ],
                          ),
                        ),
                      ],
                      const SizedBox(height: 18),
                      Text('Recent Activity', style: VoltTheme.display(size: 17)),
                      const SizedBox(height: 10),
                      if ((sum?.transactions ?? []).isEmpty)
                        Card(
                          child: Padding(
                            padding: const EdgeInsets.all(20),
                            child: Text(
                              'No wallet transactions yet. Add ₹100 to try live charging.',
                              style: VoltTheme.body(size: 13, color: VoltColors.inkMuted),
                            ),
                          ),
                        )
                      else
                        ...sum!.transactions.map((tx) {
                          final isCredit = tx.direction == 'credit';
                          final isInfo = tx.direction == 'hold' || tx.direction == 'info';
                          final canOpen = tx.txType == 'charge';
                          return Card(
                            margin: const EdgeInsets.only(bottom: 8),
                            child: ListTile(
                              onTap: canOpen ? () => _showBreakdown(tx) : null,
                              leading: CircleAvatar(
                                backgroundColor: tx.inProgress
                                    ? VoltColors.emeraldSoft
                                    : isCredit
                                        ? VoltColors.emeraldSoft
                                        : VoltColors.surfaceElevated,
                                child: Icon(
                                  tx.inProgress
                                      ? Icons.bolt_rounded
                                      : isCredit
                                          ? Icons.arrow_downward_rounded
                                          : isInfo
                                              ? Icons.lock_outline_rounded
                                              : Icons.arrow_upward_rounded,
                                  color: tx.inProgress || isCredit ? VoltColors.emeraldBright : VoltColors.ink,
                                  size: 18,
                                ),
                              ),
                              title: Text(
                                tx.inProgress
                                    ? 'Charging at ${tx.stationName ?? 'Station'}'
                                    : tx.description,
                                style: VoltTheme.body(size: 13.5, weight: FontWeight.w700, color: VoltColors.ink),
                              ),
                              subtitle: Text(
                                tx.inProgress
                                    ? 'In progress · Tap for live ledger'
                                    : 'Balance after: ${formatInrFromPaise(tx.balanceAfterPaise)}',
                                style: VoltTheme.body(
                                  size: 11.5,
                                  color: tx.inProgress ? VoltColors.emeraldBright : VoltColors.inkMuted,
                                ),
                              ),
                              trailing: Text(
                                '${isCredit ? '+' : isInfo ? '' : '-'}${formatInrFromPaise(tx.amountPaise)}',
                                style: VoltTheme.display(
                                  size: 14,
                                  color: isCredit ? VoltColors.emeraldBright : VoltColors.ink,
                                ),
                              ),
                            ),
                          );
                        }),
                    ],
                  ),
                ),
    );
  }
}

class _MiniTile extends StatelessWidget {
  final String label;
  final String value;

  const _MiniTile({required this.label, required this.value});

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: VoltColors.surfaceElevated,
        borderRadius: BorderRadius.circular(12),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(label, style: VoltTheme.body(size: 11, color: VoltColors.inkMuted)),
          const SizedBox(height: 2),
          Text(value, style: VoltTheme.display(size: 15)),
        ],
      ),
    );
  }
}
