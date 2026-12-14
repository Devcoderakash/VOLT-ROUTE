import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:provider/provider.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../core/config/app_config.dart';
import '../../core/theme/volt_theme.dart';
import '../../shared/empty_error_view.dart';
import '../../shared/legal_sheet.dart';
import '../../shared/volt_widgets.dart';
import '../auth/auth_provider.dart';
import '../booking/booking_provider.dart';
import '../session/live_session_provider.dart';
import '../session/live_session_screen.dart';
import '../vehicle/vehicle_model.dart';
import '../vehicle/vehicle_provider.dart';
import '../vehicle/vehicle_setup_screen.dart';
import '../wallet/wallet_provider.dart';
import '../wallet/wallet_screen.dart';

class ProfileScreen extends StatelessWidget {
  final VoidCallback onRequireSignIn;

  const ProfileScreen({super.key, required this.onRequireSignIn});

  Future<void> _openHostWebsite(BuildContext context) async {
    final uri = Uri.parse(AppConfig.hostPortalUrl);
    if (await canLaunchUrl(uri)) {
      await launchUrl(uri, mode: LaunchMode.externalApplication);
      return;
    }
    if (context.mounted) {
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text('Open ${AppConfig.hostPortalUrl} in your browser to host a charger.')),
      );
    }
  }

  Future<void> _editProfileDialog(BuildContext context, AuthProvider auth) async {
    final u = auth.user;
    if (u == null) return;
    final nameCtrl = TextEditingController(text: u.name);
    final phoneCtrl = TextEditingController(text: u.phone ?? '');

    await showDialog<void>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: Text('Edit Profile', style: VoltTheme.display(size: 18)),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            TextField(
              controller: nameCtrl,
              decoration: const InputDecoration(labelText: 'Full Name'),
            ),
            const SizedBox(height: 12),
            TextField(
              controller: phoneCtrl,
              keyboardType: TextInputType.phone,
              decoration: const InputDecoration(labelText: 'Mobile Number'),
            ),
          ],
        ),
        actions: [
          TextButton(onPressed: () => Navigator.pop(ctx), child: const Text('Cancel')),
          FilledButton(
            onPressed: () async {
              try {
                await auth.updateProfile({
                  'name': nameCtrl.text.trim(),
                  'phone': phoneCtrl.text.trim(),
                });
                if (ctx.mounted) Navigator.pop(ctx);
              } catch (e) {
                if (context.mounted) {
                  ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(e.toString())));
                }
              }
            },
            child: const Text('Save'),
          ),
        ],
      ),
    );
    nameCtrl.dispose();
    phoneCtrl.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final auth = context.watch<AuthProvider>();
    final vp = context.watch<VehicleProvider>();

    if (!auth.isAuthenticated || auth.user == null) {
      return ListView(
        padding: const EdgeInsets.all(20),
        children: [
          const SizedBox(height: 24),
          EmptyErrorView(
            icon: Icons.person_outline_rounded,
            title: 'Sign in to view your Profile',
            subtitle: 'Sync your EV garage, battery stats, CO₂ estimate, and booking history.',
            actionLabel: 'Sign In',
            onAction: onRequireSignIn,
          ),
          const SizedBox(height: 16),
          _HostWebsiteCard(onTap: () => _openHostWebsite(context)),
        ],
      );
    }

    final u = auth.user!;
    final stats = auth.stats;
    final wp = context.watch<WalletProvider>();
    final lsp = context.watch<LiveSessionProvider>();
    final walletBalPaise = wp.summary?.availableBalancePaise ?? stats?.availableBalancePaise ?? u.walletBalancePaise;
    final credits = wp.summary?.greenCredits ?? stats?.greenCredits ?? u.greenCredits;

    return RefreshIndicator(
      onRefresh: () async {
        await auth.refreshProfile();
        await vp.syncFromBackend();
        await wp.syncWallet(silent: true);
      },
      child: ListView(
        padding: const EdgeInsets.fromLTRB(16, 12, 16, 96),
        children: [
          // Header Card
          Container(
            padding: const EdgeInsets.all(16),
            decoration: BoxDecoration(
              color: VoltColors.surface,
              borderRadius: BorderRadius.circular(18),
              border: Border.all(color: VoltColors.border),
            ),
            child: Row(
              children: [
                CircleAvatar(
                  radius: 28,
                  backgroundColor: VoltColors.emeraldSoft,
                  backgroundImage: (u.pictureUrl != null && u.pictureUrl!.startsWith('http'))
                      ? NetworkImage(u.pictureUrl!)
                      : null,
                  child: (u.pictureUrl == null || !u.pictureUrl!.startsWith('http'))
                      ? Text(
                          u.name.isNotEmpty ? u.name[0].toUpperCase() : 'V',
                          style: VoltTheme.display(size: 22, color: VoltColors.emeraldBright),
                        )
                      : null,
                ),
                const SizedBox(width: 14),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(u.name, style: VoltTheme.display(size: 19)),
                      if (u.email != null)
                        Text(u.email!, style: VoltTheme.body(size: 12.5, color: VoltColors.inkSecondary)),
                      Text(
                        u.phone ?? 'No phone added',
                        style: VoltTheme.body(size: 12, color: VoltColors.inkMuted),
                      ),
                    ],
                  ),
                ),
                IconButton(
                  onPressed: () => _editProfileDialog(context, auth),
                  icon: const Icon(Icons.edit_outlined),
                ),
              ],
            ),
          ),
          const SizedBox(height: 14),

          // Charging Wallet & Eco Credits Card
          Card(
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      const Icon(Icons.account_balance_wallet_outlined, color: VoltColors.emeraldBright),
                      const SizedBox(width: 8),
                      Text('Charging Wallet (Simulated)', style: VoltTheme.display(size: 16)),
                      const Spacer(),
                      Container(
                        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                        decoration: BoxDecoration(
                          color: VoltColors.emeraldSoft,
                          borderRadius: BorderRadius.circular(20),
                        ),
                        child: Text(
                          '$credits Green Credits',
                          style: VoltTheme.body(size: 11.5, weight: FontWeight.w700, color: VoltColors.emeraldDark),
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 10),
                  Text(
                    formatInrFromPaise(walletBalPaise),
                    style: VoltTheme.display(size: 26, color: VoltColors.ink),
                  ),
                  if (wp.hasInProgressCharge || lsp.hasActiveCharging) ...[
                    const SizedBox(height: 4),
                    Text(
                      'Charging session in progress · Tap Live Session to monitor',
                      style: VoltTheme.body(size: 12, weight: FontWeight.w700, color: VoltColors.emeraldBright),
                    ),
                  ],
                  const SizedBox(height: 12),
                  Row(
                    children: [
                      Expanded(
                        child: FilledButton(
                          onPressed: () => Navigator.push(
                            context,
                            MaterialPageRoute(builder: (_) => const WalletScreen()),
                          ),
                          child: const Text('Wallet & Ledger'),
                        ),
                      ),
                      const SizedBox(width: 10),
                      Expanded(
                        child: OutlinedButton(
                          onPressed: () => Navigator.push(
                            context,
                            MaterialPageRoute(builder: (_) => const LiveSessionScreen()),
                          ),
                          child: Text(lsp.hasActiveCharging ? 'Live Session' : 'Activate'),
                        ),
                      ),
                    ],
                  ),
                ],
              ),
            ),
          ),
          const SizedBox(height: 14),

          // Stats Grid
          Container(
            padding: const EdgeInsets.all(16),
            decoration: BoxDecoration(
              color: VoltColors.surface,
              borderRadius: BorderRadius.circular(18),
              border: Border.all(color: VoltColors.border),
            ),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text('Driver Impact', style: VoltTheme.display(size: 16)),
                const SizedBox(height: 12),
                Row(
                  children: [
                    _StatBox(
                      label: 'kWh Charged',
                      value: (stats?.totalKwhCharged ?? 0).toStringAsFixed(1),
                    ),
                    const SizedBox(width: 10),
                    _StatBox(
                      label: 'Money Spent',
                      value: '₹${(stats?.moneySpent ?? 0).toStringAsFixed(0)}',
                    ),
                  ],
                ),
                const SizedBox(height: 10),
                Row(
                  children: [
                    _StatBox(
                      label: 'CO₂ Saved (${stats?.co2EstimateLabel ?? 'estimated'})',
                      value: '${(stats?.co2SavedKg ?? 0).toStringAsFixed(1)} kg',
                    ),
                    const SizedBox(width: 10),
                    _StatBox(
                      label: 'Rescue Bookings',
                      value: '${stats?.rescueBookingsUsed ?? 0}',
                    ),
                  ],
                ),
              ],
            ),
          ),
          const SizedBox(height: 14),

          // My Vehicles
          Card(
            clipBehavior: Clip.antiAlias,
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    Text('My Vehicles', style: VoltTheme.display(size: 16)),
                    const Spacer(),
                    TextButton.icon(
                      onPressed: () => Navigator.push(
                        context,
                        MaterialPageRoute(builder: (_) => const VehicleSetupScreen()),
                      ),
                      icon: const Icon(Icons.add_rounded, size: 18),
                      label: const Text('Add EV'),
                    ),
                  ],
                ),
                if (vp.vehicles.isEmpty)
                  Text(
                    'No saved vehicles yet. Tap Add EV to configure your car or scooter.',
                    style: VoltTheme.body(size: 12.5, color: VoltColors.inkMuted),
                  )
                else
                  ...vp.vehicles.map((UserVehicle v) => ListTile(
                        contentPadding: EdgeInsets.zero,
                        title: Text(v.model, style: VoltTheme.body(weight: FontWeight.w700, color: VoltColors.ink)),
                        subtitle: Text(
                          '${v.rangeKm.toInt()} km · ${v.batteryKwh} kWh · ${v.connectorType}${v.isDefault ? ' · Default' : ''}',
                          style: VoltTheme.body(size: 12, color: VoltColors.inkMuted),
                        ),
                        trailing: PopupMenuButton<String>(
                          onSelected: (action) async {
                            if (action == 'default') {
                              await vp.setDefaultVehicle(v.id);
                            } else if (action == 'edit') {
                              if (!context.mounted) return;
                              await Navigator.push(
                                context,
                                MaterialPageRoute(builder: (_) => VehicleSetupScreen(existingVehicle: v)),
                              );
                            } else if (action == 'delete') {
                              await vp.deleteVehicle(v.id);
                            }
                          },
                          itemBuilder: (_) => [
                            if (!v.isDefault)
                              const PopupMenuItem(value: 'default', child: Text('Set Default')),
                            const PopupMenuItem(value: 'edit', child: Text('Edit')),
                            const PopupMenuItem(value: 'delete', child: Text('Delete')),
                          ],
                        ),
                      )),
              ],
            ),
            ),
          ),
          const SizedBox(height: 14),

          // Settings
          Card(
            clipBehavior: Clip.antiAlias,
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text('Preferences & Diagnostics', style: VoltTheme.display(size: 16)),
                SwitchListTile.adaptive(
                  contentPadding: EdgeInsets.zero,
                  title: const Text('Booking status notifications'),
                  subtitle: Text(
                    'Polled every 10s while booking active (Push requires Firebase)',
                    style: VoltTheme.body(size: 11.5, color: VoltColors.inkMuted),
                  ),
                  value: u.notificationPrefs['booking_updates'] ?? true,
                  onChanged: (val) {
                    final next = Map<String, bool>.from(u.notificationPrefs);
                    next['booking_updates'] = val;
                    auth.updateProfile({'notification_prefs': next});
                  },
                ),
                SwitchListTile.adaptive(
                  contentPadding: EdgeInsets.zero,
                  title: const Text('OBD Demo Mode (Experimental)'),
                  subtitle: Text(
                    'Explicitly simulate OBD battery % drops without a dongle',
                    style: VoltTheme.body(size: 11.5, color: VoltColors.inkMuted),
                  ),
                  value: vp.obdDemoMode,
                  onChanged: vp.setObdDemoMode,
                ),
                ListTile(
                  contentPadding: EdgeInsets.zero,
                  title: const Text('Language'),
                  trailing: DropdownButton<String>(
                    value: const {'en', 'hi', 'kn'}.contains(u.language) ? u.language : 'en',
                    dropdownColor: VoltColors.surface,
                    underline: const SizedBox.shrink(),
                    items: const [
                      DropdownMenuItem(value: 'en', child: Text('English')),
                      DropdownMenuItem(value: 'hi', child: Text('Hindi')),
                      DropdownMenuItem(value: 'kn', child: Text('Kannada')),
                    ],
                    onChanged: (lang) {
                      if (lang != null) auth.updateProfile({'language': lang});
                    },
                  ),
                ),
              ],
            ),
            ),
          ),
          const SizedBox(height: 14),

          // Single small Host link to website (Host mode is strictly web-only)
          _HostWebsiteCard(onTap: () => _openHostWebsite(context)),
          const SizedBox(height: 14),

          // Legal, DPDP Consents & Account Actions
          Card(
            clipBehavior: Clip.antiAlias,
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Text('DPDP Data & Consent Rights', style: VoltTheme.display(size: 16)),
                  const SizedBox(height: 6),
                  Text(
                    'Export your portable personal JSON data, manage processing consents, or reach our Grievance Officer.',
                    style: VoltTheme.body(size: 12, color: VoltColors.inkMuted),
                  ),
                  const SizedBox(height: 10),
                  Row(
                    children: [
                      Expanded(
                        child: OutlinedButton.icon(
                          onPressed: () async {
                            try {
                              final data = await auth.api.exportProfileData();
                              final jsonStr = const JsonEncoder.withIndent('  ').convert(data);
                              if (!context.mounted) return;
                              await showDialog<void>(
                                context: context,
                                builder: (ctx) => AlertDialog(
                                  title: Text('My VoltRoute Data (JSON)', style: VoltTheme.display(size: 18)),
                                  content: SizedBox(
                                    width: double.maxFinite,
                                    height: 260,
                                    child: SingleChildScrollView(
                                      child: SelectableText(
            jsonStr,
            style: const TextStyle(fontFamily: 'monospace', fontSize: 11),
          ),
                                    ),
                                  ),
                                  actions: [
                                    TextButton(
                                      onPressed: () {
                                        Clipboard.setData(ClipboardData(text: jsonStr));
                                        Navigator.pop(ctx);
                                        ScaffoldMessenger.of(context).showSnackBar(
                                          const SnackBar(content: Text('Copied JSON export to clipboard')),
                                        );
                                      },
                                      child: const Text('Copy JSON'),
                                    ),
                                    TextButton(onPressed: () => Navigator.pop(ctx), child: const Text('Close')),
                                  ],
                                ),
                              );
                            } catch (e) {
                              if (context.mounted) {
                                ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(e.toString())));
                              }
                            }
                          },
                          icon: const Icon(Icons.download_rounded, size: 18),
                          label: const Text('Export JSON'),
                        ),
                      ),
                      const SizedBox(width: 8),
                      Expanded(
                        child: OutlinedButton.icon(
                          onPressed: () => showGrievanceSheet(context, auth.api),
                          icon: const Icon(Icons.support_agent_rounded, size: 18),
                          label: const Text('Grievance'),
                        ),
                      ),
                    ],
                  ),
                ],
              ),
            ),
          ),
          const SizedBox(height: 12),

          Row(
            children: [
              Expanded(
                child: OutlinedButton(
                  onPressed: () => showLegalSheet(context, isTerms: false),
                  child: const Text('Privacy Policy'),
                ),
              ),
              const SizedBox(width: 10),
              Expanded(
                child: OutlinedButton(
                  onPressed: () => showLegalSheet(context, isTerms: true),
                  child: const Text('Terms'),
                ),
              ),
            ],
          ),
          const SizedBox(height: 10),
          OutlinedButton.icon(
            onPressed: () async {
              context.read<BookingProvider>().clearSession();
              vp.clearBackendSession();
              await auth.logout();
            },
            icon: const Icon(Icons.logout_rounded),
            label: const Text('Logout'),
          ),
          const SizedBox(height: 10),
          TextButton.icon(
            onPressed: () async {
              final confirmed = await showConfirmDialog(
                context,
                title: 'Delete Account Permanently?',
                message:
                    'Your active bookings will be cancelled, saved vehicles removed, and personal identity scrubbed permanently.',
                confirmLabel: 'Delete Account',
                destructive: true,
              );
              if (!confirmed || !context.mounted) return;
              try {
                context.read<BookingProvider>().clearSession();
                vp.clearBackendSession();
                await auth.deleteAccount();
              } catch (e) {
                if (context.mounted) {
                  ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(e.toString())));
                }
              }
            },
            style: TextButton.styleFrom(foregroundColor: VoltColors.emergencyRed),
            icon: const Icon(Icons.delete_forever_outlined),
            label: const Text('Delete Account'),
          ),
        ],
      ),
    );
  }
}

class _StatBox extends StatelessWidget {
  final String label;
  final String value;

  const _StatBox({required this.label, required this.value});

  @override
  Widget build(BuildContext context) {
    return Expanded(
      child: Container(
        padding: const EdgeInsets.all(12),
        decoration: BoxDecoration(
          color: VoltColors.surfaceElevated,
          borderRadius: BorderRadius.circular(12),
          border: Border.all(color: VoltColors.border),
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(value, style: VoltTheme.display(size: 18, color: VoltColors.emeraldBright)),
            const SizedBox(height: 2),
            Text(label, style: VoltTheme.body(size: 11.5, color: VoltColors.inkMuted)),
          ],
        ),
      ),
    );
  }
}

class _HostWebsiteCard extends StatelessWidget {
  final VoidCallback onTap;

  const _HostWebsiteCard({required this.onTap});

  @override
  Widget build(BuildContext context) {
    return Material(
      color: VoltColors.hostOrangeSoft,
      clipBehavior: Clip.antiAlias,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(16),
        side: const BorderSide(color: VoltColors.hostOrangeBorder),
      ),
      child: ListTile(
        onTap: onTap,
        leading: const Icon(Icons.open_in_browser_rounded, color: VoltColors.hostOrange),
        title: Text(
          'Want to host a charger? Open the website',
          style: VoltTheme.body(size: 13.5, weight: FontWeight.w700, color: VoltColors.hostOrange),
        ),
        subtitle: Text(
          AppConfig.hostPortalUrl,
          style: VoltTheme.body(size: 11.5, color: VoltColors.inkSecondary),
        ),
        trailing: const Icon(Icons.north_east_rounded, size: 18, color: VoltColors.hostOrange),
      ),
    );
  }
}
