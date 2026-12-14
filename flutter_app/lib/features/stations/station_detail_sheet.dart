import 'package:flutter/material.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../core/theme/volt_theme.dart';
import '../../shared/volt_widgets.dart';
import 'station_model.dart';

class StationDetailSheet extends StatelessWidget {
  final StationModel station;
  final VoidCallback onBookPressed;

  const StationDetailSheet({
    super.key,
    required this.station,
    required this.onBookPressed,
  });

  Future<void> _navigateExternal(BuildContext context) async {
    final googleUri = Uri.parse(
      'https://www.google.com/maps/dir/?api=1&destination=${station.lat},${station.lng}',
    );
    final osmUri = Uri.parse(
      'https://www.openstreetmap.org/?mlat=${station.lat}&mlon=${station.lng}#map=16/${station.lat}/${station.lng}',
    );
    if (await canLaunchUrl(googleUri)) {
      await launchUrl(googleUri, mode: LaunchMode.externalApplication);
      return;
    }
    if (await canLaunchUrl(osmUri)) {
      await launchUrl(osmUri, mode: LaunchMode.externalApplication);
      return;
    }
    if (context.mounted) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('No maps app available to open navigation.')),
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    final photo = (station.photoUrl != null && station.photoUrl!.isNotEmpty)
        ? station.photoUrl!
        : station.image;

    return Padding(
      padding: const EdgeInsets.fromLTRB(20, 14, 20, 24),
      child: SingleChildScrollView(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Center(
              child: Container(
                width: 42,
                height: 4,
                decoration: BoxDecoration(
                  color: VoltColors.borderStrong,
                  borderRadius: BorderRadius.circular(99),
                ),
              ),
            ),
            const SizedBox(height: 14),

            if (photo.startsWith('http'))
              ClipRRect(
                borderRadius: BorderRadius.circular(16),
                child: Image.network(
                  photo,
                  height: 165,
                  width: double.infinity,
                  fit: BoxFit.cover,
                  errorBuilder: (_, _, _) => const SizedBox.shrink(),
                ),
              ),
            if (photo.startsWith('http')) const SizedBox(height: 14),

            Wrap(
              spacing: 8,
              runSpacing: 6,
              children: [
                VoltBadge(
                  label: station.isHost
                      ? 'Host · ${station.hostCategory ?? 'private'}'
                      : (station.isLiveExternal ? station.sourceLabel : 'Public Charger'),
                  fg: station.isHost ? VoltColors.hostOrange : VoltColors.publicBlue,
                  bg: station.isHost ? VoltColors.hostOrangeSoft : VoltColors.publicBlueSoft,
                ),
                if (station.verified)
                  const VoltBadge(
                    label: 'Verified',
                    fg: VoltColors.emeraldBright,
                    bg: VoltColors.emeraldSoft,
                    icon: Icons.verified_rounded,
                  ),
                VoltBadge(
                  label: station.isOpenNow ? 'Open ${station.openFrom}–${station.openTo}' : 'Closed now',
                  fg: station.isOpenNow ? VoltColors.emeraldBright : VoltColors.inkMuted,
                  bg: VoltColors.surfaceElevated,
                ),
              ],
            ),
            const SizedBox(height: 10),
            Text(station.name, style: VoltTheme.display(size: 22)),
            const SizedBox(height: 4),
            Text(station.address, style: VoltTheme.body(size: 13.5, color: VoltColors.inkSecondary)),
            const SizedBox(height: 14),

            // Core specs box
            Container(
              padding: const EdgeInsets.all(14),
              decoration: BoxDecoration(
                color: VoltColors.surfaceElevated,
                borderRadius: BorderRadius.circular(16),
                border: Border.all(color: VoltColors.border),
              ),
              child: Column(
                children: [
                  _DetailRow('Connector', '${station.connectorType} (${station.compatible ? 'Compatible' : 'Incompatible'})'),
                  _DetailRow('Power', '${station.chargerKw.toStringAsFixed(1)} kW (${station.isSlowCharger ? 'Slow AC' : 'Fast Charger'})'),
                  _DetailRow('Tariff', '₹${station.pricePerKwh.toStringAsFixed(0)}/kWh · Est. ₹${station.estimatedCost.toStringAsFixed(0)}'),
                  _DetailRow('Available Bays (Walk-in)', '${station.availableSlots} of ${station.totalSlots} free'),
                  _DetailRow('Rating', '★ ${station.rating.toStringAsFixed(1)} (${station.ratingCount} reviews)'),
                  _DetailRow('Time Estimate', '${station.travelTimeMin.round()}m drive + ${station.waitTimeMin.round()}m wait + ${station.chargingTimeMin.round()}m charge'),
                ],
              ),
            ),

            if (station.isHost) ...[
              const SizedBox(height: 12),
              Container(
                padding: const EdgeInsets.all(12),
                decoration: BoxDecoration(
                  color: VoltColors.hostOrangeSoft,
                  borderRadius: BorderRadius.circular(14),
                  border: Border.all(color: VoltColors.hostOrangeBorder),
                ),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      children: [
                        const Icon(Icons.shield_outlined, color: VoltColors.hostOrange, size: 18),
                        const SizedBox(width: 8),
                        Text(
                          'Community Host & Safety',
                          style: VoltTheme.body(weight: FontWeight.w700, color: VoltColors.hostOrange),
                        ),
                      ],
                    ),
                    const SizedBox(height: 6),
                    Text(
                      'Host: ${station.hostName ?? 'Verified Member'} · Phone: ${station.hostPhone ?? 'Hidden'}\n'
                      'Full phone number is unlocked automatically once your slot request is accepted. Registered hosts confirm earthing, MCB protection, and proper EVSE/15A socket.',
                      style: VoltTheme.body(size: 12, color: VoltColors.inkSecondary, height: 1.45),
                    ),
                  ],
                ),
              ),
            ],

            const SizedBox(height: 18),
            Row(
              children: [
                Expanded(
                  child: station.canBook
                      ? OutlinedButton.icon(
                          onPressed: () => _navigateExternal(context),
                          icon: const Icon(Icons.directions_rounded),
                          label: const Text('Navigate'),
                        )
                      : OutlinedButton(
                          onPressed: () => Navigator.pop(context),
                          child: const Text('Close'),
                        ),
                ),
                const SizedBox(width: 12),
                Expanded(
                  flex: 2,
                  child: station.canBook
                      ? FilledButton.icon(
                          onPressed: () {
                            Navigator.pop(context);
                            onBookPressed();
                          },
                          icon: Icon(
                            station.isHost ? Icons.send_rounded : Icons.event_available_rounded,
                          ),
                          label: Text(station.isHost ? 'Request Slot' : 'Book Bay'),
                        )
                      : FilledButton.icon(
                          onPressed: () => _navigateExternal(context),
                          icon: const Icon(Icons.directions_rounded),
                          label: const Text('Open in Google Maps'),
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

class _DetailRow extends StatelessWidget {
  final String label;
  final String value;

  const _DetailRow(this.label, this.value);

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 5),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Expanded(
            flex: 4,
            child: Text(label, style: VoltTheme.body(size: 12.5, color: VoltColors.inkMuted)),
          ),
          Expanded(
            flex: 5,
            child: Text(
              value,
              textAlign: TextAlign.right,
              style: VoltTheme.body(size: 12.5, weight: FontWeight.w700, color: VoltColors.ink),
            ),
          ),
        ],
      ),
    );
  }
}
