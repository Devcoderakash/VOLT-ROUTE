import 'package:flutter/material.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../core/theme/volt_theme.dart';
import '../../shared/volt_widgets.dart';
import 'station_model.dart';

class StationCard extends StatelessWidget {
  final StationModel station;
  final int rank;
  final VoidCallback onTap;
  final VoidCallback onBookTap;

  const StationCard({
    super.key,
    required this.station,
    required this.rank,
    required this.onTap,
    required this.onBookTap,
  });

  String _hostCategoryLabel(String? cat) {
    switch (cat) {
      case 'home':
        return 'Home';
      case 'shop':
        return 'Shop';
      case 'restaurant':
        return 'Restaurant';
      case 'dhaba':
        return 'Dhaba';
      default:
        return 'Host';
    }
  }

  Future<void> _launchNav(BuildContext context) async {
    final uri = Uri.parse(
      'https://www.google.com/maps/dir/?api=1&destination=${station.lat},${station.lng}',
    );
    if (await canLaunchUrl(uri)) {
      await launchUrl(uri, mode: LaunchMode.externalApplication);
      return;
    }
    if (context.mounted) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('No maps app available for turn-by-turn navigation.')),
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    final incompatible = !station.compatible;
    final dimmed = incompatible || !station.reachable;
    final isTop = rank == 1 && !station.lastResortRescue;
    final typeColor = station.isHost ? VoltColors.hostOrange : VoltColors.publicBlue;
    final typeSoft = station.isHost ? VoltColors.hostOrangeSoft : VoltColors.publicBlueSoft;
    final typeBorder = station.isHost ? VoltColors.hostOrangeBorder : VoltColors.publicBlueBorder;

    return Opacity(
      opacity: incompatible ? 0.68 : (dimmed ? 0.88 : 1.0),
      child: Container(
        margin: const EdgeInsets.only(bottom: 12),
        decoration: BoxDecoration(
          color: VoltColors.surface,
          borderRadius: BorderRadius.circular(18),
          border: Border.all(
            color: station.lastResortRescue
                ? VoltColors.emergencyBorder
                : (isTop ? VoltColors.emerald : VoltColors.border),
            width: isTop || station.lastResortRescue ? 1.8 : 1,
          ),
          boxShadow: isTop
              ? [
                  BoxShadow(
                    color: VoltColors.emerald.withValues(alpha: 0.12),
                    blurRadius: 16,
                    offset: const Offset(0, 6),
                  ),
                ]
              : const [
                  BoxShadow(
                    color: Color(0x061C1917),
                    blurRadius: 8,
                    offset: Offset(0, 2),
                  ),
                ],
        ),
        child: InkWell(
          borderRadius: BorderRadius.circular(18),
          onTap: onTap,
          child: Padding(
            padding: const EdgeInsets.all(15),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                // Top badge row: Best / Rank + Public/Host/Live Source + Verified + Rating
                Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Expanded(
                      child: Wrap(
                        spacing: 6,
                        runSpacing: 6,
                        crossAxisAlignment: WrapCrossAlignment.center,
                        children: [
                          if (isTop)
                            const VoltBadge(
                              label: 'Best Match',
                              fg: Colors.white,
                              bg: VoltColors.emerald,
                              border: VoltColors.emerald,
                              icon: Icons.bolt_rounded,
                            )
                          else
                            VoltBadge(
                              label: '#$rank · ${station.score.toStringAsFixed(0)}',
                              fg: VoltColors.ink,
                              bg: VoltColors.surfaceElevated,
                            ),
                          VoltBadge(
                            label: station.isHost
                                ? 'Host · ${_hostCategoryLabel(station.hostCategory)}'
                                : (station.isLiveExternal ? station.sourceLabel : 'Public'),
                            fg: typeColor,
                            bg: typeSoft,
                            border: typeBorder,
                            icon: station.isHost
                                ? Icons.home_work_outlined
                                : (station.isLiveExternal
                                    ? Icons.public_rounded
                                    : Icons.ev_station_rounded),
                          ),
                          if (station.isFastDc)
                            const VoltBadge(
                              label: 'Fast',
                              fg: VoltColors.amber,
                              bg: VoltColors.amberSoft,
                              border: VoltColors.amberBorder,
                            ),
                          if (station.verified)
                            const Icon(Icons.verified_rounded,
                                color: VoltColors.emerald, size: 17),
                        ],
                      ),
                    ),
                    const SizedBox(width: 8),
                    if (station.ratingCount > 0 || station.source == 'google_places')
                      Row(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          const Icon(Icons.star_rounded, color: VoltColors.amber, size: 16),
                          const SizedBox(width: 2),
                          Text(
                            station.rating.toStringAsFixed(1),
                            style: VoltTheme.body(
                                size: 12.5, weight: FontWeight.w700, color: VoltColors.ink),
                          ),
                        ],
                      ),
                  ],
                ),
                const SizedBox(height: 10),

                // Name + Address
                Text(
                  station.name,
                  style: VoltTheme.display(size: 17),
                ),
                const SizedBox(height: 2),
                Text(
                  station.address,
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: VoltTheme.body(size: 12.5, color: VoltColors.inkMuted),
                ),
                const SizedBox(height: 10),

                // Key metrics strip
                Wrap(
                  spacing: 12,
                  runSpacing: 6,
                  children: [
                    _MetricChip(Icons.near_me_outlined, '${station.distanceKm.toStringAsFixed(1)} km'),
                    _MetricChip(Icons.schedule_rounded, '${station.travelTimeMin.round()} min ETA'),
                    _MetricChip(Icons.bolt_rounded, '${station.chargerKw.toStringAsFixed(1)} kW'),
                    _MetricChip(
                      Icons.currency_rupee_rounded,
                      '₹${station.pricePerKwh.toStringAsFixed(0)}/kWh · Est ₹${station.estimatedCost.toStringAsFixed(0)}',
                    ),
                  ],
                ),
                const SizedBox(height: 10),

                // Status & Warnings Wrap
                Wrap(
                  spacing: 6,
                  runSpacing: 6,
                  children: [
                    VoltBadge(
                      label: station.compatible
                          ? '${station.connectorType} · Match'
                          : '${station.connectorType} · Incompatible',
                      fg: station.compatible ? VoltColors.emeraldBright : VoltColors.emergencyRed,
                      bg: station.compatible ? VoltColors.emeraldSoft : VoltColors.emergencySoft,
                      icon: station.compatible ? Icons.check_circle_outline : Icons.block_rounded,
                    ),
                    VoltBadge(
                      label: station.isOpenNow ? 'Open now' : 'Closed',
                      fg: station.isOpenNow ? VoltColors.emeraldBright : VoltColors.inkMuted,
                      bg: station.isOpenNow ? VoltColors.emeraldSoft : VoltColors.surfaceElevated,
                    ),
                    if (station.lastResortRescue)
                      const VoltBadge(
                        label: 'Last-resort rescue',
                        fg: VoltColors.emergencyRed,
                        bg: VoltColors.emergencySoft,
                        icon: Icons.sos_rounded,
                      ),
                    if (station.isSlowCharger)
                      const VoltBadge(
                        label: 'Slow charger (<11 kW)',
                        fg: VoltColors.amber,
                        bg: VoltColors.amberSoft,
                        icon: Icons.hourglass_bottom_rounded,
                      ),
                    if (!station.reachable)
                      const VoltBadge(
                        label: 'Out of range',
                        fg: VoltColors.emergencyRed,
                        bg: VoltColors.emergencySoft,
                      ),
                    if (station.availableSlots > 0)
                      VoltBadge(
                        label: '${station.availableSlots}/${station.totalSlots} bays · Walk-in OK',
                        fg: VoltColors.publicBlue,
                        bg: VoltColors.publicBlueSoft,
                      ),
                    ...station.reasonTags
                        .where((t) =>
                            t != 'Open now' &&
                            t != 'Rescue option' &&
                            t != 'Slow charger' &&
                            t != 'Verified host')
                        .take(3)
                        .map(
                          (tag) => VoltBadge(
                            label: tag,
                            fg: VoltColors.inkSecondary,
                            bg: VoltColors.surfaceElevated,
                          ),
                        ),
                  ],
                ),

                if (station.emergencyNote != null) ...[
                  const SizedBox(height: 10),
                  Container(
                    width: double.infinity,
                    padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 7),
                    decoration: BoxDecoration(
                      color: VoltColors.emergencySoft,
                      borderRadius: BorderRadius.circular(10),
                      border: Border.all(color: VoltColors.emergencyBorder),
                    ),
                    child: Text(
                      station.emergencyNote!,
                      style: VoltTheme.body(size: 12, weight: FontWeight.w700, color: VoltColors.ink),
                    ),
                  ),
                ],
                const SizedBox(height: 12),

                Row(
                  children: [
                    Expanded(
                      child: OutlinedButton(
                        onPressed: onTap,
                        child: const Text('Details'),
                      ),
                    ),
                    const SizedBox(width: 10),
                    Expanded(
                      flex: 2,
                      child: station.canBook
                          ? FilledButton.icon(
                              onPressed: onBookTap,
                              icon: Icon(
                                station.isHost ? Icons.send_rounded : Icons.event_available_rounded,
                                size: 18,
                              ),
                              label: Text(station.isHost ? 'Request Slot' : 'Book Bay'),
                            )
                          : FilledButton.icon(
                              onPressed: () => _launchNav(context),
                              icon: const Icon(Icons.directions_rounded, size: 18),
                              label: const Text('Navigate'),
                            ),
                    ),
                  ],
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

class _MetricChip extends StatelessWidget {
  final IconData icon;
  final String text;

  const _MetricChip(this.icon, this.text);

  @override
  Widget build(BuildContext context) {
    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        Icon(icon, size: 14, color: VoltColors.emeraldBright),
        const SizedBox(width: 4),
        Flexible(
          child: Text(
            text,
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
            style: VoltTheme.body(size: 12.5, weight: FontWeight.w600, color: VoltColors.ink),
          ),
        ),
      ],
    );
  }
}
