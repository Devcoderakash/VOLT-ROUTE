import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../core/config/app_config.dart';
import '../../core/theme/volt_theme.dart';
import '../auth/auth_provider.dart';
import 'obd_connect_screen.dart';
import 'vehicle_model.dart';
import 'vehicle_presets.dart';
import 'vehicle_provider.dart';

class VehicleSetupScreen extends StatefulWidget {
  final UserVehicle? existingVehicle;
  final bool isPostLoginFlow;
  final VoidCallback? onCompleted;

  const VehicleSetupScreen({
    super.key,
    this.existingVehicle,
    this.isPostLoginFlow = false,
    this.onCompleted,
  });

  @override
  State<VehicleSetupScreen> createState() => _VehicleSetupScreenState();
}

class _VehicleSetupScreenState extends State<VehicleSetupScreen> {
  final _formKey = GlobalKey<FormState>();
  late TextEditingController _modelCtrl;
  late TextEditingController _rangeCtrl;
  late TextEditingController _batteryCtrl;
  late TextEditingController _plateCtrl;

  String _connectorType = 'CCS2';
  String? _selectedPresetId;
  bool _isDefault = true;
  int _modeIndex = 0; // 0 = Manual, 1 = Bluetooth, 2 = Wi-Fi

  @override
  void initState() {
    super.initState();
    final v = widget.existingVehicle;
    if (v != null) {
      _modelCtrl = TextEditingController(text: v.model);
      _rangeCtrl = TextEditingController(text: v.rangeKm.toStringAsFixed(0));
      _batteryCtrl = TextEditingController(text: v.batteryKwh.toStringAsFixed(1));
      _plateCtrl = TextEditingController(text: v.plateNumber ?? '');
      _connectorType = AppConfig.connectorTypes.contains(v.connectorType)
          ? v.connectorType
          : 'CCS2';
      _isDefault = v.isDefault;
    } else {
      final first = kVehiclePresets.first;
      _selectedPresetId = first.id;
      _modelCtrl = TextEditingController(text: first.name);
      _rangeCtrl = TextEditingController(text: first.rangeKm.toStringAsFixed(0));
      _batteryCtrl = TextEditingController(text: first.batteryKwh.toStringAsFixed(1));
      _plateCtrl = TextEditingController();
      _connectorType = first.connectorType;
    }
  }

  @override
  void dispose() {
    _modelCtrl.dispose();
    _rangeCtrl.dispose();
    _batteryCtrl.dispose();
    _plateCtrl.dispose();
    super.dispose();
  }

  void _pickPreset(VehiclePreset preset) {
    setState(() {
      _selectedPresetId = preset.id;
      _modelCtrl.text = preset.name;
      _rangeCtrl.text = preset.rangeKm.toStringAsFixed(0);
      _batteryCtrl.text = preset.batteryKwh.toStringAsFixed(1);
      _connectorType = preset.connectorType;
    });
  }

  Future<void> _save() async {
    if (!(_formKey.currentState?.validate() ?? false)) return;
    final auth = context.read<AuthProvider>();
    final vp = context.read<VehicleProvider>();

    try {
      await vp.saveVehicle(
        isAuthenticated: auth.isAuthenticated,
        model: _modelCtrl.text.trim(),
        rangeKm: double.parse(_rangeCtrl.text.trim()),
        batteryKwh: double.parse(_batteryCtrl.text.trim()),
        connectorType: _connectorType,
        plateNumber: _plateCtrl.text.trim(),
        isDefault: _isDefault,
        editingVehicleId: widget.existingVehicle?.id,
      );
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Vehicle saved for your route planner.')),
      );
      if (widget.onCompleted != null) {
        widget.onCompleted!();
      } else if (Navigator.canPop(context)) {
        Navigator.pop(context, true);
      }
    } catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text(e.toString())),
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    final vp = context.watch<VehicleProvider>();
    final parsedRange = double.tryParse(_rangeCtrl.text.trim()) ?? vp.activeVehicle.rangeKm;
    final parsedBattery = double.tryParse(_batteryCtrl.text.trim()) ?? vp.activeVehicle.batteryKwh;
    final liveRangeKm = (vp.batterySoc / 100.0) * parsedRange;

    return Scaffold(
      backgroundColor: VoltColors.bg,
      appBar: AppBar(
        title: Text(
          widget.existingVehicle != null ? 'Edit Your Vehicle' : 'Add Your Vehicle',
          style: VoltTheme.display(size: 20),
        ),
        bottom: const PreferredSize(
          preferredSize: Size.fromHeight(1),
          child: Divider(height: 1, color: VoltColors.border),
        ),
        actions: [
          if (widget.isPostLoginFlow && widget.onCompleted != null)
            TextButton(
              onPressed: widget.onCompleted,
              child: const Text('Skip to Home'),
            ),
        ],
      ),
      body: SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.fromLTRB(18, 14, 18, 28),
          child: Center(
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 600),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
              // Website Home.js-matching Dark Charcoal EV Profile Showcase Card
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
                          padding: const EdgeInsets.all(8),
                          decoration: BoxDecoration(
                            color: VoltColors.emerald.withValues(alpha: 0.18),
                            borderRadius: BorderRadius.circular(10),
                          ),
                          child: const Icon(Icons.electric_car_rounded,
                              color: Color(0xFF34D399), size: 20),
                        ),
                        const SizedBox(width: 10),
                        Expanded(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Text(
                                'EV PROFILE',
                                style: VoltTheme.body(
                                  size: 10.5,
                                  weight: FontWeight.w700,
                                  color: const Color(0xFF34D399),
                                ),
                              ),
                              Text(
                                _modelCtrl.text.trim().isNotEmpty
                                    ? _modelCtrl.text.trim()
                                    : 'Custom Electric Vehicle',
                                maxLines: 1,
                                overflow: TextOverflow.ellipsis,
                                style: VoltTheme.display(size: 19, color: Colors.white),
                              ),
                            ],
                          ),
                        ),
                        Container(
                          padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
                          decoration: BoxDecoration(
                            color: VoltColors.emerald.withValues(alpha: 0.22),
                            borderRadius: BorderRadius.circular(99),
                          ),
                          child: Text(
                            '${vp.batterySoc.toInt()}% SoC',
                            style: VoltTheme.body(
                              size: 12,
                              weight: FontWeight.w700,
                              color: const Color(0xFF6EE7B7),
                            ),
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 14),
                    Row(
                      children: [
                        Expanded(
                          child: _DarkStatTile(
                            label: 'RATED RANGE',
                            value: '${parsedRange.toStringAsFixed(0)} km',
                          ),
                        ),
                        const SizedBox(width: 10),
                        Expanded(
                          child: _DarkStatTile(
                            label: 'PACK SIZE',
                            value: '${parsedBattery.toStringAsFixed(1)} kWh',
                          ),
                        ),
                        const SizedBox(width: 10),
                        Expanded(
                          child: _DarkStatTile(
                            label: 'PORT',
                            value: _connectorType,
                          ),
                        ),
                      ],
                    ),
                  ],
                ),
              ),
              const SizedBox(height: 14),

              // 3 connection/setup methods: Manual (primary), Bluetooth, Wi-Fi
              SegmentedButton<int>(
                segments: const [
                  ButtonSegment(value: 0, icon: Icon(Icons.tune_rounded), label: Text('Manual')),
                  ButtonSegment(value: 1, icon: Icon(Icons.bluetooth_rounded), label: Text('Bluetooth')),
                  ButtonSegment(value: 2, icon: Icon(Icons.wifi_rounded), label: Text('Wi-Fi')),
                ],
                selected: {_modeIndex},
                onSelectionChanged: (sel) => setState(() => _modeIndex = sel.first),
              ),
              const SizedBox(height: 16),

              if (_modeIndex == 0) ...[
                Text(
                  'Popular Indian EVs (10 Presets)',
                  style: VoltTheme.body(size: 12.5, weight: FontWeight.w700, color: VoltColors.inkSecondary),
                ),
                const SizedBox(height: 10),
                SizedBox(
                  height: 86,
                  child: ListView.separated(
                    scrollDirection: Axis.horizontal,
                    itemCount: kVehiclePresets.length,
                    separatorBuilder: (_, _) => const SizedBox(width: 10),
                    itemBuilder: (_, idx) {
                      final p = kVehiclePresets[idx];
                      final selected = _selectedPresetId == p.id;
                      return GestureDetector(
                        onTap: () => _pickPreset(p),
                        child: AnimatedContainer(
                          duration: const Duration(milliseconds: 160),
                          width: 162,
                          padding: const EdgeInsets.all(12),
                          decoration: BoxDecoration(
                            color: selected ? VoltColors.darkCard : VoltColors.surface,
                            borderRadius: BorderRadius.circular(16),
                            border: Border.all(
                              color: selected ? VoltColors.darkCard : VoltColors.border,
                              width: selected ? 1.5 : 1,
                            ),
                          ),
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            mainAxisAlignment: MainAxisAlignment.center,
                            children: [
                              Text(
                                p.name,
                                maxLines: 1,
                                overflow: TextOverflow.ellipsis,
                                style: VoltTheme.body(
                                  size: 13,
                                  weight: FontWeight.w700,
                                  color: selected ? Colors.white : VoltColors.ink,
                                ),
                              ),
                              const SizedBox(height: 4),
                              Text(
                                '${p.rangeKm.toInt()} km · ${p.connectorType}',
                                style: VoltTheme.body(
                                  size: 11.5,
                                  color: selected ? const Color(0xFFA7F3D0) : VoltColors.inkMuted,
                                ),
                              ),
                            ],
                          ),
                        ),
                      );
                    },
                  ),
                ),
                const SizedBox(height: 16),

                Container(
                  padding: const EdgeInsets.all(16),
                  decoration: BoxDecoration(
                    color: VoltColors.surface,
                    borderRadius: BorderRadius.circular(20),
                    border: Border.all(color: VoltColors.border),
                  ),
                  child: Form(
                    key: _formKey,
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.stretch,
                      children: [
                        TextFormField(
                          controller: _modelCtrl,
                          decoration: const InputDecoration(
                            labelText: 'Vehicle Model',
                            prefixIcon: Icon(Icons.directions_car_outlined),
                          ),
                          onChanged: (_) => setState(() => _selectedPresetId = null),
                          validator: (v) =>
                              (v == null || v.trim().length < 2) ? 'Enter EV model name' : null,
                        ),
                        const SizedBox(height: 12),
                        Row(
                          children: [
                            Expanded(
                              child: TextFormField(
                                controller: _rangeCtrl,
                                keyboardType: TextInputType.number,
                                decoration: const InputDecoration(labelText: 'Rated Range (km)'),
                                onChanged: (_) => setState(() {}),
                                validator: (v) {
                                  final numVal = double.tryParse((v ?? '').trim());
                                  if (numVal == null || numVal <= 10 || numVal > 1500) {
                                    return '10–1500 km';
                                  }
                                  return null;
                                },
                              ),
                            ),
                            const SizedBox(width: 12),
                            Expanded(
                              child: TextFormField(
                                controller: _batteryCtrl,
                                keyboardType: TextInputType.number,
                                decoration: const InputDecoration(labelText: 'Battery (kWh)'),
                                onChanged: (_) => setState(() {}),
                                validator: (v) {
                                  final numVal = double.tryParse((v ?? '').trim());
                                  if (numVal == null || numVal <= 1 || numVal > 300) {
                                    return '1–300 kWh';
                                  }
                                  return null;
                                },
                              ),
                            ),
                          ],
                        ),
                        const SizedBox(height: 14),
                        Text(
                          'Connector Type',
                          style: VoltTheme.body(
                            size: 12.5,
                            weight: FontWeight.w700,
                            color: VoltColors.inkSecondary,
                          ),
                        ),
                        const SizedBox(height: 8),
                        Wrap(
                          spacing: 8,
                          runSpacing: 8,
                          children: AppConfig.connectorTypes.map((ct) {
                            final selected = _connectorType == ct;
                            return ChoiceChip(
                              selected: selected,
                              onSelected: (_) => setState(() => _connectorType = ct),
                              label: Text(ct),
                            );
                          }).toList(),
                        ),
                        const SizedBox(height: 14),
                        TextFormField(
                          controller: _plateCtrl,
                          textCapitalization: TextCapitalization.characters,
                          decoration: const InputDecoration(
                            labelText: 'Registration Plate (optional)',
                            hintText: 'KA01EV1234',
                          ),
                        ),
                        const SizedBox(height: 14),

                        // Battery % Slider Inset
                        Container(
                          padding: const EdgeInsets.all(14),
                          decoration: BoxDecoration(
                            color: VoltColors.surfaceElevated,
                            borderRadius: BorderRadius.circular(16),
                            border: Border.all(color: VoltColors.border),
                          ),
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Row(
                                children: [
                                  Icon(
                                    vp.batterySoc < 15
                                        ? Icons.battery_alert_rounded
                                        : Icons.battery_charging_full_rounded,
                                    color: vp.batterySoc < 15
                                        ? VoltColors.emergencyRed
                                        : VoltColors.emeraldBright,
                                  ),
                                  const SizedBox(width: 8),
                                  Expanded(
                                    child: Text(
                                      'Battery: ${vp.batterySoc.toInt()}%',
                                      overflow: TextOverflow.ellipsis,
                                      style: VoltTheme.display(size: 16),
                                    ),
                                  ),
                                  const SizedBox(width: 8),
                                  Text(
                                    '~${liveRangeKm.toStringAsFixed(0)} km left',
                                    style: VoltTheme.body(
                                      size: 13,
                                      weight: FontWeight.w700,
                                      color: VoltColors.emeraldBright,
                                    ),
                                  ),
                                ],
                              ),
                              Slider(
                                value: vp.batterySoc,
                                min: 5,
                                max: 100,
                                divisions: 95,
                                activeColor: vp.batterySoc < 15
                                    ? VoltColors.emergencyRed
                                    : VoltColors.emerald,
                                onChanged: (val) => vp.setBatterySoc(val),
                              ),
                            ],
                          ),
                        ),
                        const SizedBox(height: 8),
                        Material(
                          type: MaterialType.transparency,
                          child: SwitchListTile.adaptive(
                            contentPadding: EdgeInsets.zero,
                            value: _isDefault,
                            onChanged: (v) => setState(() => _isDefault = v),
                            title: const Text('Set as default EV'),
                          ),
                        ),
                        const SizedBox(height: 12),
                        FilledButton.icon(
                          onPressed: vp.savingVehicle ? null : _save,
                          icon: vp.savingVehicle
                              ? const SizedBox(
                                  width: 20,
                                  height: 20,
                                  child: CircularProgressIndicator(
                                    strokeWidth: 2,
                                    color: Colors.white,
                                  ),
                                )
                              : const Icon(Icons.arrow_forward_rounded),
                          label: const Text('Save Vehicle & Find Chargers'),
                        ),
                      ],
                    ),
                  ),
                ),
              ] else ...[
                ObdConnectPanel(
                  key: ValueKey(_modeIndex),
                  startOnWifi: _modeIndex == 2,
                  onUseManual: () => setState(() => _modeIndex = 0),
                ),
                if (widget.isPostLoginFlow && widget.onCompleted != null) ...[
                  const SizedBox(height: 12),
                  FilledButton.icon(
                    onPressed: widget.onCompleted,
                    icon: const Icon(Icons.arrow_forward_rounded),
                    label: const Text('Continue to Home'),
                  ),
                ],
              ],
            ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}

class _DarkStatTile extends StatelessWidget {
  final String label;
  final String value;

  const _DarkStatTile({required this.label, required this.value});

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 10),
      decoration: BoxDecoration(
        color: VoltColors.darkCardMuted,
        borderRadius: BorderRadius.circular(12),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            label,
            style: VoltTheme.body(size: 9.5, weight: FontWeight.w700, color: const Color(0xFFA8A29E)),
          ),
          const SizedBox(height: 2),
          Text(
            value,
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
            style: VoltTheme.display(size: 14.5, color: Colors.white),
          ),
        ],
      ),
    );
  }
}
