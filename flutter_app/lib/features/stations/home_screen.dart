import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../core/theme/volt_theme.dart';
import '../../shared/empty_error_view.dart';
import '../../shared/skeletons.dart';
import '../../shared/volt_widgets.dart';
import '../vehicle/obd_connect_screen.dart';
import '../vehicle/obd_service.dart';
import '../vehicle/vehicle_provider.dart';
import '../vehicle/vehicle_setup_screen.dart';
import 'location_picker_sheet.dart';
import 'station_card.dart';
import 'station_detail_sheet.dart';
import 'station_model.dart';
import 'station_provider.dart';

class HomeScreen extends StatefulWidget {
  final void Function(StationModel station) onBookStation;

  const HomeScreen({super.key, required this.onBookStation});

  @override
  State<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends State<HomeScreen> {
  void _openDetails(StationModel s) {
    showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      useSafeArea: true,
      builder: (_) => StationDetailSheet(
        station: s,
        onBookPressed: () => widget.onBookStation(s),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final vp = context.watch<VehicleProvider>();
    final sp = context.watch<StationProvider>();

    final emergency = vp.batterySoc < 15.0 || (sp.result?.emergencyMode ?? false);
    final ranked = sp.filteredStations;
    final top = sp.topMatch;

    return RefreshIndicator(
      onRefresh: () => sp.refresh(vp),
      child: ListView(
        padding: const EdgeInsets.fromLTRB(16, 12, 16, 96),
        children: [
          // Offline cache banner
          if (sp.showingCachedOffline && sp.cachedAt != null) ...[
            OfflineCacheBanner(
              cachedAt: sp.cachedAt!,
              onRetry: () => sp.refresh(vp),
            ),
            const SizedBox(height: 10),
          ],

          // Red Emergency Banner below 15%
          if (emergency) ...[
            Container(
              padding: const EdgeInsets.all(14),
              decoration: BoxDecoration(
                color: VoltColors.emergencySoft,
                borderRadius: BorderRadius.circular(16),
                border: Border.all(color: VoltColors.emergencyBorder, width: 1.5),
              ),
              child: Row(
                children: [
                  const Icon(Icons.warning_amber_rounded, color: VoltColors.emergencyRed, size: 26),
                  const SizedBox(width: 12),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          'Emergency Mode (${vp.batterySoc.toInt()}% SoC)',
                          style: VoltTheme.display(size: 15, color: VoltColors.emergencyRed),
                        ),
                        const SizedBox(height: 2),
                        Text(
                          'Prioritizing fastest reachable DC chargers & open rescue host plugs within ${vp.remainingRangeKm.toStringAsFixed(0)} km.',
                          style: VoltTheme.body(size: 12, color: VoltColors.ink),
                        ),
                      ],
                    ),
                  ),
                ],
              ),
            ),
            const SizedBox(height: 12),
          ],

          // Website Home.js Dark Charcoal EV Profile Showcase Card
          Container(
            padding: const EdgeInsets.all(18),
            decoration: BoxDecoration(
              color: VoltColors.darkCard,
              borderRadius: BorderRadius.circular(22),
              boxShadow: const [
                BoxShadow(
                  color: Color(0x181C1917),
                  blurRadius: 18,
                  offset: Offset(0, 8),
                ),
              ],
            ),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    Container(
                      padding: const EdgeInsets.all(10),
                      decoration: BoxDecoration(
                        color: VoltColors.emerald.withValues(alpha: 0.2),
                        borderRadius: BorderRadius.circular(12),
                      ),
                      child: const Icon(Icons.electric_car_rounded,
                          color: Color(0xFF34D399), size: 22),
                    ),
                    const SizedBox(width: 12),
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            'ACTIVE VEHICLE',
                            style: VoltTheme.body(
                              size: 10,
                              weight: FontWeight.w700,
                              color: const Color(0xFF34D399),
                            ),
                          ),
                          Text(
                            vp.activeVehicle.model,
                            maxLines: 1,
                            overflow: TextOverflow.ellipsis,
                            style: VoltTheme.display(size: 18, color: Colors.white),
                          ),
                          Text(
                            '${vp.activeVehicle.connectorType} · ${vp.activeVehicle.rangeKm.toStringAsFixed(0)} km rated · ${vp.activeVehicle.batteryKwh.toStringAsFixed(1)} kWh',
                            maxLines: 1,
                            overflow: TextOverflow.ellipsis,
                            style: VoltTheme.body(size: 11.5, color: const Color(0xFFA8A29E)),
                          ),
                        ],
                      ),
                    ),
                    IconButton(
                      tooltip: 'Wi-Fi / Bluetooth OBD Sync',
                      onPressed: () {
                        Navigator.push(
                          context,
                          MaterialPageRoute(
                            builder: (_) => ObdConnectScreen(
                              onUseManual: () {
                                Navigator.push(
                                  context,
                                  MaterialPageRoute(
                                    builder: (_) =>
                                        VehicleSetupScreen(existingVehicle: vp.activeVehicle),
                                  ),
                                );
                              },
                            ),
                          ),
                        );
                      },
                      icon: Icon(
                        vp.obdState == ObdConnectionState.connected
                            ? Icons.bluetooth_connected_rounded
                            : Icons.sensors_rounded,
                        color: vp.obdState == ObdConnectionState.connected
                            ? const Color(0xFF34D399)
                            : const Color(0xFFD6D3D1),
                      ),
                    ),
                    TextButton(
                      onPressed: () async {
                        await Navigator.push(
                          context,
                          MaterialPageRoute(
                            builder: (_) => VehicleSetupScreen(existingVehicle: vp.activeVehicle),
                          ),
                        );
                        if (mounted && sp.hasLocation) sp.refresh(vp);
                      },
                      style: TextButton.styleFrom(
                        foregroundColor: const Color(0xFF6EE7B7),
                        padding: const EdgeInsets.symmetric(horizontal: 8),
                      ),
                      child: const Text('Change'),
                    ),
                  ],
                ),
                const SizedBox(height: 12),

                // Inset Battery Slider Bar
                Container(
                  padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
                  decoration: BoxDecoration(
                    color: VoltColors.darkCardMuted,
                    borderRadius: BorderRadius.circular(14),
                  ),
                  child: Row(
                    children: [
                      Text('Battery', style: VoltTheme.body(size: 12, color: const Color(0xFFA8A29E))),
                      Expanded(
                        child: Slider(
                          value: vp.batterySoc,
                          min: 5,
                          max: 100,
                          divisions: 95,
                          activeColor: emergency ? VoltColors.emergencyRed : const Color(0xFF10B981),
                          inactiveColor: const Color(0xFF44403C),
                          onChanged: (val) => vp.setBatterySoc(val),
                          onChangeEnd: (_) {
                            if (sp.hasLocation) sp.refresh(vp);
                          },
                        ),
                      ),
                      Text(
                        '${vp.batterySoc.toInt()}%',
                        style: VoltTheme.display(
                          size: 15,
                          color: emergency ? const Color(0xFFFCA5A5) : const Color(0xFF6EE7B7),
                        ),
                      ),
                    ],
                  ),
                ),
              ],
            ),
          ),
          const SizedBox(height: 12),

          // Website Dashboard.js 2x2 Stat Tiles + Location Controls
          Row(
            children: [
              Expanded(
                child: _HomeStatTile(
                  label: 'Remaining Range',
                  value: '${vp.remainingRangeKm.toStringAsFixed(0)} km',
                  icon: Icons.route_rounded,
                  accent: emergency ? VoltColors.emergencyRed : VoltColors.emerald,
                ),
              ),
              const SizedBox(width: 10),
              Expanded(
                child: _HomeStatTile(
                  label: 'Required Energy',
                  value: '${sp.requiredKwh.toInt()} kWh',
                  icon: Icons.bolt_rounded,
                  accent: VoltColors.amber,
                  trailing: DropdownButtonHideUnderline(
                    child: DropdownButton<double>(
                      value: [10.0, 15.0, 25.0, 35.0, 50.0].contains(sp.requiredKwh)
                          ? sp.requiredKwh
                          : 25.0,
                      isDense: true,
                      iconSize: 18,
                      items: const [10.0, 15.0, 25.0, 35.0, 50.0]
                          .map((v) => DropdownMenuItem(
                                value: v,
                                child: Text(
                                  '${v.toInt()}',
                                  style: VoltTheme.body(
                                    size: 12,
                                    weight: FontWeight.w700,
                                    color: VoltColors.ink,
                                  ),
                                ),
                              ))
                          .toList(),
                      onChanged: (v) {
                        if (v != null) {
                          sp.setRequiredKwh(v);
                          if (sp.hasLocation) sp.refresh(vp);
                        }
                      },
                    ),
                  ),
                ),
              ),
            ],
          ),
          const SizedBox(height: 10),

          // Location & Search Bar Card matching Dashboard location controls
          Container(
            padding: const EdgeInsets.all(14),
            decoration: BoxDecoration(
              color: VoltColors.surface,
              borderRadius: BorderRadius.circular(18),
              border: Border.all(color: VoltColors.border),
            ),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                Row(
                  children: [
                    Expanded(
                      child: InkWell(
                        borderRadius: BorderRadius.circular(12),
                        onTap: () => showLocationPickerSheet(context),
                        child: Container(
                          padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 11),
                          decoration: BoxDecoration(
                            color: VoltColors.surfaceElevated,
                            borderRadius: BorderRadius.circular(12),
                            border: Border.all(color: VoltColors.border),
                          ),
                          child: Row(
                            children: [
                              const Icon(Icons.location_on_rounded,
                                  size: 18, color: VoltColors.emerald),
                              const SizedBox(width: 8),
                              Expanded(
                                child: Text(
                                  sp.locating ? 'Detecting GPS location...' : sp.locationLabel,
                                  maxLines: 1,
                                  overflow: TextOverflow.ellipsis,
                                  style: VoltTheme.body(
                                    size: 13.5,
                                    weight: FontWeight.w600,
                                    color: VoltColors.ink,
                                  ),
                                ),
                              ),
                              const Icon(Icons.search_rounded, size: 17, color: VoltColors.inkMuted),
                            ],
                          ),
                        ),
                      ),
                    ),
                    const SizedBox(width: 8),
                    IconButton.filledTonal(
                      tooltip: 'Detect Live GPS',
                      onPressed: sp.locating
                          ? null
                          : () async {
                              final err = await sp.useCurrentGps(vp);
                              if (err != null && context.mounted) {
                                ScaffoldMessenger.of(context)
                                    .showSnackBar(SnackBar(content: Text(err)));
                              }
                            },
                      style: IconButton.styleFrom(
                        backgroundColor: VoltColors.emeraldSoft,
                        foregroundColor: VoltColors.emeraldDark,
                        minimumSize: const Size(48, 46),
                        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
                      ),
                      icon: sp.locating
                          ? const SizedBox(
                              width: 18,
                              height: 18,
                              child: CircularProgressIndicator(strokeWidth: 2),
                            )
                          : const Icon(Icons.my_location_rounded),
                    ),
                  ],
                ),
                const SizedBox(height: 10),
                SizedBox(
                  width: double.infinity,
                  child: FilledButton.icon(
                    onPressed: sp.loading
                        ? null
                        : () {
                            if (sp.hasLocation) {
                              sp.refresh(vp);
                            } else {
                              showLocationPickerSheet(context);
                            }
                          },
                    icon: const Icon(Icons.bolt_rounded),
                    label: Text(sp.loading ? 'Finding Real Chargers...' : 'Find Chargers'),
                  ),
                ),
              ],
            ),
          ),
          const SizedBox(height: 12),

          // Quick Filter Chips
          SingleChildScrollView(
            scrollDirection: Axis.horizontal,
            child: Row(
              children: [
                FilterChip(
                  label: const Text('Fast only'),
                  selected: sp.fastOnly,
                  onSelected: sp.toggleFastOnly,
                ),
                const SizedBox(width: 8),
                FilterChip(
                  label: const Text('Include host stations'),
                  selected: sp.includeHost,
                  onSelected: (v) => sp.toggleIncludeHost(v, vp),
                ),
                const SizedBox(width: 8),
                FilterChip(
                  label: const Text('Open now'),
                  selected: sp.openNowOnly,
                  onSelected: sp.toggleOpenNowOnly,
                ),
                const SizedBox(width: 8),
                FilterChip(
                  label: const Text('Compatible only'),
                  selected: sp.hideIncompatible,
                  onSelected: sp.toggleHideIncompatible,
                ),
              ],
            ),
          ),
          const SizedBox(height: 14),

          if (sp.loading || sp.locating)
            const StationCardSkeletonList()
          else if (!sp.hasLocation && sp.locationPrompt != null && ranked.isEmpty)
            EmptyErrorView(
              icon: Icons.location_searching_rounded,
              title: 'Select your location',
              subtitle: sp.locationPrompt!,
              actionLabel: 'Search City or Area',
              onAction: () => showLocationPickerSheet(context),
            )
          else if (sp.error != null)
            EmptyErrorView(
              icon: Icons.wifi_off_rounded,
              title: 'Could not load chargers',
              subtitle: sp.error!,
              actionLabel: 'Retry',
              isError: true,
              onAction: () => sp.refresh(vp),
            )
          else if (ranked.isEmpty)
            EmptyErrorView(
              icon: Icons.ev_station_outlined,
              title: 'No chargers found here',
              subtitle:
                  'Try searching a nearby highway or major city, or turn off filters like "Fast only".',
              actionLabel: 'Pick Location / Reset',
              onAction: () {
                sp.toggleFastOnly(false);
                sp.toggleOpenNowOnly(false);
                sp.toggleHideIncompatible(false);
                sp.toggleIncludeHost(true, vp);
                if (!sp.hasLocation) {
                  showLocationPickerSheet(context);
                }
              },
            )
          else ...[
            if (top != null && sp.explanation != null && sp.explanation!.explanation.isNotEmpty) ...[
              Container(
                margin: const EdgeInsets.only(bottom: 12),
                padding: const EdgeInsets.all(14),
                decoration: BoxDecoration(
                  color: VoltColors.emeraldSoft,
                  borderRadius: BorderRadius.circular(18),
                  border: Border.all(color: VoltColors.emeraldBorder),
                ),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      children: [
                        const Icon(Icons.auto_awesome_rounded,
                            color: VoltColors.emeraldDark, size: 17),
                        const SizedBox(width: 6),
                        Expanded(
                          child: Text(
                            'Why ${top.name}?',
                            maxLines: 1,
                            overflow: TextOverflow.ellipsis,
                            style: VoltTheme.body(
                              size: 13.5,
                              weight: FontWeight.w700,
                              color: VoltColors.emeraldDark,
                            ),
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 6),
                    Text(
                      sp.explanation!.explanation,
                      style: VoltTheme.body(size: 13, color: VoltColors.ink, height: 1.45),
                    ),
                  ],
                ),
              ),
            ],
            Row(
              children: [
                Expanded(
                  child: Text(
                    'Available Stations (${ranked.length})',
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: VoltTheme.display(size: 17),
                  ),
                ),
                const SizedBox(width: 8),
                Text(
                  'Distance & score',
                  style: VoltTheme.body(size: 11.5, color: VoltColors.inkMuted),
                ),
              ],
            ),
            const SizedBox(height: 10),
            ...List.generate(ranked.length, (i) {
              final s = ranked[i];
              return StationCard(
                station: s,
                rank: i + 1,
                onTap: () => _openDetails(s),
                onBookTap: () => widget.onBookStation(s),
              );
            }),
          ],
        ],
      ),
    );
  }
}

class _HomeStatTile extends StatelessWidget {
  final String label;
  final String value;
  final IconData icon;
  final Color accent;
  final Widget? trailing;

  const _HomeStatTile({
    required this.label,
    required this.value,
    required this.icon,
    required this.accent,
    this.trailing,
  });

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 13, vertical: 11),
      decoration: BoxDecoration(
        color: VoltColors.surface,
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: VoltColors.border),
      ),
      child: Row(
        children: [
          Container(
            padding: const EdgeInsets.all(7),
            decoration: BoxDecoration(
              color: accent.withValues(alpha: 0.1),
              borderRadius: BorderRadius.circular(10),
            ),
            child: Icon(icon, size: 17, color: accent),
          ),
          const SizedBox(width: 9),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(label,
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: VoltTheme.body(size: 10.5, color: VoltColors.inkMuted)),
                Text(
                  value,
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: VoltTheme.display(size: 15, color: VoltColors.ink),
                ),
              ],
            ),
          ),
          ?trailing,
        ],
      ),
    );
  }
}
