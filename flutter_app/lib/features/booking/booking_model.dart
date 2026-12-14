class BookingModel {
  final String bookingId;
  final String stationId;
  final String stationName;
  final String stationType;
  final String name;
  final String phone;
  final int slotNumber;
  final String startTime;
  final String endTime;
  final String status;
  final String createdAt;
  final String expectedArrival;
  final String? driverToken;
  final String? hostPhone;
  final String? sessionId;
  final String? sessionStatus;
  final double? kwhDelivered;
  final double? amount;
  final double? pricePerKwh;
  final int? secondsRemaining;
  final String? activationCode;
  final String? paymentStatus;
  final String? stopReason;

  const BookingModel({
    required this.bookingId,
    required this.stationId,
    required this.stationName,
    required this.stationType,
    required this.name,
    required this.phone,
    required this.slotNumber,
    required this.startTime,
    required this.endTime,
    required this.status,
    required this.createdAt,
    required this.expectedArrival,
    this.driverToken,
    this.hostPhone,
    this.sessionId,
    this.sessionStatus,
    this.kwhDelivered,
    this.amount,
    this.pricePerKwh,
    this.secondsRemaining,
    this.activationCode,
    this.paymentStatus,
    this.stopReason,
  });

  bool get isActive =>
      const {'PENDING', 'CONFIRMED', 'ACCEPTED', 'CHARGING'}.contains(status);

  factory BookingModel.fromJson(Map<String, dynamic> j) => BookingModel(
        bookingId: j['booking_id'] as String,
        stationId: j['station_id'] as String,
        stationName: j['station_name'] as String,
        stationType: j['station_type'] as String? ?? 'public',
        name: j['name'] as String,
        phone: j['phone'] as String,
        slotNumber: (j['slot_number'] as num).toInt(),
        startTime: j['start_time'] as String,
        endTime: j['end_time'] as String,
        status: j['status'] as String,
        createdAt: j['created_at'] as String,
        expectedArrival: j['expected_arrival'] as String,
        driverToken: j['driver_token'] as String?,
        hostPhone: j['host_phone'] as String?,
        sessionId: j['session_id'] as String?,
        sessionStatus: j['session_status'] as String?,
        kwhDelivered: (j['kwh_delivered'] as num?)?.toDouble(),
        amount: (j['amount'] as num?)?.toDouble(),
        pricePerKwh: (j['price_per_kwh'] as num?)?.toDouble(),
        secondsRemaining: (j['seconds_remaining'] as num?)?.toInt(),
        activationCode: j['activation_code'] as String?,
        paymentStatus: j['payment_status'] as String?,
        stopReason: j['stop_reason'] as String?,
      );
}
