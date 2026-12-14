class VehicleObdProfile {
  final String key;
  final String modelName;
  final bool supportsLiveObd;
  final String? pidCommand;
  final List<String> initCommands;
  final String note;

  const VehicleObdProfile({
    required this.key,
    required this.modelName,
    required this.supportsLiveObd,
    this.pidCommand,
    this.initCommands = const ['ATZ', 'ATE0', 'ATL0', 'ATS0', 'ATH0', 'ATSP0'],
    required this.note,
  });
}

class VehicleProfileRegistry {
  static const String unsupportedMessage =
      'Live battery not supported for this vehicle yet, enter battery % manually.';

  // Only vehicles with SAE J1979 standard EV/HV SoC PID 015B check are listed as experimental.
  // Proprietary Indian EVs (Tata, Mahindra, MG, BYD, Ather, Ola) do not expose uniform public OBD-II SoC PIDs.
  static const Map<String, VehicleObdProfile> profiles = {
    'hyundai kona': VehicleObdProfile(
      key: 'hyundai kona',
      modelName: 'Hyundai Kona',
      supportsLiveObd: true,
      pidCommand: '015B',
      note: 'Experimental SAE J1979 PID 015B (depends on adapter & BMS firmware).',
    ),
    'kia ev6': VehicleObdProfile(
      key: 'kia ev6',
      modelName: 'Kia EV6',
      supportsLiveObd: true,
      pidCommand: '015B',
      note: 'Experimental SAE J1979 PID 015B (depends on adapter & BMS firmware).',
    ),
  };

  static VehicleObdProfile resolveForModel(String modelName) {
    final norm = modelName.trim().toLowerCase();
    for (final entry in profiles.entries) {
      if (norm == entry.key || norm.contains(entry.key)) {
        return entry.value;
      }
    }
    return VehicleObdProfile(
      key: norm,
      modelName: modelName,
      supportsLiveObd: false,
      note: unsupportedMessage,
    );
  }
}
