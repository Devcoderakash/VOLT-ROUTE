import 'package:flutter/foundation.dart';

import '../../core/api/local_cache.dart';
import '../../core/api/volt_api.dart';
import 'obd_service.dart';
import 'vehicle_model.dart';
import 'vehicle_presets.dart';
import 'vehicle_profiles.dart';

class VehicleProvider extends ChangeNotifier {
  final VoltApi api;
  final LocalCache cache;
  final BleObdService bleService = BleObdService();
  final WifiObdService wifiService = WifiObdService();

  List<UserVehicle> _vehicles = [];
  UserVehicle _activeVehicle = UserVehicle(
    id: kVehiclePresets.first.id,
    model: kVehiclePresets.first.name,
    rangeKm: kVehiclePresets.first.rangeKm,
    batteryKwh: kVehiclePresets.first.batteryKwh,
    connectorType: kVehiclePresets.first.connectorType,
    isDefault: true,
  );

  double _batterySoc = 50.0;
  double? _lastTriggeredSoc;
  bool _obdDemoMode = false;
  DateTime? _lastObdReadingAt;

  ObdConnectionState _obdState = ObdConnectionState.disconnected;
  ObdTransport _obdTransport = ObdTransport.none;
  String? _obdMessage;
  List<ObdDeviceItem> _scannedDevices = [];
  bool _savingVehicle = false;
  bool _backendLoadedOnce = false;
  bool _hasCachedLocalVehicle = false;

  VoidCallback? onSignificantSocChange;

  VehicleProvider({required this.api, required this.cache});

  List<UserVehicle> get vehicles => _vehicles;
  UserVehicle get activeVehicle => _activeVehicle;
  double get batterySoc => _batterySoc;
  double get remainingRangeKm => (_batterySoc / 100.0) * _activeVehicle.rangeKm;
  bool get obdDemoMode => _obdDemoMode;
  DateTime? get lastObdReadingAt => _lastObdReadingAt;
  ObdConnectionState get obdState => _obdState;
  ObdTransport get obdTransport => _obdTransport;
  String? get obdMessage => _obdMessage;
  List<ObdDeviceItem> get scannedDevices => _scannedDevices;
  bool get savingVehicle => _savingVehicle;
  bool get hasConfiguredVehicle => _vehicles.isNotEmpty || _hasCachedLocalVehicle;
  bool get needsInitialVehicleSetup => _backendLoadedOnce && _vehicles.isEmpty && !_hasCachedLocalVehicle;
  VehicleObdProfile get obdProfile => VehicleProfileRegistry.resolveForModel(_activeVehicle.model);

  Future<void> initLocal() async {
    final cachedVeh = await cache.loadVehicleJson();
    if (cachedVeh != null) {
      _activeVehicle = UserVehicle.fromJson(cachedVeh);
      _hasCachedLocalVehicle = true;
    } else {
      _hasCachedLocalVehicle = false;
    }
    final cachedSoc = await cache.loadBatterySoc();
    if (cachedSoc != null) {
      _batterySoc = cachedSoc;
    }
    _obdDemoMode = await cache.loadObdDemoMode();
    final obdSnap = await cache.loadObdReading();
    if (obdSnap != null) {
      _lastObdReadingAt = obdSnap.recordedAt;
    }
    notifyListeners();
  }

  Future<void> syncFromBackend({Duration timeout = const Duration(seconds: 3)}) async {
    try {
      final list = await api.fetchVehicles().timeout(timeout);
      _vehicles = list;
      _backendLoadedOnce = true;
      if (list.isNotEmpty) {
        final def = list.firstWhere((v) => v.isDefault, orElse: () => list.first);
        _activeVehicle = def;
        _hasCachedLocalVehicle = true;
        await cache.saveVehicleJson(def.toJson());
      }
      notifyListeners();
    } catch (_) {}
  }

  void clearBackendSession() {
    _vehicles = [];
    _backendLoadedOnce = false;
    _hasCachedLocalVehicle = false;
    notifyListeners();
  }

  Future<void> selectPreset(VehiclePreset preset) async {
    _activeVehicle = UserVehicle(
      id: preset.id,
      model: preset.name,
      rangeKm: preset.rangeKm,
      batteryKwh: preset.batteryKwh,
      connectorType: preset.connectorType,
      isDefault: true,
    );
    await cache.saveVehicleJson(_activeVehicle.toJson());
    notifyListeners();
  }

  Future<void> selectSavedVehicle(UserVehicle v) async {
    _activeVehicle = v;
    await cache.saveVehicleJson(v.toJson());
    notifyListeners();
  }

  Future<void> setBatterySoc(double value, {bool fromObd = false}) async {
    final clamped = value.clamp(1.0, 100.0);
    _batterySoc = clamped;
    await cache.saveBatterySoc(clamped);
    if (fromObd) {
      await cache.saveObdReading(clamped);
      _lastObdReadingAt = DateTime.now();
      final baseline = _lastTriggeredSoc ?? clamped;
      if ((clamped - baseline).abs() >= 2.0) {
        _lastTriggeredSoc = clamped;
        onSignificantSocChange?.call();
      } else {
        _lastTriggeredSoc ??= clamped;
      }
    }
    notifyListeners();
  }

  Future<UserVehicle> saveVehicle({
    required bool isAuthenticated,
    required String model,
    required double rangeKm,
    required double batteryKwh,
    required String connectorType,
    String? plateNumber,
    bool isDefault = true,
    String? editingVehicleId,
  }) async {
    _savingVehicle = true;
    notifyListeners();
    try {
      final cleanModel = model.trim();
      final cleanPlate = plateNumber?.trim();
      final payload = {
        'model': cleanModel,
        'range_km': rangeKm,
        'battery_kwh': batteryKwh,
        'connector_type': connectorType,
        'plate_number': (cleanPlate != null && cleanPlate.isNotEmpty) ? cleanPlate : null,
        'is_default': isDefault,
      };

      UserVehicle saved;
      if (isAuthenticated) {
        saved = editingVehicleId != null
            ? await api.updateVehicle(editingVehicleId, payload)
            : await api.createVehicle(payload);
        _vehicles = await api.fetchVehicles();
        _backendLoadedOnce = true;
      } else {
        saved = UserVehicle(
          id: editingVehicleId ?? 'guest-${DateTime.now().millisecondsSinceEpoch}',
          model: cleanModel,
          rangeKm: rangeKm,
          batteryKwh: batteryKwh,
          connectorType: connectorType,
          plateNumber: (cleanPlate != null && cleanPlate.isNotEmpty) ? cleanPlate : null,
          isDefault: isDefault,
        );
      }

      _activeVehicle = saved;
      _hasCachedLocalVehicle = true;
      await cache.saveVehicleJson(saved.toJson());
      return saved;
    } finally {
      _savingVehicle = false;
      notifyListeners();
    }
  }

  Future<void> setDefaultVehicle(String id) async {
    await api.updateVehicle(id, {'is_default': true});
    await syncFromBackend();
  }

  Future<void> deleteVehicle(String id) async {
    await api.deleteVehicle(id);
    await syncFromBackend();
  }

  Future<void> setObdDemoMode(bool enabled) async {
    _obdDemoMode = enabled;
    await cache.saveObdDemoMode(enabled);
    if (!enabled && _obdTransport == ObdTransport.demo) {
      _obdTransport = ObdTransport.none;
      _obdState = ObdConnectionState.disconnected;
      _obdMessage = null;
    }
    notifyListeners();
  }

  Future<void> startBleScan() async {
    _obdTransport = ObdTransport.bluetooth;
    _obdState = ObdConnectionState.scanning;
    _obdMessage = 'Scanning for nearby Bluetooth ELM327 dongles...';
    notifyListeners();
    try {
      _scannedDevices = await bleService.scan();
      if (_scannedDevices.isEmpty) {
        _obdState = ObdConnectionState.disconnected;
        _obdMessage = 'No BLE OBD dongles found nearby. Ensure dongle is plugged in and ignition is ON.';
      } else {
        _obdState = ObdConnectionState.disconnected;
        _obdMessage = 'Found ${_scannedDevices.length} BLE device(s). Tap one to read SoC.';
      }
    } catch (e) {
      _obdState = ObdConnectionState.error;
      _obdMessage = e.toString().replaceFirst('Exception: ', '');
    }
    notifyListeners();
  }

  Future<void> connectBleDevice(ObdDeviceItem item) async {
    if (item.bleDevice == null) return;
    _obdTransport = ObdTransport.bluetooth;
    _obdState = ObdConnectionState.connecting;
    _obdMessage = 'Connecting to ${item.name}...';
    notifyListeners();

    final res = await bleService.connectAndRead(
      device: item.bleDevice!,
      profile: obdProfile,
    );
    _obdState = res.state;
    _obdMessage = res.message;
    if (res.socPercent != null) {
      await setBatterySoc(res.socPercent!, fromObd: true);
    }
    notifyListeners();
  }

  Future<void> connectWifiObd({String host = '192.168.0.10', int port = 35000}) async {
    _obdTransport = ObdTransport.wifi;
    _obdState = ObdConnectionState.connecting;
    _obdMessage = 'Connecting to Wi-Fi OBD at $host:$port...';
    notifyListeners();

    final res = await wifiService.connectAndRead(
      profile: obdProfile,
      host: host.trim().isEmpty ? '192.168.0.10' : host.trim(),
      port: port,
    );
    _obdState = res.state;
    _obdMessage = res.message;
    if (res.socPercent != null) {
      await setBatterySoc(res.socPercent!, fromObd: true);
    }
    notifyListeners();
  }

  Future<void> applyDemoObdReading(double socPercent) async {
    if (!_obdDemoMode) return;
    _obdTransport = ObdTransport.demo;
    _obdState = ObdConnectionState.connected;
    _obdMessage = 'DEMO MODE (Simulated): Reading ${socPercent.toStringAsFixed(0)}% SoC';
    await setBatterySoc(socPercent, fromObd: true);
  }

  Future<void> disconnectObd() async {
    await bleService.disconnect();
    await wifiService.disconnect();
    _obdTransport = ObdTransport.none;
    _obdState = ObdConnectionState.disconnected;
    _obdMessage = null;
    notifyListeners();
  }

  @override
  void dispose() {
    bleService.disconnect();
    wifiService.disconnect();
    super.dispose();
  }
}
