class VehiclePreset {
  final String id;
  final String name;
  final double rangeKm;
  final double batteryKwh;
  final String connectorType;

  const VehiclePreset({
    required this.id,
    required this.name,
    required this.rangeKm,
    required this.batteryKwh,
    required this.connectorType,
  });
}

class PresetLocation {
  final String label;
  final double lat;
  final double lng;

  const PresetLocation({
    required this.label,
    required this.lat,
    required this.lng,
  });
}

const List<VehiclePreset> kVehiclePresets = <VehiclePreset>[
  VehiclePreset(id: 'tata-nexon', name: 'Tata Nexon EV Max', rangeKm: 465, batteryKwh: 40.5, connectorType: 'CCS2'),
  VehiclePreset(id: 'tata-tiago', name: 'Tata Tiago EV', rangeKm: 315, batteryKwh: 24.0, connectorType: 'CCS2'),
  VehiclePreset(id: 'mahindra-xuv', name: 'Mahindra XUV400', rangeKm: 456, batteryKwh: 39.4, connectorType: 'CCS2'),
  VehiclePreset(id: 'hyundai-kona', name: 'Hyundai Kona', rangeKm: 452, batteryKwh: 39.2, connectorType: 'CCS2'),
  VehiclePreset(id: 'mg-zs', name: 'MG ZS EV', rangeKm: 461, batteryKwh: 50.3, connectorType: 'CCS2'),
  VehiclePreset(id: 'kia-ev6', name: 'Kia EV6', rangeKm: 708, batteryKwh: 77.4, connectorType: 'CCS2'),
  VehiclePreset(id: 'byd-atto', name: 'BYD Atto 3', rangeKm: 521, batteryKwh: 60.5, connectorType: 'CCS2'),
  VehiclePreset(id: 'ather-450x', name: 'Ather 450X', rangeKm: 150, batteryKwh: 3.7, connectorType: '15A socket'),
  VehiclePreset(id: 'ola-s1', name: 'Ola S1 Pro', rangeKm: 195, batteryKwh: 4.0, connectorType: '15A socket'),
  VehiclePreset(id: 'bmw-i4', name: 'BMW i4', rangeKm: 590, batteryKwh: 83.9, connectorType: 'CCS2'),
];

const List<PresetLocation> kPresetLocations = <PresetLocation>[
  PresetLocation(label: 'MG Road (City Center)', lat: 12.9716, lng: 77.5946),
  PresetLocation(label: 'Koramangala', lat: 12.9352, lng: 77.6245),
  PresetLocation(label: 'Indiranagar', lat: 12.9784, lng: 77.6408),
  PresetLocation(label: 'Electronic City', lat: 12.8452, lng: 77.6602),
  PresetLocation(label: 'Hebbal / Airport Rd', lat: 13.0358, lng: 77.5970),
];
