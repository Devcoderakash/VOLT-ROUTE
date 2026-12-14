import 'dart:math' as math;

import 'package:flutter/material.dart';
import 'package:flutter_map/flutter_map.dart';
import 'package:latlong2/latlong.dart';
import 'package:provider/provider.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../core/theme/volt_theme.dart';
import '../../shared/volt_widgets.dart';
import '../vehicle/vehicle_provider.dart';
import 'location_picker_sheet.dart';
import 'station_detail_sheet.dart';
import 'station_model.dart';
import 'station_provider.dart';

class MapScreen extends StatefulWidget {
  final void Function(StationModel station) onBookStation;

  const MapScreen({super.key, required this.onBookStation});

  @override
  State<MapScreen> createState() => _MapScreenState();
}

class _MapScreenState extends State<MapScreen> {
  final MapController _mapController = MapController();
  final PageController _cardController = PageController(viewportFraction: 0.88);

  String? _selectedStationId;
  double? _lastLat;
  double? _lastLng;
  int _lastStationCount = -1;
  LatLng? _pannedCenter;
  bool _showSearchThisArea = false;
  bool _mapReady = false;
  bool _useFallbackTiles = false;
  int _tileErrors = 0;
  double _zoom = 12.6;

  @override
  void dispose() {
    _cardController.dispose();
    super.dispose();
  }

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

  Future<void> _navigateTo(StationModel s) async {
    final uri = Uri.parse(
      'https://www.google.com/maps/dir/?api=1&destination=${s.lat},${s.lng}',
    );
    if (await canLaunchUrl(uri)) {
      await launchUrl(uri, mode: LaunchMode.externalApplication);
      return;
    }
    if (mounted) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('No maps app available to open navigation.')),
      );
    }
  }

  void _selectFromMarker(StationModel s, List<StationModel> list) {
    setState(() => _selectedStationId = s.stationId);
    if (_mapReady) {
      try {
        _mapController.move(LatLng(s.lat, s.lng), _zoom.clamp(12.5, 16.0));
      } catch (_) {}
    }
    final idx = list.indexWhere((e) => e.stationId == s.stationId);
    if (idx >= 0 && _cardController.hasClients) {
      _cardController.animateToPage(
        idx,
        duration: const Duration(milliseconds: 280),
        curve: Curves.easeOutCubic,
      );
    }
  }

  void _fitCameraToOriginAndStations(StationProvider sp, List<StationModel> stations) {
    if (!_mapReady || !mounted) return;
    final center = LatLng(sp.userLat, sp.userLng);
    try {
      final nearbyPts = <LatLng>[center];
      for (final s in stations.take(6)) {
        if (s.distanceKm <= 80.0) {
          nearbyPts.add(LatLng(s.lat, s.lng));
        }
      }
      if (nearbyPts.length >= 2) {
        final bounds = LatLngBounds.fromPoints(nearbyPts);
        _mapController.fitCamera(
          CameraFit.bounds(
            bounds: bounds,
            padding: const EdgeInsets.fromLTRB(44, 150, 44, 210),
            maxZoom: 14.2,
          ),
        );
      } else {
        _mapController.move(center, 12.6);
      }
    } catch (_) {
      try {
        _mapController.move(center, 12.6);
      } catch (_) {}
    }
  }

  void _syncCameraIfChanged(StationProvider sp, List<StationModel> stations) {
    if (!_mapReady) return;
    if (_lastLat != sp.userLat ||
        _lastLng != sp.userLng ||
        _lastStationCount != stations.length) {
      _lastLat = sp.userLat;
      _lastLng = sp.userLng;
      _lastStationCount = stations.length;
      _showSearchThisArea = false;
      WidgetsBinding.instance.addPostFrameCallback((_) {
        _fitCameraToOriginAndStations(sp, stations);
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    final vp = context.watch<VehicleProvider>();
    final sp = context.watch<StationProvider>();
    final stations = sp.filteredStations;
    _syncCameraIfChanged(sp, stations);

    final center = LatLng(sp.userLat, sp.userLng);
    // Keep visual radius ring bounded so Canvas does not blow up at city zoom levels
    final rangeMeters = (vp.remainingRangeKm.clamp(1.0, 120.0)) * 1000.0;

    StationModel? focused;
    if (stations.isNotEmpty) {
      focused = stations.firstWhere(
        (s) => s.stationId == _selectedStationId,
        orElse: () => stations.first,
      );
    }

    return LayoutBuilder(
      builder: (context, constraints) {
        final cardHeight = math.min(184.0, math.max(168.0, constraints.maxHeight * 0.30));
        final fabBottom = stations.isNotEmpty ? cardHeight + 22 : 22.0;

        return Stack(
          children: [
            FlutterMap(
              mapController: _mapController,
              options: MapOptions(
                initialCenter: center,
                initialZoom: _zoom,
                onMapReady: () {
                  _mapReady = true;
                  _lastLat = sp.userLat;
                  _lastLng = sp.userLng;
                  _lastStationCount = stations.length;
                  _fitCameraToOriginAndStations(sp, stations);
                },
                onPositionChanged: (camera, hasGesture) {
                  _zoom = camera.zoom;
                  if (hasGesture) {
                    final dist = const Distance().as(LengthUnit.Kilometer, center, camera.center);
                    if (dist > 1.5 && mounted) {
                      setState(() {
                        _pannedCenter = camera.center;
                        _showSearchThisArea = true;
                      });
                    }
                  }
                },
              ),
              children: [
                // OpenStreetMap tiles only (same map source as Website Leaflet; zero Carto API key watermark)
                TileLayer(
                  urlTemplate: _useFallbackTiles
                      ? 'https://tile.openstreetmap.de/{z}/{x}/{y}.png'
                      : 'https://tile.openstreetmap.org/{z}/{x}/{y}.png',
                  userAgentPackageName: 'com.voltroute.voltroute_app',
                  tileProvider: NetworkTileProvider(
                    headers: {
                      'User-Agent': 'VoltRoute/1.0 (+https://volt-route.vercel.app)',
                    },
                  ),
                  errorTileCallback: (_, err, _) {
                    final msg = err.toString();
                    // Ignore normal request cancellations while zooming/panning
                    if (msg.contains('Abort') || msg.contains('canceled') || msg.contains('closed')) {
                      return;
                    }
                    if (!_useFallbackTiles) {
                      _tileErrors++;
                      if (_tileErrors >= 8 && mounted) {
                        setState(() => _useFallbackTiles = true);
                      }
                    }
                  },
                ),
                CircleLayer(
                  circles: [
                    CircleMarker(
                      point: center,
                      radius: rangeMeters,
                      useRadiusInMeter: true,
                      color: VoltColors.emerald.withValues(alpha: 0.08),
                      borderColor: VoltColors.emerald.withValues(alpha: 0.55),
                      borderStrokeWidth: 2,
                    ),
                  ],
                ),
                if (focused != null)
                  PolylineLayer(
                    polylines: [
                      Polyline(
                        points: [center, LatLng(focused.lat, focused.lng)],
                        strokeWidth: 4.0,
                        color: VoltColors.emerald,
                        pattern: StrokePattern.dashed(segments: const [10, 8]),
                        borderColor: Colors.white.withValues(alpha: 0.8),
                        borderStrokeWidth: 1.4,
                      ),
                    ],
                  ),
                MarkerLayer(
                  markers: [
                    // User Origin Marker (.ev-marker-user)
                    Marker(
                      point: center,
                      width: 34,
                      height: 34,
                      child: Container(
                        decoration: BoxDecoration(
                          color: VoltColors.darkCard,
                          shape: BoxShape.circle,
                          border: Border.all(color: VoltColors.emerald, width: 3),
                          boxShadow: const [BoxShadow(blurRadius: 8, color: Colors.black38)],
                        ),
                        child: const Icon(Icons.navigation_rounded, color: Colors.white, size: 16),
                      ),
                    ),
                    ...stations.asMap().entries.map((entry) {
                      final idx = entry.key;
                      final s = entry.value;
                      final isBest = idx == 0;
                      final isSelected = focused?.stationId == s.stationId;
                      Color pinColor = s.isHost ? VoltColors.hostOrange : VoltColors.publicBlue;
                      if (s.lastResortRescue) {
                        pinColor = VoltColors.emergencyRed;
                      } else if (isBest || isSelected) {
                        pinColor = VoltColors.emerald;
                      }

                      final dim = isSelected || isBest ? 46.0 : 38.0;
                      return Marker(
                        point: LatLng(s.lat, s.lng),
                        width: dim,
                        height: dim,
                        child: GestureDetector(
                          onTap: () => _selectFromMarker(s, stations),
                          child: AnimatedContainer(
                            duration: const Duration(milliseconds: 160),
                            decoration: BoxDecoration(
                              color: pinColor,
                              shape: BoxShape.circle,
                              border: Border.all(
                                color: isSelected ? const Color(0xFFFBBF24) : Colors.white,
                                width: isSelected ? 3 : 2.5,
                              ),
                              boxShadow: [
                                BoxShadow(
                                  blurRadius: isSelected ? 12 : 6,
                                  color: Colors.black.withValues(alpha: 0.35),
                                ),
                              ],
                            ),
                            child: Icon(
                              s.isHost
                                  ? Icons.home_work_rounded
                                  : (isBest ? Icons.bolt_rounded : Icons.ev_station_rounded),
                              color: Colors.white,
                              size: isSelected || isBest ? 22 : 18,
                            ),
                          ),
                        ),
                      );
                    }),
                  ],
                ),
              ],
            ),

            // Top Search & Website-style Map Legend Overlay
            Positioned(
              top: 12,
              left: 12,
              right: 12,
              child: Center(
                child: ConstrainedBox(
                  constraints: const BoxConstraints(maxWidth: 680),
                  child: Column(
                    children: [
                      Container(
                        padding: const EdgeInsets.fromLTRB(12, 10, 12, 10),
                        decoration: BoxDecoration(
                          color: VoltColors.surface.withValues(alpha: 0.96),
                          borderRadius: BorderRadius.circular(18),
                          border: Border.all(color: VoltColors.border),
                          boxShadow: const [
                            BoxShadow(
                              color: Color(0x141C1917),
                              blurRadius: 14,
                              offset: Offset(0, 4),
                            ),
                          ],
                        ),
                        child: Column(
                          children: [
                            InkWell(
                              borderRadius: BorderRadius.circular(10),
                              onTap: () => showLocationPickerSheet(context),
                              child: Row(
                                children: [
                                  const Icon(Icons.search_rounded,
                                      size: 19, color: VoltColors.emerald),
                                  const SizedBox(width: 8),
                                  Expanded(
                                    child: Text(
                                      sp.locationLabel,
                                      maxLines: 1,
                                      overflow: TextOverflow.ellipsis,
                                      style: VoltTheme.body(
                                        size: 13.5,
                                        weight: FontWeight.w700,
                                        color: VoltColors.ink,
                                      ),
                                    ),
                                  ),
                                  Text(
                                    'Change city',
                                    style: VoltTheme.body(
                                      size: 11.5,
                                      weight: FontWeight.w600,
                                      color: VoltColors.emerald,
                                    ),
                                  ),
                                ],
                              ),
                            ),
                            const SizedBox(height: 8),
                            const Divider(height: 1, color: VoltColors.border),
                            const SizedBox(height: 8),
                            Wrap(
                              alignment: WrapAlignment.spaceBetween,
                              crossAxisAlignment: WrapCrossAlignment.center,
                              spacing: 10,
                              runSpacing: 6,
                              children: [
                                const _LegendDot(color: VoltColors.emerald, label: 'Best'),
                                const _LegendDot(color: VoltColors.publicBlue, label: 'Public'),
                                const _LegendDot(color: VoltColors.hostOrange, label: 'Host'),
                                const _LegendDot(color: VoltColors.darkCard, label: 'You'),
                                VoltBadge(
                                  label: '${vp.remainingRangeKm.toStringAsFixed(0)} km range',
                                  fg: VoltColors.emeraldDark,
                                  bg: VoltColors.emeraldSoft,
                                  border: VoltColors.emeraldBorder,
                                ),
                              ],
                            ),
                          ],
                        ),
                      ),
                      if (_showSearchThisArea && _pannedCenter != null) ...[
                        const SizedBox(height: 10),
                        FilledButton.icon(
                          onPressed: sp.loading
                              ? null
                              : () {
                                  final c = _pannedCenter!;
                                  setState(() => _showSearchThisArea = false);
                                  sp.selectCoordinates(
                                    lat: c.latitude,
                                    lng: c.longitude,
                                    label:
                                        'Map Area (${c.latitude.toStringAsFixed(2)}, ${c.longitude.toStringAsFixed(2)})',
                                    vp: vp,
                                  );
                                },
                          style: FilledButton.styleFrom(
                            backgroundColor: VoltColors.darkCard,
                            foregroundColor: Colors.white,
                            minimumSize: const Size(160, 40),
                            padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
                            shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(99)),
                          ),
                          icon: const Icon(Icons.radar_rounded, size: 17),
                          label: Text(sp.loading ? 'Scanning...' : 'Search This Area'),
                        ),
                      ],
                    ],
                  ),
                ),
              ),
            ),

            // Map Zoom, Fit Pins & Recenter Controls
            Positioned(
              right: 12,
              bottom: fabBottom,
              child: Column(
                children: [
                  _MapCircleButton(
                    heroTag: 'map_fit_all',
                    icon: Icons.center_focus_strong_rounded,
                    onTap: () => _fitCameraToOriginAndStations(sp, stations),
                  ),
                  const SizedBox(height: 8),
                  _MapCircleButton(
                    heroTag: 'map_zoom_in',
                    icon: Icons.add_rounded,
                    onTap: () {
                      if (_mapReady) {
                        _mapController.move(
                          _mapController.camera.center,
                          (_zoom + 1).clamp(4.0, 18.0),
                        );
                      }
                    },
                  ),
                  const SizedBox(height: 8),
                  _MapCircleButton(
                    heroTag: 'map_zoom_out',
                    icon: Icons.remove_rounded,
                    onTap: () {
                      if (_mapReady) {
                        _mapController.move(
                          _mapController.camera.center,
                          (_zoom - 1).clamp(4.0, 18.0),
                        );
                      }
                    },
                  ),
                  const SizedBox(height: 8),
                  FloatingActionButton.small(
                    heroTag: 'recenter_map',
                    backgroundColor: VoltColors.surface,
                    foregroundColor: VoltColors.emerald,
                    onPressed: () async {
                      final messenger = ScaffoldMessenger.of(context);
                      final err = await sp.useCurrentGps(vp);
                      if (!mounted) return;
                      if (err != null) {
                        _fitCameraToOriginAndStations(sp, sp.filteredStations);
                        messenger.showSnackBar(SnackBar(content: Text(err)));
                      } else {
                        _fitCameraToOriginAndStations(sp, sp.filteredStations);
                      }
                    },
                    child: const Icon(Icons.my_location_rounded),
                  ),
                ],
              ),
            ),

            // Empty station overlay prompt on Map
            if (stations.isEmpty)
              Positioned(
                left: 20,
                right: 20,
                bottom: 24,
                child: Center(
                  child: ConstrainedBox(
                    constraints: const BoxConstraints(maxWidth: 440),
                    child: Container(
                      padding: const EdgeInsets.all(14),
                      decoration: BoxDecoration(
                        color: VoltColors.surface,
                        borderRadius: BorderRadius.circular(18),
                        border: Border.all(color: VoltColors.border),
                        boxShadow: const [BoxShadow(blurRadius: 16, color: Color(0x181C1917))],
                      ),
                      child: Row(
                        children: [
                          const Icon(Icons.place_outlined, color: VoltColors.emerald),
                          const SizedBox(width: 10),
                          Expanded(
                            child: Text(
                              sp.loading
                                  ? 'Loading real & host stations...'
                                  : 'Tap "Change city" to view chargers in Bhopal, Indore, Bengaluru, Mumbai & more.',
                              style: VoltTheme.body(size: 12.5, color: VoltColors.inkSecondary),
                            ),
                          ),
                          const SizedBox(width: 8),
                          FilledButton(
                            onPressed: () => showLocationPickerSheet(context),
                            style: FilledButton.styleFrom(
                              minimumSize: const Size(74, 38),
                              padding: const EdgeInsets.symmetric(horizontal: 12),
                            ),
                            child: const Text('Cities'),
                          ),
                        ],
                      ),
                    ),
                  ),
                ),
              ),

            // Synced Bottom Horizontal Station Preview Carousel
            if (stations.isNotEmpty)
              Positioned(
                left: 0,
                right: 0,
                bottom: 12,
                height: cardHeight,
                child: Center(
                  child: ConstrainedBox(
                    constraints: const BoxConstraints(maxWidth: 680),
                    child: PageView.builder(
                      controller: _cardController,
                      itemCount: stations.length,
                      onPageChanged: (idx) {
                        final s = stations[idx];
                        setState(() => _selectedStationId = s.stationId);
                        if (_mapReady) {
                          try {
                            _mapController.move(LatLng(s.lat, s.lng), _zoom.clamp(12.2, 16.0));
                          } catch (_) {}
                        }
                      },
                      itemBuilder: (_, idx) {
                        final s = stations[idx];
                        final isBest = idx == 0;
                        return Padding(
                          padding: const EdgeInsets.symmetric(horizontal: 6),
                          child: Container(
                            padding: const EdgeInsets.all(11),
                            decoration: BoxDecoration(
                              color: VoltColors.surface,
                              borderRadius: BorderRadius.circular(20),
                              border: Border.all(
                                color: isBest ? VoltColors.emerald : VoltColors.border,
                                width: isBest ? 1.8 : 1,
                              ),
                              boxShadow: const [
                                BoxShadow(
                                  color: Color(0x1E1C1917),
                                  blurRadius: 16,
                                  offset: Offset(0, 6),
                                ),
                              ],
                            ),
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Row(
                                  children: [
                                    Expanded(
                                      child: Wrap(
                                        spacing: 6,
                                        runSpacing: 4,
                                        children: [
                                          VoltBadge(
                                            label: isBest ? 'Best #1' : '#${idx + 1}',
                                            fg: isBest ? Colors.white : VoltColors.ink,
                                            bg: isBest
                                                ? VoltColors.emerald
                                                : VoltColors.surfaceElevated,
                                          ),
                                          VoltBadge(
                                            label: s.isHost ? 'Host' : s.sourceLabel,
                                            fg: s.isHost
                                                ? VoltColors.hostOrange
                                                : VoltColors.publicBlue,
                                            bg: s.isHost
                                                ? VoltColors.hostOrangeSoft
                                                : VoltColors.publicBlueSoft,
                                          ),
                                        ],
                                      ),
                                    ),
                                    const SizedBox(width: 6),
                                    Text(
                                      '${s.distanceKm.toStringAsFixed(1)} km · ${s.travelTimeMin.round()}m',
                                      style: VoltTheme.body(
                                        size: 11.5,
                                        weight: FontWeight.w700,
                                        color: VoltColors.emeraldDark,
                                      ),
                                    ),
                                  ],
                                ),
                                const SizedBox(height: 4),
                                Text(
                                  s.name,
                                  maxLines: 1,
                                  overflow: TextOverflow.ellipsis,
                                  style: VoltTheme.display(size: 15),
                                ),
                                Text(
                                  '${s.chargerKw.toStringAsFixed(0)} kW · ${s.connectorType} · ${s.address}',
                                  maxLines: 1,
                                  overflow: TextOverflow.ellipsis,
                                  style: VoltTheme.body(size: 11.5, color: VoltColors.inkMuted),
                                ),
                                const Spacer(),
                                Row(
                                  children: [
                                    Expanded(
                                      child: OutlinedButton(
                                        onPressed: () => _openDetails(s),
                                        style: OutlinedButton.styleFrom(
                                          minimumSize: const Size(0, 36),
                                          padding: const EdgeInsets.symmetric(horizontal: 10),
                                        ),
                                        child: const Text('Details'),
                                      ),
                                    ),
                                    const SizedBox(width: 8),
                                    Expanded(
                                      flex: 2,
                                      child: s.canBook
                                          ? FilledButton.icon(
                                              onPressed: () => widget.onBookStation(s),
                                              style: FilledButton.styleFrom(
                                                minimumSize: const Size(0, 36),
                                              ),
                                              icon: Icon(
                                                s.isHost
                                                    ? Icons.send_rounded
                                                    : Icons.event_available_rounded,
                                                size: 16,
                                              ),
                                              label: Text(
                                                s.isHost ? 'Request Slot' : 'Book Bay',
                                                maxLines: 1,
                                                overflow: TextOverflow.ellipsis,
                                              ),
                                            )
                                          : FilledButton.icon(
                                              onPressed: () => _navigateTo(s),
                                              style: FilledButton.styleFrom(
                                                minimumSize: const Size(0, 36),
                                              ),
                                              icon: const Icon(Icons.directions_rounded, size: 16),
                                              label: const Text('Navigate'),
                                            ),
                                    ),
                                  ],
                                ),
                              ],
                            ),
                          ),
                        );
                      },
                    ),
                  ),
                ),
              ),
          ],
        );
      },
    );
  }
}

class _MapCircleButton extends StatelessWidget {
  final String heroTag;
  final IconData icon;
  final VoidCallback onTap;

  const _MapCircleButton({
    required this.heroTag,
    required this.icon,
    required this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    return FloatingActionButton.small(
      heroTag: heroTag,
      backgroundColor: VoltColors.surface,
      foregroundColor: VoltColors.ink,
      onPressed: onTap,
      child: Icon(icon),
    );
  }
}

class _LegendDot extends StatelessWidget {
  final Color color;
  final String label;

  const _LegendDot({required this.color, required this.label});

  @override
  Widget build(BuildContext context) {
    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        Container(
          width: 10,
          height: 10,
          decoration: BoxDecoration(color: color, shape: BoxShape.circle),
        ),
        const SizedBox(width: 5),
        Text(
          label,
          style: VoltTheme.body(size: 11.5, weight: FontWeight.w600, color: VoltColors.ink),
        ),
      ],
    );
  }
}
