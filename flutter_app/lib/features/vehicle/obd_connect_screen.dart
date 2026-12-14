import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../core/theme/volt_theme.dart';
import '../../shared/volt_widgets.dart';
import 'obd_service.dart';
import 'vehicle_profiles.dart';
import 'vehicle_provider.dart';

class ObdConnectScreen extends StatelessWidget {
  final VoidCallback onUseManual;

  const ObdConnectScreen({super.key, required this.onUseManual});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: Text('OBD-II Battery Sync', style: VoltTheme.display(size: 19)),
      ),
      body: SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(16),
          child: ObdConnectPanel(onUseManual: () {
            Navigator.pop(context);
            onUseManual();
          }),
        ),
      ),
    );
  }
}

class ObdConnectPanel extends StatefulWidget {
  final VoidCallback onUseManual;
  final bool startOnWifi;

  const ObdConnectPanel({
    super.key,
    required this.onUseManual,
    this.startOnWifi = false,
  });

  @override
  State<ObdConnectPanel> createState() => _ObdConnectPanelState();
}

class _ObdConnectPanelState extends State<ObdConnectPanel> {
  final _hostCtrl = TextEditingController(text: '192.168.0.10');
  final _portCtrl = TextEditingController(text: '35000');
  late bool _wifiTab;

  @override
  void initState() {
    super.initState();
    _wifiTab = widget.startOnWifi;
  }

  @override
  void dispose() {
    _hostCtrl.dispose();
    _portCtrl.dispose();
    super.dispose();
  }

  (String label, Color fg, Color bg) _statusBadge(ObdConnectionState s) {
    switch (s) {
      case ObdConnectionState.connected:
        return ('Connected', VoltColors.emeraldBright, VoltColors.emeraldSoft);
      case ObdConnectionState.scanning:
        return ('Scanning', VoltColors.publicBlue, VoltColors.publicBlueSoft);
      case ObdConnectionState.connecting:
        return ('Connecting', VoltColors.amber, VoltColors.amberSoft);
      case ObdConnectionState.unsupported:
        return ('Unsupported', VoltColors.hostOrange, VoltColors.hostOrangeSoft);
      case ObdConnectionState.error:
        return ('Error', VoltColors.emergencyRed, VoltColors.emergencySoft);
      case ObdConnectionState.disconnected:
        return ('Disconnected', VoltColors.inkMuted, VoltColors.surfaceElevated);
    }
  }

  @override
  Widget build(BuildContext context) {
    final vp = context.watch<VehicleProvider>();
    final profile = vp.obdProfile;
    final badge = _statusBadge(vp.obdState);

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        // Status + Active EV card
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
              Row(
                children: [
                  VoltBadge(label: 'Experimental', fg: VoltColors.amber, bg: VoltColors.amberSoft),
                  const SizedBox(width: 8),
                  VoltBadge(label: badge.$1, fg: badge.$2, bg: badge.$3),
                  const Spacer(),
                  if (vp.obdState == ObdConnectionState.connected)
                    TextButton(
                      onPressed: vp.disconnectObd,
                      child: const Text('Disconnect'),
                    ),
                ],
              ),
              const SizedBox(height: 12),
              Text(vp.activeVehicle.model, style: VoltTheme.display(size: 18)),
              const SizedBox(height: 4),
              Text(
                profile.supportsLiveObd
                    ? profile.note
                    : VehicleProfileRegistry.unsupportedMessage,
                style: VoltTheme.body(
                  size: 12.5,
                  color: profile.supportsLiveObd ? VoltColors.inkSecondary : VoltColors.hostOrange,
                  height: 1.4,
                ),
              ),
              if (vp.obdMessage != null) ...[
                const SizedBox(height: 10),
                Container(
                  width: double.infinity,
                  padding: const EdgeInsets.all(12),
                  decoration: BoxDecoration(
                    color: badge.$3,
                    borderRadius: BorderRadius.circular(12),
                    border: Border.all(color: badge.$2.withValues(alpha: 0.35)),
                  ),
                  child: Text(
                    vp.obdMessage!,
                    style: VoltTheme.body(size: 12.5, weight: FontWeight.w600, color: VoltColors.ink),
                  ),
                ),
              ],
            ],
          ),
        ),
        const SizedBox(height: 14),

        // Bluetooth vs Wi-Fi Toggle
        SegmentedButton<bool>(
          segments: const [
            ButtonSegment<bool>(
              value: false,
              icon: Icon(Icons.bluetooth_rounded, size: 17),
              label: Text('Bluetooth BLE'),
            ),
            ButtonSegment<bool>(
              value: true,
              icon: Icon(Icons.wifi_rounded, size: 17),
              label: Text('Wi-Fi Dongle'),
            ),
          ],
          selected: {_wifiTab},
          onSelectionChanged: (sel) => setState(() => _wifiTab = sel.first),
        ),
        const SizedBox(height: 14),

        if (!_wifiTab) ...[
          Card(
            clipBehavior: Clip.antiAlias,
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                Text('ELM327 Bluetooth Low Energy', style: VoltTheme.display(size: 16)),
                const SizedBox(height: 6),
                Text(
                  'Requires Bluetooth ON & nearby devices permission. Most Indian EVs do not broadcast SoC over standard OBD-II PIDs yet.',
                  style: VoltTheme.body(size: 12.5, color: VoltColors.inkMuted, height: 1.4),
                ),
                const SizedBox(height: 14),
                FilledButton.icon(
                  onPressed: vp.obdState == ObdConnectionState.scanning ||
                          vp.obdState == ObdConnectionState.connecting
                      ? null
                      : vp.startBleScan,
                  icon: vp.obdState == ObdConnectionState.scanning
                      ? const SizedBox(
                          width: 18,
                          height: 18,
                          child: CircularProgressIndicator(strokeWidth: 2),
                        )
                      : const Icon(Icons.bluetooth_searching_rounded),
                  label: Text(
                    vp.obdState == ObdConnectionState.scanning
                        ? 'Scanning BLE devices...'
                        : 'Scan ELM327 Devices',
                  ),
                ),
                if (vp.scannedDevices.isNotEmpty) ...[
                  const SizedBox(height: 12),
                  ...vp.scannedDevices.map(
                    (dev) => ListTile(
                      contentPadding: EdgeInsets.zero,
                      leading: const CircleAvatar(
                        backgroundColor: VoltColors.publicBlueSoft,
                        child: Icon(Icons.bluetooth, color: VoltColors.publicBlue, size: 20),
                      ),
                      title: Text(dev.name, style: VoltTheme.body(weight: FontWeight.w700, color: VoltColors.ink)),
                      subtitle: Text('RSSI ${dev.rssi} dBm · ${dev.id}',
                          style: VoltTheme.body(size: 11.5, color: VoltColors.inkMuted)),
                      trailing: OutlinedButton(
                        onPressed: vp.obdState == ObdConnectionState.connecting
                            ? null
                            : () => vp.connectBleDevice(dev),
                        child: const Text('Connect'),
                      ),
                    ),
                  ),
                ],
              ],
            ),
            ),
          ),
        ] else ...[
          Container(
            padding: const EdgeInsets.all(16),
            decoration: BoxDecoration(
              color: VoltColors.surface,
              borderRadius: BorderRadius.circular(18),
              border: Border.all(color: VoltColors.border),
            ),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                Text('Wi-Fi ELM327 Adapter', style: VoltTheme.display(size: 16)),
                const SizedBox(height: 6),
                Container(
                  padding: const EdgeInsets.all(10),
                  decoration: BoxDecoration(
                    color: VoltColors.amberSoft,
                    borderRadius: BorderRadius.circular(10),
                    border: Border.all(color: VoltColors.amberBorder),
                  ),
                  child: Text(
                    'Note: Joining the OBD dongle Wi-Fi usually pauses mobile internet. VoltRoute caches your last chargers and battery % automatically.',
                    style: VoltTheme.body(size: 12, color: VoltColors.amber, height: 1.4),
                  ),
                ),
                const SizedBox(height: 12),
                Row(
                  children: [
                    Expanded(
                      flex: 2,
                      child: TextField(
                        controller: _hostCtrl,
                        decoration: const InputDecoration(labelText: 'Dongle IP'),
                      ),
                    ),
                    const SizedBox(width: 10),
                    Expanded(
                      child: TextField(
                        controller: _portCtrl,
                        keyboardType: TextInputType.number,
                        decoration: const InputDecoration(labelText: 'Port'),
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 12),
                FilledButton.icon(
                  onPressed: vp.obdState == ObdConnectionState.connecting
                      ? null
                      : () {
                          final port = int.tryParse(_portCtrl.text.trim()) ?? 35000;
                          vp.connectWifiObd(host: _hostCtrl.text, port: port);
                        },
                  icon: vp.obdState == ObdConnectionState.connecting
                      ? const SizedBox(
                          width: 18,
                          height: 18,
                          child: CircularProgressIndicator(strokeWidth: 2),
                        )
                      : const Icon(Icons.wifi_tethering_rounded),
                  label: const Text('Connect Wi-Fi OBD'),
                ),
              ],
            ),
          ),
        ],

        // Optional Demo Mode card ONLY when user explicitly turns it ON in Settings
        if (vp.obdDemoMode) ...[
          const SizedBox(height: 14),
          Container(
            padding: const EdgeInsets.all(14),
            decoration: BoxDecoration(
              color: VoltColors.emeraldSoft,
              borderRadius: BorderRadius.circular(16),
              border: Border.all(color: VoltColors.emeraldBorder),
            ),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  'DEMO MODE ACTIVE (Settings opt-in)',
                  style: VoltTheme.body(size: 12, weight: FontWeight.w800, color: VoltColors.emeraldBright),
                ),
                const SizedBox(height: 4),
                Text(
                  'Simulate a live telemetry drop to test >=2% auto-refresh:',
                  style: VoltTheme.body(size: 12, color: VoltColors.inkSecondary),
                ),
                const SizedBox(height: 8),
                Wrap(
                  spacing: 8,
                  children: [12.0, 28.0, 56.0, 82.0].map((val) {
                    return ActionChip(
                      label: Text('${val.toInt()}%'),
                      onPressed: () => vp.applyDemoObdReading(val),
                    );
                  }).toList(),
                ),
              ],
            ),
          ),
        ],

        const SizedBox(height: 14),
        OutlinedButton.icon(
          onPressed: widget.onUseManual,
          icon: const Icon(Icons.tune_rounded),
          label: const Text('Use manual battery % instead'),
        ),
      ],
    );
  }
}
