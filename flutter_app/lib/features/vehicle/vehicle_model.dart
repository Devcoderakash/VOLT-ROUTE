class UserVehicle {
  final String id;
  final String model;
  final double rangeKm;
  final double batteryKwh;
  final String connectorType;
  final String? plateNumber;
  final bool isDefault;

  const UserVehicle({
    required this.id,
    required this.model,
    required this.rangeKm,
    required this.batteryKwh,
    required this.connectorType,
    this.plateNumber,
    required this.isDefault,
  });

  factory UserVehicle.fromJson(Map<String, dynamic> j) => UserVehicle(
        id: j['id'] as String? ?? 'local',
        model: j['model'] as String? ?? 'EV',
        rangeKm: (j['range_km'] as num? ?? 350).toDouble(),
        batteryKwh: (j['battery_kwh'] as num? ?? 40).toDouble(),
        connectorType: j['connector_type'] as String? ?? 'CCS2',
        plateNumber: j['plate_number'] as String?,
        isDefault: j['is_default'] as bool? ?? false,
      );

  Map<String, dynamic> toJson() => {
        'id': id,
        'model': model,
        'range_km': rangeKm,
        'battery_kwh': batteryKwh,
        'connector_type': connectorType,
        'plate_number': plateNumber,
        'is_default': isDefault,
      };
}
