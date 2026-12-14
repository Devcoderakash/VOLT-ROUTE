import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../core/theme/volt_theme.dart';
import '../vehicle/vehicle_provider.dart';
import 'station_provider.dart';

class _QuickCity {
  final String label;
  final double lat;
  final double lng;

  const _QuickCity(this.label, this.lat, this.lng);
}

const List<_QuickCity> _kIndiaCities = [
  _QuickCity('Bengaluru (MG Rd)', 12.9716, 77.5946),
  _QuickCity('Bhopal (MP Nagar)', 23.2332, 77.4343),
  _QuickCity('Indore (Vijay Nagar)', 22.7441, 75.8935),
  _QuickCity('Mumbai (BKC)', 19.0596, 72.8656),
  _QuickCity('Hyderabad (Hitech)', 17.4435, 78.3772),
  _QuickCity('Pune (Hinjewadi)', 18.5913, 73.7389),
  _QuickCity('Chennai (OMR)', 12.9896, 80.2485),
  _QuickCity('New Delhi (CP)', 28.6315, 77.2167),
];

Future<void> showLocationPickerSheet(BuildContext context) {
  return showModalBottomSheet<void>(
    context: context,
    isScrollControlled: true,
    useSafeArea: true,
    builder: (_) => const _LocationPickerSheet(),
  );
}

class _LocationPickerSheet extends StatefulWidget {
  const _LocationPickerSheet();

  @override
  State<_LocationPickerSheet> createState() => _LocationPickerSheetState();
}

class _LocationPickerSheetState extends State<_LocationPickerSheet> {
  final _searchCtrl = TextEditingController();
  List<Map<String, dynamic>> _results = const [];
  bool _searching = false;
  String? _searchError;

  @override
  void dispose() {
    _searchCtrl.dispose();
    super.dispose();
  }

  Future<void> _runSearch() async {
    final q = _searchCtrl.text.trim();
    if (q.length < 2) {
      setState(() => _searchError = 'Type at least 2 characters to search.');
      return;
    }
    setState(() {
      _searching = true;
      _searchError = null;
    });
    try {
      final rows = await context.read<StationProvider>().searchLocation(q);
      if (!mounted) return;
      setState(() {
        _results = rows;
        _searching = false;
        if (rows.isEmpty) {
          _searchError = 'No places found for "$q". Try a city or landmark name.';
        }
      });
    } catch (e) {
      if (!mounted) return;
      setState(() {
        _searching = false;
        _searchError = e.toString();
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    final sp = context.read<StationProvider>();
    final vp = context.read<VehicleProvider>();
    final bottomInset = MediaQuery.of(context).viewInsets.bottom;

    return Padding(
      padding: EdgeInsets.fromLTRB(18, 14, 18, 22 + bottomInset),
      child: SingleChildScrollView(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Center(
              child: Container(
                width: 40,
                height: 4,
                decoration: BoxDecoration(
                  color: VoltColors.borderStrong,
                  borderRadius: BorderRadius.circular(99),
                ),
              ),
            ),
            const SizedBox(height: 14),
            Text('Choose Charging Location', style: VoltTheme.display(size: 20)),
            const SizedBox(height: 4),
            Text(
              'Use live GPS or search any city, area, or highway to fetch real chargers.',
              style: VoltTheme.body(size: 12.5, color: VoltColors.inkSecondary),
            ),
            const SizedBox(height: 14),

            // Live GPS Card
            InkWell(
              borderRadius: BorderRadius.circular(14),
              onTap: () async {
                Navigator.pop(context);
                final err = await sp.useCurrentGps(vp);
                if (err != null && context.mounted) {
                  ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(err)));
                }
              },
              child: Container(
                padding: const EdgeInsets.all(14),
                decoration: BoxDecoration(
                  color: VoltColors.emeraldSoft,
                  borderRadius: BorderRadius.circular(14),
                  border: Border.all(color: VoltColors.emeraldBorder),
                ),
                child: Row(
                  children: [
                    Container(
                      padding: const EdgeInsets.all(8),
                      decoration: BoxDecoration(
                        color: VoltColors.emerald,
                        borderRadius: BorderRadius.circular(10),
                      ),
                      child: const Icon(Icons.my_location_rounded, color: Colors.white, size: 18),
                    ),
                    const SizedBox(width: 12),
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            'Detect Live GPS Location',
                            style: VoltTheme.body(
                              size: 14,
                              weight: FontWeight.w700,
                              color: VoltColors.emeraldDark,
                            ),
                          ),
                          Text(
                            'Automatically find closest real chargers around you',
                            style: VoltTheme.body(size: 11.5, color: VoltColors.emeraldBright),
                          ),
                        ],
                      ),
                    ),
                    const Icon(Icons.chevron_right_rounded, color: VoltColors.emeraldDark),
                  ],
                ),
              ),
            ),
            const SizedBox(height: 14),

            // Live City / Highway Geocode Search
            Row(
              children: [
                Expanded(
                  child: TextField(
                    controller: _searchCtrl,
                    textInputAction: TextInputAction.search,
                    onSubmitted: (_) => _runSearch(),
                    decoration: const InputDecoration(
                      hintText: 'Search city, area or highway (e.g. Indore, Noida)',
                      prefixIcon: Icon(Icons.search_rounded),
                    ),
                  ),
                ),
                const SizedBox(width: 8),
                FilledButton(
                  onPressed: _searching ? null : _runSearch,
                  style: FilledButton.styleFrom(minimumSize: const Size(56, 52)),
                  child: _searching
                      ? const SizedBox(
                          width: 18,
                          height: 18,
                          child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white),
                        )
                      : const Text('Go'),
                ),
              ],
            ),

            if (_searchError != null) ...[
              const SizedBox(height: 10),
              Text(
                _searchError!,
                style: VoltTheme.body(size: 12.5, color: VoltColors.emergencyRed),
              ),
            ],

            if (_results.isNotEmpty) ...[
              const SizedBox(height: 12),
              Text(
                'Search Results',
                style: VoltTheme.body(size: 12, weight: FontWeight.w700, color: VoltColors.inkMuted),
              ),
              const SizedBox(height: 6),
              ..._results.map((r) {
                final name = (r['name'] ?? 'Selected Place').toString();
                final disp = (r['display_name'] ?? '').toString();
                final lat = (r['lat'] as num).toDouble();
                final lng = (r['lng'] as num).toDouble();
                return ListTile(
                  contentPadding: EdgeInsets.zero,
                  leading: const Icon(Icons.place_rounded, color: VoltColors.emerald),
                  title: Text(name, style: VoltTheme.body(size: 14, weight: FontWeight.w700, color: VoltColors.ink)),
                  subtitle: Text(
                    disp,
                    maxLines: 2,
                    overflow: TextOverflow.ellipsis,
                    style: VoltTheme.body(size: 11.5, color: VoltColors.inkMuted),
                  ),
                  onTap: () {
                    Navigator.pop(context);
                    sp.selectCoordinates(lat: lat, lng: lng, label: name, vp: vp);
                  },
                );
              }),
            ],

            const SizedBox(height: 14),
            Text(
              'Quick Cities',
              style: VoltTheme.body(size: 12, weight: FontWeight.w700, color: VoltColors.inkMuted),
            ),
            const SizedBox(height: 8),
            Wrap(
              spacing: 8,
              runSpacing: 8,
              children: _kIndiaCities
                  .map(
                    (c) => ActionChip(
                      label: Text(c.label),
                      onPressed: () {
                        Navigator.pop(context);
                        sp.selectCoordinates(lat: c.lat, lng: c.lng, label: c.label, vp: vp);
                      },
                    ),
                  )
                  .toList(),
            ),
          ],
        ),
      ),
    );
  }
}
